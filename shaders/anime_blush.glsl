// Anime Blush
// Category: Funny Face
// Order: 5
// Pink cheeks with small slanted lines, drawn on the skin.
uniform vec3 tint; // Color = #ff6f91
uniform float strength; // Strength [0, 1] = 0.6
uniform float lines; // Lines [0, 1] = 0.8
uniform float amount; // Number of lines [1, 6] = 3
uniform float size; // Size [0.5, 1.5] = 1

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec4 map = texelFetch(iFaceMap, ivec2(fragCoord), 0);
    if (map.z > 0.5) {
        vec2 center = vec2(map.x < 0.5 ? 0.265 : 0.735, 0.485);
        vec2 p = (map.xy - center) / size;
        float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
        float on = iFacePresence * smoothstep(0.0, 0.5, texture(iFace, uv).r);
        vec2 round_cheek = p / vec2(0.125, 0.07);
        float pink = exp(-dot(round_cheek, round_cheek) * 1.1) * strength * 0.9;
        c = mix(c, clamp(tint * (0.35 + light * 1.0), 0.0, 1.0), pink * on);

        // strokes with round, thinner ends
        float n = floor(amount + 0.5), gap = 0.036;
        float slanted = p.x - p.y * 0.45;
        float which = clamp(round(slanted / gap + (n - 1.0) * 0.5), 0.0, n - 1.0) - (n - 1.0) * 0.5;
        float along = p.y / 0.036;
        float thick = 0.0052 * sqrt(max(1.0 - along * along, 0.0));
        float pixel = 1.0 / max(iFaceWidth * size, 1.0);
        float stroke = smoothstep(thick + pixel, thick - pixel, abs(slanted - which * gap)) * step(abs(along), 1.0);
        c = mix(c, tint * vec3(0.78, 0.42, 0.5) * (0.5 + light * 0.6), stroke * lines * on);
    }
    fragColor = vec4(c, 1.0);
}
