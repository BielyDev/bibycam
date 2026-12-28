// Privacy Mask
// Category: Face
// Order: 4
// Hides the eyes or the whole face of one person. Without a face, it can hide the whole image, so
// nothing appears while the face is being looked for. Style: 1 pixels, 2 blur, 3 solid color.
uniform float whole_face; // Whole face [0, 1] = 1
uniform float style; // Style [1, 3] = 1
uniform float size; // Size [0.8, 2] = 1.1
uniform float cover_all; // Cover everything without a face [0, 1] = 1
uniform vec3 tint; // Color = #101014

// under 1 inside the hidden area, which grows by some pixels
float area(vec2 p, float grow) {
    vec2 eyes = (iEyes.xy + iEyes.zw) * 0.5, down = eyes - iMouth.xy;
    // the width shrinks when the head turns, but the distance from the eyes to the mouth does not
    float unit = max(max(iFaceWidth, length(down) * 2.2), 1.0) * size;
    float a = iFaceCenter.z;
    mat2 turn = mat2(cos(a), -sin(a), sin(a), cos(a));
    if (whole_face < 0.5) {
        vec2 d = abs(turn * (p - eyes)) / (vec2(0.54, 0.17) * unit + grow);
        return max(d.x, d.y);
    }
    return length(turn * (p - iFaceCenter.xy) / (vec2(0.66, 0.86) * unit + grow));
}

void mainImage(out vec4 fragColor, in vec2 p) {
    vec3 c = texture(iChannel0, p / iResolution.xy).rgb;
    float missing = step(0.5, cover_all) * (1.0 - iFacePresence);
    float unit = max(iFaceWidth, iResolution.y * 0.3);
    int kind = int(floor(style + 0.5));
    float block = exp2(floor(log2(max(unit * 0.15, 8.0)) * 2.0) * 0.5);  // in steps, or it would flicker
    // whole blocks, so the edge does not show part of the face
    vec2 middle = kind == 1 ? (floor(p / block) + 0.5) * block : p;
    float inside = iFacePresence > 0.0 ? smoothstep(1.03, 1.0, area(middle, kind == 1 ? block * 0.5 : 0.0)) : 0.0;
    float hide = max(inside, missing > 0.0 ? 1.0 : 0.0);
    if (hide > 0.0) {
        vec3 cover = tint;
        if (kind < 3) {
            cover = vec3(0.0);
            float total = 0.0;
            for (int i = 0; i < 100; i++) {
                vec2 offset;
                float w = 1.0;
                if (kind == 1) {
                    offset = (vec2(i % 10, i / 10) + 0.5) / 10.0 * block - block * 0.5;
                } else {
                    float r = sqrt((float(i) + 0.5) / 100.0), a = float(i) * 2.39996;
                    offset = vec2(cos(a), sin(a)) * r * unit * 0.4;
                    w = exp(-2.0 * r * r);
                }
                cover += textureLod(iChannel0, (middle + offset) / iResolution.xy, 0.0).rgb * w;
                total += w;
            }
            cover /= total;
        }
        c = mix(c, cover, hide);
    }
    fragColor = vec4(c, 1.0);
}
