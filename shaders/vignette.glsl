// Vignette
// Category: Light and Lens
// Order: 10
uniform float strength; // Strength [0, 1] = 0.5
uniform float size; // Bright area [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    float d = length(uv - 0.5) * 1.414;
    float start = mix(0.1, 0.8, size);
    float shade = smoothstep(start, start + 0.6, d) * strength;
    fragColor = vec4(texture(iChannel0, uv).rgb * (1.0 - shade), 1.0);
}
