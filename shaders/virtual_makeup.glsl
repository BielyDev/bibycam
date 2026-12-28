// Virtual Makeup
// Category: Face
// Order: 35
// Eyeshadow, eyeliner and blush that stick to the skin. For the lips, add Lipstick.
uniform vec3 shadow_color; // Eyeshadow color = #a8527c
uniform float shadow; // Eyeshadow [0, 1] = 0.55
uniform vec3 liner_color; // Eyeliner color = #17121a
uniform float liner; // Eyeliner [0, 1] = 0.8
uniform float wing; // Eyeliner wing [0, 1] = 0.5
uniform vec3 blush_color; // Blush color = #e8607a
uniform float blush; // Blush [0, 1] = 0.4

// upper eyelid on the flat face, from the outer corner to the inner one
const vec2 LID[9] = vec2[9](vec2(0.280, 0.624), vec2(0.290, 0.632), vec2(0.301, 0.637), vec2(0.319, 0.642),
    vec2(0.343, 0.645), vec2(0.366, 0.644), vec2(0.389, 0.638), vec2(0.409, 0.626), vec2(0.419, 0.613));

// distance to a line that gets thinner: x is the distance, y goes from 0 to 1 along it
vec2 line(vec2 p, vec2 a, vec2 b) {
    float t = clamp(dot(p - a, b - a) / dot(b - a, b - a), 0.0, 1.0);
    return vec2(length(p - mix(a, b, t)), t);
}

vec3 paint(vec3 c, vec3 color, float amount) {
    float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
    return mix(c, clamp(color * (0.2 + light * 1.35), 0.0, 1.0), amount);  // follows the light of the skin
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec4 map = texelFetch(iFaceMap, ivec2(fragCoord), 0);
    if (map.z > 0.5) {
        vec2 p = vec2(min(map.x, 1.0 - map.x), map.y);  // both sides are the same
        vec4 parts = texture(iFace, uv);
        float open_eye = parts.a;

        vec2 cheek = p - vec2(0.262, 0.485);
        cheek = vec2(cheek.x * 0.8 + cheek.y * 0.6, cheek.y * 0.8 - cheek.x * 0.6) / vec2(0.085, 0.13);
        c = paint(c, blush_color, blush * 0.75 * exp(-dot(cheek, cheek) * 1.3) * parts.r * iFacePresence);

        float near = 1.0, along = 0.0;
        for (int i = 0; i < 8; i++) {
            vec2 d = line(p, LID[i], LID[i + 1]);
            if (d.x < near) {
                near = d.x;
                along = (float(i) + d.y) / 8.0;
            }
        }
        // the height of the lid above this point tells the shadow from the eye itself
        float x = clamp((p.x - 0.345) / 0.075, -1.4, 1.4);
        float lid = 0.646 - 0.026 * x * x;
        float up = (p.y - lid) / 0.055;
        float shade = smoothstep(-0.12, 0.05, up) * smoothstep(1.0, 0.1, up) * smoothstep(1.35, 0.75, abs(x));
        shade *= mix(1.0, 0.7, smoothstep(-0.3, 1.0, x));  // stronger at the outer corner
        c = paint(c, shadow_color, shadow * shade * (1.0 - open_eye) * iFacePresence);

        float pixel = 1.3 / max(iFaceWidth, 1.0);
        float thick = mix(0.0075, 0.0025, along);
        float ink = smoothstep(thick + pixel, thick - pixel, near);
        vec2 tail = line(p, LID[0], LID[0] + vec2(-0.052, 0.030) * wing);
        float tail_thick = 0.0075 * (1.0 - tail.y);
        ink = max(ink, step(0.02, wing) * smoothstep(tail_thick + pixel, tail_thick - pixel, tail.x));
        c = mix(c, liner_color, ink * liner * iFacePresence);
    }
    fragColor = vec4(c, 1.0);
}
