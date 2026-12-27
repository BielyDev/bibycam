// Nitidez
uniform float forca; // Força [0, 2] = 0.6
uniform float raio; // Raio [0.5, 3] = 1

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 px = raio / iResolution.xy;
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    vec3 borrado = (texture(iChannel0, uv + vec2(px.x, 0)).rgb + texture(iChannel0, uv - vec2(px.x, 0)).rgb
                  + texture(iChannel0, uv + vec2(0, px.y)).rgb + texture(iChannel0, uv - vec2(0, px.y)).rgb) / 4.0;
    // o limite evita contornos claros demais
    fragColor = vec4(c + clamp((c - borrado) * forca * 2.0, -0.15, 0.15), 1.0);
}
