// Ghost Trail
// Category: Fun
// Order: 50
uniform float trail; // Trail [0, 1] = 0.7

void mainImage(out vec4 fragColor, in vec2 p) {
    vec2 uv = p / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float keep = iFrame == 0 ? 0.0 : pow(trail * 0.96, clamp(iTimeDelta * 30.0, 0.2, 3.0));
    fragColor = vec4(mix(c, texture(iPrevious, uv).rgb, keep), 1.0);
}
