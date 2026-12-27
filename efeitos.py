# SPDX-License-Identifier: GPL-3.0-or-later
"""Efeitos em GLSL aplicados na placa de video.

Cada arquivo de shaders/ e um efeito no estilo do Shadertoy (funcao mainImage).
Uma linha como a de baixo vira um controle no painel:

    uniform float forca; // Força [0, 1] = 0.5
    uniform vec3 cor; // Cor = #ff8800
"""
import re
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import moderngl
import numpy as np

from borda import cor_valida, rgb

PASTA = Path(__file__).with_name("shaders")

VERTICE = """#version 330
out vec2 uv;
void main() {
    uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}"""
# A imagem chega com a primeira linha no topo; os efeitos veem o Y para cima, como no Shadertoy.
COPIA = """#version 330
uniform sampler2D origem;
in vec2 uv;
out vec4 cor;
void main() { cor = vec4(texture(origem, vec2(uv.x, 1.0 - uv.y)).bgr, 1.0); }"""
ANTES = """#version 330
uniform sampler2D iChannel0;  // imagem
uniform sampler2D iAnterior;  // resultado deste efeito no quadro anterior
uniform vec3 iResolution;
uniform float iTime;
uniform float iTimeDelta;
uniform int iFrame;
uniform vec4 iMouse;
out vec4 _saida;
#line 1
"""
DEPOIS = """
void main() {
    vec4 c = vec4(0.0);
    mainImage(c, gl_FragCoord.xy);
    _saida = vec4(clamp(c.rgb, 0.0, 1.0), 1.0);
}"""

_NUM = r"\s*(-?\d*\.?\d+)\s*"
_UNIFORME = re.compile(r"^[ \t]*uniform[ \t]+(float|vec3)[ \t]+(\w+)[ \t]*;[ \t]*(?://[ \t]*(.*))?$", re.M)
_COR = re.compile(r"^(.*?)\s*=\s*(#[0-9a-fA-F]{6})$")
_DETALHE = re.compile(rf"^(.*?)\s*\[{_NUM},{_NUM}\]\s*(?:={_NUM})?$")


@dataclass(frozen=True)
class Controle:
    nome: str
    rotulo: str
    minimo: float
    maximo: float
    padrao: float | str
    cor: bool = False  # padrao e valor sao "#rrggbb"


@dataclass(frozen=True)
class Shader:
    arquivo: str
    nome: str
    controles: tuple
    codigo: str


def interpretar(arquivo, codigo):
    titulo = re.match(r"\s*//[ \t]*(\S.*)", codigo)
    nome = titulo.group(1).strip()[:32] if titulo else Path(arquivo).stem.replace("_", " ").capitalize()
    controles = []
    for tipo, var, comentario in _UNIFORME.findall(codigo):
        if tipo == "vec3":
            if d := _COR.match(comentario.strip()):  # sem cor padrao, nao e um controle
                controles.append(Controle(var, d[1] or var, 0, 1, d[2].lower(), True))
            continue
        d = _DETALHE.match(comentario.strip())
        rot, a, b, p = d.groups() if d else (comentario.strip(), "0", "1", None)
        a, b = float(a), float(b)
        if a >= b:
            a, b = 0.0, 1.0
        p = float(p) if p is not None else (a + b) / 2
        controles.append(Controle(var, rot or var, a, b, min(max(p, a), b)))
    return Shader(arquivo, nome, tuple(controles), codigo)


_lidos = {}


def ler(arquivo):
    """Le um shader, relendo so quando o arquivo muda. None se nao existir."""
    caminho = PASTA / arquivo
    try:
        marca = caminho.stat().st_mtime_ns
        if arquivo not in _lidos or _lidos[arquivo][0] != marca:
            _lidos[arquivo] = marca, interpretar(arquivo, caminho.read_text("utf-8-sig", "replace"))
        return _lidos[arquivo][1]
    except OSError:
        return None


def listar():
    shaders = [ler(p.name) for p in PASTA.glob("*.glsl")]
    return sorted((s for s in shaders if s), key=lambda s: s.nome.casefold())


def novo(shader):
    return {"arquivo": shader.arquivo, "ligado": True,
            "valores": {c.nome: c.padrao for c in shader.controles}}


def validar(lista):
    """Mantem so efeitos bem formados, vindos da configuracao ou de um perfil."""
    bons = []
    for e in lista if isinstance(lista, list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("arquivo"), str):
            continue
        if Path(e["arquivo"]).name != e["arquivo"] or not e["arquivo"].endswith(".glsl"):
            continue
        valores = e.get("valores") if isinstance(e.get("valores"), dict) else {}
        bons.append({"arquivo": e["arquivo"], "ligado": e.get("ligado") is not False,
                     "valores": {str(k): v if isinstance(v, str) else float(v) for k, v in valores.items()
                                 if type(v) in (int, float) or (type(v) is str and cor_valida(v, None))}})
    return bons


def valor(efeito, controle):
    v = efeito["valores"].get(controle.nome, controle.padrao)
    if controle.cor:
        return cor_valida(v, controle.padrao)
    if isinstance(v, str):  # o arquivo mudou de cor para numero
        v = controle.padrao
    return min(max(v, controle.minimo), controle.maximo)


def _resumir(erro, codigo):
    if "mainImage" not in codigo:
        return "Falta a função mainImage."
    linhas = [l.strip() for l in str(erro).splitlines() if "error" in l.lower() and "(" in l]
    texto = linhas[0] if linhas else str(erro).strip().splitlines()[-1]
    achou = re.match(r"\d+\((\d+)\)\s*:\s*(.*)", texto) or re.match(r"ERROR: \d+:(\d+):\s*(.*)", texto)
    return (f"Linha {achou.group(1)}: {achou.group(2)}" if achou else texto)[:200]


class Processador:
    """Aplica os efeitos em sequencia. Deve ser criado, usado e fechado na mesma thread."""

    def __init__(self):
        self.erros = {}  # arquivo -> mensagem ("" vale para todos)
        self.ctx = None
        self.tamanho = None
        self.programas = {}  # arquivo -> (shader tentado, programa que funciona, vao)
        self.historico = {}  # (posicao, arquivo) -> [atual, anterior]
        self.inicio = self.antes = time.monotonic()
        self.quadros = 0
        self.conferir_em = 0.0

    def preparar(self):
        """Abre a placa de video antes do primeiro uso, que pode demorar."""
        try:
            self._abrir()
        except Exception as e:
            self._desistir(e)

    def _desistir(self, erro):
        self.fechar()
        self.erros = {"": f"A placa de vídeo não aceitou os efeitos: {erro}"[:200]}

    def aplicar(self, img, lista):
        ativos = [(i, e) for i, e in enumerate(lista) if e["ligado"]]
        if not ativos or (self.ctx is None and "" in self.erros):
            return img
        try:
            return self._aplicar(img, ativos)
        except Exception as e:
            self._desistir(e)
            return img

    def _abrir(self):
        self.ctx = moderngl.create_context(standalone=True, require=330)
        self.copia = self.ctx.program(vertex_shader=VERTICE, fragment_shader=COPIA)
        self.vao_copia = self.ctx.vertex_array(self.copia, [])

    def _textura(self, bits="f2"):
        t = self.ctx.texture(self.tamanho, 4, dtype=bits)
        t.repeat_x = t.repeat_y = False
        f = self.ctx.framebuffer([t])
        f.clear()
        return t, f

    def _redimensionar(self, tamanho):
        self._soltar_texturas()
        self.tamanho = tamanho
        self.entrada = self.ctx.texture(tamanho, 3, alignment=1)
        self.entrada.repeat_x = self.entrada.repeat_y = False
        self.trocas = [self._textura(), self._textura()]
        self.final = self._textura("f1")
        self.buffer = np.empty((tamanho[1], tamanho[0], 4), np.uint8)

    def _soltar_texturas(self):
        if self.tamanho:
            for t, f in (*self.trocas, self.final, *(p for h in self.historico.values() for p in h)):
                f.release()
                t.release()
            self.entrada.release()
        self.historico, self.tamanho = {}, None

    def _programa(self, arquivo, conferir):
        """Compila quando o arquivo muda. Com erro, continua com a ultima versao boa."""
        atual = self.programas.get(arquivo)
        if atual and not conferir:
            return atual[1], atual[2]
        shader = ler(arquivo)
        if atual and shader is atual[0]:
            return atual[1], atual[2]
        prog, vao = (atual[1], atual[2]) if atual else (None, None)
        erros = dict(self.erros)
        if shader is None:
            erros[arquivo] = "O arquivo não está mais na pasta shaders."
        else:
            codigo = re.sub(r"^[ \t]*#version.*$", "", shader.codigo, flags=re.M)
            try:
                novo_prog = self.ctx.program(vertex_shader=VERTICE, fragment_shader=ANTES + codigo + DEPOIS)
                novo_vao = self.ctx.vertex_array(novo_prog, [])
                if prog:
                    vao.release()
                    prog.release()
                prog, vao = novo_prog, novo_vao
                erros.pop(arquivo, None)
            except moderngl.Error as e:
                erros[arquivo] = _resumir(e, codigo)
        self.erros = erros  # troca inteira: a interface le de outra thread
        self.programas[arquivo] = shader, prog, vao
        return prog, vao

    def _aplicar(self, img, ativos):
        if self.ctx is None:
            self._abrir()
        alt, larg = img.shape[:2]
        if self.tamanho != (larg, alt):
            self._redimensionar((larg, alt))
        agora = time.monotonic()
        conferir = agora >= self.conferir_em
        if conferir:
            self.conferir_em = agora + 0.5
        padrao = {"iResolution": (larg, alt, 1.0), "iTime": agora - self.inicio,
                  "iTimeDelta": agora - self.antes, "iFrame": self.quadros,
                  "iChannel0": 0, "iAnterior": 1}
        self.antes = agora
        self.quadros += 1

        self.entrada.write(img)
        self.entrada.use(0)
        self.trocas[0][1].use()
        self.vao_copia.render(moderngl.TRIANGLES, 3)
        fonte, vez = self.trocas[0][0], 1
        usados = set()
        for posicao, efeito in ativos:
            prog, vao = self._programa(efeito["arquivo"], conferir)
            if not prog:
                continue
            shader = self.programas[efeito["arquivo"]][0]
            valores = dict(efeito["valores"])
            if shader:
                valores = {c.nome: valor(efeito, c) for c in shader.controles}
            for nome, v in {**valores, **padrao}.items():
                if nome in prog:
                    prog[nome].value = tuple(n / 255 for n in rgb(v)) if isinstance(v, str) else v
            fonte.use(0)
            if "iAnterior" in prog:
                chave = posicao, efeito["arquivo"]
                usados.add(chave)
                if chave not in self.historico:
                    self.historico[chave] = [self._textura(), self._textura()]
                par = self.historico[chave]
                par.reverse()
                par[1][0].use(1)
                destino = par[0]
            else:
                destino = self.trocas[vez]
                vez = 1 - vez
            destino[1].use()
            vao.render(moderngl.TRIANGLES, 3)
            fonte = destino[0]
        for chave in set(self.historico) - usados:
            for t, f in self.historico.pop(chave):
                f.release()
                t.release()

        fonte.use(0)
        self.final[1].use()
        self.vao_copia.render(moderngl.TRIANGLES, 3)
        self.final[1].read_into(self.buffer, components=4, alignment=1)
        return cv2.cvtColor(self.buffer, cv2.COLOR_BGRA2BGR)

    def fechar(self):
        if self.ctx:
            try:
                self._soltar_texturas()
                self.ctx.release()
            except Exception:
                pass
        self.ctx = self.tamanho = None
        self.programas, self.historico = {}, {}
