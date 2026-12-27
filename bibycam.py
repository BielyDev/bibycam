# SPDX-License-Identifier: GPL-3.0-or-later
"""BiByCam: interface."""
import ctypes
import functools
import os
import sys
import threading

import cv2
from PySide6.QtCore import QByteArray, QLibraryInfo, QPointF, QRectF, QSize, Qt, QTimer, QTranslator, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QToolButton, QVBoxLayout, QWidget)

import aparelho as aparelhos
import borda
import efeitos
from captura import (
    AJUSTES, CHAVES_PERFIL, CONFIG, PERFIS, VISUAL_LIVE, ErroCamera, Motor, Saida, Webcam,
    carregar_config, carregar_perfis, configurar_wifi, endereco_wifi, gravar, tamanho_saida)

NOME = "BiByCam"
VERSAO = "1.0.0"
PAGINA = "https://bielydev.itch.io/bibycam"
FUNDO, LATERAL, CENTRO, REALCE = "#1e1f22", "#2b2d31", "#313338", "#404249"
TEXTO, APAGADO, DESTAQUE = "#dbdee1", "#949ba4", "#5865f2"
VERDE, AMARELO, VERMELHO = "#23a55a", "#f0b232", "#da373c"

# perfis padrao: o original deixa camera, qualidade, fps e espelhamento como estao
LIMPO = dict(girar="0", zoom=0, efeitos=[], **borda.PADRAO)
PRONTOS = {
    "Live": {**LIMPO, **VISUAL_LIVE},
    "Natural": {**LIMPO, **dict.fromkeys(AJUSTES, 0.0)},
}

ESTILO = f"""
* {{ font-family: "Segoe UI"; font-size: 14px; color: {TEXTO}; }}
QToolTip {{ background: #111214; color: {TEXTO}; border: none; padding: 6px 8px; }}
#raiz, #centro {{ background: {CENTRO}; }}
#lateral, #ajustes, #conteudo, #lista, QDialog {{ background: {LATERAL}; }}
#rodape {{ background: #232428; }}
#titulo {{ font-size: 16px; font-weight: 600; color: #f2f3f5; }}
#secao {{ font-size: 12px; font-weight: 700; color: {APAGADO}; }}
#apagado {{ font-size: 12px; color: {APAGADO}; }}
#valor {{ font-size: 12px; color: {APAGADO}; }}
#item {{ text-align: left; padding: 8px 10px; border: none; border-radius: 6px;
         background: transparent; color: {APAGADO}; font-weight: 500; }}
#item:hover {{ background: #35373c; color: {TEXTO}; }}
#item:checked {{ background: {REALCE}; color: #ffffff; }}
#item:focus, #segmento:focus, #redondo:focus, #lupa:focus, #primario:focus {{ border: 2px solid #00a8fc; }}
#segmento {{ background: {FUNDO}; border: none; border-radius: 6px; padding: 7px 0; color: {APAGADO}; }}
#segmento:hover {{ color: {TEXTO}; }}
#segmento:checked {{ background: {DESTAQUE}; color: #ffffff; font-weight: 600; }}
#redondo {{ background: {LATERAL}; border: none; border-radius: 24px; }}
#redondo:hover {{ background: {REALCE}; }}
#redondo:checked {{ background: #ffffff; }}
#redondo:disabled {{ background: #2e3035; }}
#secundario {{ background: transparent; border: none; border-radius: 6px; padding: 9px 14px; }}
#secundario:hover {{ background: {REALCE}; }}
#perigo {{ background: {VERMELHO}; color: #ffffff; border: none; border-radius: 6px;
           padding: 9px 18px; font-weight: 600; }}
#perigo:hover {{ background: #a12828; }}
#erro {{ font-size: 12px; color: #fa777c; }}
QLineEdit {{ background: {FUNDO}; border: 1px solid {FUNDO}; border-radius: 6px; padding: 9px 10px;
             selection-background-color: {DESTAQUE}; }}
QLineEdit:focus {{ border-color: {DESTAQUE}; }}
QMenu {{ background: #111214; border: 1px solid {FUNDO}; padding: 6px; }}
QMenu::item {{ padding: 8px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {DESTAQUE}; color: #ffffff; }}
QMenu::separator {{ height: 1px; background: {REALCE}; margin: 4px 6px; }}
#versao {{ background: transparent; border: none; border-radius: 4px; padding: 4px 6px;
           font-size: 12px; color: {APAGADO}; }}
#versao:hover {{ color: #00a8fc; text-decoration: underline; }}
#versao:focus {{ border: 2px solid #00a8fc; }}
#cartao {{ background: #232428; border-radius: 8px; }}
#virtual {{ background: #232428; border: 1px solid {REALCE}; border-radius: 10px; }}
#virtual[ativa="true"] {{ border-color: {VERDE}; }}
#divisoria {{ background: #3a3c43; border: none; }}
#dobra {{ text-align: left; background: transparent; border: none; border-radius: 6px;
          padding: 6px 4px; font-size: 12px; font-weight: 700; color: {APAGADO}; }}
#dobra:hover {{ color: {TEXTO}; }}
#dobraEfeito {{ text-align: left; background: transparent; border: none; border-radius: 6px;
                padding: 4px 0; font-weight: 600; }}
#dobraEfeito:hover {{ color: #ffffff; }}
#dobra:focus, #dobraEfeito:focus {{ border: 2px solid #00a8fc; }}
#passos {{ color: {TEXTO}; }}
#lupa {{ background: transparent; border: none; border-radius: 6px; }}
#lupa:hover {{ background: {REALCE}; }}
#desligar {{ background: {VERMELHO}; border: none; border-radius: 24px; }}
#desligar:hover {{ background: #a12828; }}
#desligar[ligar="true"] {{ background: #248046; }}
#desligar[ligar="true"]:hover {{ background: #1a6334; }}
#primario {{ background: {DESTAQUE}; color: #ffffff; border: none; border-radius: 6px;
             padding: 9px 18px; font-weight: 600; }}
#primario:hover {{ background: #4752c4; }}
QComboBox {{ background: {FUNDO}; border: none; border-radius: 6px; padding: 8px 10px; }}
QComboBox::drop-down {{ border: none; width: 0; }}
QComboBox QAbstractItemView {{ background: {LATERAL}; border: 1px solid {FUNDO}; outline: none;
                               padding: 4px; selection-background-color: {REALCE}; }}
QScrollArea {{ border: none; background: {LATERAL}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {FUNDO}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""

ICONES = {
    "aberta": '<path d="M6 9l6 6 6-6"/>',
    "fechada": '<path d="M9 6l6 6-6 6"/>',
    "ajuda": '<circle cx="12" cy="12" r="9"/><path d="M9.2 9a2.9 2.9 0 0 1 5.6 1c0 2-2.8 2.4-2.8 4M12 17.2h.01"/>',
    "novo": '<path d="M12 5v14M5 12h14"/>',
    "opcoes": '<path d="M5 12h.01M12 12h.01M19 12h.01"/>',
    "perfil": '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    "menos": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5M8 11h6"/>',
    "mais": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5M8 11h6M11 8v6"/>',
    "camera": '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2"/>',
    "visual": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    "espelhar": '<path d="M12 3v18M8 7l-6 10h6V7zM16 7l6 10h-6V7z"/>',
    "girar": '<path d="M21 3v6h-6"/><path d="M20.5 13a9 9 0 1 1-2.2-7.4L21 9"/>',
    "lanterna": '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/>',
    "janela": '<path d="M14 3h7v7M21 3l-9 9M19 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5"/>',
    "energia": '<path d="M12 2v10M18.4 6.6a9 9 0 1 1-12.8 0"/>',
}


def pixmap_svg(nome, cor, tam=20, dpr=2):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{cor}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONES[nome]}</svg>')
    pm = QPixmap(tam * dpr, tam * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


@functools.cache
def icone(nome, cor=TEXTO, cor_ativo=None):
    ic = QIcon(pixmap_svg(nome, cor))
    ic.addPixmap(pixmap_svg(nome, "#5c5e66"), QIcon.Mode.Disabled)
    if cor_ativo:
        ic.addPixmap(pixmap_svg(nome, cor_ativo), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def icone_app():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(DESTAQUE))
    p.drawRoundedRect(0, 0, 64, 64, 18, 18)
    p.drawPixmap(14, 14, pixmap_svg("camera", "#ffffff", 36, 1))
    p.end()
    return QIcon(pm)


def rotulo(texto, nome):
    r = QLabel(texto)
    r.setObjectName(nome)
    return r


def barra_escura(janela):
    """Pinta a barra de titulo (a cor exata so funciona no Windows 11)."""
    c = QColor(FUNDO)
    dwm = ctypes.windll.dwmapi
    for atributo, valor in ((20, 1), (35, c.red() | c.green() << 8 | c.blue() << 16)):
        v = ctypes.c_int(valor)
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(int(janela.winId())), atributo, ctypes.byref(v), 4)


class Video(QWidget):
    """Mostra o ultimo quadro mantendo a proporcao."""

    def __init__(self, raio=0, parent=None):
        super().__init__(parent)
        self.raio, self.quadro = raio, None

    def mostrar(self, quadro):
        self.quadro = quadro
        self.update()

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            if self.raio:
                caminho = QPainterPath()
                caminho.addRoundedRect(QRectF(self.rect()), self.raio, self.raio)
                p.setClipPath(caminho)
            p.fillRect(self.rect(), QColor("#111214" if self.raio else "#000000"))
            if self.quadro is None:
                return
            img, dpr = self.quadro, self.devicePixelRatioF()
            h, w = img.shape[:2]
            lw, lh = self.width() * dpr, self.height() * dpr
            escala = min(lw / w, lh / h)
            nw, nh = max(1, round(w * escala)), max(1, round(h * escala))
            if (nw, nh) != (w, h):
                img = cv2.resize(img, (nw, nh),
                                 interpolation=cv2.INTER_AREA if escala < 1 else cv2.INTER_LINEAR)
            qimg = QImage(img.data, nw, nh, nw * 3, QImage.Format.Format_BGR888)
            qimg.setDevicePixelRatio(dpr)
            p.drawImage(QPointF((lw - nw) / 2 / dpr, (lh - nh) / 2 / dpr), qimg)


class JanelaLimpa(Video):
    """So a imagem, para o OBS capturar."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{NOME} - limpa")

    def ajustar(self, tamanho):
        tela = self.screen().availableGeometry()
        dpr = self.devicePixelRatioF()
        w, h = tamanho[0] / dpr, tamanho[1] / dpr
        escala = min(1, tela.width() / w, (tela.height() - 40) / h)
        self.resize(int(w * escala), int(h * escala))


class Interruptor(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(40, 24)

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#00a8fc"), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
            p.setBrush(QColor(VERDE if self.isChecked() else "#80848e"))
            p.drawRoundedRect(QRectF(1, 1, 38, 22), 11, 11)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QRectF(20 if self.isChecked() else 4, 4, 16, 16))


class Deslizante(QSlider):
    """Barra preenchida a partir do zero; dois cliques voltam ao padrao."""

    MARGEM = 8

    def __init__(self, minimo, maximo, pagina=10, padrao=0):
        super().__init__(Qt.Orientation.Horizontal)
        self.padrao = padrao
        self.setRange(minimo, maximo)
        self.setPageStep(pagina)
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip("Dois cliques para voltar ao padrão")

    def _x(self, valor):
        fracao = (valor - self.minimum()) / (self.maximum() - self.minimum())
        return self.MARGEM + fracao * (self.width() - 2 * self.MARGEM)

    def _ir_para(self, x):
        fracao = (x - self.MARGEM) / (self.width() - 2 * self.MARGEM)
        self.setValue(round(self.minimum() + fracao * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._ir_para(e.position().x())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._ir_para(e.position().x())

    def mouseReleaseEvent(self, e):
        e.accept()

    def mouseDoubleClickEvent(self, _e):
        self.setValue(self.padrao)

    def wheelEvent(self, e):
        e.ignore()  # deixa o painel rolar sem mexer no ajuste

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            meio, x, zero = self.height() / 2, self._x(self.value()), self._x(max(self.minimum(), 0))
            p.setBrush(QColor("#4e5058"))
            p.drawRoundedRect(QRectF(self.MARGEM, meio - 3, self.width() - 2 * self.MARGEM, 6), 3, 3)
            p.setBrush(QColor(DESTAQUE))
            p.drawRoundedRect(QRectF(min(x, zero), meio - 3, abs(x - zero), 6), 3, 3)
            if self.hasFocus():
                p.setPen(QPen(QColor("#00a8fc"), 2))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(x, meio), 7, 7)


class Seletor(QComboBox):
    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(APAGADO), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            x, y = self.width() - 18, self.height() / 2
            p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class BotaoCor(QAbstractButton):
    """Amostra da cor; clicar abre o seletor, que mostra o resultado ao vivo."""

    mudou = Signal(str)

    def __init__(self, titulo):
        super().__init__()
        self.titulo, self.cor = titulo, "#ffffff"
        self.setFixedSize(92, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(titulo)
        self.setToolTip("Escolher cor")
        self.clicked.connect(self.escolher)

    def mostrar(self, cor):
        self.cor = cor
        self.update()

    def escolher(self):
        antes = self.cor
        d = QColorDialog(QColor(antes), self.window())
        d.setWindowTitle(self.titulo)
        d.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        d.currentColorChanged.connect(lambda c: self.mudou.emit(c.name()))
        barra_escura(d)
        if not d.exec():
            self.mudou.emit(antes)

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#00a8fc" if self.hasFocus() else "#4e5058"), 1.5))
            p.setBrush(QColor(FUNDO))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
            p.setPen(QPen(QColor("#6d6f78"), 1))
            p.setBrush(QColor(self.cor))
            p.drawRoundedRect(QRectF(6, 6, 16, 16), 4, 4)
            p.setPen(QColor(TEXTO))
            fonte = p.font()
            fonte.setPixelSize(12)
            p.setFont(fonte)
            p.drawText(QRectF(28, 0, 60, 28), Qt.AlignmentFlag.AlignVCenter, self.cor)


class Secao(QWidget):
    """Titulo com seta que mostra ou esconde o conteudo."""

    def __init__(self, titulo, ao_mudar, acao=None):
        super().__init__()
        fora = QVBoxLayout(self)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        topo = QHBoxLayout()
        self.botao = QPushButton(titulo, objectName="dobra")
        self.botao.setCheckable(True)
        self.botao.setIconSize(QSize(16, 16))
        self.botao.setCursor(Qt.CursorShape.PointingHandCursor)
        self.botao.clicked.connect(ao_mudar)
        topo.addWidget(self.botao, 1)
        if acao:
            topo.addWidget(acao)
        fora.addLayout(topo)
        self.corpo = QWidget(objectName="conteudo")
        self.dentro = QVBoxLayout(self.corpo)
        self.dentro.setContentsMargins(4, 8, 4, 6)
        self.dentro.setSpacing(8)
        fora.addWidget(self.corpo)

    def abrir(self, aberta):
        self.botao.setChecked(aberta)
        self.botao.setIcon(icone("aberta" if aberta else "fechada", APAGADO))
        self.botao.setToolTip("Esconder" if aberta else "Mostrar")
        self.corpo.setVisible(aberta)


class DialogoUSB(QDialog):
    """Passo a passo da depuracao USB."""

    PASSOS = (
        "Abra <b>Configurações &gt; Sobre o telefone</b> e toque 7 vezes em <b>Número da versão</b>. "
        "Em Samsung, ele fica em <b>Informações do software</b>.",
        "Volte às Configurações e abra <b>Opções do desenvolvedor</b>. Em alguns celulares, "
        "fica dentro de <b>Sistema</b>.",
        "Ative a <b>Depuração USB</b>.",
        "Conecte o cabo, desbloqueie o celular e toque em <b>Permitir</b>.",
    )

    def __init__(self, pai):
        super().__init__(pai)
        self.setWindowTitle("Depuração USB")
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(12)
        d.addWidget(rotulo("Como ativar a depuração USB", "titulo"))
        for n, passo in enumerate(self.PASSOS, 1):
            t = rotulo(f"{n}. {passo}", "passos")
            t.setWordWrap(True)
            d.addWidget(t)
        nota = rotulo("Alguns cabos servem só para carregar: se o celular não aparecer, tente outro. "
                      "Permita apenas computadores em que você confia, porque a depuração dá bastante "
                      "acesso ao celular.", "apagado")
        nota.setWordWrap(True)
        d.addWidget(nota)
        ok = QPushButton("Entendi", objectName="primario")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        d.addWidget(ok, 0, Qt.AlignmentFlag.AlignRight)
        barra_escura(self)


class DialogoWifi(QDialog):
    """Escolhe o endereco do celular na rede, sozinho pelo cabo ou digitado."""

    pronto = Signal(str, str)  # endereco, erro

    def __init__(self, pai, endereco, antes):
        super().__init__(pai)
        self.antes = antes  # desliga a camera antes de mexer no adb do celular
        self.setWindowTitle("Conexão Wi-Fi")
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(10)
        d.addWidget(rotulo("Conectar por Wi-Fi", "titulo"))
        self._texto(d, "O celular e o PC precisam estar na mesma rede. O cabo só é necessário para "
                       "configurar, e de novo sempre que o celular reiniciar.")
        self.b_cabo = QPushButton("Configurar pelo cabo USB", objectName="primario")
        self.b_cabo.clicked.connect(self.pelo_cabo)
        d.addWidget(self.b_cabo)
        d.addSpacing(6)
        self._texto(d, "Ou, se já estiver configurado, digite o endereço do celular:")
        linha = QHBoxLayout()
        self.campo = QLineEdit(endereco)
        self.campo.setPlaceholderText("192.168.0.10:5555")
        self.campo.setAccessibleName("Endereço do celular")
        self.b_usar = QPushButton("Conectar", objectName="secundario")
        self.b_usar.clicked.connect(self.pelo_endereco)
        linha.addWidget(self.campo, 1)
        linha.addWidget(self.b_usar)
        d.addLayout(linha)
        self.aviso = rotulo("", "erro")
        self.aviso.setWordWrap(True)
        d.addWidget(self.aviso)
        self._texto(d, "Use só em redes de confiança: enquanto ativo, o celular aceita pedidos de "
                       "depuração pela rede. Reiniciar o celular desativa.")
        for b in (self.b_cabo, self.b_usar):
            b.setAutoDefault(False)
        self.campo.returnPressed.connect(self.pelo_endereco)
        self.pronto.connect(self._terminou)
        barra_escura(self)

    def _texto(self, d, texto):
        t = rotulo(texto, "apagado")
        t.setWordWrap(True)
        d.addWidget(t)

    def pelo_endereco(self):
        self.endereco = endereco_wifi(self.campo.text())
        if self.endereco:
            self.accept()
        else:
            self.aviso.setText("Digite um endereço como 192.168.0.10:5555.")

    def pelo_cabo(self):
        self.setEnabled(False)
        self.aviso.setText("")
        self.b_cabo.setText("Configurando...")
        esperar = self.antes()

        def trabalho():
            try:
                esperar()
                self.pronto.emit(configurar_wifi(), "")
            except ErroCamera as e:
                self.pronto.emit("", str(e))
            except Exception as e:
                self.pronto.emit("", f"Erro inesperado: {e}")
        threading.Thread(target=trabalho, daemon=True).start()

    def _terminou(self, endereco, erro):
        self.setEnabled(True)
        self.b_cabo.setText("Configurar pelo cabo USB")
        self.aviso.setText(erro)
        if endereco:
            self.endereco = endereco
            self.accept()

    def reject(self):
        if self.isEnabled():  # nao fecha no meio da configuracao
            super().reject()


class Dialogo(QDialog):
    """Pergunta curta. Com `validar`, pede um nome; sem, so confirma."""

    def __init__(self, pai, titulo, acao, texto="", valor="", validar=None):
        super().__init__(pai)
        self.validar = validar
        self.setWindowTitle(titulo)
        self.setFixedWidth(380)
        d = QVBoxLayout(self)
        d.setContentsMargins(20, 20, 20, 16)
        d.setSpacing(10)
        d.addWidget(rotulo(titulo, "titulo"))
        if texto:
            t = rotulo(texto, "apagado")
            t.setWordWrap(True)
            d.addWidget(t)
        self.campo = QLineEdit(valor)
        self.campo.setMaxLength(24)
        self.campo.setPlaceholderText("Nome do perfil")
        self.campo.setAccessibleName("Nome do perfil")
        self.campo.selectAll()
        self.erro = rotulo("", "erro")
        self.campo.textChanged.connect(lambda _: self.erro.setText(""))
        if validar:
            d.addWidget(self.campo)
            d.addWidget(self.erro)
        linha = QHBoxLayout()
        linha.addStretch()
        cancelar = QPushButton("Cancelar", objectName="secundario")
        cancelar.setAutoDefault(False)
        cancelar.clicked.connect(self.reject)
        ok = QPushButton(acao, objectName="primario" if validar else "perigo")
        ok.setDefault(True)
        ok.clicked.connect(self.confirmar)
        linha.addWidget(cancelar)
        linha.addWidget(ok)
        d.addLayout(linha)
        barra_escura(self)

    def nome(self):
        return " ".join(self.campo.text().split())

    def confirmar(self):
        erro = self.validar(self.nome()) if self.validar else ""
        if erro:
            self.erro.setText(erro)
        else:
            self.accept()


class Janela(QWidget):
    def __init__(self, opcoes=None):
        super().__init__()
        self.opcoes = opcoes
        self.cfg = carregar_config()
        self.aparelho = aparelhos.lembrar()  # o ultimo celular, ate conectar
        if self.aparelho:
            self.cfg = aparelhos.adaptar(self.cfg, self.aparelho)
        self.perfis = carregar_perfis()
        self.perfis_mudaram = False
        if self.cfg["perfil"] not in {**PRONTOS, **self.perfis}:
            self.cfg["perfil"] = ""
        self.guardar_ativo()  # o ultimo estado vale mais que o perfil gravado
        self.webcam = Webcam()
        self.webcam.ligar(self.cfg["webcam"])
        self.saida = Saida(self.webcam)
        # motor: o pedido mais recente; no_ar: o que esta fornecendo imagem
        self.motor = self.ultimo_motor = self.no_ar = None
        self.visto = -1
        self.limpa = JanelaLimpa()
        self.setObjectName("raiz")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(f"{NOME} {VERSAO}")
        self.resize(1240, 760)
        self.setMinimumSize(1000, 540)

        base = QHBoxLayout(self)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)
        base.addWidget(self._lateral())
        base.addWidget(self._centro(), 1)
        base.addWidget(self._ajustes())

        self.salvar_depois = QTimer(self, singleShot=True, interval=500)
        self.salvar_depois.timeout.connect(self.salvar)
        self.relogio = QTimer(self, interval=10)
        self.relogio.setTimerType(Qt.TimerType.PreciseTimer)
        self.relogio.timeout.connect(self.ciclo)
        # contorno de foco so para quem navega com Tab
        for b in self.findChildren(QAbstractButton):
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()
        self.vigia = QTimer(self, interval=700)  # percebe shaders editados fora daqui
        self.vigia.timeout.connect(self.mostrar_efeitos)
        self.sincronizar()
        self.iniciar()
        self.relogio.start()
        self.vigia.start()

    # ---- montagem

    def _lupa(self, nome_icone, dica, ao_clicar=None):
        b = QToolButton(objectName="lupa")
        b.setFixedSize(30, 30)
        b.setIconSize(QSize(18, 18))
        b.setIcon(icone(nome_icone, APAGADO))
        b.setToolTip(dica)
        b.setAccessibleName(dica)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if ao_clicar:
            b.clicked.connect(lambda: ao_clicar())
        return b

    def montar_perfis(self):
        """Refaz a lista da lateral."""
        for b in self.b_perfis.values():
            self.lista.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.b_perfis = {}
        for i, nome in enumerate([*PRONTOS, *(n for n in self.perfis if n not in PRONTOS)]):
            b = QPushButton(objectName="item")
            b.setCheckable(True)
            b.setIcon(icone("visual" if nome in PRONTOS else "perfil", APAGADO, "#ffffff"))
            b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(lambda _=0, n=nome: self.aplicar_perfil(n))
            dentro = QHBoxLayout(b)
            dentro.setContentsMargins(0, 0, 4, 0)
            dentro.addStretch()
            mais = self._lupa("opcoes", f"Opções de {nome}")
            mais.clicked.connect(lambda _=0, n=nome, m=mais: self.menu_perfil(n).popup(
                m.mapToGlobal(m.rect().bottomLeft())))
            dentro.addWidget(mais)
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(
                lambda p, n=nome, o=b: self.menu_perfil(n).popup(o.mapToGlobal(p)))
            self.b_perfis[nome] = b
            self.lista.insertWidget(i, b)

    def menu_perfil(self, nome):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if nome in PRONTOS:
            menu.addAction("Resetar perfil", lambda: self.resetar_perfil(nome)).setEnabled(
                nome in self.perfis)
        else:
            menu.addAction("Renomear", lambda: self.renomear_perfil(nome))
            menu.addSeparator()
            menu.addAction("Excluir", lambda: self.excluir_perfil(nome))
        return menu

    def _lateral(self):
        w = QFrame(objectName="lateral")
        w.setFixedWidth(220)
        fora = QVBoxLayout(w)
        fora.setContentsMargins(0, 0, 0, 0)
        cima = QVBoxLayout()
        cima.setContentsMargins(10, 18, 10, 10)
        cima.setSpacing(3)
        topo = QHBoxLayout()
        topo.setContentsMargins(8, 0, 2, 4)
        topo.addWidget(rotulo("PERFIS", "secao"))
        topo.addStretch()
        topo.addWidget(self._lupa("novo", "Salvar os ajustes atuais como novo perfil", self.novo_perfil))
        cima.addLayout(topo)

        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lista = QWidget(objectName="lista")
        rolagem.setWidget(lista)
        self.lista = QVBoxLayout(lista)
        self.lista.setContentsMargins(0, 0, 0, 0)
        self.lista.setSpacing(3)
        self.lista.addStretch()
        self.b_perfis = {}
        self.montar_perfis()
        cima.addWidget(rolagem, 1)
        fora.addLayout(cima, 1)

        rodape = QFrame(objectName="rodape")
        r = QHBoxLayout(rodape)
        r.setContentsMargins(16, 10, 10, 10)
        r.setSpacing(12)
        self.ponto = QLabel()
        self.ponto.setFixedSize(10, 10)
        textos = QVBoxLayout()
        textos.setSpacing(0)
        self.l_estado = QLabel()
        self.l_estado.setStyleSheet("font-weight: 600;")
        self.l_detalhe = rotulo("", "apagado")
        textos.addWidget(self.l_estado)
        textos.addWidget(self.l_detalhe)
        r.addWidget(self.ponto)
        r.addLayout(textos, 1)
        versao = QPushButton(f"v{VERSAO}", objectName="versao")
        versao.setToolTip(f"Abrir a página do {NOME}")
        versao.setCursor(Qt.CursorShape.PointingHandCursor)
        versao.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(PAGINA)))
        r.addWidget(versao)
        self.b_versao = versao
        fora.addWidget(rodape)
        return w

    def _redondo(self, nome_icone, dica, ao_clicar, marcavel=False):
        b = QToolButton(objectName="redondo")
        b.setFixedSize(48, 48)
        b.setIconSize(QSize(20, 20))
        b.setIcon(icone(nome_icone, TEXTO, FUNDO))
        b.setCheckable(marcavel)
        b.setToolTip(dica)
        b.setAccessibleName(dica)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(ao_clicar)
        return b

    def _centro(self):
        w = QFrame(objectName="centro")
        c = QVBoxLayout(w)
        c.setContentsMargins(16, 16, 16, 16)
        c.setSpacing(12)
        topo = QHBoxLayout()
        self.c_camera = Seletor()
        self.c_camera.setAccessibleName("Câmera")
        self.c_camera.setFixedWidth(230)
        self.c_camera.setPlaceholderText("Conecte o celular")
        self.c_camera.setIconSize(QSize(18, 18))
        self.c_camera.activated.connect(lambda _: self.trocar_camera(self.c_camera.currentData()))
        topo.addWidget(self.c_camera)
        topo.addStretch()
        self.grupo_conexao = QButtonGroup(self)
        self.b_conexao = {}
        for tipo, texto, dica in (("usb", "USB", "Cabo USB: melhor qualidade e menos atraso"),
                                  ("wifi", "Wi-Fi", "Sem cabo, com um pouco menos de qualidade")):
            b = QPushButton(texto, objectName="segmento")
            b.setCheckable(True)
            b.setFixedWidth(68)
            b.setToolTip(dica)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, t=tipo: self.trocar_conexao(t))
            self.grupo_conexao.addButton(b)
            self.b_conexao[tipo] = b
            topo.addWidget(b)
        topo.addWidget(self._lupa("ajuda", "Como ativar a depuração USB", self.ajuda_usb))
        c.addLayout(topo)

        self.video = Video(raio=10)
        self.video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c.addWidget(self.video, 1)

        aviso = QVBoxLayout(self.video)
        aviso.setSpacing(6)
        aviso.addStretch()
        self.l_aviso = rotulo("", "titulo")
        self.l_ajuda = rotulo("", "apagado")
        for l in (self.l_aviso, self.l_ajuda):
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setWordWrap(True)
            aviso.addWidget(l)
        self.b_tentar = QPushButton("Tentar de novo", objectName="primario")
        self.b_tentar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_tentar.clicked.connect(self.iniciar)
        self.b_ajuda = QPushButton(objectName="secundario")
        self.b_ajuda.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_ajuda.clicked.connect(lambda: self.abrir_wifi() if self.motor and self.motor.erro_tipo == "wifi"
                                     else self.ajuda_usb())
        aviso.addSpacing(8)
        aviso.addWidget(self.b_tentar, 0, Qt.AlignmentFlag.AlignCenter)
        aviso.addWidget(self.b_ajuda, 0, Qt.AlignmentFlag.AlignCenter)
        aviso.addStretch()

        zoom = QHBoxLayout()
        zoom.setSpacing(8)
        zoom.addStretch(1)
        self.s_zoom = Deslizante(0, aparelhos.ZOOM_MAX, 3)
        self.s_zoom.setAccessibleName("Zoom")
        self.s_zoom.setToolTip("Zoom da câmera. Dois cliques para voltar a 1×")
        self.s_zoom.setMinimumWidth(260)
        self.s_zoom.valueChanged.connect(lambda v: self.mudar("zoom", v))
        for nome, dica, passo in (("menos", "Diminuir zoom", -1), ("mais", "Aumentar zoom", 1)):
            b = self._lupa(nome, dica)
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _=0, p=passo: self.s_zoom.setValue(self.s_zoom.value() + p))
            zoom.addWidget(b)
            if passo < 0:
                zoom.addWidget(self.s_zoom, 3)
        self.l_zoom = rotulo("", "valor")
        self.l_zoom.setFixedWidth(34)
        zoom.addWidget(self.l_zoom)
        zoom.addStretch(1)
        c.addLayout(zoom)

        barra = QHBoxLayout()
        barra.setSpacing(12)
        barra.addStretch()
        self.b_espelhar = self._redondo("espelhar", "Espelhar imagem",
                                        lambda v: self.mudar("espelhar", v), True)
        self.b_girar = self._redondo("girar", "Girar 90°", self.girar)
        self.b_lanterna = self._redondo("lanterna", "Lanterna",
                                        lambda v: self.mudar("lanterna", v), True)
        self.b_janela = self._redondo("janela", "Abrir janela limpa para o OBS", self.abrir_limpa)
        self.b_energia = self._redondo("energia", "Desligar câmera", self.alternar)
        self.b_energia.setObjectName("desligar")
        for b in (self.b_espelhar, self.b_girar, self.b_lanterna, self.b_janela, self.b_energia):
            barra.addWidget(b)
        barra.addStretch()
        c.addLayout(barra)
        return w

    def _secao(self, titulo, acao=None):
        """Secao recolhivel do painel da direita; lembra se estava fechada."""
        s = self.secoes[titulo] = Secao(titulo, lambda: self.dobrar(titulo), acao)
        linha = QFrame(objectName="divisoria")
        linha.setFixedHeight(1)
        self.painel.addWidget(linha)
        self.painel.addWidget(s)
        return s.dentro

    def _cartao_virtual(self):
        cartao = self.q_virtual = QFrame(objectName="virtual")
        c = QVBoxLayout(cartao)
        c.setContentsMargins(16, 14, 14, 14)
        c.setSpacing(8)
        topo = QHBoxLayout()
        topo.setSpacing(10)
        desenho = QLabel()
        desenho.setPixmap(pixmap_svg("camera", "#ffffff", 22))
        topo.addWidget(desenho)
        topo.addWidget(rotulo("Câmera virtual", "titulo"), 1)
        self.i_webcam = Interruptor()
        self.i_webcam.setAccessibleName("Câmera virtual")
        self.i_webcam.clicked.connect(self.ligar_webcam)
        topo.addWidget(self.i_webcam)
        c.addLayout(topo)
        self.l_webcam = rotulo("", "apagado")
        self.l_webcam.setWordWrap(True)
        c.addWidget(self.l_webcam)
        return cartao

    def _ajustes(self):
        rolagem = QScrollArea(objectName="ajustes")
        rolagem.setFixedWidth(328)
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget(objectName="conteudo")
        rolagem.setWidget(w)
        self.secoes = {}
        a = self.painel = QVBoxLayout(w)
        a.setContentsMargins(16, 16, 16, 20)
        a.setSpacing(12)
        a.addWidget(self._cartao_virtual())

        v = self._secao("VÍDEO")
        v.addWidget(QLabel("Qualidade"))
        self.c_qualidade = Seletor()
        self.c_qualidade.setAccessibleName("Qualidade")
        self.c_qualidade.activated.connect(
            lambda _: self.mudar("qualidade", self.c_qualidade.currentText(), True))
        v.addWidget(self.c_qualidade)
        v.addSpacing(8)
        v.addWidget(QLabel("Quadros por segundo"))
        linha = QHBoxLayout()
        linha.setSpacing(6)
        self.grupo_fps = QButtonGroup(self)
        self.b_fps = {}
        for f in aparelhos.FPS:
            b = QPushButton(f, objectName="segmento")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, v=f: self.mudar("fps", v, True))
            self.grupo_fps.addButton(b)
            self.b_fps[f] = b
            linha.addWidget(b)
        v.addLayout(linha)

        v = self._secao("IMAGEM")
        v.setSpacing(16)
        self.barras, self.valores = {}, {}
        for nome, (texto, minimo, maximo) in AJUSTES.items():
            s = self.barras[nome] = Deslizante(round(minimo * 100), round(maximo * 100))
            s.setAccessibleName(texto)
            s.valueChanged.connect(lambda v, n=nome: self.mudar(n, v / 100))
            self.valores[nome] = rotulo("", "valor")
            v.addLayout(self._controle(QLabel(texto), self.valores[nome], s))

        v = self._secao("BORDA")
        v.setSpacing(14)
        self.c_borda = Seletor()
        self.c_borda.setAccessibleName("Tipo de borda")
        for tipo, texto in borda.TIPOS.items():
            self.c_borda.addItem(texto, tipo)
        self.c_borda.activated.connect(lambda _: self.mudar("borda", self.c_borda.currentData()))
        v.addWidget(self.c_borda)
        self.linhas_borda, self.barras_borda, self.cores_borda = {}, {}, {}
        for nome, texto, maximo in (("borda_raio", "Arredondamento", 100),
                                    ("borda_espessura", "Espessura", round(borda.ESPESSURA_MAX))):
            escala = 100 if nome == "borda_raio" else 1
            barra = Deslizante(0, maximo, padrao=round(borda.PADRAO[nome] * escala))
            barra.setAccessibleName(texto)
            barra.valueChanged.connect(lambda n, k=nome, e=escala: self.mudar(k, n / e))
            numero = rotulo("", "valor")
            self.barras_borda[nome] = barra, numero, escala
            self.linhas_borda[nome] = w = QWidget()
            w.setLayout(self._controle(QLabel(texto), numero, barra))
            w.layout().setContentsMargins(0, 0, 0, 0)
            v.addWidget(w)
        for nome, texto in (("borda_cor", "Cor da borda"), ("borda_fundo", "Cor do fundo")):
            b = self.cores_borda[nome] = BotaoCor(texto)
            b.mudou.connect(lambda c, k=nome: self.mudar(k, c))
            self.linhas_borda[nome] = w = QWidget()
            linha = QHBoxLayout(w)
            linha.setContentsMargins(0, 0, 0, 0)
            linha.addWidget(QLabel(texto), 1)
            linha.addWidget(b)
            v.addWidget(w)
        self.l_borda = rotulo("Para deixar o fundo transparente no OBS, escolha um verde forte e use o "
                              "filtro Chroma Key.", "apagado")
        self.l_borda.setWordWrap(True)
        v.addWidget(self.l_borda)

        self.b_efeito = self._lupa("novo", "Adicionar efeito")
        self.b_efeito.clicked.connect(lambda: self.menu_efeitos().popup(
            self.b_efeito.mapToGlobal(self.b_efeito.rect().bottomLeft())))
        v = self._secao("EFEITOS", self.b_efeito)
        self.l_efeitos = rotulo("", "apagado")
        self.l_efeitos.setWordWrap(True)
        v.addWidget(self.l_efeitos)
        self.lista_efeitos = QVBoxLayout()
        self.lista_efeitos.setSpacing(10)
        v.addLayout(self.lista_efeitos)
        self.cartoes, self._forma_efeitos = [], None
        a.addStretch()
        return rolagem

    def _controle(self, nome, valor, barra):
        """Nome e valor em cima, barra embaixo."""
        bloco = QVBoxLayout()
        bloco.setSpacing(6)
        topo = QHBoxLayout()
        topo.addWidget(nome)
        topo.addStretch()
        topo.addWidget(valor)
        bloco.addLayout(topo)
        bloco.addWidget(barra)
        return bloco

    def dobrar(self, nome):
        fechadas = self.cfg["recolhidas"]
        self.mudar("recolhidas", [n for n in fechadas if n != nome] if nome in fechadas
                   else [*fechadas, nome])

    # ---- ajustes

    def sincronizar(self):
        """Leva a configuracao atual para os controles, sem disparar mudancas."""
        c = self.cfg
        cam = self.aparelho.camera(c["camera"]) if self.aparelho else None
        self.c_camera.clear()
        for outra in self.aparelho.cameras if cam else ():
            self.c_camera.addItem(icone("camera", TEXTO), outra.nome, outra.id)
        self.c_camera.setCurrentIndex(self.c_camera.findData(c["camera"]))
        self.c_camera.setEnabled(bool(cam))
        self.c_camera.setToolTip(self.aparelho.modelo if cam else "")
        self.c_qualidade.clear()
        self.c_qualidade.addItems(list(cam.qualidades()) if cam else [c["qualidade"]])
        self.c_qualidade.setCurrentText(c["qualidade"])
        for f, b in self.b_fps.items():
            b.setVisible(not cam or f in cam.fps)
        self.b_fps[c["fps"]].setChecked(True)
        self.b_espelhar.setChecked(c["espelhar"])
        self.b_conexao[c["conexao"]].setChecked(True)
        for nome, secao in self.secoes.items():
            secao.abrir(nome not in c["recolhidas"])
        tem_luz = bool(cam and cam.lanterna)
        self.b_lanterna.setEnabled(tem_luz)
        self.b_lanterna.setChecked(tem_luz and c["lanterna"])
        self.b_lanterna.setToolTip("Lanterna" if tem_luz else "Esta câmera não tem lanterna")
        self.i_webcam.setChecked(c["webcam"])
        self.s_zoom.blockSignals(True)
        if cam:
            self.s_zoom.setRange(cam.zoom_min, cam.zoom_max)
        self.s_zoom.setEnabled(not cam or cam.zoom_max > cam.zoom_min)
        self.s_zoom.setValue(c["zoom"])
        self.s_zoom.blockSignals(False)
        self.l_zoom.setText(f"{aparelhos.ZOOM_PASSO ** c['zoom']:.1f}×")
        for nome, barra in self.barras.items():
            barra.blockSignals(True)
            barra.setValue(round(c[nome] * 100))
            barra.blockSignals(False)
            self.valores[nome].setText(f"{c[nome]:+.2f}" if c[nome] else "0")
        self.mostrar_borda()
        self.mostrar_efeitos()
        for nome, b in self.b_perfis.items():
            b.setChecked(nome == c["perfil"])
            b.setText(f"  {nome}")

    def mudar(self, nome, valor, reiniciar=False):
        self.mudar_varios({nome: valor}, reiniciar)

    def mudar_varios(self, valores, reiniciar=False):
        nova = {**self.cfg, **valores}
        if self.aparelho:
            nova = aparelhos.adaptar(nova, self.aparelho)
        mudou, self.cfg = nova != self.cfg, nova
        if mudou and "perfil" not in valores:
            self.guardar_ativo()
        self.sincronizar()
        if not mudou:
            return
        self.salvar_depois.start()
        if not self.motor:
            return
        if reiniciar:
            self.iniciar()
        else:
            self.motor.atualizar(self.cfg)
            if self.no_ar and self.no_ar is not self.motor:
                self.no_ar.atualizar(self.cfg)

    def ligar_webcam(self, ligada):
        self.mudar("webcam", ligada)
        self.webcam.ligar(ligada)

    def trocar_camera(self, id_):
        if id_ != self.cfg["camera"]:
            self.mudar_varios({"camera": id_, "zoom": 0}, True)

    def conhecer_aparelho(self, aparelho):
        """O motor descobriu o celular: mostra as cameras dele."""
        self.aparelho = aparelho
        self.cfg = aparelhos.adaptar(self.cfg, aparelho)
        self.sincronizar()
        self.salvar_depois.start()

    # ---- conexao

    def ajuda_usb(self):
        DialogoUSB(self).exec()

    def trocar_conexao(self, tipo):
        if tipo == "wifi" and not self.cfg["wifi"]:
            self.abrir_wifi()
        elif tipo != self.cfg["conexao"]:
            self.mudar("conexao", tipo, True)
        self.sincronizar()  # desfaz o clique se a pessoa cancelou

    def abrir_wifi(self):
        parou = False

        def antes():
            nonlocal parou
            parou, motor = True, self.ultimo_motor
            if self.motor:
                self.desligar()
            return motor.esperar if motor else lambda: None

        d = DialogoWifi(self, self.cfg["wifi"], antes)
        if d.exec():
            self.mudar_varios({"conexao": "wifi", "wifi": d.endereco})
            self.iniciar()
        elif parou:
            self.iniciar()  # volta para como estava

    # ---- efeitos

    def menu_efeitos(self):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for shader in efeitos.listar():
            menu.addAction(shader.nome, lambda s=shader: self.mudar(
                "efeitos", [*self.cfg["efeitos"], efeitos.novo(s)]))
        menu.addSeparator()
        menu.addAction("Abrir pasta de shaders", self.abrir_pasta)
        return menu

    def abrir_pasta(self):
        efeitos.PASTA.mkdir(exist_ok=True)
        os.startfile(efeitos.PASTA)

    def mudar_efeito(self, i, **valores):
        lista = list(self.cfg["efeitos"])
        lista[i] = {**lista[i], **valores}
        self.mudar("efeitos", lista)

    def mover_efeito(self, i, para):
        lista = list(self.cfg["efeitos"])
        lista.insert(para, lista.pop(i))
        self.mudar("efeitos", lista)

    def menu_efeito(self, i):
        lista = self.cfg["efeitos"]
        shader = efeitos.ler(lista[i]["arquivo"])
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction("Mover para cima", lambda: self.mover_efeito(i, i - 1)).setEnabled(i > 0)
        menu.addAction("Mover para baixo", lambda: self.mover_efeito(i, i + 1)).setEnabled(i < len(lista) - 1)
        if shader:
            menu.addAction("Voltar ao padrão", lambda: self.mudar_efeito(
                i, valores=efeitos.novo(shader)["valores"]))
        menu.addSeparator()
        menu.addAction("Remover", lambda: self.mudar(
            "efeitos", [e for n, e in enumerate(self.cfg["efeitos"]) if n != i]))
        return menu

    def mostrar_borda(self):
        c, tipo = self.cfg, self.cfg["borda"]
        self.c_borda.setCurrentIndex(self.c_borda.findData(tipo))
        usa = {"nenhuma": (), "reta": ("borda_espessura", "borda_cor")}.get(
            tipo, ("borda_espessura", "borda_cor", "borda_fundo"))
        for nome, linha in self.linhas_borda.items():
            linha.setVisible(nome in usa or (nome == "borda_raio" and tipo == "arredondada"))
        self.l_borda.setVisible("borda_fundo" in usa)
        for nome, (barra, numero, escala) in self.barras_borda.items():
            barra.blockSignals(True)
            barra.setValue(round(c[nome] * escala))
            barra.blockSignals(False)
            numero.setText(f"{c[nome] * 100:.0f}%" if escala == 100 else f"{c[nome]:.0f} px")
        for nome, b in self.cores_borda.items():
            b.mostrar(c[nome])

    def mostrar_efeitos(self):
        """Atualiza os cartoes; so os refaz quando a lista ou um arquivo muda."""
        lista = self.cfg["efeitos"]
        shaders = [efeitos.ler(e["arquivo"]) for e in lista]
        forma = [(e["arquivo"], s and s.nome, s and s.controles) for e, s in zip(lista, shaders)]
        if forma != self._forma_efeitos:
            self._forma_efeitos = forma
            for cartao, *_ in self.cartoes:
                self.lista_efeitos.removeWidget(cartao)
                cartao.hide()
                cartao.deleteLater()
            self.cartoes = [self._cartao(i, e, s) for i, (e, s) in enumerate(zip(lista, shaders))]
            for cartao, *_ in self.cartoes:
                self.lista_efeitos.addWidget(cartao)
        for e, (_, dobra, corpo, chave, barras, _erro) in zip(lista, self.cartoes):
            chave.setChecked(e["ligado"])
            aberto = "efeito:" + e["arquivo"] not in self.cfg["recolhidas"]
            corpo.setVisible(aberto and bool(barras))
            dobra.setIcon(icone("aberta" if aberto else "fechada", APAGADO))
            for controle, barra, numero in barras:
                v = efeitos.valor(e, controle)
                if controle.cor:
                    barra.mostrar(v)
                    continue
                barra.blockSignals(True)
                barra.setValue(round((v - controle.minimo) / (controle.maximo - controle.minimo) * 100))
                barra.blockSignals(False)
                numero.setText(f"{v:.0f}" if controle.maximo - controle.minimo > 10 else f"{v:.2f}")
        self.mostrar_erros_efeitos()

    def _cartao(self, i, efeito, shader):
        cartao = QFrame(objectName="cartao")
        c = QVBoxLayout(cartao)
        c.setContentsMargins(10, 8, 8, 10)
        c.setSpacing(6)
        topo = QHBoxLayout()
        nome = QPushButton(shader.nome if shader else efeito["arquivo"], objectName="dobraEfeito")
        nome.setIconSize(QSize(16, 16))
        nome.setMinimumWidth(40)
        nome.setToolTip("Mostrar ou esconder os controles")
        nome.setCursor(Qt.CursorShape.PointingHandCursor)
        nome.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        nome.clicked.connect(lambda: self.dobrar("efeito:" + efeito["arquivo"]))
        chave = Interruptor()
        chave.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        chave.setAccessibleName(f"Ligar {nome.text()}")
        chave.clicked.connect(lambda v: self.mudar_efeito(i, ligado=v))
        mais = self._lupa("opcoes", f"Opções de {nome.text()}")
        mais.clicked.connect(lambda: self.menu_efeito(i).popup(mais.mapToGlobal(mais.rect().bottomLeft())))
        topo.addWidget(nome, 1)
        topo.addWidget(chave)
        topo.addWidget(mais)
        c.addLayout(topo)
        erro = rotulo("", "erro")
        erro.setWordWrap(True)
        erro.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c.addWidget(erro)
        corpo = QWidget()
        dentro = QVBoxLayout(corpo)
        dentro.setContentsMargins(6, 4, 6, 2)
        dentro.setSpacing(12)
        barras = []
        for controle in shader.controles if shader else ():
            if controle.cor:
                b = BotaoCor(f"{nome.text()}: {controle.rotulo}")
                b.mudou.connect(lambda v, k=controle: self.mudar_efeito(i, valores={
                    **self.cfg["efeitos"][i]["valores"], k.nome: v}))
                linha = QHBoxLayout()
                linha.addWidget(rotulo(controle.rotulo, "apagado"), 1)
                linha.addWidget(b)
                dentro.addLayout(linha)
                barras.append((controle, b, None))
                continue
            numero = rotulo("", "valor")
            faixa = controle.maximo - controle.minimo
            barra = Deslizante(0, 100, padrao=round((controle.padrao - controle.minimo) / faixa * 100))
            barra.setAccessibleName(f"{nome.text()}: {controle.rotulo}")
            barra.valueChanged.connect(lambda v, k=controle, f=faixa: self.mudar_efeito(i, valores={
                **self.cfg["efeitos"][i]["valores"], k.nome: round(k.minimo + v / 100 * f, 4)}))
            dentro.addLayout(self._controle(rotulo(controle.rotulo, "apagado"), numero, barra))
            barras.append((controle, barra, numero))
        c.addWidget(corpo)
        return cartao, nome, corpo, chave, barras, erro

    def mostrar_erros_efeitos(self):
        erros = self.saida.erros
        geral = erros.get("", "")
        self.l_efeitos.setText(geral or ("" if self.cfg["efeitos"] else "Clique no + para adicionar."))
        self.l_efeitos.setVisible(bool(self.l_efeitos.text()))
        for e, (*_, erro) in zip(self.cfg["efeitos"], self.cartoes):
            texto = erros.get(e["arquivo"], "") if e["ligado"] else ""
            if erro.text() != texto or erro.isHidden() == bool(texto):
                erro.setText(texto)
                erro.setVisible(bool(texto))

    # ---- perfis

    def guardar_ativo(self):
        """Leva os ajustes atuais para o perfil selecionado. O arquivo e gravado por salvar()."""
        nome, atual = self.cfg["perfil"], {k: self.cfg[k] for k in CHAVES_PERFIL}
        if not nome or atual == self.perfis.get(nome):
            return
        original = PRONTOS.get(nome)
        if original and nome not in self.perfis and all(atual[k] == v for k, v in original.items()):
            return  # perfil padrao que ninguem mexeu
        self.perfis = {**self.perfis, nome: atual}
        self.perfis_mudaram = True

    def aplicar_perfil(self, nome):
        self.usar({**(self.perfis.get(nome) or PRONTOS[nome]), "perfil": nome})

    def usar(self, valores):
        reabre = any(k in valores and valores[k] != self.cfg[k] for k in ("camera", "qualidade", "fps"))
        self.mudar_varios(valores, reabre)

    def resetar_perfil(self, nome):
        if Dialogo(self, f"Resetar “{nome}”?", "Resetar",
                   "As cores voltam ao original, e o zoom, a rotação, a borda e os efeitos deste perfil "
                   "são removidos.").exec():
            if self.gravar_perfis({n: v for n, v in self.perfis.items() if n != nome}, self.cfg["perfil"]) \
                    and self.cfg["perfil"] == nome:
                self.aplicar_perfil(nome)

    def erro_no_nome(self, nome, atual=None):
        usados = {n.casefold() for n in (*PRONTOS, *self.perfis) if n != atual}
        if not nome:
            return "Digite um nome."
        return "Já existe um perfil com esse nome." if nome.casefold() in usados else ""

    def novo_perfil(self):
        d = Dialogo(self, "Novo perfil", "Criar",
                    "Começa com a imagem atual. Depois, tudo o que você mudar é salvo nele sozinho.",
                    validar=self.erro_no_nome)
        if d.exec():
            self.criar_perfil(d.nome())

    def criar_perfil(self, nome):
        self.gravar_perfis({**self.perfis, nome: {k: self.cfg[k] for k in CHAVES_PERFIL}}, nome)

    def renomear_perfil(self, nome):
        d = Dialogo(self, "Renomear perfil", "Salvar", valor=nome,
                    validar=lambda n: self.erro_no_nome(n, nome))
        if d.exec():
            novos = {d.nome() if n == nome else n: v for n, v in self.perfis.items()}
            self.gravar_perfis(novos, d.nome() if self.cfg["perfil"] == nome else self.cfg["perfil"])

    def excluir_perfil(self, nome):
        if Dialogo(self, f"Excluir “{nome}”?", "Excluir",
                   "O perfil será apagado." + (" O programa volta para o Live."
                                               if self.cfg["perfil"] == nome else "")).exec():
            novos = {n: v for n, v in self.perfis.items() if n != nome}
            era_ativo = self.cfg["perfil"] == nome
            if self.gravar_perfis(novos, "" if era_ativo else self.cfg["perfil"]) and era_ativo:
                self.aplicar_perfil("Live")

    def gravar_perfis(self, novos, ativo):
        try:
            gravar(PERFIS, novos)
        except OSError as e:
            QMessageBox.warning(self, NOME, f"Não consegui salvar os perfis: {e}")
            return False
        self.perfis, self.perfis_mudaram = novos, False
        self.cfg["perfil"] = ativo
        self.montar_perfis()
        self.sincronizar()
        self.salvar_depois.start()
        return True

    def girar(self):
        self.mudar("girar", str((int(self.cfg["girar"]) + 90) % 360))

    def salvar(self):
        try:
            gravar(CONFIG, self.cfg)
            if self.perfis_mudaram:
                gravar(PERFIS, self.perfis)
                self.perfis_mudaram = False
        except OSError:
            self.l_detalhe.setText("Não consegui salvar os ajustes")

    # ---- camera

    def iniciar(self):
        # o novo motor para o anterior quando estiver pronto, sem travar a janela
        self.motor = self.ultimo_motor = Motor(self.cfg, self.saida, self.ultimo_motor, self.opcoes)
        self.mostrar_estado()

    def desligar(self):
        self.motor.encerrar()
        self.motor = self.no_ar = None
        self.webcam.pausar()
        self.mostrar_estado()

    def alternar(self):
        if self.motor and not self.motor.erro:
            self.desligar()
        else:
            self.iniciar()

    def abrir_limpa(self):
        if not self.limpa.isVisible():
            if self.no_ar:
                tamanho = self.no_ar.saida
            elif self.aparelho:
                cam = self.aparelho.camera(self.cfg["camera"])
                tamanho = tamanho_saida(*cam.qualidades()[self.cfg["qualidade"]][:2], self.cfg["girar"])
            else:
                tamanho = 1920, 1080
            self.limpa.ajustar(tamanho)
        self.limpa.showNormal()
        self.limpa.raise_()

    def ciclo(self):
        if self.motor and self.motor.aparelho and self.motor.aparelho != self.aparelho:
            self.conhecer_aparelho(self.motor.aparelho)
        if self.motor and self.motor.numero and self.no_ar is not self.motor:
            self.no_ar, self.visto = self.motor, -1
        m = self.no_ar
        if m and m.numero != self.visto:
            self.visto = m.numero
            for v in (self.video, self.limpa):
                if v.isVisible() and not v.window().isMinimized():
                    v.mostrar(m.quadro)
        self.mostrar_estado()

    def mostrar_estado(self):
        m = self.motor
        aviso = ajuda = detalhe = extra = ""
        por_usb = self.cfg["conexao"] == "usb"
        if not m:
            cor, estado, aviso = "#80848e", "Desligada", "Câmera desligada"
            ajuda = "Use o botão verde para ligar."
        elif m.erro:
            self.no_ar = None
            self.webcam.pausar()
            cor, estado, ajuda = VERMELHO, "Sem imagem", m.erro
            aviso = {"usb": "Conecte o celular pelo cabo USB", "autorizar": "Autorize este computador",
                     "wifi": "Celular não encontrado no Wi-Fi"}.get(m.erro_tipo, "Não consegui abrir a câmera")
            if m.erro_tipo == "usb":
                ajuda = "Para usar o cabo, a depuração USB precisa estar ativada no celular."
                extra = "Como ativar a depuração USB"
            elif m.erro_tipo == "wifi":
                ajuda += " Se ele foi reiniciado, configure de novo pelo cabo."
                extra = "Configurar Wi-Fi"
        elif m.numero == 0 and self.no_ar:
            cor, estado, detalhe = AMARELO, "Trocando...", "A imagem já volta"
        elif m.numero == 0:
            cor, estado, aviso = AMARELO, "Conectando", "Conectando ao celular..."
            ajuda = "A depuração USB precisa estar ativada no celular." if por_usb else self.cfg["wifi"]
        else:
            cor, estado = VERDE, "Ao vivo"
            detalhe = f"{m.saida[0]}×{m.saida[1]}" + (f"  •  {m.fps} fps" if m.fps else "")
        no_ar = self.webcam.estado == "ativa"
        if not self.cfg["webcam"]:
            webcam = "Desligada. Ligue para usar a imagem no Discord, Zoom, OBS etc."
        elif self.webcam.estado == "ocupada":
            webcam = "Ocupada. Pare a câmera virtual no OBS."
        elif self.webcam.estado == "ausente":
            webcam = "Não encontrei a webcam do OBS. Instale o OBS Studio."
        elif self.webcam.estado == "falhou":
            webcam = "O Windows não deixou abrir a câmera virtual. Tentando de novo..."
        elif no_ar:
            webcam = "No ar. Nos outros programas, escolha <b>OBS Virtual Camera</b>."
        else:
            webcam = "Começa assim que a imagem do celular chegar."

        atual = (cor, estado, detalhe, aviso, ajuda, extra, webcam, no_ar)
        if atual == getattr(self, "_estado", None):
            return
        self._estado = atual
        self.ponto.setStyleSheet(f"background: {cor}; border-radius: 5px;")
        self.l_estado.setText(estado)
        self.l_detalhe.setText(detalhe)
        self.l_detalhe.setVisible(bool(detalhe))
        self.l_aviso.setText(aviso)
        self.l_ajuda.setText(ajuda)
        self.l_aviso.setVisible(bool(aviso))
        self.l_ajuda.setVisible(bool(ajuda))
        self.b_tentar.setVisible(bool(m and m.erro))
        self.b_ajuda.setVisible(bool(extra))
        self.b_ajuda.setText(extra)
        self.l_webcam.setText(webcam)
        self.q_virtual.setProperty("ativa", no_ar)
        self.q_virtual.style().polish(self.q_virtual)
        if aviso:
            self.video.mostrar(None)
            self.limpa.mostrar(None)
        ligar = not m or bool(m.erro)
        self.b_energia.setProperty("ligar", ligar)
        self.b_energia.setToolTip("Ligar câmera" if ligar else "Desligar câmera")
        self.b_energia.style().polish(self.b_energia)

    def closeEvent(self, e):
        self.relogio.stop()
        self.vigia.stop()
        self.salvar()
        self.hide()
        self.limpa.close()
        if self.ultimo_motor:
            self.ultimo_motor.encerrar()
            self.ultimo_motor.esperar(8)
        self.saida.fechar()
        self.webcam.fechar()
        e.accept()
        QApplication.quit()


def main():
    # agrupa a janela com o proprio icone na barra de tarefas
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NOME)
    app = QApplication(sys.argv)
    traducao = QTranslator(app)  # textos do proprio Qt, como os do seletor de cores
    if traducao.load("qtbase_pt_BR", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(traducao)
    app.setStyle("Fusion")
    app.setStyleSheet(ESTILO)
    app.setWindowIcon(icone_app())
    janela = Janela()
    barra_escura(janela)
    barra_escura(janela.limpa)
    janela.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
