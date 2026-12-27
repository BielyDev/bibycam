// Laser Eyes
// Category: Funny Face
// Order: 20
uniform vec3 tint; // Color = #ff2020
uniform float thickness; // Thickness [0.2, 2] = 1
uniform float spread; // Spread [0, 1] = 0.35
uniform float open_mouth; // Only with the mouth open [0, 1] = 1

float beam(vec2 p, vec2 eye, vec2 dir, float width) {
    vec2 d = p - eye;
    float along = max(dot(d, dir), 0.0);
    float away = length(d - dir * along);
    return width / (away + width * 0.35) * smoothstep(width * 14.0, 0.0, away);
}

void mainImage(out vec4 fragColor, in vec2 p) {
    vec3 c = texture(iChannel0, p / iResolution.xy).rgb;
    float opening = iMouth.w / max(iMouth.z, 1.0);
    float on = iFacePresence * mix(1.0, smoothstep(0.12, 0.25, opening), step(0.5, open_mouth));
    if (on > 0.0) {
        float a = iFaceCenter.z;
        vec2 right = vec2(cos(a), sin(a)), down = vec2(sin(a), -cos(a));
        float width = iFaceWidth * 0.028 * thickness * (1.0 + 0.15 * sin(iTime * 50.0));
        float light = beam(p, iEyes.xy, normalize(down - right * spread), width)
                    + beam(p, iEyes.zw, normalize(down + right * spread), width);
        c += on * (tint * light * 0.8 + vec3(smoothstep(1.3, 2.6, light)));
    }
    fragColor = vec4(c, 1.0);
}
