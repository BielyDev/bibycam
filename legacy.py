# SPDX-License-Identifier: GPL-3.0-or-later
"""Convert settings and profiles saved by versions that used Portuguese names."""

PROFILES_FILE = "perfis.json"

KEYS = {
    "qualidade": "quality", "espelhar": "mirror", "girar": "rotation", "lanterna": "torch",
    "perfil": "profile", "efeitos": "effects", "conexao": "connection", "recolhidas": "collapsed",
    "borda": "border", "borda_espessura": "border_thickness", "borda_raio": "border_radius",
    "borda_cor": "border_color", "borda_fundo": "border_background", "brilho": "brightness",
    "gama": "gamma", "contraste": "contrast", "saturacao": "saturation", "temperatura": "temperature",
}
BORDERS = {"nenhuma": "none", "reta": "straight", "arredondada": "rounded", "circulo": "circle"}
CAMERAS = {"Traseira principal": "0", "Frontal": "1", "Traseira aberta": "2"}
SECTIONS = {"VÍDEO": "VIDEO", "IMAGEM": "IMAGE", "BORDA": "BORDER", "EFEITOS": "EFFECTS"}
SHADERS = {  # old file: (new file, {old control: new control})
    "aberracao_cromatica.glsl": ("chromatic_aberration.glsl", {"forca": "strength"}),
    "bloom.glsl": ("bloom.glsl", {"forca": "strength", "corte": "threshold", "tamanho": "size"}),
    "color_ramp.glsl": ("color_ramp.glsl", {
        "forca": "strength", "sombras": "shadows", "meios": "midtones", "luzes": "highlights",
        "meio": "midpoint", "degraus": "steps"}),
    "crt.glsl": ("crt.glsl", {"curvatura": "curvature", "linhas": "scanlines", "quantidade": "line_count"}),
    "granulado.glsl": ("grain.glsl", {"forca": "strength", "tamanho": "size"}),
    "nitidez.glsl": ("sharpen.glsl", {"forca": "strength", "raio": "radius"}),
    "pixelado.glsl": ("pixelate.glsl", {"tamanho": "size", "cores": "tones"}),
    "reducao_de_ruido.glsl": ("noise_reduction.glsl", {"forca": "strength", "rastro": "tolerance"}),
    "vinheta.glsl": ("vignette.glsl", {"forca": "strength", "tamanho": "size"}),
}


def is_old(data):
    return any(k in data for k in KEYS)


def _effect(e):
    if not isinstance(e, dict) or "arquivo" not in e:
        return e
    file, controls = SHADERS.get(e["arquivo"], (e["arquivo"], {}))
    values = e.get("valores")
    values = {controls.get(k, k): v for k, v in values.items()} if isinstance(values, dict) else {}
    return {"file": file, "enabled": e.get("ligado") is not False, "values": values}


def _section(name):
    if isinstance(name, str) and name.startswith("efeito:"):
        file = name.removeprefix("efeito:")
        return "effect:" + SHADERS.get(file, (file,))[0]
    return SECTIONS.get(name, name) if isinstance(name, str) else name


def convert(data):
    """Return the same settings with the current names. Values are checked later, by capture.validate()."""
    new = {KEYS.get(k, k): v for k, v in data.items()}
    if isinstance(new.get("effects"), list):
        new["effects"] = [_effect(e) for e in new["effects"]]
    if isinstance(new.get("collapsed"), list):
        new["collapsed"] = [_section(n) for n in new["collapsed"]]
    for key, names in (("border", BORDERS), ("camera", CAMERAS)):
        if isinstance(new.get(key), str):
            new[key] = names.get(new[key], new[key])
    return new
