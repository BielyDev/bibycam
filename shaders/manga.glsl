// Manga
// Category: Fun
// Order: 35
// Ink lines, white paper and shadows made of dots.
uniform float outline; // Outline [0, 1] = 0.7
uniform float shadows; // Shadows [0, 1] = 0.35
uniform float dot_size; // Dot size [0.5, 3] = 1
uniform float colors; // Original colors [0, 1] = 0

float light(vec2 p) {
    return dot(texture(iChannel0, p / iResolution.xy).rgb, vec3(0.299, 0.587, 0.114));
}

void mainImage(out vec4 fragColor, in vec2 p) {
    float unit = iResolution.y / 1080.0;
    // two blurs: the difference between them draws the lines, and the wide one gives clean shadows
    float fine = 0.0, wide = 0.0, fine_total = 0.0, wide_total = 0.0;
    vec3 color = vec3(0.0);
    for (int i = 0; i < 60; i++) {
        float r = sqrt((float(i) + 0.5) / 60.0) * 9.0, a = float(i) * 2.39996;
        vec2 q = p + vec2(cos(a), sin(a)) * r * unit;
        vec3 s = texture(iChannel0, q / iResolution.xy).rgb;
        float l = dot(s, vec3(0.299, 0.587, 0.114));
        float f = exp(-r * r / 6.0), w = exp(-r * r / 34.0);
        fine += l * f;
        fine_total += f;
        wide += l * w;
        wide_total += w;
        color += s * w;
    }
    fine /= fine_total;
    wide /= wide_total;
    color /= wide_total;

    float line = smoothstep(0.01, 0.04, (wide - fine) / (0.35 + wide)) * outline * 1.4;
    float tone = pow(clamp(wide, 0.0, 1.0), mix(0.45, 1.25, shadows));
    float black = smoothstep(0.2, 0.15, tone);
    // dots in diagonal rows, larger where it is darker
    vec2 grid = mat2(0.7071, 0.7071, -0.7071, 0.7071) * p / (8.0 * unit * dot_size);
    float amount = clamp((0.58 - tone) / 0.5, 0.0, 1.0);
    float soft = 0.12 / dot_size;
    float dots = smoothstep(soft, -soft, length(fract(grid) - 0.5) - 0.62 * sqrt(amount)) * step(0.02, amount);
    float ink = clamp(max(max(line, black), dots), 0.0, 1.0);
    vec3 paper = mix(vec3(0.98), clamp(color / max(wide, 0.05) * 0.85, 0.0, 1.0), colors);
    fragColor = vec4(mix(paper, vec3(0.06, 0.06, 0.08), ink), 1.0);
}
