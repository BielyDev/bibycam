# BiByCam

Usa a câmera de um celular Android como webcam no Windows, por USB ou Wi-Fi, sem marca d'água, com ajustes de imagem ao vivo. Interface em PySide6.

## Recursos

- Detecta as câmeras do celular e oferece só o que cada uma aceita, até 4K
- Troca de câmera, qualidade, fps e rotação
- Brilho, gama, contraste, saturação e temperatura em tempo real
- Zoom da própria câmera, até cerca de 4×
- Espelhamento e lanterna
- Efeitos em GLSL na placa de vídeo: redução de ruído, nitidez, bloom, vinheta, Color Ramp e outros
- Zoom, lanterna, rotação e ajustes mudam ao vivo; câmera, qualidade e fps reabrem a câmera mantendo a última imagem
- Saída pela OBS Virtual Camera, para Discord, Zoom etc.
- Janela limpa para capturar no OBS
- Perfis: dois prontos (Live e Natural) e os que você criar, com câmera, qualidade, fps, rotação, zoom, imagem, borda e efeitos, salvos automaticamente
- Seções recolhíveis e último estado salvo automaticamente

## Requisitos

- Windows 10 ou 11
- Celular com Android 12 ou superior e **Depuração USB** ativada
- [Python 3.12+](https://www.python.org/downloads/) com o launcher `py`
- [scrcpy](https://github.com/Genymobile/scrcpy), instalado pelo Scoop ou com a pasta dele no `PATH`
- [OBS Studio](https://obsproject.com/), que fornece a webcam virtual

## Como usar

1. Conecte o celular por USB e aceite a depuração.
2. Abra `BiByCam.bat`. Na primeira vez, ou quando o `requirements.txt` mudar, ele prepara o ambiente em `%USERPROFILE%\.camera-celular`.
3. No aplicativo de vídeo, escolha **OBS Virtual Camera**.

Para usar em uma live, clique no botão **Abrir janela limpa para o OBS** e adicione uma **Captura de janela** no OBS. A janela não pode ficar minimizada.

## Conexão por Wi-Fi (experimental)

1. Conecte o celular pelo cabo, com o PC na mesma rede Wi-Fi.
2. Clique em **Wi-Fi** e em **Configurar pelo cabo USB**. Quando a imagem aparecer, pode tirar o cabo.

Isso vale até o celular reiniciar. Use só em redes de confiança: enquanto está ativo, o celular aceita pedidos de depuração pela rede. No Wi-Fi, a taxa de dados é limitada a 20 Mbps.

## Perfis e borda

Tudo o que você muda é salvo sozinho no perfil selecionado. O **+** cria um perfil a partir da imagem atual. Nos três pontinhos, os perfis padrão têm **Resetar perfil**, e os seus, **Renomear** e **Excluir**.

A borda pode ser reta, arredondada ou em círculo. Para ter fundo transparente no OBS, escolha um fundo verde forte e use o filtro Chroma Key.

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
- `uniform vec3 cor; // Cor = #ff8800` vira um seletor de cor.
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

- O programa foi testado apenas em um Galaxy A54. Em outros celulares ele deve se adaptar sozinho, mas podem aparecer diferenças.
- Alguns fabricantes não liberam todas as câmeras, resoluções ou fps para outros aplicativos.
- Para refazer a detecção, feche o programa e apague o `aparelhos.json`.

## Código

- `aparelho.py`: detecção das câmeras de cada celular
- `captura.py`: conexão com o celular, decodificação, ajustes de imagem e webcam virtual
- `efeitos.py`: leitura e execução dos shaders
- `borda.py`: formato e moldura da imagem
- `webcam_obs.py`: envio para a OBS Virtual Camera
- `bibycam.py`: interface

## Licença

[GPL v3](LICENSE) ou posterior, sem nenhuma garantia. Os componentes usados e suas licenças estão em [LICENCAS_DE_TERCEIROS.md](LICENCAS_DE_TERCEIROS.md).

A captura no celular usa o servidor do [scrcpy](https://github.com/Genymobile/scrcpy), que não está incluído neste repositório. Este projeto não é afiliado ao scrcpy nem ao OBS Studio.
