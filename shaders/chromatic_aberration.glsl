// Chromatic Aberration
// Category: Light and Lens
// Order: 30
uniform float strength; // Strength [0, 1] = 0.3

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec2 d = (uv - 0.5) * length(uv - 0.5) * strength * 0.05;
    fragColor = vec4(texture(iChannel0, uv + d).r, texture(iChannel0, uv).g, texture(iChannel0, uv - d).b, 1.0);
}
