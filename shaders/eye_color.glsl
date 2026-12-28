// Eye Color
// Category: Face
// Order: 25
// Paints the iris and keeps the pupil and the reflections. Works best close to the camera; a
// reflection on glasses may hide it.
uniform vec3 tint; // Color = #2f9bff
uniform float strength; // Strength [0, 1] = 0.7
uniform float brightness; // Brightness [0, 1] = 0.5
uniform float size; // Iris size [0.8, 1.4] = 1

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec2 a = fragCoord - iIrises.xy, b = fragCoord - iIrises.zw;
    vec2 d = dot(a, a) < dot(b, b) ? a : b;
    float r = length(d) / max(iIrisSize * size, 1.0);
    if (iFacePresence > 0.0 && r < 1.2) {
        float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
        float soft = max(0.12, 1.0 / max(iIrisSize, 1.0));
        float iris = smoothstep(1.0 + soft, 1.0 - soft, r) * texture(iFace, uv).a;
        float pupil = smoothstep(0.42, 0.28, r);
        float reflection = smoothstep(0.42, 0.62, light);
        // rays from the pupil and a dark ring at the edge, as in a real eye
        float angle = atan(d.y, d.x);
        float rays = 0.95 + 0.05 * sin(angle * 23.0 + sin(angle * 7.0) * 2.0);
        float ring = mix(1.0, 0.45, smoothstep(0.7, 1.0, r));
        vec3 painted = tint * (light * 1.6 + 0.12 + brightness * 0.45) * rays * ring;
        painted = mix(painted, c, max(pupil * 0.85, reflection));
        c = mix(c, painted, iris * strength);
    }
    fragColor = vec4(c, 1.0);
}
