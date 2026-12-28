// Face Outline
// Category: Fun
// Order: 25
// A glowing line around the face.
uniform vec3 tint; // Color = #ff3df0
uniform vec3 tint_top; // Color at the top = #35d6ff
uniform float thickness; // Thickness [0.2, 3] = 1
uniform float glow; // Neon glow [0, 1] = 0.6
uniform float distance_out; // Distance from the face [0, 1] = 0.15

// how much of a circle around the point is on the face: half of it at the outline
float covered(vec2 p, float radius) {
    float sum = 0.0;
    for (int i = 0; i < 96; i++) {
        float r = sqrt((float(i) + 0.5) / 96.0), a = float(i) * 2.39996;
        vec2 q = p + vec2(cos(a), sin(a)) * r * radius;
        sum += textureLod(iFaceMap, clamp(q / iResolution.xy, 0.0, 1.0), 0.0).z;
    }
    return sum / 96.0;
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    vec2 d = fragCoord - iFaceCenter.xy;
    if (iFacePresence > 0.0 && length(d) < iFaceWidth * 1.7) {
        float larger = 1.0 + distance_out * 0.5;
        vec2 p = iFaceCenter.xy + d / larger;
        float width = max(iFaceWidth * 0.011 * thickness, 1.0);
        // near the outline, the covered part of the circle tells the distance to it
        float radius = width * 2.5, wide = width * 2.5 + iFaceWidth * 0.14;
        float away = abs(covered(p, radius) - 0.5) * radius * 1.57 * larger;
        float line = smoothstep(width * 0.5 + 0.8, width * 0.5 - 0.8, away);
        float halo = max(1.0 - abs(covered(p, wide) - 0.5) * 2.0, 0.0);
        float a = iFaceCenter.z;
        float up = dot(d, vec2(-sin(a), cos(a))) / max(iFaceWidth, 1.0);
        vec3 color = mix(tint, tint_top, smoothstep(-0.6, 0.6, up));
        c = 1.0 - (1.0 - c) * (1.0 - color * halo * halo * glow * 0.75 * iFacePresence);
        c = mix(c, mix(color, vec3(1.0), glow * 0.45), line * iFacePresence);
    }
    fragColor = vec4(c, 1.0);
}
