// Neon
// Category: Fun
// Order: 20
uniform float strength; // Strength [0, 1] = 0.9
uniform float speed; // Speed [0, 2] = 0.4
uniform float thickness; // Thickness [0.5, 4] = 1.5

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
    vec2 uv = p / iResolution.xy, px = thickness * iResolution.y / 1080.0 / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float line = smoothstep(0.08, 0.5, edge(uv, px)) + 0.45 * smoothstep(0.05, 0.6, edge(uv, px * 3.5));
    vec3 tint = 0.5 + 0.5 * cos(6.28318 * (uv.x * 0.6 + uv.y * 0.4 + iTime * speed + vec3(0.0, 0.33, 0.67)));
    vec3 neon = c * 0.10 + mix(tint, vec3(1.0), 0.15) * line * 1.2;
    fragColor = vec4(mix(c, neon, strength), 1.0);
}
