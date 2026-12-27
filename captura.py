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
import pyvirtualcam
from av.codec.hwaccel import HWAccel
from av.video.reformatter import VideoReformatter

import efeitos

CONFIG = Path(__file__).with_name("config.json")
PERFIS = Path(__file__).with_name("perfis.json")
SEM_JANELA = subprocess.CREATE_NO_WINDOW

CAMERAS = {
    "Traseira principal": 0,
    "Traseira aberta": 2,
    "Frontal": 1,
}
# (largura, altura, bitrate). Cada camera so aceita os tamanhos da sua lista.
QUALIDADES = {
    "4K 16:9": (3840, 2160, 60_000_000),
    "1440p 16:9": (2560, 1440, 45_000_000),
    "1080p 16:9": (1920, 1080, 30_000_000),
    "1440p 4:3": (1920, 1440, 40_000_000),
    "720p 16:9": (1280, 720, 15_000_000),
}
AJUSTES = {  # nome: (rotulo, minimo, maximo)
    "brilho": ("Brilho", -0.5, 0.5),
    "gama": ("Gama", -1.0, 1.0),
    "contraste": ("Contraste", -0.5, 1.0),
    "saturacao": ("Saturação", -1.0, 1.0),
    "temperatura": ("Temperatura", -1.0, 1.0),
}
VISUAL_LIVE = dict(brilho=0.0, gama=-0.10, contraste=0.15, saturacao=-0.35, temperatura=0.0)
ZOOM_PASSO = 1 + 1 / 16  # o servidor do scrcpy anda nestes passos
ZOOM_MAX = 23  # passos; cerca de 4x
PADRAO = dict(
    camera="Traseira aberta", qualidade="1440p 4:3", fps="30",
    espelhar=True, girar="0", lanterna=False, webcam=True, zoom=0, perfil="Live", efeitos=[], **VISUAL_LIVE,
)
# o que um perfil salvo guarda; lanterna e webcam ficam de fora de proposito
CHAVES_PERFIL = ("camera", "qualidade", "fps", "girar", "espelhar", "zoom", "efeitos", *AJUSTES)


def qualidades_da(camera):
    return [q for q in QUALIDADES if not (camera == "Frontal" and q.startswith("4K"))]


def validar(salvo):
    """Completa com o padrao e corrige valores que nao servem."""
    cfg = dict(PADRAO)
    cfg.update({k: v for k, v in salvo.items() if k in PADRAO and type(v) is type(PADRAO[k])})
    if cfg["camera"] not in CAMERAS:
        cfg["camera"] = PADRAO["camera"]
    if cfg["qualidade"] not in qualidades_da(cfg["camera"]):
        cfg["qualidade"] = "1080p 16:9"
    if cfg["fps"] not in ("15", "24", "30"):
        cfg["fps"] = "30"
    if cfg["girar"] not in ("0", "90", "180", "270"):
        cfg["girar"] = "0"
    cfg["zoom"] = min(max(cfg["zoom"], 0), ZOOM_MAX)
    cfg["efeitos"] = efeitos.validar(cfg["efeitos"])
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
    def __init__(self):
        try:
            self.ctx = av.CodecContext.create("hevc", "r", hwaccel=HWAccel("d3d11va"))
        except Exception:
            self.ctx = av.CodecContext.create("hevc", "r")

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
    pass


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


class Celular:
    """Uma transmissao de video do celular, lida por um socket local.

    O servidor so abre a camera depois que os dois sockets conectam. Por isso da para
    preparar uma nova transmissao enquanto a anterior ainda usa a camera.
    """

    enviados = set()  # celulares que ja receberam o servidor nesta execucao

    def __init__(self, opcoes):
        self.adb, servidor, versao = achar_scrcpy()
        self.serial = self._achar_usb()
        self.log = []
        self.porta = self.proc = self.sock = self.controle = None
        scid = f"{random.getrandbits(31):08x}"
        remoto = "/data/local/tmp/camera-celular-server.jar"
        try:
            if self.serial not in self.enviados:
                self._adb("push", servidor, remoto)
                self.enviados.add(self.serial)
            self.porta = int(self._adb("forward", "tcp:0", f"localabstract:scrcpy_{scid}").strip())
            args = dict(scid=scid, log_level="info", tunnel_forward="true", audio="false",
                        control="true", clipboard_autosync="false", power_on="false",
                        cleanup="false", raw_stream="true", send_dummy_byte="true",
                        video_codec="h265", **opcoes)
            comando = (f"CLASSPATH={remoto} app_process / com.genymobile.scrcpy.Server {versao} "
                       + " ".join(f"{k}={v}" for k, v in args.items()))
            self.proc = subprocess.Popen(
                [self.adb, "-s", self.serial, "shell", comando], stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                encoding="utf-8", errors="replace", creationflags=SEM_JANELA)
            threading.Thread(target=self._ler_log, daemon=True).start()
        except BaseException:
            self.fechar()
            raise

    def _achar_usb(self):
        saida = subprocess.run([self.adb, "devices", "-l"], capture_output=True, text=True,
                               creationflags=SEM_JANELA, timeout=20).stdout
        linhas = [l.split() for l in saida.splitlines()[1:] if l.strip()]
        prontos = [l[0] for l in linhas if len(l) > 1 and l[1] == "device"]
        if prontos:
            return next((s for s in prontos if ":" not in s), prontos[0])
        if any("unauthorized" in l for l in linhas):
            raise ErroCamera("Aceite a depuração USB na tela do celular.")
        raise ErroCamera("Celular não encontrado. Confira o cabo e a depuração USB.")

    def _adb(self, *args):
        r = subprocess.run([self.adb, "-s", self.serial, *args], capture_output=True, text=True,
                           creationflags=SEM_JANELA, timeout=20)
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
        self.estado = "desligada"  # desligada | ativa | ocupada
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
        if self._cam and (self._cam.width, self._cam.height) != (larg, alt):
            self._cam.close()
            self._cam = None
        if not self._cam:
            if agora < self._tentar_em:
                return
            try:
                self._cam = pyvirtualcam.Camera(larg, alt, 30, backend="obs",
                                                fmt=pyvirtualcam.PixelFormat.BGR)
            except RuntimeError:
                self.estado, self._tentar_em = "ocupada", agora + 3
                return
            self.estado = "ativa"
        self._cam.send(img)
        self._quando = agora

    def _repetir(self):
        """Reenvia o ultimo quadro quando a camera demora, para a chamada nao cair."""
        while not self._fim.wait(0.1):
            with self._trava:
                if self._cam and self._ultimo is not None and time.monotonic() - self._quando > 0.15:
                    self._mandar(self._ultimo)

    def _soltar(self):
        if self._cam:
            self._cam.close()
        self._cam = self._ultimo = None
        self.estado = "desligada"


# ---------------------------------------------------------------- saida

class Saida:
    """Aplica os efeitos e entrega a imagem. Vive enquanto o programa estiver aberto."""

    def __init__(self, webcam):
        self.webcam = webcam
        self.erros = {}  # erros dos shaders, por arquivo
        self._vez, self._chegou, self._fim = None, threading.Event(), False
        self._thread = threading.Thread(target=self._rodar, daemon=True)
        self._thread.start()

    def enviar(self, motor, img, lista):
        self._vez = motor, img, lista  # so o mais recente: evita acumular atraso
        self._chegou.set()

    def fechar(self):
        self._fim = True
        self._chegou.set()
        self._thread.join(3)

    def _rodar(self):
        placa = efeitos.Processador()
        placa.preparar()
        while True:
            self._chegou.wait()
            self._chegou.clear()
            if self._fim:
                break
            motor, img, lista = self._vez
            if motor.parar.is_set():
                continue
            img = placa.aplicar(img, lista)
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
        self.erro, self.saida, self.fps = None, None, 0
        self.contagem, self.inicio = 0, time.monotonic()
        self.celular = None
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
        cfg = self.cfg
        try:
            larg, alt, bitrate = QUALIDADES[cfg["qualidade"]]
            self.tem_lanterna = cfg["camera"] == "Traseira principal"
            self.lanterna = cfg["lanterna"] and self.tem_lanterna
            self.zoom = cfg["zoom"]
            opcoes = self.opcoes or dict(
                video_source="camera", camera_id=CAMERAS[cfg["camera"]],
                camera_size=f"{larg}x{alt}", camera_fps=cfg["fps"], video_bit_rate=bitrate,
                camera_torch=str(self.lanterna).lower(),
                camera_zoom=f"{ZOOM_PASSO ** self.zoom:.4f}")
            celular = self.celular = Celular(opcoes)
            celular.preparar(self.parar)
            if self.parar.is_set():
                return
            self._parar_anterior()
            celular.abrir_camera()
            dec = Decodificador()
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
        falta = cfg["zoom"] - self.zoom
        if falta:
            passos = max(-3, min(3, falta))  # poucos por quadro: o zoom desliza
            celular.mudar_zoom(passos)
            self.zoom += passos
        lanterna = cfg["lanterna"] and self.tem_lanterna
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
                self.destino.enviar(self, img, cfg["efeitos"])
                self._controlar(celular, cfg)
        except Exception as e:
            self.falha_ajuste = e
