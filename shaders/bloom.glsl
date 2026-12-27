// Bloom
// Category: Light and Lens
// Order: 20
uniform float strength; // Strength [0, 2] = 0.7
uniform float threshold; // Threshold [0, 1] = 0.55
uniform float size; // Size [0.01, 0.15] = 0.05

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 scale = vec2(iResolution.y / iResolution.x, 1.0) * size;
    vec3 light = vec3(0.0);
    float total = 0.0;
    for (int i = 0; i < 64; i++) {
        float r = sqrt((float(i) + 0.5) / 64.0);
        float a = float(i) * 2.39996;
        float weight = exp(-r * r * 2.5);
        vec3 c = texture(iChannel0, uv + vec2(cos(a), sin(a)) * r * scale).rgb;
        light += c * smoothstep(threshold, threshold + 0.25, max(c.r, max(c.g, c.b))) * weight;
        total += weight;
    }
    vec3 base = texture(iChannel0, uv).rgb;
    vec3 glow = clamp(light / total * strength, 0.0, 1.0);
    fragColor = vec4(1.0 - (1.0 - base) * (1.0 - glow), 1.0);
}
