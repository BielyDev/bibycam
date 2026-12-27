// Film Grain
// Category: Retro
// Order: 10
uniform float strength; // Strength [0, 1] = 0.3
uniform float size; // Grain size [1, 4] = 1.5

float random(vec3 p) {
    p = fract(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return fract((p.x + p.y) * p.z);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec3 c = texture(iChannel0, fragCoord / iResolution.xy).rgb;
    float g = random(vec3(floor(fragCoord / size), mod(float(iFrame), 512.0))) - 0.5;
    float light = dot(c, vec3(0.2126, 0.7152, 0.0722));
    fragColor = vec4(c + g * strength * 0.35 * (1.0 - light * 0.7), 1.0);
}
