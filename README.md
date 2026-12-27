# Câmera do Celular

Usa a câmera de um celular Android como webcam no Windows, por USB e sem marca d'água, com ajustes de imagem ao vivo. Interface em PySide6.

## Recursos

- Troca de câmera, qualidade (até 4K, conforme o celular), fps e rotação
- Brilho, gama, contraste, saturação e temperatura em tempo real
- Zoom da própria câmera, até cerca de 4×
- Espelhamento e lanterna
- Zoom, lanterna, rotação e ajustes mudam ao vivo; câmera, qualidade e fps reabrem a câmera mantendo a última imagem
- Saída pela OBS Virtual Camera, para Discord, Zoom etc.
- Janela limpa para capturar no OBS
- Perfis: dois prontos (Live e Natural) e os que você criar, com câmera, qualidade, fps, rotação, zoom e imagem
- Último estado salvo automaticamente

## Requisitos

- Windows 10 ou 11
- Celular com Android 12 ou superior e **Depuração USB** ativada
- [Python 3.12+](https://www.python.org/downloads/) com o launcher `py`
- [scrcpy](https://github.com/Genymobile/scrcpy), instalado pelo Scoop ou com a pasta dele no `PATH`
- [OBS Studio](https://obsproject.com/), que fornece a webcam virtual

## Como usar

1. Conecte o celular por USB e aceite a depuração.
2. Abra `Abrir Camera.bat`. Na primeira vez, ou quando o `requirements.txt` mudar, ele prepara o ambiente em `%USERPROFILE%\.camera-celular`.
3. No aplicativo de vídeo, escolha **OBS Virtual Camera**.

Para usar em uma live, clique no botão **Abrir janela limpa para o OBS** e adicione uma **Captura de janela** no OBS. A janela não pode ficar minimizada.

## Problemas comuns

| Mensagem | O que fazer |
|---|---|
| A câmera está em uso | Feche scrcpy, DroidCam ou Vincular ao Windows |
| Webcam virtual ocupada | Pare a câmera virtual no OBS |
| Celular não encontrado | Confira o cabo e a depuração USB |

## Limitações

Os números das câmeras e as resoluções foram definidos para um Galaxy A54. Em outro aparelho, veja os valores com `scrcpy --list-camera-sizes` e ajuste `CAMERAS` e `QUALIDADES` em `captura.py`.

## Código

- `captura.py`: conexão com o celular, decodificação, ajustes de imagem e webcam virtual
- `camera_celular.py`: interface

## Créditos

A captura no celular usa o servidor do [scrcpy](https://github.com/Genymobile/scrcpy), que não está incluído neste repositório.
