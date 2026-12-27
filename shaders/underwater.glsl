// Underwater
// Category: Fun
// Order: 60
uniform float waves; // Waves [0, 1] = 0.5
uniform float speed; // Speed [0, 3] = 1
uniform float tone; // Water color [0, 1] = 0.4

void mainImage(out vec4 fragColor, in vec2 p) {
    vec2 uv = p / iResolution.xy;
    float t = iTime * speed;
    vec2 q = p / iResolution.y;
    vec2 wave = vec2(sin(q.y * 14.0 + t * 1.7) + sin(q.y * 27.0 - t * 2.3 + q.x * 6.0) * 0.5,
                     cos(q.x * 12.0 + t * 1.3) + sin(q.x * 23.0 + t * 1.9) * 0.5);
    vec3 c = texture(iChannel0, uv + wave * 0.009 * waves).rgb;
    vec2 k = q * 9.0;
    for (int i = 1; i < 4; i++)
        k += vec2(sin(k.y * 1.3 + t * 0.7 + float(i)), cos(k.x * 1.2 - t * 0.6)) * 0.7;
    float shine = pow(1.0 - abs(sin(k.x + k.y)), 3.0);
    vec3 water = c * vec3(0.35, 0.85, 1.05) + vec3(0.0, 0.05, 0.09) + shine * vec3(0.05, 0.10, 0.10);
    fragColor = vec4(mix(c, water, tone), 1.0);
}
