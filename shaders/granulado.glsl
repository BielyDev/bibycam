// Granulado
uniform float forca; // Força [0, 1] = 0.3
uniform float tamanho; // Tamanho do grão [1, 4] = 1.5

float acaso(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    float g = acaso(vec3(floor(fragCoord / tamanho), mod(float(iFrame), 512.0))) - 0.5;
    float luz = dot(c, vec3(0.2126, 0.7152, 0.0722));
    fragColor = vec4(c + g * forca * 0.35 * (1.0 - luz * 0.7), 1.0);
}
