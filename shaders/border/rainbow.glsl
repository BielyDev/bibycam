// Rainbow
// Order: 30
// Colors that turn around the border.
uniform float speed; // Speed [0, 3] = 0.6
uniform float count; // Repetitions [1, 6] = 1
uniform float glow; // Neon glow [0, 1] = 0.4

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec4 b = texture(iBorder, uv);
    float unit = min(iResolution.x, iResolution.y) / 1080.0;
    float away = abs(b.z + iBorderWidth * 0.5), thick = max(iBorderWidth * 0.5, 2.0 * unit);
    float hue = atan(b.y, b.x) / 6.2831853 * floor(count + 0.5) - iTime * speed * 0.25;
    vec3 color = clamp(abs(fract(hue + vec3(0.0, 2.0, 1.0) / 3.0) * 6.0 - 3.0) - 1.0, 0.0, 1.0);
    float light = glow * exp(-max(away - thick, 0.0) / ((12.0 + 90.0 * glow) * unit) * 2.5);
    c = 1.0 - (1.0 - c) * (1.0 - color * light * 0.85);
    fragColor = vec4(mix(c, color, smoothstep(thick + unit, thick - unit, away)), 1.0);
}
