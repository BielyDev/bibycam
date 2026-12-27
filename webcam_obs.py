# SPDX-License-Identifier: GPL-3.0-or-later
"""Envia imagens para a "OBS Virtual Camera".

O filtro instalado pelo OBS le os quadros de uma memoria compartilhada com este formato:
um cabecalho e tres quadros NV12, cada um precedido de 32 bytes com o horario.
"""
import ctypes
import time
import winreg
from ctypes import wintypes

import cv2
import numpy as np

NOME = "OBSVirtualCamVideo"
FILTRO = r"CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}"
INICIANDO, PRONTA, PARANDO = 1, 2, 3
_ANTES_DO_QUADRO = 32
_LER, _TUDO, _LEITURA_ESCRITA, _JA_EXISTE = 0x4, 0xF001F, 0x4, 183

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.CreateFileMappingW.argtypes = (
    [wintypes.HANDLE, ctypes.c_void_p] + [wintypes.DWORD] * 3 + [wintypes.LPCWSTR])
_k32.CreateFileMappingW.restype = wintypes.HANDLE
_k32.MapViewOfFile.argtypes = [wintypes.HANDLE] + [wintypes.DWORD] * 3 + [ctypes.c_size_t]
_k32.MapViewOfFile.restype = ctypes.c_void_p
_k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


class Cabecalho(ctypes.Structure):
    _fields_ = [("escrita", ctypes.c_uint32), ("leitura", ctypes.c_uint32), ("estado", ctypes.c_uint32),
                ("posicoes", ctypes.c_uint32 * 3), ("tipo", ctypes.c_uint32),
                ("largura", ctypes.c_uint32), ("altura", ctypes.c_uint32),
                ("intervalo", ctypes.c_uint64), ("reserva", ctypes.c_uint32 * 8)]


class Ocupada(Exception):
    """Outro programa, como o proprio OBS, esta usando a webcam virtual."""


class Ausente(Exception):
    """O OBS nao esta instalado."""


def instalada():
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, FILTRO, 0,
                                       winreg.KEY_READ | winreg.KEY_WOW64_64KEY))
        return True
    except OSError:
        return False


class WebcamOBS:
    def __init__(self, largura, altura, fps=30, nome=NOME):
        if largura % 2 or altura % 2:
            raise ValueError("largura e altura precisam ser pares")
        if not instalada():
            raise Ausente
        self.largura, self.altura = largura, altura
        bloco = _ANTES_DO_QUADRO + largura * altura * 3 // 2
        total, posicoes = (ctypes.sizeof(Cabecalho) + 31) & ~31, []
        for _ in range(3):
            posicoes.append(total)
            total = (total + bloco + 31) & ~31

        existente = _k32.OpenFileMappingW(_LER, False, nome)
        if existente:
            _k32.CloseHandle(existente)
            raise Ocupada
        self._handle = _k32.CreateFileMappingW(wintypes.HANDLE(-1), None, _LEITURA_ESCRITA, 0, total, nome)
        erro = ctypes.get_last_error()
        if not self._handle:
            raise OSError(erro, "não foi possível criar a webcam virtual")
        if erro == _JA_EXISTE:  # outro programa criou no mesmo instante
            _k32.CloseHandle(self._handle)
            raise Ocupada
        self._base = _k32.MapViewOfFile(self._handle, _TUDO, 0, 0, 0)
        if not self._base:
            _k32.CloseHandle(self._handle)
            raise OSError(ctypes.get_last_error(), "não foi possível abrir a webcam virtual")

        self._cab = Cabecalho.from_address(self._base)
        self._cab.largura, self._cab.altura = largura, altura
        self._cab.intervalo = 10_000_000 // fps  # em unidades de 100 ns
        self._cab.posicoes[:] = posicoes
        self._cab.estado = INICIANDO
        self._i420 = np.empty((altura * 3 // 2, largura), np.uint8)

    def enviar(self, bgr):
        """Recebe a imagem BGR do tamanho combinado."""
        larg, alt = self.largura, self.altura
        i420 = cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420, dst=self._i420).reshape(-1)
        y, quarto = larg * alt, larg * alt // 4
        proximo = (self._cab.escrita + 1) & 0xFFFFFFFF
        self._cab.escrita = proximo
        inicio = self._base + self._cab.posicoes[proximo % 3]
        ctypes.c_uint64.from_address(inicio).value = time.perf_counter_ns()
        destino = np.ctypeslib.as_array((ctypes.c_uint8 * (y * 3 // 2)).from_address(inicio + _ANTES_DO_QUADRO))
        destino[:y] = i420[:y]
        meio = alt // 2, larg // 2  # intercala os dois planos de cor
        cv2.merge([i420[y:y + quarto].reshape(meio), i420[y + quarto:].reshape(meio)],
                  destino[y:].reshape(*meio, 2))
        self._cab.leitura = proximo
        self._cab.estado = PRONTA

    def fechar(self):
        if self._base:
            self._cab.estado = PARANDO
            self._cab = None
            _k32.UnmapViewOfFile(self._base)
            _k32.CloseHandle(self._handle)
            self._base = None
