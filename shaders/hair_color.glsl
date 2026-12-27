// Hair Color
// Category: Face
// Order: 40
// Keeps the strands, the light and the shadows of the hair. Dark headphones may be painted too.
uniform vec3 tint; // Color = #8a2be2
uniform float strength; // Strength [0, 1] = 0.85
uniform float lighten; // Lighten dark hair [0, 1] = 0.5
uniform float shine; // Hair shine [0, 1] = 0.3

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float hair = smoothstep(0.25, 0.75, texture(iHair, uv).r);
    float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
    // dark hair has little light to color: raise the shadows, keeping the difference between strands
    float raised = pow(max(light, 0.0), mix(1.0, 0.42, lighten));
    vec3 painted = tint * (raised * 1.55 + 0.03 * lighten);
    painted = mix(painted, vec3(1.0), smoothstep(0.55, 1.1, raised) * 0.55);  // bright strands stay bright
    painted += (tint * 0.6 + 0.4) * shine * smoothstep(0.35, 0.75, raised) * 0.35;
    fragColor = vec4(mix(c, clamp(painted, 0.0, 1.0), hair * strength), 1.0);
}
