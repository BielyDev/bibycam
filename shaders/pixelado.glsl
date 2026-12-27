// Pixelado
uniform float tamanho; // Tamanho do pixel [2, 40] = 8
uniform float cores; // Tons por cor [2, 32] = 32

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float lado = floor(tamanho);
    vec2 uv = (floor(fragCoord / lado) + 0.5) * lado / iResolution.xy;
    float tons = floor(cores) - 1.0;
    fragColor = vec4(floor(texture(iChannel0, uv).rgb * tons + 0.5) / tons, 1.0);
}
