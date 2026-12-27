// Caricature
// Category: Funny Face
// Order: 10
// Negative values shrink.
uniform float eyes; // Eyes [-1, 1] = 0.6
uniform float mouth; // Mouth [-1, 1] = 0.4
uniform float head; // Head [-1, 1] = 0

vec2 swell(vec2 p, vec2 center, float radius, float amount) {
    vec2 d = p - center;
    float r = length(d) / max(radius, 1.0);
    if (r >= 1.0) return p;
    float k = (1.0 - r * r) * (1.0 - r * r);
    return center + d * (1.0 - amount * iFacePresence * k * (amount > 0.0 ? 0.7 : 0.9));
}

void mainImage(out vec4 fragColor, in vec2 p) {
    if (iFacePresence > 0.0) {
        p = swell(p, iFaceCenter.xy, iFaceWidth * 1.1, head);
        p = swell(p, iMouth.xy, iFaceWidth * 0.42, mouth);
        p = swell(p, iEyes.xy, iFaceWidth * 0.3, eyes);
        p = swell(p, iEyes.zw, iFaceWidth * 0.3, eyes);
    }
    fragColor = vec4(texture(iChannel0, p / iResolution.xy).rgb, 1.0);
}
