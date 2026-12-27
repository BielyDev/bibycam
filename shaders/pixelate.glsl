// Pixelate
// Category: Retro
// Order: 30
uniform float size; // Pixel size [2, 40] = 8
uniform float tones; // Levels per color [2, 32] = 32

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    float side = floor(size);
    vec2 uv = (floor(fragCoord / side) + 0.5) * side / iResolution.xy;
    float levels = floor(tones) - 1.0;
    fragColor = vec4(floor(texture(iChannel0, uv).rgb * levels + 0.5) / levels, 1.0);
}
