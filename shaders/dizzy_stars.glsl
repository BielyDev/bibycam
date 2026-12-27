// Dizzy Stars
// Category: Funny Face
// Order: 30
uniform vec3 tint; // Color = #ffd83d
uniform float amount; // Amount [1, 10] = 6
uniform float speed; // Speed [0, 3] = 1
uniform float size; // Size [0.5, 2] = 1

// distance to a five-pointed star of radius r
float star(vec2 p, float r) {
    float a = abs(mod(atan(p.x, p.y) + 0.62832, 1.25664) - 0.62832);  // 0 at a point, 36 degrees at a notch
    vec2 q = length(p) * vec2(cos(a), sin(a)) - vec2(r, 0.0);
    vec2 side = r * 0.45 * vec2(0.80902, 0.58779) - vec2(r, 0.0);
    return dot(q, normalize(vec2(side.y, -side.x)));
}

void mainImage(out vec4 fragColor, in vec2 p) {
    vec3 c = texture(iChannel0, p / iResolution.xy).rgb;
    if (iFacePresence > 0.0) {
        float a = iFaceCenter.z;
        vec2 d = p - iFaceCenter.xy;
        d = vec2(dot(d, vec2(cos(a), sin(a))), dot(d, vec2(-sin(a), cos(a)))) / iFaceWidth;
        float count = floor(amount + 0.5);
        for (float i = 0.0; i < count; i++) {
            float t = i / count * 6.28318 + iTime * speed * 2.5;
            float near = 0.5 - 0.5 * sin(t);  // the ones behind the head are smaller and hidden by it
            vec2 q = d - vec2(cos(t) * 0.72, 0.72 + sin(t) * 0.16);
            float s = star(q, 0.105 * size * mix(0.65, 1.0, near));
            float seen = iFacePresence * (near < 0.5 ? smoothstep(0.38, 0.5, abs(d.x)) : 1.0);
            c = mix(c, vec3(0.12, 0.09, 0.05), smoothstep(0.018, 0.010, s) * seen);
            c = mix(c, tint * mix(0.75, 1.0, near), smoothstep(0.004, -0.004, s) * seen);
        }
    }
    fragColor = vec4(c, 1.0);
}
