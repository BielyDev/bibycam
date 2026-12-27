# Licenças de terceiros

O Câmera do Celular é distribuído sob a [GPL v3](LICENSE), ou qualquer versão posterior. Ele usa os componentes abaixo, cada um com a própria licença. Nenhum deles está incluído neste repositório: são instalados separadamente.

| Componente | Uso | Licença |
|---|---|---|
| [scrcpy](https://github.com/Genymobile/scrcpy) | Servidor que captura a câmera no celular | Apache 2.0 |
| [adb](https://developer.android.com/tools/adb) | Comunicação com o celular, vem com o scrcpy | Apache 2.0 (código do Android) |
| [OBS Studio](https://github.com/obsproject/obs-studio) | Fornece a webcam virtual | GPL v2 ou posterior |
| [PySide6 / Qt](https://doc.qt.io/qtforpython-6/) | Interface | LGPL v3, GPL v2 ou GPL v3 |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Decodificação de vídeo | BSD 3-Clause |
| [FFmpeg](https://ffmpeg.org/legal.html) | Vem com o PyAV | LGPL/GPL, conforme a compilação; o pacote do PyAV inclui o x265, que é GPL |
| [OpenCV](https://github.com/opencv/opencv) | Processamento de imagem | Apache 2.0 |
| [NumPy](https://github.com/numpy/numpy) | Cálculo | BSD 3-Clause e outras permissivas |
| [ModernGL](https://github.com/moderngl/moderngl) e glcontext | Efeitos na placa de vídeo | MIT |

`webcam_obs.py` foi escrito para este projeto e segue o formato de memória compartilhada da câmera virtual do OBS Studio.

Este projeto não é afiliado ao scrcpy, ao OBS Studio, ao Android nem aos demais projetos citados.
