// Kaleidoscope
// Category: Fun
// Order: 80
uniform float slices; // Slices [3, 16] = 6
uniform float speed; // Speed [-1, 1] = 0.15
uniform float zoom; // Zoom [0.5, 3] = 1

void mainImage(out vec4 fragColor, in vec2 p) {
    vec2 d = (p - iResolution.xy * 0.5) / iResolution.y;
    float slice = 6.28318 / floor(slices + 0.5);
    float a = abs(mod(atan(d.y, d.x) + iTime * speed, slice) - slice * 0.5) + iTime * speed * 0.5;
    vec2 uv = vec2(cos(a), sin(a)) * length(d) / zoom * vec2(iResolution.y / iResolution.x, 1.0) + 0.5;
    uv = 1.0 - abs(1.0 - mod(uv, 2.0));
    fragColor = vec4(texture(iChannel0, uv).rgb, 1.0);
}
