// Face Lighting
// Category: Face
// Order: 7
// A virtual lamp aimed at the face. It follows the head and does not light the background.
uniform vec3 tint; // Color = #ffe3c2
uniform float strength; // Strength [0, 1] = 0.6
uniform float side; // Side of the light [-1, 1] = -0.6
uniform float height; // Height of the light [-1, 1] = 0.4
uniform float shadow; // Shadow on the other side [0, 1] = 0.35

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    if (iFacePresence > 0.0) {
        float a = iFaceCenter.z;
        vec2 d = (fragCoord - iFaceCenter.xy) / max(iFaceWidth, 1.0);
        d = vec2(dot(d, vec2(cos(a), sin(a))), dot(d, vec2(-sin(a), cos(a))));
        vec2 round_head = d / vec2(0.6, 0.8);
        float far = length(round_head);
        if (far < 1.0) {
            // the head as an egg, with a nose
            vec3 normal = vec3(round_head, sqrt(1.0 - far * far));
            vec4 map = texelFetch(iFaceMap, ivec2(fragCoord), 0);
            vec2 nose = (map.xy - vec2(0.5, 0.49)) / vec2(0.055, 0.11);
            normal.x += map.z * nose.x * exp(-dot(nose, nose)) * 0.9;
            vec3 lamp = normalize(vec3(side * 1.3, height * 1.3, 0.55));
            float light = dot(normalize(normal), lamp);
            float edge = smoothstep(1.0, 0.72, far) * iFacePresence;
            float lit = smoothstep(-0.05, 0.9, light) * strength * edge;
            float dark = smoothstep(0.45, -0.45, light) * shadow * edge;
            // light multiplies what is there; the end of the range is kept from burning out
            vec3 bright = c * (1.0 + tint * 2.2) + tint * 0.07;
            bright = 1.0 - exp(-bright * 1.35);
            bright = max(bright, c);
            c = mix(c, bright, lit);
            c *= 1.0 - dark * 0.9;
        }
    }
    fragColor = vec4(c, 1.0);
}
