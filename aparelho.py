# SPDX-License-Identifier: GPL-3.0-or-later
"""Descobre as cameras de cada celular e o que cada uma aceita."""
import json
import math
import re
from dataclasses import asdict, dataclass
from pathlib import Path

ARQUIVO = Path(__file__).with_name("aparelhos.json")  # evita consultar o celular toda vez
VERSAO = 1  # mude quando o formato guardado mudar

# Tamanhos oferecidos quando a camera aceita: nome -> (largura, altura, bitrate)
QUALIDADES = {
    "4K 16:9": (3840, 2160, 60_000_000),
    "1440p 16:9": (2560, 1440, 45_000_000),
    "1080p 16:9": (1920, 1080, 30_000_000),
    "720p 16:9": (1280, 720, 15_000_000),
    "1440p 4:3": (1920, 1440, 40_000_000),
    "1080p 4:3": (1440, 1080, 25_000_000),
    "720p 4:3": (960, 720, 12_000_000),
}
FPS = ("15", "24", "30")
ZOOM_PASSO = 1 + 1 / 16  # o servidor do scrcpy anda nestes passos
ZOOM_MAX = 23  # passos; cerca de 4x


@dataclass(frozen=True)
class Camera:
    id: str
    nome: str
    tamanhos: tuple  # ((largura, altura), ...)
    fps: tuple  # subconjunto de FPS; vazio = deixa o celular escolher
    zoom_min: int  # em passos
    zoom_max: int
    lanterna: bool

    def qualidades(self):
        """Nome -> (largura, altura, bitrate), so com o que a camera aceita."""
        boas = {n: q for n, q in QUALIDADES.items() if q[:2] in self.tamanhos}
        if not boas:  # aparelho incomum: oferece os maiores tamanhos dele
            for w, h in sorted(self.tamanhos, key=lambda t: -t[0] * t[1])[:4]:
                boas[f"{w}x{h}"] = w, h, max(8_000_000, min(60_000_000, w * h * 14))
        return boas


@dataclass(frozen=True)
class Aparelho:
    modelo: str
    codec: str  # h265 ou h264
    cameras: tuple

    def camera(self, id_):
        return next((c for c in self.cameras if c.id == id_), self.cameras[0])


def _lentes(dumpsys):
    """id -> (campo de visao relativo, tem lanterna), do que o Android publicar."""
    lentes = {}
    partes = re.split(r"== Camera HAL device \S*/(\w+) \(v[\d.]+\) static information", dumpsys)
    for id_, bloco in zip(partes[1::2], partes[2::2]):
        def campo(nome):
            m = re.search(rf"android\.{nome} \(\w+\): \w+\[\d+\]\s*\[([^\]]*)\]", bloco)
            return m.group(1).split() if m else []
        try:
            foco = min(float(f) for f in campo(r"lens\.info\.availableFocalLengths"))
            larg, alt = (float(x) for x in campo(r"sensor\.info\.physicalSize")[:2])
            visao = math.hypot(larg, alt) / (2 * foco)
        except (ValueError, ZeroDivisionError):
            visao = None
        flash = campo(r"flash\.info\.available")
        lentes.setdefault(id_, (visao, flash[0] == "TRUE" if flash else None))
    return lentes


def interpretar(listagem, dumpsys="", modelo=""):
    """Monta o Aparelho a partir da listagem do scrcpy. None se nao houver camera."""
    lentes = _lentes(dumpsys)
    brutas, atual = [], None
    for linha in listagem.splitlines():
        m = re.search(r"--camera-id=(\S+)\s+\((\w+),\s*\d+x\d+(.*)\)\s*$", linha)
        if m:
            resto = m.group(3)
            fps = re.search(r"fps=[{\[]([^}\]]*)", resto)
            zoom = re.search(r"zoom-range=\[([\d.]+),\s*([\d.]+)\]", resto)
            atual = {"id": m.group(1), "lado": m.group(2), "tamanhos": [],
                     "fps": re.findall(r"\d+", fps.group(1)) if fps else [],
                     "zoom": (float(zoom.group(1)), float(zoom.group(2))) if zoom else (1.0, 1.0)}
            brutas.append(atual)
        elif "High speed" in linha:
            atual = None  # tamanhos de camera lenta nao servem para uso normal
        elif atual is not None and (t := re.match(r"\s+- (\d+)x(\d+)\s*$", linha)):
            atual["tamanhos"].append((int(t.group(1)), int(t.group(2))))
    ordem = {"back": 0, "front": 1}
    brutas = sorted((b for b in brutas if b["tamanhos"]), key=lambda b: ordem.get(b["lado"], 2))
    if not brutas:
        return None

    cameras, principais, nomes = [], {}, set()
    for b in brutas:
        base = {"back": "Traseira", "front": "Frontal"}.get(b["lado"], "Externa")
        visao, flash = lentes.get(b["id"], (None, None))
        if b["lado"] not in principais:
            principais[b["lado"]] = visao
            nome = "Traseira principal" if base == "Traseira" else base
            flash = base == "Traseira" if flash is None else flash
        else:
            nome, ref = base, principais[b["lado"]]
            if visao and ref:
                nome += " aberta" if visao / ref > 1.3 else " tele" if visao / ref < 0.7 else ""
        unico, n = nome, 2
        while unico in nomes or unico == "Traseira":
            unico, n = f"{nome} {n}", n + 1
        nomes.add(unico)
        menor, maior = b["zoom"]
        passo = math.log(ZOOM_PASSO)
        cameras.append(Camera(
            b["id"], unico, tuple(b["tamanhos"]),
            tuple(f for f in FPS if f in b["fps"]),
            min(0, math.ceil(math.log(max(menor, 0.1)) / passo)),
            max(0, min(ZOOM_MAX, math.floor(math.log(max(maior, 1)) / passo))), bool(flash)))
    codec = "h264" if "--video-codec=h264" in listagem and "--video-codec=h265" not in listagem else "h265"
    return Aparelho(modelo, codec, tuple(cameras))


def adaptar(cfg, aparelho):
    """Ajusta a configuracao ao que a camera escolhida aceita."""
    cam = aparelho.camera(cfg["camera"])
    qualidade, opcoes = cfg["qualidade"], list(cam.qualidades())
    if qualidade not in opcoes:  # a melhor no mesmo formato, ou a melhor que houver
        formato = qualidade.split()[-1]
        qualidade = next((q for q in opcoes if q.endswith(formato)), opcoes[0])
    return {**cfg, "camera": cam.id, "qualidade": qualidade,
            "fps": cfg["fps"] if cfg["fps"] in cam.fps or not cam.fps else cam.fps[-1],
            "zoom": min(max(cfg["zoom"], cam.zoom_min), cam.zoom_max)}


# ---------------------------------------------------------------- memoria em disco

def _ler():
    try:
        dados = json.loads(ARQUIVO.read_text("utf-8"))
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def _montar(d):
    cams = tuple(Camera(**{**c, "tamanhos": tuple(map(tuple, c["tamanhos"])), "fps": tuple(c["fps"])})
                 for c in d["cameras"])
    return Aparelho(d["modelo"], d["codec"], cams) if cams else None


def lembrar(serial=None, sistema=None):
    """O aparelho guardado; sem argumentos, o ultimo usado."""
    dados = _ler()
    item = dados.get(serial) if serial else next(reversed(dados.values()), None)
    try:
        if item["versao"] == VERSAO and sistema in (None, item["sistema"]):
            return _montar(item["aparelho"])
    except (TypeError, KeyError):
        pass
    return None


def guardar(serial, sistema, aparelho):
    dados = _ler()
    dados.pop(serial, None)  # volta para o fim: o ultimo usado
    dados[serial] = {"versao": VERSAO, "sistema": sistema, "aparelho": asdict(aparelho)}
    try:
        ARQUIVO.write_text(json.dumps(dados, indent=1, ensure_ascii=False), "utf-8")
    except OSError:
        pass  # so perde a memoria; na proxima vez consulta de novo
