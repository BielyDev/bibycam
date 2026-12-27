// Focus
// Category: Enhance
// Order: 30
// Keeps the person sharp and blurs the background. The outline is estimated from the face.
uniform float blur; // Background blur [0, 1] = 0.5
uniform float sharpness; // Sharpness [0, 1] = 0.35
uniform float area; // Area in focus [0.5, 2] = 1

// 0 on the person, growing to 1 in the background
float background(vec2 p) {
    float a = iFaceCenter.z * 0.5;  // the body tilts less than the head
    vec2 d = p - iFaceCenter.xy;
    d = vec2(dot(d, vec2(cos(a), sin(a))), dot(d, vec2(-sin(a), cos(a)))) / max(iFaceWidth * area, 1.0);
    float head = length((d - vec2(0.0, 0.12)) / vec2(0.78, 1.0)) - 1.0;
    float shoulders = smoothstep(-0.55, -1.35, d.y);
    float body = max(abs(d.x) - mix(0.45, 1.55, shoulders), d.y + 0.45);
    return smoothstep(0.0, 0.55, min(head, body));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy, px = 1.0 / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float far = background(fragCoord) * iFacePresence;

    vec3 around = (texture(iChannel0, uv + vec2(px.x, 0.0)).rgb + texture(iChannel0, uv - vec2(px.x, 0.0)).rgb
                 + texture(iChannel0, uv + vec2(0.0, px.y)).rgb + texture(iChannel0, uv - vec2(0.0, px.y)).rgb) * 0.25;
    vec3 detail = clamp(c - around, -0.12, 0.12);
    vec3 result = c + detail * sharpness * 2.0 * (1.0 - far);

    float radius = blur * far * iResolution.y * 0.03;
    if (radius > 0.5) {
        vec3 sum = c * 0.5;
        float total = 0.5;
        float turn = fract(sin(dot(fragCoord, vec2(12.9898, 78.233))) * 43758.5453) * 0.6;
        for (int i = 0; i < 48; i++) {
            float r = sqrt((float(i) + 0.5) / 48.0), a = float(i) * 2.39996 + turn;
            vec2 p = fragCoord + vec2(cos(a), sin(a)) * r * radius;
            float w = 0.03 + background(p);  // the sharp person must not leak into the background
            sum += texture(iChannel0, p * px).rgb * w;
            total += w;
        }
        result = mix(result, sum / total, smoothstep(0.5, 2.5, radius));
    }
    fragColor = vec4(result, 1.0);
}
