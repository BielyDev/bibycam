"""Camera do celular (USB) -> ajustes de imagem -> webcam virtual / janela limpa.

Usa o servidor do scrcpy no celular. Requer scrcpy e OBS Studio instalados.
"""
import ctypes
import json
import random
import re
import shutil
import socket
import subprocess
import threading
import time
import tkinter as tk
from ctypes import wintypes
from pathlib import Path
from tkinter import ttk

import av
import cv2
import numpy as np
import pyvirtualcam
from av.codec.hwaccel import HWAccel
from av.video.reformatter import VideoReformatter

CONFIG = Path(__file__).with_name("config.json")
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
PADRAO = dict(
    camera="Traseira aberta", qualidade="1440p 4:3", fps="30",
    espelhar=True, girar="0", lanterna=False, webcam=True, **VISUAL_LIVE,
)


def qualidades_da(camera):
    return [q for q in QUALIDADES if not (camera == "Frontal" and q.startswith("4K"))]


def carregar_config():
    cfg = dict(PADRAO)
    try:
        salvo = json.loads(CONFIG.read_text("utf-8"))
        cfg.update({k: v for k, v in salvo.items() if k in PADRAO and type(v) is type(PADRAO[k])})
    except (OSError, ValueError, AttributeError):
        pass
    if cfg["camera"] not in CAMERAS:
        cfg["camera"] = PADRAO["camera"]
    if cfg["qualidade"] not in qualidades_da(cfg["camera"]):
        cfg["qualidade"] = "1080p 16:9"
    if cfg["fps"] not in ("15", "24", "30"):
        cfg["fps"] = "30"
    if cfg["girar"] not in ("0", "90", "180", "270"):
        cfg["girar"] = "0"
    return cfg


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
    """Uma transmissao de video do celular, lida por um socket local."""

    def __init__(self, opcoes):
        self.adb, servidor, versao = achar_scrcpy()
        self.serial = self._achar_usb()
        self.log = []
        self.porta = self.proc = self.sock = None
        scid = f"{random.getrandbits(31):08x}"
        remoto = "/data/local/tmp/camera-celular-server.jar"
        try:
            self._adb("push", servidor, remoto)
            self.porta = int(self._adb("forward", "tcp:0", f"localabstract:scrcpy_{scid}").strip())
            args = dict(scid=scid, log_level="info", tunnel_forward="true", audio="false",
                        control="false", cleanup="false", raw_stream="true",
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

    def conectar(self, parar):
        """O adb aceita a conexao antes de o servidor existir; insiste ate chegar video."""
        limite = time.monotonic() + 12
        while time.monotonic() < limite and not parar.is_set():
            if self.proc.poll() is not None:
                break
            s = None
            try:
                s = socket.create_connection(("127.0.0.1", self.porta), timeout=2)
                s.settimeout(5)
                dados = s.recv(1 << 18)
                if dados:
                    self.sock = s
                    return dados
            except OSError:
                pass
            if s:
                s.close()
            time.sleep(0.1)
        if parar.is_set():
            return b""
        raise self.erro()

    def erro(self):
        time.sleep(0.3)  # deixa o resto do log chegar
        texto = "\n".join(self.log)
        if "CAMERA_IN_USE" in texto or "Higher-priority" in texto or "Camera error" in texto:
            return ErroCamera("A câmera está em uso. Feche o scrcpy, DroidCam ou Vincular ao Windows.")
        erros = [l for l in self.log if "ERROR" in l]
        return ErroCamera(erros[0][:160] if erros else "A transmissão do celular parou.")

    def fechar(self):
        if self.sock:
            self.sock.close()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(1.5)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
        if self.porta:
            subprocess.run([self.adb, "-s", self.serial, "forward", "--remove", f"tcp:{self.porta}"],
                           capture_output=True, creationflags=SEM_JANELA)


# ---------------------------------------------------------------- motor

class Motor:
    """Roda a captura em uma thread e guarda o ultimo quadro pronto."""

    def __init__(self, cfg, opcoes=None):
        self.cfg = dict(cfg)
        self.opcoes = opcoes
        self.ajuste = montar_ajuste(self.cfg)
        self.parar = threading.Event()
        self.quadro, self.numero = None, 0
        self.bruto, self.chegou, self.falha_ajuste = None, threading.Event(), None
        self.estado, self.falhou = "Conectando ao celular...", False
        self.thread = threading.Thread(target=self._rodar, daemon=True)
        self.thread.start()

    def atualizar(self, cfg):
        self.ajuste = montar_ajuste(cfg)
        self.cfg = dict(cfg)

    def _rodar(self):
        celular = webcam = ajustador = None
        cfg = self.cfg
        try:
            larg, alt, bitrate = QUALIDADES[cfg["qualidade"]]
            opcoes = self.opcoes or dict(
                video_source="camera", camera_id=CAMERAS[cfg["camera"]],
                camera_size=f"{larg}x{alt}", camera_fps=cfg["fps"], video_bit_rate=bitrate,
                **({"camera_torch": "true"} if cfg["lanterna"] and cfg["camera"] == "Traseira principal" else {}))
            saida = tamanho_saida(larg, alt, cfg["girar"])
            celular = Celular(opcoes)
            dados = celular.conectar(self.parar)
            aviso = "webcam desligada"
            if cfg["webcam"] and not self.parar.is_set():
                try:
                    webcam = pyvirtualcam.Camera(*saida, int(cfg["fps"]), backend="obs",
                                                 fmt=pyvirtualcam.PixelFormat.BGR)
                    aviso = "webcam: OBS Virtual Camera"
                except RuntimeError:
                    aviso = "webcam ocupada (pare a câmera virtual no OBS)"
            dec = Decodificador()
            ajustador = threading.Thread(target=self._ajustar, args=(saida, webcam, aviso), daemon=True)
            ajustador.start()
            while not self.parar.is_set():
                frames = dec.alimentar(dados)
                if frames:
                    self.bruto = frames[-1]  # so o mais recente: evita acumular atraso
                    self.chegou.set()
                if self.falha_ajuste:
                    raise self.falha_ajuste
                dados = celular.sock.recv(1 << 20)
                if not dados:
                    raise celular.erro()
        except ErroCamera as e:
            self.estado, self.falhou = str(e), True
        except TimeoutError:
            self.estado, self.falhou = "O celular parou de enviar imagem.", True
        except Exception as e:
            self.estado, self.falhou = f"Erro: {e}", True
        finally:
            self.parar.set()
            self.chegou.set()
            if ajustador:
                ajustador.join(3)
            if webcam:
                webcam.close()
            if celular:
                celular.fechar()

    def _ajustar(self, saida, webcam, aviso):
        """Aplica os ajustes em paralelo com a decodificacao."""
        try:
            conversor = VideoReformatter()
            contagem, inicio = 0, time.monotonic()
            while True:
                self.chegou.wait()
                self.chegou.clear()
                if self.parar.is_set():
                    return
                img = processar(self.bruto, saida, self.cfg, self.ajuste, conversor)
                if webcam:
                    webcam.send(img)
                self.quadro = img
                self.numero += 1
                contagem += 1
                agora = time.monotonic()
                if agora - inicio >= 1:
                    self.estado = f"{saida[0]}x{saida[1]}  |  {contagem / (agora - inicio):.0f} fps  |  {aviso}"
                    contagem, inicio = 0, agora
        except Exception as e:
            self.falha_ajuste = e

    def encerrar(self):
        self.parar.set()


# ---------------------------------------------------------------- desenho (GDI)

class _Cabecalho(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG), ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


_user32, _gdi32 = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
_user32.GetDC.argtypes, _user32.GetDC.restype = [wintypes.HWND], wintypes.HDC
_user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
_gdi32.SetDIBitsToDevice.argtypes = (
    [wintypes.HDC] + [ctypes.c_int] * 2 + [wintypes.DWORD] * 2 + [ctypes.c_int] * 2
    + [wintypes.UINT] * 2 + [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT])


def desenhar(widget, img):
    """Desenha a imagem centralizada no widget, mantendo a proporcao."""
    lw, lh = widget.winfo_width(), widget.winfo_height()
    h, w = img.shape[:2]
    escala = min(lw / w, lh / h)
    nw, nh = max(4, int(w * escala) // 4 * 4), max(4, int(h * escala))
    if (nw, nh) != (w, h):
        img = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR)
    cab = _Cabecalho(ctypes.sizeof(_Cabecalho), nw, -nh, 1, 24)
    hwnd = widget.winfo_id()
    dc = _user32.GetDC(hwnd)
    _gdi32.SetDIBitsToDevice(dc, (lw - nw) // 2, (lh - nh) // 2, nw, nh, 0, 0, 0, nh,
                             img.ctypes.data, ctypes.byref(cab), 0)
    _user32.ReleaseDC(hwnd, dc)


# ---------------------------------------------------------------- interface

class App:
    def __init__(self, raiz, opcoes=None):
        self.raiz, self.opcoes = raiz, opcoes
        self.cfg = carregar_config()
        self.motor = None
        self.limpa = None
        self.visto = -1
        self._salvar_id = None
        raiz.title("Câmera do Celular")
        raiz.minsize(820, 480)
        raiz.protocol("WM_DELETE_WINDOW", self.sair)

        self.video = tk.Frame(raiz, bg="black", width=720, height=540)
        self.video.pack(side="left", fill="both", expand=True)
        self.video.bind("<Expose>", self.redesenhar)
        painel = ttk.Frame(raiz, padding=12)
        painel.pack(side="right", fill="y")
        self.vars = {}

        self.combos = {}
        for nome, rotulo, valores in (
                ("camera", "Câmera", list(CAMERAS)),
                ("qualidade", "Qualidade", qualidades_da(self.cfg["camera"])),
                ("fps", "Quadros por segundo", ["30", "24", "15"]),
                ("girar", "Girar", ["0", "90", "180", "270"])):
            ttk.Label(painel, text=rotulo).pack(anchor="w")
            v = self.vars[nome] = tk.StringVar(value=self.cfg[nome])
            c = self.combos[nome] = ttk.Combobox(painel, textvariable=v, values=valores,
                                                 state="readonly", width=30)
            c.pack(fill="x", pady=(0, 6))
            c.bind("<<ComboboxSelected>>", lambda _e: self.mudou(reiniciar=True))
        for nome, rotulo, reinicia in (
                ("espelhar", "Espelhar", False),
                ("lanterna", "Lanterna (só na traseira principal)", True),
                ("webcam", "Enviar para a webcam virtual", True)):
            v = self.vars[nome] = tk.BooleanVar(value=self.cfg[nome])
            ttk.Checkbutton(painel, text=rotulo, variable=v,
                            command=lambda r=reinicia: self.mudou(reiniciar=r)).pack(anchor="w")

        ttk.Separator(painel).pack(fill="x", pady=8)
        self.rotulos = {}
        for nome, (rotulo, minimo, maximo) in AJUSTES.items():
            linha = ttk.Frame(painel)
            linha.pack(fill="x")
            ttk.Label(linha, text=rotulo).pack(side="left")
            self.rotulos[nome] = ttk.Label(linha)
            self.rotulos[nome].pack(side="right")
            v = self.vars[nome] = tk.DoubleVar(value=self.cfg[nome])
            ttk.Scale(painel, from_=minimo, to=maximo, variable=v,
                      command=lambda _v: self.mudou()).pack(fill="x", pady=(0, 4))
        botoes = ttk.Frame(painel)
        botoes.pack(fill="x", pady=6)
        ttk.Button(botoes, text="Visual live",
                   command=lambda: self.aplicar(VISUAL_LIVE)).pack(side="left", expand=True, fill="x")
        ttk.Button(botoes, text="Zerar",
                   command=lambda: self.aplicar(dict.fromkeys(AJUSTES, 0.0))).pack(side="left", expand=True, fill="x")
        self.botao = ttk.Button(painel, command=self.alternar)
        self.botao.pack(fill="x", pady=(6, 2))
        ttk.Button(painel, text="Janela limpa (para o OBS)", command=self.abrir_limpa).pack(fill="x")
        self.estado = ttk.Label(painel, wraplength=230)
        self.estado.pack(anchor="w", pady=8)

        self.mostrar_valores()
        self.iniciar()
        self.ciclo()

    def mostrar_valores(self):
        for nome, rotulo in self.rotulos.items():
            rotulo.config(text=f"{self.vars[nome].get():+.2f}")

    def mudou(self, reiniciar=False):
        permitidas = qualidades_da(self.vars["camera"].get())
        self.combos["qualidade"].config(values=permitidas)
        if self.vars["qualidade"].get() not in permitidas:
            self.vars["qualidade"].set("1440p 16:9")
        self.cfg = {k: v.get() for k, v in self.vars.items()}
        for nome in AJUSTES:
            self.cfg[nome] = round(self.cfg[nome], 2)
        self.mostrar_valores()
        if self._salvar_id:
            self.raiz.after_cancel(self._salvar_id)
        self._salvar_id = self.raiz.after(500, self.salvar)
        if self.motor and reiniciar:
            self.iniciar()
        elif self.motor:
            self.motor.atualizar(self.cfg)

    def aplicar(self, valores):
        for nome, valor in valores.items():
            self.vars[nome].set(valor)
        self.mudou()

    def salvar(self):
        self._salvar_id = None
        try:
            CONFIG.write_text(json.dumps(self.cfg, indent=2, ensure_ascii=False), "utf-8")
        except OSError as e:
            self.estado.config(text=f"Não consegui salvar os ajustes: {e}")

    def iniciar(self):
        self.parar_motor()
        self.visto = -1
        self.motor = Motor(self.cfg, self.opcoes)
        self.botao.config(text="Parar câmera")

    def parar_motor(self):
        if self.motor:
            self.motor.encerrar()
            self.motor.thread.join(8)  # libera a camera antes de reabrir
            self.motor = None

    def alternar(self):
        if self.motor:
            self.parar_motor()
            self.botao.config(text="Ligar câmera")
            self.estado.config(text="Câmera desligada.")
        else:
            self.iniciar()

    def abrir_limpa(self):
        if self.limpa and self.limpa.winfo_exists():
            self.limpa.lift()
            return
        larg, alt, _ = QUALIDADES[self.cfg["qualidade"]]
        w, h = tamanho_saida(larg, alt, self.cfg["girar"])
        self.limpa = tk.Toplevel(self.raiz, bg="black")
        self.limpa.title("Câmera do Celular - limpa")
        self.limpa.bind("<Expose>", self.redesenhar)
        escala = min(1, self.raiz.winfo_screenwidth() / w, (self.raiz.winfo_screenheight() - 80) / h)
        self.limpa.geometry(f"{int(w * escala)}x{int(h * escala)}+0+0")

    def redesenhar(self, _evento=None):
        self.visto = -1

    def ciclo(self):
        m = self.motor
        if m:
            if m.numero != self.visto and m.quadro is not None:
                self.visto, img = m.numero, m.quadro
                if self.raiz.state() != "iconic":
                    desenhar(self.video, img)
                if self.limpa and self.limpa.winfo_exists() and self.limpa.state() != "iconic":
                    desenhar(self.limpa, img)
            if self.estado.cget("text") != m.estado:
                self.estado.config(text=m.estado)
            if m.falhou:
                self.motor = None
                self.botao.config(text="Tentar de novo")
        self.raiz.after(10, self.ciclo)

    def sair(self):
        self.salvar()
        self.parar_motor()
        self.raiz.destroy()


def main():
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except OSError:
        pass
    raiz = tk.Tk()
    App(raiz)
    raiz.mainloop()


if __name__ == "__main__":
    main()
