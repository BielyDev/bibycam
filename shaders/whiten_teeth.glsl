// Whiten Teeth
// Category: Face
// Order: 20
// Only acts with the mouth open, on what is light and not red (so not on the tongue or gums).
uniform float strength; // Strength [0, 1] = 0.5
uniform float brightness; // Brightness [0, 1] = 0.3

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float mouth = texture(iFace, uv).b;
    float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
    float redness = (c.r - c.g) / max(c.r, 0.001);
    float teeth = mouth * smoothstep(0.22, 0.42, light) * (1.0 - smoothstep(0.18, 0.32, redness));
    vec3 white = mix(c, vec3(max(light, (c.r + c.g) * 0.5)), 0.85);
    white += brightness * 0.6 * white * (1.0 - white);
    fragColor = vec4(mix(c, white, teeth * strength), 1.0);
}
