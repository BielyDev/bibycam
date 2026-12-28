// Running Light
// Order: 10
// Lines of light that run around the border.
uniform vec3 tint; // Color = #40d0ff
uniform float speed; // Speed [0, 3] = 0.8
uniform float span; // Line length [0.02, 1] = 0.35
uniform float count; // Line count [1, 6] = 1
uniform float wide; // Line width [0.3, 3] = 1
uniform float glow; // Neon glow [0, 1] = 0.5
uniform float reverse; // Reverse direction [0, 1] = 0

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec4 b = texture(iBorder, uv);
    float unit = min(iResolution.x, iResolution.y) / 1080.0;
    float turn = atan(b.y, b.x) / 6.2831853 * (reverse > 0.5 ? -1.0 : 1.0);
    float lines = floor(count + 0.5);
    // how far behind the head of its line, and how far to the next one, in parts of the way around
    float behind = fract((iTime * speed * 0.25 - turn) * lines) / lines;
    float ahead = 1.0 / lines - behind;
    float tail = pow(max(1.0 - behind * lines / span, 0.0), 1.5);
    float away = abs(b.z + iBorderWidth * 0.5);  // from the middle of the border
    float thick = max(iBorderWidth * 0.5, 2.0 * unit) * wide;
    float core = smoothstep(thick + unit, thick - unit, away) * tail;
    core = max(core, smoothstep(thick + unit, thick - unit, length(vec2(away, ahead * iBorderLength))));  // round head
    float reach = (8.0 + 90.0 * glow) * unit;
    float front = exp(-ahead * iBorderLength / reach);
    float light = glow * exp(-max(away - thick, 0.0) / reach * 2.5) * max(tail, front);
    c = 1.0 - (1.0 - c) * (1.0 - tint * light * 0.85);
    c = mix(c, mix(tint, vec3(1.0), 0.35 * tail * glow), clamp(core, 0.0, 1.0));
    fragColor = vec4(c, 1.0);
}
