// Sharpen
// Category: Enhance
// Order: 20
uniform float strength; // Strength [0, 2] = 0.6
uniform float radius; // Radius [0.5, 3] = 1

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = radius / iResolution.xy;
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec3 blurred = (texture(iChannel0, uv + vec2(px.x, 0)).rgb + texture(iChannel0, uv - vec2(px.x, 0)).rgb
                  + texture(iChannel0, uv + vec2(0, px.y)).rgb + texture(iChannel0, uv - vec2(0, px.y)).rgb) / 4.0;
    // the limit avoids overly bright outlines
    fragColor = vec4(c + clamp((c - blurred) * strength * 2.0, -0.15, 0.15), 1.0);
}
