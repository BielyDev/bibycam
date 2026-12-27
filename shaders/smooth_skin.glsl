// Smooth Skin
// Category: Face
// Order: 10
// Softens spots and pores while keeping edges. Eyes, brows, lips and hair are left out.
uniform float strength; // Strength [0, 1] = 0.7
uniform float texture_kept; // Natural texture [0, 1] = 0.3
uniform float glow; // Glow [0, 1] = 0.15

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float skin = texture(iFace, uv).r;
    if (skin < 0.004) {
        fragColor = vec4(c, 1.0);
        return;
    }
    vec2 radius = iFaceWidth * 0.035 / iResolution.xy;
    vec3 sum = c, near = c;
    float total = 1.0, near_total = 1.0;
    for (int i = 0; i < 56; i++) {
        float r = sqrt((float(i) + 0.5) / 56.0);
        float a = float(i) * 2.39996;
        vec3 s = texture(iChannel0, uv + vec2(cos(a), sin(a)) * r * radius).rgb;
        vec3 d = s - c;
        float w = exp(-dot(d, d) / 0.05) * exp(-r * r);
        sum += s * w;
        total += w;
        if (r < 0.35) {
            near += s;
            near_total += 1.0;
        }
    }
    vec3 smooth_skin = sum / total;
    // fine texture, so the skin does not look like plastic; limited, so spots do not come back
    vec3 detail = clamp(c - near / near_total, -0.05, 0.05);
    vec3 result = smooth_skin + detail * texture_kept;
    result += glow * 0.25 * result * (1.0 - result);
    fragColor = vec4(mix(c, result, skin * strength), 1.0);
}
