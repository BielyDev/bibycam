// Vinheta
uniform float forca; // Força [0, 1] = 0.5
uniform float tamanho; // Área clara [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float d = length(uv - 0.5) * 1.414;
    float inicio = mix(0.1, 0.8, tamanho);
    float sombra = smoothstep(inicio, inicio + 0.6, d) * forca;
    fragColor = vec4(texture(iChannel0, uv).rgb * (1.0 - sombra), 1.0);
}
