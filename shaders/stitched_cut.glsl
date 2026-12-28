// Stitched Cut
// Category: Funny Face
// Order: 7
// A cut across the forehead, closed with stitches.
uniform vec3 tint; // Color = #1c1216
uniform float strength; // Strength [0, 1] = 1
uniform float thickness; // Thickness [0.4, 2.5] = 1
uniform float count; // Number of stitches [3, 14] = 8
uniform float size; // Size of the stitches [0.4, 1.6] = 1
uniform float height; // Height [-1, 1] = 0
uniform float red; // Red skin [0, 1] = 0.25

float random(float n) { return fract(sin(n * 91.345) * 47453.5453); }

// a pen stroke: thin at both ends. Returns the distance to its edge
float stroke(vec2 p, vec2 a, vec2 b, float thick) {
    vec2 d = b - a;
    float t = clamp(dot(p - a, d) / dot(d, d), 0.0, 1.0), middle = 1.0 - abs(t * 2.0 - 1.0);
    return length(p - a - d * t) - thick * (0.12 + 0.88 * sqrt(middle));
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    vec4 map = texelFetch(iFaceMap, ivec2(fragCoord), 0);
    if (map.z > 0.5 && iFacePresence > 0.0) {
        float x = map.x - 0.5, half_way = 0.36, pixel = 0.8 / max(iFaceWidth, 1.0);
        // the cut follows the forehead, and waves a little like a line drawn by hand
        float level = 0.826 + height * 0.035 - x * x * 0.36 + sin(x * 23.0) * 0.0022 + sin(x * 51.0 + 1.0) * 0.0012;
        vec2 p = vec2(x, map.y - level);
        float thick = 0.0042 * thickness;
        // two strokes that almost meet in the middle
        float ink = min(stroke(p, vec2(-half_way, 0.004), vec2(-0.002, -0.003), thick),
                        stroke(p, vec2(0.008, 0.004), vec2(half_way, 0.0), thick));
        float n = floor(count + 0.5), gap = half_way * 2.0 / n;
        float cell = floor((x + half_way) / gap);
        for (float i = cell - 1.0; i <= cell + 1.0; i++) {
            if (i < 0.0 || i >= n)
                continue;
            float at = -half_way + (i + 0.5 + (random(i + 3.0) - 0.5) * 0.3) * gap;
            float tall = 0.052 * size * (0.8 + 0.4 * random(i + 11.0)) * (1.0 - 0.3 * abs(at) / half_way);
            float lean = (random(i + 27.0) - 0.5) * 0.012, off = (random(i + 41.0) - 0.5) * 0.008;
            ink = min(ink, stroke(p, vec2(at - lean, off - tall), vec2(at + lean, off + tall), thick * 0.85));
        }
        float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
        float sore = exp(-max(ink, 0.0) * 95.0) * red * strength * iFacePresence;
        c = mix(c, c * vec3(1.02, 0.6, 0.6), sore);
        c = mix(c, tint * (0.55 + 0.7 * light), smoothstep(pixel, -pixel, ink) * strength * iFacePresence);
    }
    fragColor = vec4(c, 1.0);
}
