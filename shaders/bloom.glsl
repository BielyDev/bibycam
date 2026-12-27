// Brilho difuso
uniform float forca; // Força [0, 2] = 0.7
uniform float corte; // A partir de [0, 1] = 0.55
uniform float tamanho; // Tamanho [0.01, 0.15] = 0.05

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 escala = vec2(iResolution.y / iResolution.x, 1.0) * tamanho;
    vec3 luz = vec3(0.0);
    float total = 0.0;
    for (int i = 0; i < 64; i++) {
        float r = sqrt((float(i) + 0.5) / 64.0);
        float a = float(i) * 2.39996;
        float peso = exp(-r * r * 2.5);
        vec3 c = texture(iChannel0, uv + vec2(cos(a), sin(a)) * r * escala).rgb;
        luz += c * smoothstep(corte, corte + 0.25, max(c.r, max(c.g, c.b))) * peso;
        total += peso;
    }
    vec3 base = texture(iChannel0, uv).rgb;
    vec3 soma = clamp(luz / total * forca, 0.0, 1.0);
    fragColor = vec4(1.0 - (1.0 - base) * (1.0 - soma), 1.0);
}
