// Thermal Camera
// Category: Fun
// Order: 10
uniform float strength; // Strength [0, 1] = 1
uniform float contrast; // Contrast [0.5, 2] = 1.2

void mainImage(out vec4 fragColor, in vec2 p) {
    vec2 uv = p / iResolution.xy, px = 2.0 * iResolution.y / 1080.0 / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb, s = vec3(0.0);
    for (int y = -1; y <= 1; y++)
        for (int x = -1; x <= 1; x++)
            s += texture(iChannel0, uv + vec2(x, y) * px).rgb / 9.0;
    float t = clamp((dot(s, vec3(0.45, 0.45, 0.1)) - 0.5) * contrast + 0.5, 0.0, 1.0);
    vec3 heat = mix(vec3(0.02, 0.0, 0.2), vec3(0.35, 0.0, 0.65), smoothstep(0.0, 0.25, t));
    heat = mix(heat, vec3(0.95, 0.15, 0.3), smoothstep(0.25, 0.5, t));
    heat = mix(heat, vec3(1.0, 0.7, 0.1), smoothstep(0.5, 0.75, t));
    heat = mix(heat, vec3(1.0, 1.0, 0.85), smoothstep(0.75, 1.0, t));
    fragColor = vec4(mix(c, heat, strength), 1.0);
}
