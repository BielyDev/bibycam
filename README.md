# Câmera do Celular

Usa a câmera de um celular Android como webcam no Windows, por USB e sem marca d'água, com ajustes de imagem ao vivo. Interface em PySide6.

## Recursos

- Troca de câmera, qualidade (até 4K, conforme o celular), fps e rotação
- Brilho, gama, contraste, saturação e temperatura em tempo real
- Zoom da própria câmera, até cerca de 4×
- Espelhamento e lanterna
- Efeitos em GLSL na placa de vídeo: redução de ruído, nitidez, bloom, vinheta, granulado e outros
- Zoom, lanterna, rotação e ajustes mudam ao vivo; câmera, qualidade e fps reabrem a câmera mantendo a última imagem
- Saída pela OBS Virtual Camera, para Discord, Zoom etc.
- Janela limpa para capturar no OBS
- Perfis: dois prontos (Live e Natural) e os que você criar, com câmera, qualidade, fps, rotação, zoom, imagem e efeitos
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

## Criar um efeito

Salve um arquivo `.glsl` na pasta `shaders` e adicione pelo **+** em **EFEITOS**. O formato é o do Shadertoy:

```glsl
// Nome que aparece no painel
uniform float forca; // Força [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    fragColor = vec4(mix(c, 1.0 - c, forca), 1.0);
}
```

- Cada `uniform float` vira um controle. O comentário define nome, mínimo, máximo e valor padrão.
- `iChannel0` é a imagem da câmera, já com os efeitos anteriores da lista.
- `iAnterior` é o resultado deste efeito no quadro anterior.
- Também existem `iResolution`, `iTime`, `iTimeDelta`, `iFrame` e `iMouse` (sempre zero).
- Ao salvar o arquivo, a imagem atualiza. Se houver erro, ele aparece no painel e a última versão boa continua valendo.
- Shaders do Shadertoy com várias etapas (Buffer A, B...) ou outras texturas não funcionam.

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
- `efeitos.py`: leitura e execução dos shaders
- `camera_celular.py`: interface

## Créditos

A captura no celular usa o servidor do [scrcpy](https://github.com/Genymobile/scrcpy), que não está incluído neste repositório.
