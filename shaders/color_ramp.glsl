// Color Ramp
// Category: Colors
// Order: 10
// Replaces the colors with a gradient, based on the brightness of each pixel.
uniform float strength; // Strength [0, 1] = 1
uniform vec3 shadows; // Shadows = #1a0b3b
uniform vec3 midtones; // Midtones = #d6336c
uniform vec3 highlights; // Highlights = #ffe8a3
uniform float midpoint; // Midpoint [0.05, 0.95] = 0.4
uniform float steps; // Steps (0 = smooth) [0, 12] = 0

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    float t = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float n = floor(steps);
    if (n >= 2.0) t = min(floor(t * n), n - 1.0) / (n - 1.0);
    vec3 ramp = t < midpoint ? mix(shadows, midtones, t / midpoint) : mix(midtones, highlights, (t - midpoint) / (1.0 - midpoint));
    fragColor = vec4(mix(c, ramp, strength), 1.0);
}
