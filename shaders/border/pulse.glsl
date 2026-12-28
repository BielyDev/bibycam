// Pulse
// Order: 20
// The whole border shines and fades.
uniform vec3 tint; // Color = #ff5fa2
uniform float speed; // Speed [0, 3] = 0.8
uniform float glow; // Neon glow [0, 1] = 0.6

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float unit = min(iResolution.x, iResolution.y) / 1080.0;
    float away = abs(texture(iBorder, uv).z + iBorderWidth * 0.5), thick = max(iBorderWidth * 0.5, 2.0 * unit);
    float beat = 0.5 - 0.5 * cos(iTime * speed * 3.0);
    float light = glow * exp(-max(away - thick, 0.0) / ((12.0 + 110.0 * glow * beat) * unit) * 2.5);
    c = 1.0 - (1.0 - c) * (1.0 - tint * light * beat);
    fragColor = vec4(mix(c, tint, smoothstep(thick + unit, thick - unit, away) * beat), 1.0);
}
