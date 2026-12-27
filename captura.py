# SPDX-License-Identifier: GPL-3.0-or-later
"""Captura da camera do celular (USB), ajustes de imagem e webcam virtual.

Usa o servidor do scrcpy no celular. Requer scrcpy e OBS Studio instalados.
"""
import functools
import json
import random
import re
import shutil
import socket
import subprocess
import threading
import time
from pathlib import Path

import av
import cv2
import numpy as np
from av.codec.hwaccel import HWAccel
from av.video.reformatter import VideoReformatter

import aparelho as aparelhos
import borda
import efeitos
from webcam_obs import Ausente, Ocupada, WebcamOBS

CONFIG = Path(__file__).with_name("config.json")
PERFIS = Path(__file__).with_name("perfis.json")
SEM_JANELA = subprocess.CREATE_NO_WINDOW
BITRATE_WIFI = 20_000_000  # acima disso, muitas redes engasgam

AJUSTES = {  # nome: (rotulo, minimo, maximo)
    "brilho": ("Brilho", -0.5, 0.5),
    "gama": ("Gama", -1.0, 1.0),
    "contraste": ("Contraste", -0.5, 1.0),
    "saturacao": ("Saturação", -1.0, 1.0),
    "temperatura": ("Temperatura", -1.0, 1.0),
}
VISUAL_LIVE = dict(brilho=0.0, gama=-0.10, contraste=0.15, saturacao=-0.35, temperatura=0.0)
PADRAO = dict(
    camera="0", qualidade="1080p 16:9", fps="30",
    espelhar=True, girar="0", lanterna=False, webcam=True, zoom=0, perfil="Live", efeitos=[], conexao="usb", wifi="", recolhidas=[],
    **borda.PADRAO, **VISUAL_LIVE,
)
# o que um perfil salvo guarda; lanterna, webcam e conexao ficam de fora de proposito
CHAVES_PERFIL = ("camera", "qualidade", "fps", "girar", "espelhar", "zoom", "efeitos", *borda.PADRAO, *AJUSTES)


# versoes antigas guardavam o nome da camera do Galaxy A54 em vez do numero
NOMES_ANTIGOS = {"Traseira principal": "0", "Frontal": "1", "Traseira aberta": "2"}


def endereco_wifi(texto):
    """Confere e completa "ip" ou "ip:porta". None se nao servir."""
    m = re.fullmatch(r"\s*(\d{1,3}(?:\.\d{1,3}){3})(?::(\d{1,5}))?\s*", texto)
    if not m or any(int(n) > 255 for n in m[1].split(".")) or not 0 < int(m[2] or 5555) < 65536:
        return None
    return f"{m[1]}:{m[2] or 5555}"


def validar(salvo):
    """Completa com o padrao e corrige valores que nao servem para nenhum celular.

    O que depende da camera e ajustado depois, por aparelho.adaptar().
    """
    cfg = dict(PADRAO)
    cfg.update({k: v for k, v in salvo.items() if k in PADRAO and type(v) is type(PADRAO[k])})
    cfg["camera"] = NOMES_ANTIGOS.get(cfg["camera"], cfg["camera"])
    cfg["qualidade"] = cfg["qualidade"].strip() or PADRAO["qualidade"]
    if cfg["fps"] not in aparelhos.FPS:
        cfg["fps"] = "30"
    if cfg["girar"] not in ("0", "90", "180", "270"):
        cfg["girar"] = "0"
    cfg["zoom"] = min(max(cfg["zoom"], -40), aparelhos.ZOOM_MAX)
    cfg["efeitos"] = efeitos.validar(cfg["efeitos"])
    borda.validar(cfg)
    cfg["wifi"] = endereco_wifi(cfg["wifi"]) or ""
    if cfg["conexao"] != "wifi" or not cfg["wifi"]:
        cfg["conexao"] = "usb"
    cfg["recolhidas"] = [x for x in cfg["recolhidas"] if isinstance(x, str)]
    for nome, (_, minimo, maximo) in AJUSTES.items():
        cfg[nome] = min(max(cfg[nome], minimo), maximo)
    return cfg


def _ler(arquivo):
    try:
        dados = json.loads(arquivo.read_text("utf-8"))
        if isinstance(dados, dict):
            return dados
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        pass
    try:  # guarda o arquivo estragado em vez de gravar por cima
        arquivo.replace(arquivo.with_suffix(".estragado.json"))
    except OSError:
        pass
    return {}


def gravar(arquivo, dados):
    """Grava em um arquivo temporario e troca, para nunca deixar pela metade."""
    temporario = arquivo.with_suffix(".tmp")
    temporario.write_text(json.dumps(dados, indent=2, ensure_ascii=False), "utf-8")
    temporario.replace(arquivo)


def carregar_config():
    return validar(_ler(CONFIG))


def carregar_perfis():
    perfis = {}
    for nome, dados in _ler(PERFIS).items():
        if isinstance(dados, dict):
            cfg = validar(dados)
            perfis[nome] = {k: cfg[k] for k in CHAVES_PERFIL}
    return perfis


# ---------------------------------------------------------------- imagem

def montar_ajuste(cfg):
    """Devolve (tabela por canal BGR, matriz de saturacao). Escala parecida com a do OBS."""
    x = np.arange(256, dtype=np.float32) / 255
    g, c = cfg["gama"], cfg["contraste"]
    expoente = 1 - g if g < 0 else 1 / (1 + g)
    ganho = 1 / (1 - c) if c < 0 else 1 + c
    t = cfg["temperatura"] * 0.25
    canais = []
    for mult in (1 - t, 1.0, 1 + t):  # B, G, R
        y = np.power(np.clip(x * mult, 0, 1), expoente)
        y = (y - 0.5) * ganho + 0.5 + cfg["brilho"]
        canais.append(np.clip(y * 255 + 0.5, 0, 255).astype(np.uint8))
    tabela = np.stack(canais, axis=-1).reshape(1, 256, 3)
    s = 1 + cfg["saturacao"]
    luma = np.array([0.0722, 0.7152, 0.2126], dtype=np.float32)
    matriz = np.eye(3, dtype=np.float32) * s + (1 - s) * np.tile(luma, (3, 1))
    return tabela, matriz


def tamanho_saida(largura, altura, girar):
    """Limita o lado menor a 1080, com dimensoes multiplas de 4."""
    if girar in ("90", "270"):
        largura, altura = altura, largura
    escala = min(1.0, 1080 / min(largura, altura))
    return int(largura * escala) // 4 * 4, int(altura * escala) // 4 * 4


def processar(frame, saida, cfg, ajuste, conversor):
    larg, alt = saida
    if cfg["girar"] in ("90", "270"):
        larg, alt = alt, larg
    img = conversor.reformat(frame, width=larg, height=alt, format="bgr24").to_ndarray()
    giro = {"90": cv2.ROTATE_90_CLOCKWISE, "180": cv2.ROTATE_180,
            "270": cv2.ROTATE_90_COUNTERCLOCKWISE}.get(cfg["girar"])
    if giro is not None:
        img = cv2.rotate(img, giro)
    if cfg["espelhar"]:
        img = cv2.flip(img, 1)
    tabela, matriz = ajuste
    img = cv2.LUT(img, tabela)
    if cfg["saturacao"]:
        img = cv2.transform(img, matriz)
    return np.ascontiguousarray(img)


class Decodificador:
    def __init__(self, codec="h265"):
        nome = {"h265": "hevc"}.get(codec, codec)
        try:
            self.ctx = av.CodecContext.create(nome, "r", hwaccel=HWAccel("d3d11va"))
        except Exception:
            self.ctx = av.CodecContext.create(nome, "r")

    def alimentar(self, dados):
        frames = []
        for pacote in self.ctx.parse(dados):
            try:
                frames += self.ctx.decode(pacote)
            except av.error.InvalidDataError:
                pass
        return frames


# ---------------------------------------------------------------- celular

class ErroCamera(Exception):
    """tipo diz a interface que ajuda mostrar: "usb", "autorizar", "wifi" ou ""."""

    def __init__(self, texto, tipo=""):
        super().__init__(texto)
        self.tipo = tipo


@functools.cache
def achar_scrcpy():
    """Devolve (adb, servidor, versao)."""
    pastas = [Path.home() / "scoop/apps/scrcpy/current"]
    exe = shutil.which("scrcpy")
    if exe:
        pastas.append(Path(exe).resolve().parent)
    for pasta in pastas:
        adb, servidor, prog = pasta / "adb.exe", pasta / "scrcpy-server", pasta / "scrcpy.exe"
        if adb.exists() and servidor.exists() and prog.exists():
            texto = subprocess.run([prog, "--version"], capture_output=True, text=True,
                                   creationflags=SEM_JANELA, timeout=15).stdout
            versao = re.search(r"scrcpy (\S+)", texto)
            if versao:
                return str(adb), str(servidor), versao.group(1)
    raise ErroCamera("Não encontrei o scrcpy instalado.")


def _rodar_adb(adb, *args, tempo=20):
    return subprocess.run([adb, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=SEM_JANELA, timeout=tempo)


def configurar_wifi():
    """Com o celular no cabo, liga o adb por Wi-Fi e devolve o endereco.

    Reinicia o adb do celular: a camera precisa estar desligada. Vale ate o celular reiniciar.
    """
    celular = Celular()
    rede = celular._adb("shell", "ip -f inet addr show wlan0")
    ip = re.search(r"inet (\d+(?:\.\d+){3})", rede)
    if not ip:
        raise ErroCamera("O celular não está conectado a uma rede Wi-Fi.")
    endereco = endereco_wifi(ip[1])
    celular._adb("tcpip", "5555")
    limite = time.monotonic() + 15
    while True:
        time.sleep(1)
        try:
            celular._achar_wifi(endereco)
            return endereco
        except ErroCamera as e:
            if time.monotonic() > limite:
                if e.tipo == "autorizar":
                    raise
                raise ErroCamera("O celular não respondeu pelo Wi-Fi. Confira se ele e o PC estão na "
                                 "mesma rede e se o roteador não isola os aparelhos.") from None


class Celular:
    """Uma transmissao de video do celular, lida por um socket local.

    O servidor so abre a camera depois que os dois sockets conectam. Por isso da para
    preparar uma nova transmissao enquanto a anterior ainda usa a camera.
    """

    REMOTO = "/data/local/tmp/camera-celular-server.jar"
    enviados = set()  # celulares que ja receberam o servidor nesta execucao
    conhecidos = {}  # serial -> Aparelho

    def __init__(self, wifi=""):
        self.adb, self.servidor, self.versao = achar_scrcpy()
        self.wifi = wifi
        self.serial = self._achar_wifi(wifi) if wifi else self._achar_usb()
        self.log = []
        self.porta = self.proc = self.sock = self.controle = None
        if self.serial not in self.enviados:
            self._adb("push", self.servidor, self.REMOTO)
            self.enviados.add(self.serial)

    def _comando(self, **args):
        return (f"CLASSPATH={self.REMOTO} app_process / com.genymobile.scrcpy.Server {self.versao} "
                + " ".join(f"{k}={v}" for k, v in args.items()))

    def detectar(self):
        """Descobre as cameras do celular. So consulta na primeira vez ou apos uma atualizacao."""
        if self.serial in self.conhecidos:
            return self.conhecidos[self.serial]
        sdk, modelo, sistema = (self._adb(
            "shell", "getprop ro.build.version.sdk; getprop ro.product.model; getprop ro.build.fingerprint"
        ).splitlines() + [""] * 3)[:3]
        if sdk.strip().isdigit() and int(sdk) < 31:
            raise ErroCamera("Este celular tem um Android antigo. É preciso o Android 12 ou mais novo.")
        sistema = f"{sistema.strip()} scrcpy-{self.versao}"
        achado = aparelhos.lembrar(self.serial, sistema)
        if not achado:
            listagem = self._adb("shell", self._comando(
                list_encoders="true", list_camera_sizes="true", cleanup="false") + " 2>&1")
            achado = aparelhos.interpretar(listagem, self._adb("shell", "dumpsys media.camera"), modelo.strip())
            if not achado:
                self.enviados.discard(self.serial)
                raise ErroCamera("O celular não informou nenhuma câmera que o programa possa usar.")
        aparelhos.guardar(self.serial, sistema, achado)
        self.conhecidos[self.serial] = achado
        return achado

    def iniciar(self, codec, opcoes):
        """Inicia o servidor no celular, ainda sem abrir a camera."""
        scid = f"{random.getrandbits(31):08x}"
        self.porta = int(self._adb("forward", "tcp:0", f"localabstract:scrcpy_{scid}").strip())
        comando = self._comando(
            scid=scid, log_level="info", tunnel_forward="true", audio="false", control="true",
            clipboard_autosync="false", power_on="false", cleanup="false", raw_stream="true",
            send_dummy_byte="true", video_codec=codec, **opcoes)
        self.proc = subprocess.Popen(
            [self.adb, "-s", self.serial, "shell", comando], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=SEM_JANELA)
        threading.Thread(target=self._ler_log, daemon=True).start()

    def _achar_usb(self):
        saida = _rodar_adb(self.adb, "devices", "-l").stdout
        linhas = [l.split() for l in saida.splitlines()[1:] if l.strip()]
        # celulares por Wi-Fi aparecem como ip:porta ou adb-...._adb-tls-connect
        cabo = [l for l in linhas if len(l) > 1 and ":" not in l[0] and "_adb-tls" not in l[0]]
        for l in cabo:
            if l[1] == "device":
                return l[0]
        if any(l[1] == "unauthorized" for l in cabo):
            raise ErroCamera("Desbloqueie o celular e toque em Permitir no aviso de depuração USB.", "autorizar")
        raise ErroCamera("Não encontrei nenhum celular no cabo USB.", "usb")

    def _achar_wifi(self, endereco):
        try:
            saida = _rodar_adb(self.adb, "connect", endereco, tempo=8).stdout
            estado = _rodar_adb(self.adb, "-s", endereco, "get-state", tempo=5)
        except subprocess.TimeoutExpired:
            saida, estado = "", None
        if estado and estado.returncode == 0 and estado.stdout.strip() == "device":
            return endereco
        if "authenticate" in saida or (estado and "unauthorized" in estado.stderr):
            raise ErroCamera("Desbloqueie o celular e toque em Permitir no aviso de depuração.", "autorizar")
        raise ErroCamera(f"Não encontrei o celular em {endereco}.", "wifi")

    def _adb(self, *args):
        r = _rodar_adb(self.adb, "-s", self.serial, *args)
        if r.returncode:
            raise ErroCamera(f"Falha no adb: {(r.stderr or r.stdout).strip()[:150]}")
        return r.stdout

    def _ler_log(self):
        for linha in self.proc.stdout:
            self.log.append(linha.rstrip())
            del self.log[:-60]

    def preparar(self, parar):
        """Liga o socket de video. O adb aceita a conexao antes de o servidor existir,
        entao insiste ate chegar o byte que confirma a ligacao."""
        limite = time.monotonic() + 12
        while time.monotonic() < limite and not parar.is_set():
            if self.proc.poll() is not None:
                break
            s = None
            try:
                s = socket.create_connection(("127.0.0.1", self.porta), timeout=2)
                if s.recv(1):
                    self.sock = s
                    return
            except OSError:
                pass
            if s:
                s.close()
            time.sleep(0.05)
        if not parar.is_set():
            raise self.erro()

    def abrir_camera(self):
        """Liga o socket de controle, o que libera o servidor para abrir a camera."""
        self.controle = socket.create_connection(("127.0.0.1", self.porta), timeout=2)
        self.controle.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.settimeout(8)

    def mudar_lanterna(self, ligada):
        self.controle.sendall(bytes([18, ligada]))

    def mudar_zoom(self, passos):
        self.controle.sendall(bytes([19 if passos > 0 else 20]) * abs(passos))

    def erro(self):
        time.sleep(0.3)  # deixa o resto do log chegar
        self.enviados.discard(self.serial)  # reenvia o servidor na proxima tentativa
        texto = "\n".join(self.log)
        if "CAMERA_IN_USE" in texto or "Higher-priority" in texto or "Camera error" in texto:
            return ErroCamera("A câmera está em uso. Feche o scrcpy, DroidCam ou Vincular ao Windows.")
        erros = [l for l in self.log if "ERROR" in l]
        return ErroCamera(erros[0][:160] if erros else "A transmissão do celular parou.")

    def interromper(self):
        """Destrava uma leitura em andamento, vinda de outra thread."""
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def fechar(self):
        for s in (self.sock, self.controle):
            if s:
                s.close()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(1.5)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
        if self.porta:
            subprocess.run([self.adb, "-s", self.serial, "forward", "--remove", f"tcp:{self.porta}"],
                           capture_output=True, creationflags=SEM_JANELA)


# ---------------------------------------------------------------- webcam

class Webcam:
    """Webcam virtual que continua no ar enquanto a camera do celular e trocada."""

    def __init__(self):
        self.estado = "desligada"  # desligada | ativa | ocupada | ausente | falhou
        self.ligada = False
        self._cam = self._ultimo = None
        self._quando = self._tentar_em = 0.0
        self._trava = threading.Lock()
        self._fim = threading.Event()
        threading.Thread(target=self._repetir, daemon=True).start()

    def ligar(self, ligada):
        with self._trava:
            self.ligada, self._tentar_em = ligada, 0.0
            if not ligada:
                self._soltar()

    def enviar(self, img):
        with self._trava:
            self._ultimo = img
            self._mandar(img)

    def pausar(self):
        """Camera desligada: libera a webcam ate chegar outra imagem."""
        with self._trava:
            self._soltar()

    def fechar(self):
        self._fim.set()
        self.ligar(False)

    def _mandar(self, img):
        agora = time.monotonic()
        if not self.ligada:
            return
        alt, larg = img.shape[:2]
        if self._cam and (self._cam.largura, self._cam.altura) != (larg, alt):
            self._cam.fechar()
            self._cam = None
        if not self._cam:
            if agora < self._tentar_em:
                return
            try:
                self._cam = WebcamOBS(larg, alt)
            except (Ocupada, Ausente, OSError) as e:
                self.estado = {Ocupada: "ocupada", Ausente: "ausente"}.get(type(e), "falhou")
                self._tentar_em = agora + 1
                return
            self.estado = "ativa"
        self._cam.enviar(img)
        self._quando = agora

    def _repetir(self):
        """Reenvia o ultimo quadro quando a camera demora, para a chamada nao cair."""
        while not self._fim.wait(0.1):
            with self._trava:
                if self._cam and self._ultimo is not None and time.monotonic() - self._quando > 0.15:
                    self._mandar(self._ultimo)

    def _soltar(self):
        if self._cam:
            self._cam.fechar()
        self._cam = self._ultimo = None
        self.estado = "desligada"


# ---------------------------------------------------------------- saida

class Saida:
    """Aplica efeitos e borda e entrega a imagem. Vive enquanto o programa estiver aberto."""

    def __init__(self, webcam):
        self.webcam = webcam
        self.erros = {}  # erros dos shaders, por arquivo
        self._vez, self._chegou, self._fim = None, threading.Event(), False
        self._thread = threading.Thread(target=self._rodar, daemon=True)
        self._thread.start()

    def enviar(self, motor, img, cfg):
        self._vez = motor, img, cfg  # so o mais recente: evita acumular atraso
        self._chegou.set()

    def fechar(self):
        self._fim = True
        self._chegou.set()
        self._thread.join(3)

    def _rodar(self):
        placa, moldura = efeitos.Processador(), borda.Moldura()
        placa.preparar()
        while True:
            self._chegou.wait()
            self._chegou.clear()
            if self._fim:
                break
            motor, img, cfg = self._vez
            if motor.parar.is_set():
                continue
            img = moldura.aplicar(placa.aplicar(img, cfg["efeitos"]), cfg)
            self.erros = placa.erros
            if not motor.parar.is_set():
                self.webcam.enviar(img)
                motor.entregar(img)
        placa.fechar()


# ---------------------------------------------------------------- motor

class Motor:
    """Roda a captura em uma thread e guarda o ultimo quadro pronto.

    Camera, qualidade e fps valem na abertura; o resto muda ao vivo por atualizar().
    O motor anterior so e parado quando este ja esta pronto para abrir a camera.
    """

    def __init__(self, cfg, destino, anterior=None, opcoes=None):
        self.cfg, self.ajuste = dict(cfg), montar_ajuste(cfg)
        self.destino, self.anterior, self.opcoes = destino, anterior, opcoes
        self.parar = threading.Event()
        self.quadro, self.numero = None, 0
        self.bruto, self.chegou, self.falha_ajuste = None, threading.Event(), None
        self.erro, self.erro_tipo, self.saida, self.fps = None, "", None, 0
        self.contagem, self.inicio = 0, time.monotonic()
        self.celular = self.aparelho = self.camera = None
        self.thread = threading.Thread(target=self._rodar, daemon=True)
        self.thread.start()

    def atualizar(self, cfg):
        self.ajuste = montar_ajuste(cfg)
        self.cfg = dict(cfg)

    def entregar(self, img):
        """Recebe de volta a imagem pronta, ja com os efeitos."""
        self.quadro, self.saida = img, (img.shape[1], img.shape[0])
        self.numero += 1
        self.contagem += 1
        agora = time.monotonic()
        if agora - self.inicio >= 1:
            self.fps = round(self.contagem / (agora - self.inicio))
            self.contagem, self.inicio = 0, agora

    def encerrar(self):
        self.parar.set()
        self.chegou.set()
        if self.celular:
            self.celular.interromper()
        if self.anterior:
            self.anterior.encerrar()

    def esperar(self, tempo=10):
        self.thread.join(tempo)
        if self.anterior:
            self.anterior.esperar(tempo)

    def _parar_anterior(self):
        if self.anterior:
            self.anterior.encerrar()
            self.anterior.esperar()
            self.anterior = None

    def _rodar(self):
        celular = ajustador = None
        try:
            wifi = self.cfg["wifi"] if self.cfg["conexao"] == "wifi" else ""
            celular = self.celular = Celular(wifi)
            aparelho = celular.detectar()
            cfg = aparelhos.adaptar(self.cfg, aparelho)
            self.camera = aparelho.camera(cfg["camera"])
            self.aparelho = aparelho  # a interface adapta a configuracao dela ao ver isto
            larg, alt, bitrate = self.camera.qualidades()[cfg["qualidade"]]
            if wifi:
                bitrate = min(bitrate, BITRATE_WIFI)
            self.lanterna = cfg["lanterna"] and self.camera.lanterna
            self.zoom = cfg["zoom"]
            celular.iniciar(aparelho.codec, self.opcoes or dict(
                video_source="camera", camera_id=self.camera.id,
                camera_size=f"{larg}x{alt}", video_bit_rate=bitrate,
                **({"camera_fps": cfg["fps"]} if self.camera.fps else {}),
                camera_torch=str(self.lanterna).lower(),
                camera_zoom=f"{aparelhos.ZOOM_PASSO ** self.zoom:.4f}"))
            celular.preparar(self.parar)
            if self.parar.is_set():
                return
            self._parar_anterior()
            celular.abrir_camera()
            dec = Decodificador(aparelho.codec)
            ajustador = threading.Thread(target=self._ajustar, args=(celular,), daemon=True)
            ajustador.start()
            while not self.parar.is_set():
                dados = celular.sock.recv(1 << 20)
                if self.falha_ajuste:
                    raise self.falha_ajuste
                if not dados:
                    if self.parar.is_set():
                        break
                    raise celular.erro()
                frames = dec.alimentar(dados)
                if frames:
                    self.bruto = frames[-1]  # so o mais recente: evita acumular atraso
                    self.chegou.set()
        except Exception as e:
            if not self.parar.is_set():
                self.erro_tipo = getattr(e, "tipo", "")
                if isinstance(e, TimeoutError):
                    self.erro = "O celular parou de enviar imagem."
                else:
                    self.erro = str(e) if isinstance(e, ErroCamera) else f"Erro inesperado: {e}"
        finally:
            if self.erro:
                self._parar_anterior()
            self.parar.set()
            self.chegou.set()
            if ajustador:
                ajustador.join(3)
            if celular:
                celular.fechar()

    def _controlar(self, celular, cfg):
        """Leva zoom e lanterna para a camera. So funciona depois do primeiro quadro."""
        if self.opcoes:
            return
        falta = min(max(cfg["zoom"], self.camera.zoom_min), self.camera.zoom_max) - self.zoom
        if falta:
            passos = max(-3, min(3, falta))  # poucos por quadro: o zoom desliza
            celular.mudar_zoom(passos)
            self.zoom += passos
        lanterna = cfg["lanterna"] and self.camera.lanterna
        if lanterna != self.lanterna:
            celular.mudar_lanterna(lanterna)
            self.lanterna = lanterna

    def _ajustar(self, celular):
        """Aplica os ajustes em paralelo com a decodificacao."""
        try:
            conversor = VideoReformatter()
            while True:
                self.chegou.wait()
                self.chegou.clear()
                if self.parar.is_set():
                    return
                frame, cfg = self.bruto, self.cfg
                saida = tamanho_saida(frame.width, frame.height, cfg["girar"])
                img = processar(frame, saida, cfg, self.ajuste, conversor)
                self.destino.enviar(self, img, cfg)
                self._controlar(celular, cfg)
        except Exception as e:
            self.falha_ajuste = e
