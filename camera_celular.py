# SPDX-License-Identifier: GPL-3.0-or-later
"""Camera do Celular: interface."""
import ctypes
import functools
import os
import sys

import cv2
from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QToolButton, QVBoxLayout, QWidget)

import aparelho as aparelhos
import efeitos
from captura import (
    AJUSTES, CHAVES_PERFIL, CONFIG, PERFIS, VISUAL_LIVE, Motor, Saida, Webcam, carregar_config,
    carregar_perfis, gravar, tamanho_saida)

FUNDO, LATERAL, CENTRO, REALCE = "#1e1f22", "#2b2d31", "#313338", "#404249"
TEXTO, APAGADO, DESTAQUE = "#dbdee1", "#949ba4", "#5865f2"
VERDE, AMARELO, VERMELHO = "#23a55a", "#f0b232", "#da373c"

# perfis prontos: mudam so a imagem, nao a camera
PRONTOS = {
    "Live": VISUAL_LIVE,
    "Natural": dict.fromkeys(AJUSTES, 0.0),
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
#cartao {{ background: #232428; border-radius: 8px; }}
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
        self.setWindowTitle("Câmera do Celular - limpa")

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
        if self.cfg["perfil"] not in {**PRONTOS, **self.perfis}:
            self.cfg["perfil"] = ""
        self.webcam = Webcam()
        self.webcam.ligar(self.cfg["webcam"])
        self.saida = Saida(self.webcam)
        # motor: o pedido mais recente; no_ar: o que esta fornecendo imagem
        self.motor = self.ultimo_motor = self.no_ar = None
        self.visto = -1
        self.limpa = JanelaLimpa()
        self.setObjectName("raiz")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle("Câmera do Celular")
        self.resize(1180, 700)
        self.setMinimumSize(940, 520)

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
        for i, nome in enumerate([*PRONTOS, *self.perfis]):
            b = QPushButton(objectName="item")
            b.setCheckable(True)
            b.setIcon(icone("visual" if nome in PRONTOS else "perfil", APAGADO, "#ffffff"))
            b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(lambda _=0, n=nome: self.aplicar_perfil(n))
            if nome in self.perfis:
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
        menu.addAction("Salvar ajustes atuais aqui", lambda: self.guardar_perfil(nome))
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
        titulo = rotulo("Câmera do Celular", "titulo")
        titulo.setContentsMargins(8, 0, 0, 14)
        cima.addWidget(titulo)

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
        aviso.addSpacing(8)
        aviso.addWidget(self.b_tentar, 0, Qt.AlignmentFlag.AlignCenter)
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

    def _ajustes(self):
        rolagem = QScrollArea(objectName="ajustes")
        rolagem.setFixedWidth(280)
        rolagem.setWidgetResizable(True)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget(objectName="conteudo")
        rolagem.setWidget(w)
        a = QVBoxLayout(w)
        a.setContentsMargins(18, 20, 18, 18)
        a.setSpacing(8)

        a.addWidget(rotulo("QUALIDADE", "secao"))
        self.c_qualidade = Seletor()
        self.c_qualidade.activated.connect(
            lambda _: self.mudar("qualidade", self.c_qualidade.currentText(), True))
        a.addWidget(self.c_qualidade)
        a.addSpacing(8)

        a.addWidget(rotulo("QUADROS POR SEGUNDO", "secao"))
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
        a.addLayout(linha)
        a.addSpacing(8)

        a.addWidget(rotulo("IMAGEM", "secao"))
        self.barras, self.valores = {}, {}
        for nome, (texto, minimo, maximo) in AJUSTES.items():
            topo = QHBoxLayout()
            topo.addWidget(QLabel(texto))
            topo.addStretch()
            self.valores[nome] = rotulo("", "valor")
            topo.addWidget(self.valores[nome])
            a.addLayout(topo)
            s = self.barras[nome] = Deslizante(round(minimo * 100), round(maximo * 100))
            s.setAccessibleName(texto)
            s.valueChanged.connect(lambda v, n=nome: self.mudar(n, v / 100))
            a.addWidget(s)
        a.addSpacing(8)

        topo = QHBoxLayout()
        topo.addWidget(rotulo("EFEITOS", "secao"))
        topo.addStretch()
        self.b_efeito = self._lupa("novo", "Adicionar efeito")
        self.b_efeito.clicked.connect(lambda: self.menu_efeitos().popup(
            self.b_efeito.mapToGlobal(self.b_efeito.rect().bottomLeft())))
        topo.addWidget(self.b_efeito)
        a.addLayout(topo)
        self.l_efeitos = rotulo("", "apagado")
        self.l_efeitos.setWordWrap(True)
        a.addWidget(self.l_efeitos)
        self.lista_efeitos = QVBoxLayout()
        self.lista_efeitos.setSpacing(8)
        a.addLayout(self.lista_efeitos)
        self.cartoes, self._forma_efeitos = [], None
        a.addSpacing(8)

        a.addWidget(rotulo("SAÍDA", "secao"))
        linha = QHBoxLayout()
        linha.addWidget(QLabel("Webcam virtual"))
        linha.addStretch()
        self.i_webcam = Interruptor()
        self.i_webcam.setAccessibleName("Webcam virtual")
        self.i_webcam.clicked.connect(self.ligar_webcam)
        linha.addWidget(self.i_webcam)
        a.addLayout(linha)
        self.l_webcam = rotulo("", "apagado")
        self.l_webcam.setWordWrap(True)
        a.addWidget(self.l_webcam)
        a.addStretch()
        return rolagem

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
        self.mostrar_efeitos()
        for nome, b in self.b_perfis.items():
            ativo = nome == c["perfil"]
            mudado = ativo and self.perfil_mudou(nome)
            b.setChecked(ativo)
            b.setText(f"  {nome}" + (" *" if mudado else ""))
            b.setToolTip("Tem ajustes que ainda não foram salvos no perfil" if mudado and nome in self.perfis
                         else "Ajustes diferentes do perfil original" if mudado else "")

    def mudar(self, nome, valor, reiniciar=False):
        self.mudar_varios({nome: valor}, reiniciar)

    def mudar_varios(self, valores, reiniciar=False):
        nova = {**self.cfg, **valores}
        if self.aparelho:
            nova = aparelhos.adaptar(nova, self.aparelho)
        mudou, self.cfg = nova != self.cfg, nova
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
        for e, (_, chave, barras, _erro) in zip(lista, self.cartoes):
            chave.setChecked(e["ligado"])
            for controle, barra, numero in barras:
                v = efeitos.valor(e, controle)
                barra.blockSignals(True)
                barra.setValue(round((v - controle.minimo) / (controle.maximo - controle.minimo) * 100))
                barra.blockSignals(False)
                numero.setText(f"{v:.0f}" if controle.maximo - controle.minimo > 10 else f"{v:.2f}")
        self.mostrar_erros_efeitos()

    def _cartao(self, i, efeito, shader):
        cartao = QFrame(objectName="cartao")
        c = QVBoxLayout(cartao)
        c.setContentsMargins(12, 8, 8, 8)
        c.setSpacing(4)
        topo = QHBoxLayout()
        nome = QLabel(shader.nome if shader else efeito["arquivo"])
        nome.setStyleSheet("font-weight: 600;")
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
        barras = []
        for controle in shader.controles if shader else ():
            linha = QHBoxLayout()
            linha.setContentsMargins(0, 0, 6, 0)
            linha.addWidget(rotulo(controle.rotulo, "apagado"))
            linha.addStretch()
            numero = rotulo("", "valor")
            linha.addWidget(numero)
            c.addLayout(linha)
            faixa = controle.maximo - controle.minimo
            barra = Deslizante(0, 100, padrao=round((controle.padrao - controle.minimo) / faixa * 100))
            barra.setAccessibleName(f"{nome.text()}: {controle.rotulo}")
            barra.valueChanged.connect(lambda v, k=controle, f=faixa: self.mudar_efeito(i, valores={
                **self.cfg["efeitos"][i]["valores"], k.nome: round(k.minimo + v / 100 * f, 4)}))
            c.addWidget(barra)
            barras.append((controle, barra, numero))
        return cartao, chave, barras, erro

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

    def perfil_mudou(self, nome):
        valores = PRONTOS.get(nome) or self.perfis[nome]
        return any(abs(self.cfg[k] - v) > 0.005 if isinstance(v, float) else self.cfg[k] != v
                   for k, v in valores.items())

    def aplicar_perfil(self, nome):
        valores = dict(PRONTOS.get(nome) or self.perfis[nome])
        reabre = any(k in valores and valores[k] != self.cfg[k] for k in ("camera", "qualidade", "fps"))
        self.mudar_varios({**valores, "perfil": nome}, reabre)

    def erro_no_nome(self, nome, atual=None):
        usados = {n.casefold() for n in (*PRONTOS, *self.perfis) if n != atual}
        if not nome:
            return "Digite um nome."
        return "Já existe um perfil com esse nome." if nome.casefold() in usados else ""

    def novo_perfil(self):
        d = Dialogo(self, "Novo perfil", "Salvar",
                    "Guarda a câmera, qualidade, fps, rotação, zoom, ajustes de imagem e efeitos atuais.",
                    validar=self.erro_no_nome)
        if d.exec():
            self.guardar_perfil(d.nome())

    def guardar_perfil(self, nome):
        self.gravar_perfis({**self.perfis, nome: {k: self.cfg[k] for k in CHAVES_PERFIL}}, nome)

    def renomear_perfil(self, nome):
        d = Dialogo(self, "Renomear perfil", "Salvar", valor=nome,
                    validar=lambda n: self.erro_no_nome(n, nome))
        if d.exec():
            novos = {d.nome() if n == nome else n: v for n, v in self.perfis.items()}
            self.gravar_perfis(novos, d.nome() if self.cfg["perfil"] == nome else self.cfg["perfil"])

    def excluir_perfil(self, nome):
        if Dialogo(self, f"Excluir “{nome}”?", "Excluir",
                   "O perfil será apagado. A imagem atual não muda.").exec():
            novos = {n: v for n, v in self.perfis.items() if n != nome}
            self.gravar_perfis(novos, "" if self.cfg["perfil"] == nome else self.cfg["perfil"])

    def gravar_perfis(self, novos, ativo):
        try:
            gravar(PERFIS, novos)
        except OSError as e:
            QMessageBox.warning(self, "Câmera do Celular", f"Não consegui salvar os perfis: {e}")
            return
        self.perfis = novos
        self.cfg["perfil"] = ativo
        self.montar_perfis()
        self.sincronizar()
        self.salvar_depois.start()

    def girar(self):
        self.mudar("girar", str((int(self.cfg["girar"]) + 90) % 360))

    def salvar(self):
        try:
            gravar(CONFIG, self.cfg)
        except OSError:
            self.l_detalhe.setText("Não consegui salvar os ajustes")

    # ---- camera

    def iniciar(self):
        # o novo motor para o anterior quando estiver pronto, sem travar a janela
        self.motor = self.ultimo_motor = Motor(self.cfg, self.saida, self.ultimo_motor, self.opcoes)
        self.mostrar_estado()

    def alternar(self):
        if self.motor and not self.motor.erro:
            self.motor.encerrar()
            self.motor = self.no_ar = None
            self.webcam.pausar()
            self.mostrar_estado()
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
        aviso = ajuda = detalhe = ""
        if not m:
            cor, estado, aviso = "#80848e", "Desligada", "Câmera desligada"
            ajuda = "Use o botão verde para ligar."
        elif m.erro:
            self.no_ar = None
            self.webcam.pausar()
            cor, estado, aviso, ajuda = VERMELHO, "Sem imagem", "Não consegui abrir a câmera", m.erro
        elif m.numero == 0 and self.no_ar:
            cor, estado, detalhe = AMARELO, "Trocando...", "A imagem já volta"
        elif m.numero == 0:
            cor, estado, aviso = AMARELO, "Conectando", "Conectando ao celular..."
        else:
            cor, estado = VERDE, "Ao vivo"
            detalhe = f"{m.saida[0]}×{m.saida[1]}" + (f"  •  {m.fps} fps" if m.fps else "")
        if not self.cfg["webcam"]:
            webcam = "Desligada."
        elif self.webcam.estado == "ocupada":
            webcam = "Ocupada. Pare a câmera virtual no OBS."
        elif self.webcam.estado == "ausente":
            webcam = "Não encontrei a webcam do OBS. Instale o OBS Studio."
        elif self.webcam.estado == "falhou":
            webcam = "O Windows não deixou abrir a webcam virtual. Tentando de novo..."
        else:
            webcam = "Escolha “OBS Virtual Camera” no Discord, Zoom etc."

        atual = (cor, estado, detalhe, aviso, ajuda, webcam)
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
        self.l_webcam.setText(webcam)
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
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("CameraCelular")
    app = QApplication(sys.argv)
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
