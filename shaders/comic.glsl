// Comic Book
// Category: Fun
// Order: 30
uniform float outline; // Outline [0, 1] = 0.7
uniform float dots; // Dots [0, 1] = 0.35
uniform float colors; // Color levels [2, 10] = 5

float light(vec2 uv) {
    return dot(texture(iChannel0, uv).rgb, vec3(0.299, 0.587, 0.114));
}

float edge(vec2 uv, vec2 px) {
    float a = light(uv + px * vec2(-1, 1)), b = light(uv + px * vec2(0, 1)), c = light(uv + px * vec2(1, 1));
    float d = light(uv + px * vec2(-1, 0)), e = light(uv + px * vec2(1, 0));
    float f = light(uv + px * vec2(-1, -1)), g = light(uv + px * vec2(0, -1)), h = light(uv + px * vec2(1, -1));
    return length(vec2(c + 2.0 * e + h - a - 2.0 * d - f, a + 2.0 * b + c - f - 2.0 * g - h));
}

void mainImage(out vec4 fragColor, in vec2 p) {
    float unit = iResolution.y / 1080.0;
    vec2 uv = p / iResolution.xy, px = 1.6 * unit / iResolution.xy;
    vec3 c = vec3(0.0);
    for (int i = 0; i < 12; i++) {
        float a = float(i) * 2.39996;
        c += texture(iChannel0, uv + vec2(cos(a), sin(a)) * sqrt(float(i) / 12.0) * px * 3.0).rgb / 12.0;
    }
    float l = max(dot(c, vec3(0.299, 0.587, 0.114)), 0.001);
    float steps = floor(colors + 0.5);
    float level = (floor(l * steps) + 0.5) / steps;
    c = mix(vec3(level), c * level / l, 1.35);
    vec2 grid = mat2(0.7071, 0.7071, -0.7071, 0.7071) * p / (9.0 * unit);
    float radius = 0.62 * sqrt(clamp(1.0 - l * 1.25, 0.0, 1.0));
    c *= 1.0 - dots * smoothstep(radius + 0.08, radius - 0.08, length(fract(grid) - 0.5));
    c *= 1.0 - outline * smoothstep(0.25, 0.6, edge(uv, px));
    fragColor = vec4(c, 1.0);
}
