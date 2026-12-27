// Lipstick
// Category: Face
// Order: 30
uniform vec3 tint; // Color = #b3123f
uniform float strength; // Strength [0, 1] = 0.6
uniform float shine; // Shine [0, 1] = 0.25

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float lips = texture(iFace, uv).g;
    float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
    // keep the light and shadow of the lips, so the color follows their shape
    vec3 painted = tint * (0.25 + light * 1.7);
    painted += shine * smoothstep(0.45, 0.85, light) * 0.6;
    fragColor = vec4(mix(c, clamp(painted, 0.0, 1.0), lips * strength), 1.0);
}
