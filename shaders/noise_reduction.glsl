// Noise Reduction
// Category: Enhance
// Order: 10
// Blends with previous frames where the image is still and slightly smooths the rest.
uniform float strength; // Strength [0, 1] = 0.6
uniform float tolerance; // Motion tolerance [0, 1] = 0.35

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = 1.0 / iResolution.xy;
    vec2 uv = fragCoord * px;
    vec3 center = texture(iChannel0, uv).rgb;
    vec3 average = vec3(0.0), before = vec3(0.0), smooth_color = vec3(0.0);
    float total = 0.0;
    for (int y = -1; y <= 1; y++)
    for (int x = -1; x <= 1; x++) {
        vec2 p = uv + vec2(x, y) * px * 1.5;
        vec3 c = texture(iChannel0, p).rgb;
        average += c / 9.0;
        before += texture(iPrevious, p).rgb / 9.0;
        vec3 d = c - center;
        float weight = exp(-dot(d, d) / 0.006);
        smooth_color += c * weight;
        total += weight;
    }
    vec3 current = mix(center, smooth_color / total, strength);
    float limit = mix(0.02, 0.12, tolerance);
    float still = 1.0 - smoothstep(limit * 0.35, limit, length(average - before));
    fragColor = vec4(mix(current, texture(iPrevious, uv).rgb, still * strength * 0.9), 1.0);
}
