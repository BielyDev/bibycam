// Remove Background
// Category: Enhance
// Order: 40
// Keeps the people and covers what is behind them with a color. With less color, the background shows
// blurred. For a transparent background, use the Chroma Key filter of the streaming program.
uniform vec3 tint; // Color = #00b140
uniform float cover; // Color over the background [0, 1] = 1
uniform float blur; // Background blur [0, 1] = 0.6
uniform float grow; // Cutout size [-1, 1] = 0
uniform float soft; // Edge softness [0, 1] = 0.3

float person(vec2 uv) {
    float middle = 0.5 - grow * 0.35, half_width = mix(0.04, 0.34, soft);
    return smoothstep(max(middle - half_width, 0.02), min(middle + half_width, 0.98), texture(iPerson, uv).r);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float keep = person(uv);
    vec3 back = c;
    if (keep < 1.0 && cover < 1.0 && blur > 0.0) {
        float radius = blur * 0.05 * min(iResolution.x, iResolution.y);
        float total = 0.001;
        back = c * total;
        for (int i = 0; i < 72; i++) {
            float far = sqrt((float(i) + 0.5) / 72.0), turn = float(i) * 2.399963;
            vec2 at = uv + vec2(cos(turn), sin(turn)) * far * radius / iResolution.xy;
            // the person does not spread into the background
            float weight = 1.0 - 0.995 * smoothstep(0.05, 0.4, texture(iPerson, at).r);
            back += texture(iChannel0, at).rgb * weight;
            total += weight;
        }
        back /= total;
    }
    fragColor = vec4(mix(mix(back, tint, cover), c, keep), 1.0);
}
