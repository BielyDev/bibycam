# SPDX-License-Identifier: GPL-3.0-or-later
"""Formato e moldura da imagem."""
import re

import cv2
import numpy as np

TIPOS = {"nenhuma": "Sem borda", "reta": "Reta", "arredondada": "Arredondada", "circulo": "Círculo"}
PADRAO = dict(borda="nenhuma", borda_espessura=8.0, borda_raio=0.15,
              borda_cor="#ffffff", borda_fundo="#000000")
ESPESSURA_MAX = 60.0  # em pixels, para uma imagem de 1080 linhas


def cor_valida(texto, padrao="#ffffff"):
    return texto.lower() if isinstance(texto, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", texto) else padrao


def rgb(texto):
    return tuple(int(texto[i:i + 2], 16) for i in (1, 3, 5))


def validar(cfg):
    """Corrige as chaves de borda da configuracao."""
    if cfg["borda"] not in TIPOS:
        cfg["borda"] = "nenhuma"
    cfg["borda_espessura"] = min(max(cfg["borda_espessura"], 0.0), ESPESSURA_MAX)
    cfg["borda_raio"] = min(max(cfg["borda_raio"], 0.0), 1.0)
    for nome in ("borda_cor", "borda_fundo"):
        cfg[nome] = cor_valida(cfg[nome], PADRAO[nome])


class Moldura:
    """Aplica a borda. Prepara a mascara uma vez e a reaproveita ate algo mudar."""

    def __init__(self):
        self.chave = None

    def aplicar(self, img, cfg):
        if cfg["borda"] == "nenhuma":
            return img
        alt, larg = img.shape[:2]
        chave = larg, alt, *(cfg[k] for k in PADRAO)
        if chave != self.chave:
            self._preparar(larg, alt, cfg)
            self.chave = chave
        saida = img.copy()
        cv2.copyTo(self.pintura, self.coberto, saida)
        if len(self.beira):  # so a linha de transicao precisa de mistura
            pontos = saida.reshape(-1, 3)
            pontos[self.beira] = pontos[self.beira] * self.peso + self.soma
        return saida

    def _preparar(self, larg, alt, cfg):
        menor = min(larg, alt)
        espessura = cfg["borda_espessura"] * menor / 1080
        meia_l, meia_a, raio = larg / 2, alt / 2, 0.0
        if cfg["borda"] == "circulo":
            meia_l = meia_a = raio = menor / 2
        elif cfg["borda"] == "arredondada":
            raio = cfg["borda_raio"] * menor / 2
        # distancia de cada ponto ate o contorno: negativa dentro, positiva fora
        # (os lados sao par: basta um quarto da imagem, espelhado no fim)
        x = np.arange(larg // 2, dtype=np.float32) + 0.5 - (meia_l - raio)
        y = (np.arange(alt // 2, dtype=np.float32) + 0.5 - (meia_a - raio))[:, None]
        fora = np.hypot(np.maximum(x, 0), np.maximum(y, 0))
        distancia = fora + np.minimum(np.maximum(x, y), 0) - raio
        forma = np.clip(0.5 - distancia, 0, 1)
        imagem = np.clip(0.5 - distancia - espessura, 0, 1) if espessura > 0 else forma
        if raio == 0 and espessura == 0:
            imagem = forma = np.ones_like(forma)

        linha = np.array(rgb(cfg["borda_cor"])[::-1], np.float32)
        fundo = np.array(rgb(cfg["borda_fundo"])[::-1], np.float32)
        pintura = cv2.merge([(forma - imagem) * l + (1 - forma) * f for l, f in zip(linha, fundo)])

        def espelhar(quarto):
            return cv2.copyMakeBorder(quarto, alt // 2, 0, larg // 2, 0, cv2.BORDER_REFLECT)

        self.pintura = espelhar(np.clip(pintura + 0.5, 0, 255).astype(np.uint8))
        self.coberto = espelhar((imagem <= 0).astype(np.uint8))
        transicao = espelhar(np.where((imagem > 0) & (imagem < 1), imagem, 0).astype(np.float32))
        self.beira = np.flatnonzero(transicao)
        self.peso = transicao.reshape(-1)[self.beira][:, None]
        self.soma = self.pintura.reshape(-1, 3)[self.beira].astype(np.float32)
