// Glitch
// Category: Fun
// Order: 40
uniform float strength; // Strength [0, 1] = 0.5
uniform float frequency; // Frequency [0, 1] = 0.5

float random(vec2 v) {
    return fract(sin(dot(v, vec2(12.9898, 78.233))) * 43758.5453);
}

void mainImage(out vec4 fragColor, in vec2 p) {
    vec2 uv = p / iResolution.xy;
    float t = floor(mod(iTime, 100.0) * 12.0);
    float burst = step(1.0 - frequency, random(vec2(floor(t / 5.0), 3.0)));
    float row = floor(uv.y * mix(8.0, 40.0, random(vec2(t, 1.0))));
    float shift = (random(vec2(row, t)) - 0.5) * step(0.72, random(vec2(row, t + 7.0)));
    uv.x = fract(uv.x + shift * 0.35 * strength * burst);
    float split = strength * (0.004 + 0.018 * burst * random(vec2(t, 9.0)));
    vec3 c = vec3(texture(iChannel0, uv + vec2(split, 0.0)).r, texture(iChannel0, uv).g,
                  texture(iChannel0, uv - vec2(split, 0.0)).b);
    vec2 block = floor(uv * vec2(16.0, 24.0));
    c = mix(c, c.gbr, burst * step(1.0 - 0.07 * strength, random(block + t)));
    fragColor = vec4(c, 1.0);
}
