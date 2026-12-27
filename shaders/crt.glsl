// CRT
// Category: Retro
// Order: 20
uniform float curvature; // Curvature [0, 1] = 0.3
uniform float scanlines; // Scanlines [0, 1] = 0.4
uniform float line_count; // Line count [120, 540] = 270

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 p = fragCoord / iResolution.xy * 2.0 - 1.0;
    p *= 1.0 + p.yx * p.yx * curvature * 0.15;
    vec2 uv = p * 0.5 + 0.5;
    vec3 c = texture(iChannel0, uv).rgb;
    c *= 1.0 - scanlines * (0.5 + 0.5 * cos(uv.y * line_count * 6.28318));
    c *= 1.0 + scanlines * 0.5;
    vec2 edge = smoothstep(vec2(0.0), vec2(0.004), uv) * smoothstep(vec2(0.0), vec2(0.004), 1.0 - uv);
    fragColor = vec4(c * edge.x * edge.y, 1.0);
}
