// Rainbow Mouth
// Category: Funny Face
// Order: 40
// Open your mouth.
uniform float strength; // Strength [0, 1] = 0.9
uniform float speed; // Speed [0, 3] = 1

void mainImage(out vec4 fragColor, in vec2 p) {
    vec3 c = texture(iChannel0, p / iResolution.xy).rgb;
    float opening = smoothstep(0.1, 0.3, iMouth.w / max(iMouth.z, 1.0)) * iFacePresence;
    if (opening > 0.0) {
        float a = iFaceCenter.z;
        vec2 d = p - iMouth.xy;
        d = vec2(dot(d, vec2(cos(a), sin(a))), dot(d, vec2(sin(a), -cos(a)))) / iMouth.z;  // y goes down
        float fall = max(d.y, 0.0);
        float x = d.x + sin(fall * 5.0 - iTime * speed * 9.0) * 0.05 * min(fall, 1.0);
        float half_width = 0.3 + 0.22 * fall / (0.6 + fall);
        float inside = smoothstep(half_width, half_width - 0.04, abs(x)) * smoothstep(-0.06, 0.06, d.y);
        float band = floor((x / half_width * 0.5 + 0.5) * 7.0) / 7.0;
        vec3 rainbow = clamp(abs(mod(band * 6.0 + vec3(0.0, 4.0, 2.0), 6.0) - 3.0) - 1.0, 0.0, 1.0);
        rainbow = mix(rainbow, vec3(1.0), 0.18 + 0.15 * sin(fall * 16.0 - iTime * speed * 22.0));
        c = mix(c, rainbow, inside * opening * strength);
    }
    fragColor = vec4(c, 1.0);
}
