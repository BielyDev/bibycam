// Mirror
// Category: Fun
// Order: 70
uniform float side; // Side [0, 1] = 0
uniform float follow; // Follow the face [0, 1] = 1

void mainImage(out vec4 fragColor, in vec2 p) {
    float center = mix(iResolution.x * 0.5, iFaceCenter.x, iFacePresence * step(0.5, follow));
    float d = abs(p.x - center);
    vec2 uv = vec2(center + (side < 0.5 ? -d : d), p.y) / iResolution.xy;
    uv.x = 1.0 - abs(1.0 - abs(uv.x));  // past the edge, reflect again
    fragColor = vec4(texture(iChannel0, uv).rgb, 1.0);
}
