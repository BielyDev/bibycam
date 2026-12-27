// Redução de ruído
// Mistura com os quadros anteriores onde a imagem esta parada e suaviza levemente o resto.
uniform float forca; // Força [0, 1] = 0.6
uniform float rastro; // Tolerância a movimento [0, 1] = 0.35

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = 1.0 / iResolution.xy;
    vec2 uv = fragCoord * px;
    vec3 centro = texture(iChannel0, uv).rgb;
    vec3 media = vec3(0.0), antes = vec3(0.0), suave = vec3(0.0);
    float total = 0.0;
    for (int y = -1; y <= 1; y++)
    for (int x = -1; x <= 1; x++) {
        vec2 p = uv + vec2(x, y) * px * 1.5;
        vec3 c = texture(iChannel0, p).rgb;
        media += c / 9.0;
        antes += texture(iAnterior, p).rgb / 9.0;
        vec3 d = c - centro;
        float peso = exp(-dot(d, d) / 0.006);
        suave += c * peso;
        total += peso;
    }
    vec3 atual = mix(centro, suave / total, forca);
    float limite = mix(0.02, 0.12, rastro);
    float parado = 1.0 - smoothstep(limite * 0.35, limite, length(media - antes));
    fragColor = vec4(mix(atual, texture(iAnterior, uv).rgb, parado * forca * 0.9), 1.0);
}
