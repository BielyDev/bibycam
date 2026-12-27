// Color Ramp
// Troca as cores por um degrade, de acordo com a claridade de cada ponto.
uniform float forca; // Força [0, 1] = 1
uniform vec3 sombras; // Sombras = #1a0b3b
uniform vec3 meios; // Tons médios = #d6336c
uniform vec3 luzes; // Luzes = #ffe8a3
uniform float meio; // Posição do meio [0.05, 0.95] = 0.4
uniform float degraus; // Degraus (0 = suave) [0, 12] = 0

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    float t = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float n = floor(degraus);
    if (n >= 2.0) t = min(floor(t * n), n - 1.0) / (n - 1.0);
    vec3 rampa = t < meio ? mix(sombras, meios, t / meio) : mix(meios, luzes, (t - meio) / (1.0 - meio));
    fragColor = vec4(mix(c, rampa, forca), 1.0);
}
