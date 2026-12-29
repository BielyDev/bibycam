# SPDX-License-Identifier: GPL-3.0-or-later
"""GLSL effects applied on the graphics card.

Each file in shaders/ is a Shadertoy-style effect (mainImage function).
The first comment is its name, and "// Category: Retro" picks its group in the menu.
Lines like these become controls in the panel:

    uniform float strength; // Strength [0, 1] = 0.5
    uniform vec3 tint; // Color = #ff8800
"""
import itertools
import math
import re
import sys
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import moderngl
import numpy as np

import border
import paths
from border import rgb, valid_color
from face import FaceTracker, flat_mesh, mask_size
from hair import HairTracker
from i18n import tr
from person import PersonFinder, edge_size

FOLDER = paths.APP / "shaders"
USER_FOLDER = None  # effects of the person using the app, kept outside of it
# menu order, always from the most technical to the silliest; shaders may use any other name
CATEGORIES = ("Enhance", "Colors", "Light and Lens", "Face", "Retro", "Fun", "Funny Face")
OTHER = "Other"
SEARCH_SIZE, LIGHT_SEARCH_SIZE = 720, 480  # shorter side of the image where faces are looked for
BORDER = "border/"  # start of the names of the shaders that animate the border
# what a shader receives when there is no face
NO_FACE = {"iFacePresence": 0.0, "iFaceWidth": 0.0, "iFaceCenter": (0.0,) * 3, "iEyes": (0.0,) * 4,
           "iIrises": (0.0,) * 4, "iIrisSize": 0.0, "iMouth": (0.0,) * 4}

VERTEX_SHADER = """#version 330
out vec2 uv;
void main() {
    uv = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    gl_Position = vec4(uv * 2.0 - 1.0, 0.0, 1.0);
}"""
# The image arrives with its first row on top; effects see Y pointing up, as in Shadertoy.
COPY_SHADER = """#version 330
uniform sampler2D source;
in vec2 uv;
out vec4 color;
void main() { color = vec4(texture(source, vec2(uv.x, 1.0 - uv.y)).bgr, 1.0); }"""
# The frame as the camera sent it becomes the adjusted image; see picture.py.
START_SHADER = """#version 330
uniform sampler2D light, colors, curve;
uniform mat3 to_rgb, saturation;
uniform vec3 shift;
uniform vec2 corner, across, down;  // the part of the frame to use
uniform vec2 pixel_across, pixel_down;  // one pixel of the result, in the frame
uniform bool smaller;
in vec2 uv;
out vec4 color;
vec3 yuv(vec2 at) { return vec3(texture(light, at).r, texture(colors, at).rg); }
void main() {
    vec2 at = corner + across * uv.x + down * (1.0 - uv.y);
    vec3 c = yuv(at);
    if (smaller) {
        vec2 a = pixel_across * 0.25, b = pixel_down * 0.25;
        c = (yuv(at + a + b) + yuv(at + a - b) + yuv(at - a + b) + yuv(at - a - b)) * 0.25;
    }
    c = clamp(to_rgb * c + shift, 0.0, 1.0) * (255.0 / 256.0) + 0.5 / 256.0;
    c = vec3(texture(curve, vec2(c.r, 0.5)).r, texture(curve, vec2(c.g, 0.5)).g, texture(curve, vec2(c.b, 0.5)).b);
    color = vec4(clamp(saturation * c, 0.0, 1.0), 1.0);
}
"""
# The format of the virtual webcam: the light, and below it the colors in half the size.
NV12_SHADER = """#version 330
uniform sampler2D image;
uniform ivec2 size;
out vec4 color;
void main() {
    ivec2 at = ivec2(gl_FragCoord.xy);
    if (at.y < size.y) {
        vec3 c = texelFetch(image, ivec2(at.x, size.y - 1 - at.y), 0).rgb;
        color = vec4(dot(clamp(c, 0.0, 1.0), vec3(65.481, 128.553, 24.966) / 255.0) + 16.0 / 255.0);
    } else {
        vec2 middle = vec2(at.x / 2 * 2 + 1, size.y - (at.y - size.y) * 2 - 1);  // between four pixels
        vec3 c = clamp(texture(image, middle / vec2(size)).rgb, 0.0, 1.0);
        vec3 weights = at.x % 2 == 0 ? vec3(-37.797, -74.203, 112.0) : vec3(112.0, -93.786, -18.214);
        color = vec4(dot(c, weights / 255.0) + 128.0 / 255.0);
    }
}
"""
# The image in the size of a window: the average of the pixels that become one.
VIEW_SHADER = """#version 330
uniform sampler2D image;
uniform vec2 pixel;  // of the result, in the image
uniform int taps;
in vec2 uv;
out vec4 color;
void main() {
    vec3 sum = vec3(0.0);
    for (int y = 0; y < taps; y++)
        for (int x = 0; x < taps; x++)
            sum += texture(image, vec2(uv.x, 1.0 - uv.y) + ((vec2(x, y) + 0.5) / float(taps) - 0.5) * pixel).rgb;
    color = vec4((sum / float(taps * taps)).bgr, 1.0);
}
"""
LAYER_SHADER = """#version 330
uniform sampler2D image, layer;
in vec2 uv;
out vec4 color;
void main() {
    vec4 border = texture(layer, uv);
    color = vec4(texture(image, uv).rgb * border.a + border.rgb, 1.0);
}
"""
# Fits the mask of the people to the edges of the image; see person.py. The mask has its first row on top.
PERSON_SHADER = """#version 330
uniform sampler2D source;
uniform sampler2D edges;
in vec2 uv;
out vec4 color;
void main() {
    vec2 edge = texture(edges, vec2(uv.x, 1.0 - uv.y)).rg;
    color = vec4(clamp(dot(texture(source, uv).rgb, vec3(0.299, 0.587, 0.114)) * edge.x + edge.y, 0.0, 1.0));
}"""
# Draws the face mesh with its flat position as the color.
MESH_VERTEX_SHADER = """#version 330
in vec3 position;
in vec2 flat_position;
out vec2 uv;
void main() {
    uv = flat_position;
    gl_Position = vec4(position, 1.0);
}"""
MESH_SHADER = """#version 330
in vec2 uv;
out vec4 color;
void main() { color = vec4(uv, 1.0, 1.0); }"""
SHADER_HEADER = """#version 330
uniform sampler2D iChannel0;  // image
uniform sampler2D iPrevious;  // this effect's result on the previous frame
uniform sampler2D iFace;  // face areas: skin, lips, inside of the mouth, eyes
uniform sampler2D iFaceMap;  // x, y on the face opened flat; z is 1 on the face
uniform sampler2D iHair;  // the hair, in .r
uniform sampler2D iPerson;  // the people, in .r
uniform float iFacePresence;  // 0 without a face, 1 with one, in between while it fades
uniform float iFaceWidth;  // in pixels
uniform vec3 iFaceCenter;  // x, y, tilt in radians
uniform vec4 iEyes;  // x, y of the eye on the left of the image, x, y of the other
uniform vec4 iIrises;  // x, y of each iris, in the same order
uniform float iIrisSize;  // its radius, in pixels
uniform vec4 iMouth;  // x, y, width, opening
uniform sampler2D iBorder;  // border shaders: way around (cosine, sine) and distance to the outline
uniform float iBorderWidth;  // in pixels
uniform float iBorderLength;  // of the whole outline, in pixels
uniform vec3 iResolution;
uniform float iTime;
uniform float iTimeDelta;
uniform int iFrame;
uniform vec4 iMouse;
out vec4 _output;
#line 1
"""
SHADER_FOOTER = """
void main() {
    vec4 c = vec4(0.0);
    mainImage(c, gl_FragCoord.xy);
    _output = vec4(clamp(c.rgb, 0.0, 1.0), 1.0);
}"""

_NUM = r"\s*(-?\d*\.?\d+)\s*"
_UNIFORM = re.compile(r"^[ \t]*uniform[ \t]+(float|vec3)[ \t]+(\w+)[ \t]*;[ \t]*(?://[ \t]*(.*))?$", re.M)
_COLOR = re.compile(r"^(.*?)\s*=\s*(#[0-9a-fA-F]{6})$")
_CATEGORY = re.compile(r"^[ \t]*//[ \t]*category[ \t]*:[ \t]*(\S.*?)[ \t]*$", re.M | re.I)
_ORDER = re.compile(r"^[ \t]*//[ \t]*order[ \t]*:[ \t]*(\d{1,6})[ \t]*$", re.M | re.I)
_DETAIL = re.compile(rf"^(.*?)\s*\[{_NUM},{_NUM}\]\s*(?:={_NUM})?$")


@dataclass(frozen=True)
class Control:
    name: str
    label: str
    minimum: float
    maximum: float
    default: float | str
    color: bool = False  # default and value are "#rrggbb"


@dataclass(frozen=True)
class Shader:
    file: str
    name: str
    category: str
    order: float  # position in the category: the most technical first
    controls: tuple
    code: str


def parse(file, code):
    category, order = _CATEGORY.search(code), _ORDER.search(code)
    header = _ORDER.sub("", _CATEGORY.sub("", code, count=1), count=1)
    title = re.match(r"\s*//[ \t]*(\S.*)", header)
    name = title.group(1).strip()[:32] if title else Path(file).stem.replace("_", " ").capitalize()
    controls = []
    for kind, var, comment in _UNIFORM.findall(code):
        if kind == "vec3":
            if d := _COLOR.match(comment.strip()):  # without a default color it is not a control
                controls.append(Control(var, d[1] or var, 0, 1, d[2].lower(), True))
            continue
        d = _DETAIL.match(comment.strip())
        text, a, b, p = d.groups() if d else (comment.strip(), "0", "1", None)
        a, b = float(a), float(b)
        if a >= b:
            a, b = 0.0, 1.0
        p = float(p) if p is not None else (a + b) / 2
        controls.append(Control(var, text or var, a, b, min(max(p, a), b)))
    return Shader(file, name, category[1][:32] if category else OTHER,
                  float(order[1]) if order else float("inf"), tuple(controls), code)


_loaded = {}


def read(file):
    """Read a shader, re-reading only when the file changes. None if it does not exist."""
    path = FOLDER / file
    users = border.USER_FOLDER if file.startswith(BORDER) else USER_FOLDER
    if users and not path.exists():
        path = users / Path(file).name
    try:
        stamp = path.stat().st_mtime_ns
        if file not in _loaded or _loaded[file][0] != stamp:
            _loaded[file] = stamp, parse(file, path.read_text("utf-8-sig", "replace"))
        return _loaded[file][1]
    except OSError:
        return None


def list_all():
    names = {p.name for folder in (FOLDER, USER_FOLDER) if folder for p in folder.glob("*.glsl")}
    shaders = [read(name) for name in names]
    return sorted((s for s in shaders if s), key=lambda s: (s.order, s.name.casefold()))


def list_borders():
    """Shaders of the border: the app's own and the ones in the user's folder of frames."""
    names = {p.name for folder in (FOLDER / BORDER, border.USER_FOLDER) if folder for p in folder.glob("*.glsl")}
    shaders = [read(BORDER + name) for name in names]
    return sorted((s for s in shaders if s), key=lambda s: (s.order, s.name.casefold()))


def by_category():
    """[(category, shaders)]: the known ones first, new ones by name and "Other" at the end."""
    groups = {}
    for shader in list_all():
        # the same category may be typed with different capital letters
        key = next((c for c in (*CATEGORIES, OTHER, *groups) if c.casefold() == shader.category.casefold()),
                   shader.category)
        groups.setdefault(key, []).append(shader)
    order = {c: i for i, c in enumerate(CATEGORIES)}
    return sorted(groups.items(), key=lambda g: (g[0] == OTHER, order.get(g[0], len(order)), g[0].casefold()))


def new(shader):
    return {"file": shader.file, "enabled": True,
            "values": {c.name: c.default for c in shader.controls}}


TEMPLATES = {  # starting points for the user's own effects
    "Color": '''// Category: My effects
uniform vec3 tint; // Color = #ff5fa2
uniform float strength; // Strength [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    float light = dot(c, vec3(0.299, 0.587, 0.114));
    fragColor = vec4(mix(c, light * tint * 1.6, strength), 1.0);
}
''',
    "Movement": '''// Category: My effects
uniform float strength; // Strength [0, 1] = 0.4
uniform float speed; // Speed [0, 5] = 1.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    uv.x += sin(uv.y * 20.0 + iTime * speed) * 0.03 * strength;
    fragColor = texture(iChannel0, uv);
}
''',
    "Follow the face": '''// Category: My effects
uniform vec3 tint; // Color = #ffd24a
uniform float size; // Size [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    // a glow around the face
    float far = length(fragCoord - iFaceCenter.xy) / max(iFaceWidth, 1.0);
    float ring = smoothstep(0.25, 0.0, abs(far - 0.8 - size * 0.5));
    fragColor = vec4(c + tint * ring * iFacePresence, 1.0);
}
''',
}


def is_users(file):
    return bool(USER_FOLDER) and not (FOLDER / file).exists() and (USER_FOLDER / file).exists()


def create(name, code):
    """Save a new effect in the user's folder, with this name in its first line, and return it."""
    name = name.replace("\\", "/")  # at the end of a comment, it would swallow the next line
    if (title := re.match(r"\s*//[^\n]*\n", code)) and not (_CATEGORY.match(title[0]) or _ORDER.match(title[0])):
        code = code[title.end():]
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    stem = re.sub(r"[^a-z0-9]+", "_", plain).strip("_") or "effect"
    file, n = f"{stem}.glsl", 2
    while (FOLDER / file).exists() or (USER_FOLDER / file).exists():
        file, n = f"{stem}_{n}.glsl", n + 1
    save(file, f"// {name}\n{code}")
    return read(file)


def save(file, code):
    USER_FOLDER.mkdir(parents=True, exist_ok=True)
    temporary = USER_FOLDER / f"{file}.tmp"
    temporary.write_text(code, "utf-8", newline="\n")
    temporary.replace(USER_FOLDER / file)


# Folders only organize the list: each effect keeps the name of its folder, and the effects of
# one folder are always next to each other, because the order of the list is the order of drawing.

def folder_of(effect):
    return effect.get("folder", "")


def folders(items):
    return list(dict.fromkeys(filter(None, map(folder_of, items))))


def arrange(items):
    """Bring the effects of each folder together, where its first one is."""
    first = {}
    for i, e in enumerate(items):
        first.setdefault(folder_of(e) or i, i)
    return [e for _, e in sorted(enumerate(items), key=lambda p: first[folder_of(p[1]) or p[0]])]


def put_in_folder(items, indexes, name):
    """Move effects to the end of a folder, or out of theirs when the name is empty."""
    chosen = [{**{k: v for k, v in items[i].items() if k != "folder"}, **({"folder": name} if name else {})}
              for i in indexes]
    rest = [e for i, e in enumerate(items) if i not in indexes]
    near = name or folder_of(items[indexes[0]])
    last = [i for i, e in enumerate(rest) if near and folder_of(e) == near]
    at = last[-1] + 1 if last else sum(i not in indexes for i in range(indexes[0]))
    if not last and at and at < len(rest) and folder_of(rest[at]) and folder_of(rest[at]) == folder_of(rest[at - 1]):
        at = max(i for i, e in enumerate(rest) if folder_of(e) == folder_of(rest[at])) + 1  # not inside another
    return rest[:at] + chosen + rest[at:]


def _blocks(items):
    return [list(block) for _, block in itertools.groupby(
        enumerate(items), lambda p: folder_of(p[1]) or p[0])]


def move(items, i, step, whole_folder=False):
    """The list with an effect, or its whole folder, one place up (-1) or down (1). None if it cannot move.

    Inside a folder the effect stays in it; outside, it jumps over whole folders.
    """
    blocks = _blocks(items)
    if folder_of(items[i]) and not whole_folder:
        blocks = [[pair] for block in blocks for pair in block]
        to = i + step
        if not 0 <= to < len(items) or folder_of(items[to]) != folder_of(items[i]):
            return None
    at = next(n for n, block in enumerate(blocks) if any(p[0] == i for p in block))
    if not 0 <= at + step < len(blocks):
        return None
    blocks[at], blocks[at + step] = blocks[at + step], blocks[at]
    return [e for block in blocks for _, e in block]


def place(items, indexes, at, name=None):
    """Move effects to a position of the list. The name is their new folder: "" for none, None to keep it."""
    chosen = [items[i] for i in indexes]
    if name is not None:
        chosen = [{**{k: v for k, v in e.items() if k != "folder"}, **({"folder": name} if name else {})}
                  for e in chosen]
    before, after = ([e for i, e in enumerate(items) if i not in indexes and (i < at) == first]
                     for first in (True, False))
    return arrange(before + chosen + after)


def validate(items):
    """Keep only well-formed effects, from the settings or a profile."""
    valid = []
    for e in items if isinstance(items, list) else []:
        if not isinstance(e, dict) or not isinstance(e.get("file"), str):
            continue
        if Path(e["file"]).name != e["file"] or not e["file"].endswith(".glsl"):
            continue
        values = e.get("values") if isinstance(e.get("values"), dict) else {}
        valid.append({"file": e["file"], "enabled": e.get("enabled") is not False,
                     "values": {str(k): v if isinstance(v, str) else float(v) for k, v in values.items()
                                 if type(v) in (int, float) or (type(v) is str and valid_color(v, None))}})
        if isinstance(e.get("folder"), str) and (folder := " ".join(e["folder"].split())[:24]):
            valid[-1]["folder"] = folder
    return arrange(valid)


def value(effect, control):
    v = effect["values"].get(control.name, control.default)
    if control.color:
        return valid_color(v, control.default)
    if isinstance(v, str):  # the file changed from color to number
        v = control.default
    return min(max(v, control.minimum), control.maximum)


def _summarize(error, code):
    if "mainImage" not in code:
        return tr("The mainImage function is missing.")
    lines = [l.strip() for l in str(error).splitlines() if "error" in l.lower() and "(" in l]
    text = lines[0] if lines else str(error).strip().splitlines()[-1]
    match = re.match(r"\d+\((\d+)\)\s*:\s*(.*)", text) or re.match(r"ERROR: \d+:(\d+):\s*(.*)", text)
    if match:
        text = tr("Line {line}: {error}").format(line=match.group(1), error=match.group(2))
    return text[:200]


@dataclass(frozen=True)
class Wants:
    """What is needed of an image: reading it back from the graphics card is the slowest part."""
    video: bool = False  # for the virtual webcam and the recording
    views: dict = field(default_factory=dict)  # name -> largest size, in pixels
    photo: bool = False  # in full size

    @property
    def anything(self):
        return self.video or bool(self.views) or self.photo


@dataclass
class Done:
    video: object = None  # NV12, or BGR when made by the processor
    views: dict = field(default_factory=dict)  # BGR
    photo: object = None  # BGR


class Renderer:
    """Apply the adjustments, the effects in sequence and the border. Must be created, used and closed in the same thread."""

    def __init__(self):
        self.errors = {}  # file -> message ("" applies to all)
        self.ctx = None
        self.size = None
        self.programs = {}  # file -> (attempted shader, working program, vao)
        self.history = {}  # (position, file) -> [current, previous]
        self.started = self.before = time.monotonic()
        self.frame_count = 0
        self.check_at = 0.0
        self.planes, self.video, self.view_targets = [], None, {}
        self.search_size = SEARCH_SIZE
        self.border_layer = None  # (what it was made for, texture)
        self.border_map = None  # (what it was made for, texture, length)
        self.face = FaceTracker()
        self.hair = HairTracker()
        self.person = PersonFinder()
        self.face_lock = threading.Lock()

    def prepare(self):
        """Open the graphics card before the first use, which can be slow."""
        try:
            self._open()
        except Exception as e:
            self._give_up(e)

    def _give_up(self, error):
        self.close()
        self.errors = {"": tr("The graphics card rejected the effects: {error}").format(error=error)[:200]}

    def _uses(self, file, *names):
        prog = self.programs.get(file, (None, None))[1]
        return bool(prog) and any(name in prog for name in names)

    def _uses_face(self, file):
        return self._uses(file, "iFace", "iFaceMap", "iHair", *NO_FACE)

    def look_for_face(self, picture, items):
        """find_face() for a Picture. The processor only makes the image if an effect needs it."""
        if not any(self._uses_face(e["file"]) or self._uses(e["file"], "iPerson") for e in items if e["enabled"]):
            return None, {}
        return self.find_face(picture.bgr(self.search_size), items, picture.size)

    def find_face(self, img, items, size=None):
        """(mask, shader values) for drawing. May run in another thread, ahead of the frame being drawn.

        size: of the image that will be drawn, if this one is a smaller copy."""
        size = size or img.shape[1::-1]
        active = [e["file"] for e in items if e["enabled"]]
        files = [f for f in active if self._uses_face(f)]
        person = {}
        if any(self._uses(f, "iPerson") for f in active):
            with self.face_lock:
                person = {"person edges": self.person.find(img, size)}
        if not files:
            return None, person
        with self.face_lock:
            mask, values = self.face.find(img, any("iFace" in self.programs[f][1] for f in files), size)
            if values and any("iHair" in self.programs[f][1] for f in files):
                hair = self.hair.find(img, self.face.points, mask_size(*size))
                if hair is not None:
                    values["hair"] = cv2.convertScaleAbs(hair, alpha=values["iFacePresence"])
            return mask, {**values, **person}

    def apply(self, img, items, face=None):
        """Only the effects, on a BGR image."""
        active_effects = [(i, e) for i, e in enumerate(items) if e["enabled"]]
        if not active_effects or (self.ctx is None and "" in self.errors):
            return img
        try:
            return self._render(img, active_effects, face, None, None, Wants(photo=True)).photo
        except Exception as e:
            self._give_up(e)
            return img

    def draw(self, picture, cfg, face, painter, wants):
        """Adjustments, effects and border, all in a single trip to the graphics card."""
        if not wants.anything:
            return Done()
        if self.ctx or "" not in self.errors:
            try:
                active_effects = [(i, e) for i, e in enumerate(cfg["effects"]) if e["enabled"]]
                return self._render(picture, active_effects, face, cfg, painter, wants)
            except Exception as e:
                self._give_up(e)
        img = painter.apply(picture.bgr(), cfg)  # without effects, but the camera goes on
        return Done(img, dict.fromkeys(wants.views, img), img)

    def _draw_border(self, source, turn, cfg, painter, check, now):
        """Paint the border over the image, and animate it. Returns the final texture."""
        width, height = self.size
        key = painter.update(width, height, cfg)
        if not self.border_layer or self.border_layer[0] != key:
            if not self.border_layer:
                texture = self.ctx.texture(self.size, 4)
                texture.repeat_x = texture.repeat_y = False
            else:
                texture = self.border_layer[1]
            texture.write(np.ascontiguousarray(painter.layer(cfg)[::-1]))
            self.border_layer = key, texture
        source.use(0)
        self.border_layer[1].use(6)
        self.swap[turn][1].use()
        self.layer_vao.render(moderngl.TRIANGLES, 3)
        prog, vao = self._program(BORDER + cfg["border_effect"], check) if cfg["border_effect"] else (None, None)
        if not prog:
            return self.swap[turn][0]
        key = width, height, border.shape_of(cfg), cfg["border_radius"]
        if not self.border_map or self.border_map[0] != key:
            values, length = border.around(width, height, cfg)
            if self.border_map:
                self.border_map[1].release()
            texture = self.ctx.texture(values.shape[1::-1], 4, values[::-1].astype(np.float16).tobytes(), dtype="f2")
            texture.repeat_x = texture.repeat_y = False
            self.border_map = key, texture, length
        effect, shader = {"values": cfg["border_values"]}, self.programs[BORDER + cfg["border_effect"]][0]
        values = {c.name: value(effect, c) for c in shader.controls} if shader else {}
        values.update({"iResolution": (width, height, 1.0), "iTime": now - self.started, "iChannel0": 0, "iBorder": 6,
                       "iBorderWidth": cfg["border_thickness"] * min(width, height) / 1080,
                       "iBorderLength": self.border_map[2]})
        for name, v in values.items():
            if name in prog:
                prog[name].value = tuple(n / 255 for n in rgb(v)) if isinstance(v, str) else v
        self.swap[turn][0].use(0)
        self.border_map[1].use(6)
        self.swap[1 - turn][1].use()
        vao.render(moderngl.TRIANGLES, 3)
        return self.swap[1 - turn][0]

    def _read(self, texture):
        texture.use(0)
        self.final[1].use()
        self.vao_copia.render(moderngl.TRIANGLES, 3)
        self.final[1].read_into(self.buffer, components=4, alignment=1)
        return cv2.cvtColor(self.buffer, cv2.COLOR_BGRA2BGR)

    def _read_video(self, texture):
        width, height = self.size
        if not self.video:
            t = self.ctx.texture((width, height * 3 // 2), 1)
            self.video = t, self.ctx.framebuffer([t])
        texture.use(0)
        self.video[1].use()
        self.nv12_program["size"].value = self.size
        self.nv12_vao.render(moderngl.TRIANGLES, 3)
        img = np.empty((height * 3 // 2, width), np.uint8)  # others keep it: never the same one
        self.video[1].read_into(img, components=1, alignment=1)
        return img

    def _read_view(self, texture, name, room):
        width, height = self.size
        scale = min(room[0] / width, room[1] / height, 1.0)
        if scale == 1.0:
            return None  # the whole image
        size = max(round(width * scale), 1), max(round(height * scale), 1)
        if name not in self.view_targets or self.view_targets[name][0].size != size:
            self._release_view(name)
            t = self.ctx.texture(size, 4)
            self.view_targets[name] = t, self.ctx.framebuffer([t]), np.empty((size[1], size[0], 4), np.uint8)
        _, target, buffer = self.view_targets[name]
        texture.use(0)
        target.use()
        self.view_program["pixel"].value = 1 / size[0], 1 / size[1]
        self.view_program["taps"].value = min(math.ceil(1 / scale / 1.5), 4)
        self.view_vao.render(moderngl.TRIANGLES, 3)
        target.read_into(buffer, components=4, alignment=1)
        return cv2.cvtColor(buffer, cv2.COLOR_BGRA2BGR)

    def _release_view(self, name):
        for part in self.view_targets.pop(name, ())[1::-1]:
            part.release()

    def _finish(self, texture, wants):
        done = Done(self._read_video(texture) if wants.video else None)
        for name, room in wants.views.items():
            done.views[name] = self._read_view(texture, name, room)
        for name in set(self.view_targets) - set(wants.views):
            self._release_view(name)
        if wants.photo or any(img is None for img in done.views.values()):
            img = self._read(texture)
            done.photo = img if wants.photo else None
            done.views = {name: img if view is None else view for name, view in done.views.items()}
        return done

    def _start(self, source):
        """Put the image in the first texture: a Picture, or a finished BGR image."""
        planes = None if isinstance(source, np.ndarray) else source.planes()
        if planes is None:
            self.input_texture.write(source if isinstance(source, np.ndarray) else source.bgr())
            self.input_texture.use(0)
            self.swap[0][1].use()
            self.vao_copia.render(moderngl.TRIANGLES, 3)
            return
        sizes = [p.shape[1::-1] for p in planes]
        if not self.planes or [t.size for t in self.planes] != sizes:
            for t in self.planes:
                t.release()
            self.planes = [self.ctx.texture(size, n, alignment=1) for size, n in zip(sizes, (1, 2))]
            for t in self.planes:
                t.repeat_x = t.repeat_y = False
        for unit, (t, p) in enumerate(zip(self.planes, planes)):
            t.write(p)
            t.use(unit)
        table, saturation = source.adjustment
        if self.curve_of is not table:
            self.curve.write(np.ascontiguousarray(table[..., ::-1]))
            self.curve_of = table
        self.curve.use(2)
        prog = self.start_program
        matrix, shift = source.matrix()
        corner, across, down = source.place()
        pixel_across, pixel_down = across / self.size[0], down / self.size[1]
        frame = np.array(sizes[0])
        values = {"to_rgb": matrix.T.ravel(), "saturation": saturation[::-1, ::-1].T.ravel(), "shift": shift,
                  "corner": corner, "across": across, "down": down,
                  "pixel_across": pixel_across, "pixel_down": pixel_down}
        for name, v in values.items():
            prog[name].value = tuple(map(float, v))
        prog["smaller"].value = bool(np.abs((np.abs(pixel_across) + np.abs(pixel_down)) * frame).max() > 1.05)
        self.swap[0][1].use()
        self.start_vao.render(moderngl.TRIANGLES, 3)

    def _open(self):
        self.ctx = None
        if sys.platform != "win32":
            try:  # works on Wayland and X11
                self.ctx = moderngl.create_context(standalone=True, require=330, backend="egl")
            except Exception:
                pass  # try the usual way
        self.ctx = self.ctx or moderngl.create_context(standalone=True, require=330)
        self.copy_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=COPY_SHADER)
        self.vao_copia = self.ctx.vertex_array(self.copy_program, [])
        self.person_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=PERSON_SHADER)
        self.person_program["edges"].value = 1
        self.start_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=START_SHADER)
        for unit, name in enumerate(("light", "colors", "curve")):
            self.start_program[name].value = unit
        self.start_vao = self.ctx.vertex_array(self.start_program, [])
        self.nv12_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=NV12_SHADER)
        self.nv12_vao = self.ctx.vertex_array(self.nv12_program, [])
        self.view_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=VIEW_SHADER)
        self.view_vao = self.ctx.vertex_array(self.view_program, [])
        self.curve = self.ctx.texture((256, 1), 3, alignment=1)
        self.curve.repeat_x = self.curve.repeat_y = False
        self.curve_of = None
        self.layer_program = self.ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=LAYER_SHADER)
        self.layer_program["layer"].value = 6
        self.layer_vao = self.ctx.vertex_array(self.layer_program, [])
        self.person_vao = self.ctx.vertex_array(self.person_program, [])

    def _texture(self, bits="f2"):
        t = self.ctx.texture(self.size, 4, dtype=bits)
        t.repeat_x = t.repeat_y = False
        f = self.ctx.framebuffer([t])
        f.clear()
        return t, f

    def _resize(self, size):
        self._release_textures()
        self.size = size
        self.input_texture = self.ctx.texture(size, 3, alignment=1)
        self.input_texture.repeat_x = self.input_texture.repeat_y = False
        self.face_texture = self.ctx.texture(mask_size(*size), 4, alignment=1)
        self.face_texture.repeat_x = self.face_texture.repeat_y = False
        self.face_texture.write(bytes(self.face_texture.width * self.face_texture.height * 4))
        self.face_drawn = False
        self.hair_texture = self.ctx.texture(self.face_texture.size, 1, alignment=1)
        self.hair_texture.repeat_x = self.hair_texture.repeat_y = False
        self.person_mask = None  # only created if an effect uses it
        self.face_map = None  # only created if an effect uses it
        self.swap = [self._texture(), self._texture()]
        self.final = self._texture("f1")
        self.buffer = np.empty((size[1], size[0], 4), np.uint8)

    def _release_textures(self):
        if self.size:
            for t, f in (*self.swap, self.final, *(p for h in self.history.values() for p in h)):
                f.release()
                t.release()
            self.input_texture.release()
            for part in self.video or ():
                part.release()
            self.face_texture.release()
            self.hair_texture.release()
            if self.border_layer:
                self.border_layer[1].release()
            for part in self.person_mask or ():
                part.release()
            if self.face_map:
                for part in self.face_map:
                    part.release()
        self.history, self.size, self.border_layer, self.video = {}, None, None, None

    def _program(self, file, check):
        """Compile when the file changes. On error, keep using the last good version."""
        current = self.programs.get(file)
        if current and not check:
            return current[1], current[2]
        shader = read(file)
        if current and shader is current[0]:
            return current[1], current[2]
        prog, vao = (current[1], current[2]) if current else (None, None)
        errors = dict(self.errors)
        if shader is None:
            errors[file] = tr("The file is no longer in the shaders folder.")
        else:
            code = re.sub(r"^[ \t]*#version.*$", "", shader.code, flags=re.M)
            try:
                new_program = self.ctx.program(
                    vertex_shader=VERTEX_SHADER, fragment_shader=SHADER_HEADER + code + SHADER_FOOTER)
                new_vao = self.ctx.vertex_array(new_program, [])
                if prog:
                    vao.release()
                    prog.release()
                prog, vao = new_program, new_vao
                errors.pop(file, None)
            except moderngl.Error as e:
                errors[file] = _summarize(e, code)
        self.errors = errors  # replaced as a whole: the interface reads it from another thread
        self.programs[file] = shader, prog, vao
        return prog, vao

    def _draw_map(self, vertices):
        """Draw where each pixel is on the flat face, so effects can paint on the skin."""
        if not self.face_map:
            texture, depth = self.ctx.texture(self.size, 4, dtype="f2"), self.ctx.depth_renderbuffer(self.size)
            texture.filter = moderngl.NEAREST, moderngl.NEAREST
            target = self.ctx.framebuffer([texture], depth)
            flat, triangles = flat_mesh()
            program = self.ctx.program(vertex_shader=MESH_VERTEX_SHADER, fragment_shader=MESH_SHADER)
            moving = self.ctx.buffer(reserve=len(flat) * 12, dynamic=True)
            still, order = self.ctx.buffer(flat.tobytes()), self.ctx.buffer(triangles.tobytes())
            mesh = self.ctx.vertex_array(
                program, [(moving, "3f", "position"), (still, "2f", "flat_position")], order)
            self.face_map = mesh, target, texture, depth, moving, still, order, program
        mesh, target, texture, _, moving, *_ = self.face_map
        target.use()
        target.clear()
        if vertices is not None:
            moving.write(vertices.tobytes())
            self.ctx.enable(moderngl.DEPTH_TEST)
            mesh.render(moderngl.TRIANGLES)
            self.ctx.disable(moderngl.DEPTH_TEST)
        texture.use(3)

    def _use_mask(self, mask):
        """Send the face mask of this frame to the graphics card."""
        if mask is not None:
            self.face_texture.write(np.ascontiguousarray(mask[::-1]))  # effects see Y pointing up
        elif self.face_drawn:
            self.face_texture.write(bytes(self.face_texture.width * self.face_texture.height * 4))
        self.face_drawn = mask is not None
        self.face_texture.use(2)

    def _draw_person(self, edges):
        """Draw the mask of the people of this frame. Without it nobody is marked, so the background never leaks."""
        if not self.person_mask:
            texture = self.ctx.texture(self.size, 1)
            values = self.ctx.texture(edge_size(*self.size), 2, dtype="f4")
            for t in (texture, values):
                t.repeat_x = t.repeat_y = False
            self.person_mask = self.ctx.framebuffer([texture]), texture, values
        target, texture, values = self.person_mask
        target.use()
        target.clear()
        if edges is not None:
            values.write(edges)
            values.use(1)
            self.person_vao.render(moderngl.TRIANGLES, 3)
        texture.use(5)

    def _render(self, source, active_effects, face, cfg, painter, wants):
        if self.ctx is None:
            self._open()
        plain = isinstance(source, np.ndarray)
        width, height = source.shape[1::-1] if plain else source.size
        if self.size != (width, height):
            self._resize((width, height))
        now = time.monotonic()
        check = now >= self.check_at
        if check:
            self.check_at = now + 0.5
        default = {"iResolution": (width, height, 1.0), "iTime": now - self.started,
                  "iTimeDelta": now - self.before, "iFrame": self.frame_count,
                  "iChannel0": 0, "iPrevious": 1, "iFace": 2, "iFaceMap": 3, "iHair": 4, "iPerson": 5, **NO_FACE}
        self.before = now
        self.frame_count += 1

        programs = [self._program(effect["file"], check) for _, effect in active_effects]
        face_files = [effect["file"] for _, effect in active_effects
                      if self._uses_face(effect["file"])]
        person_files = [effect["file"] for _, effect in active_effects if self._uses(effect["file"], "iPerson")]
        if (person_files or face_files) and not face:
            items = [e for _, e in active_effects]
            face = self.find_face(source, items) if plain else self.look_for_face(source, items)
        if person_files:
            if error := self.person.error:
                message = tr("Finding people is not available: {error}").format(error=error)[:200]
                self.errors = {**self.errors, **dict.fromkeys(person_files, message)}
        if face_files:
            self._use_mask(face[0])
            default.update(face[1])
            if any("iFaceMap" in self.programs[file][1] for file in face_files):
                self._draw_map(default.get("mesh"))
            if any("iHair" in self.programs[file][1] for file in face_files):
                hair = default.get("hair")
                size = self.hair_texture.width * self.hair_texture.height
                self.hair_texture.write(bytes(size) if hair is None else np.ascontiguousarray(hair[::-1]))
                self.hair_texture.use(4)
            if error := self.face.error or self.hair.error:
                message = tr("Face detection is not available: {error}").format(error=error)[:200]
                self.errors = {**self.errors, **dict.fromkeys(face_files, message)}

        self._start(source)
        source, turn = self.swap[0][0], 1
        if person_files:
            source.use(0)
            self._draw_person(face[1].get("person edges"))
        if face_files:  # _start() uses the same units
            self.face_texture.use(2)
        used = set()
        for (position, effect), (prog, vao) in zip(active_effects, programs):
            if not prog:
                continue
            shader = self.programs[effect["file"]][0]
            values = dict(effect["values"])
            if shader:
                values = {c.name: value(effect, c) for c in shader.controls}
            for name, v in {**values, **default}.items():
                if name in prog:
                    prog[name].value = tuple(n / 255 for n in rgb(v)) if isinstance(v, str) else v
            source.use(0)
            if "iPrevious" in prog:
                key = position, effect["file"]
                used.add(key)
                if key not in self.history:
                    self.history[key] = [self._texture(), self._texture()]
                pair = self.history[key]
                pair.reverse()
                pair[1][0].use(1)
                target = pair[0]
            else:
                target = self.swap[turn]
                turn = 1 - turn
            target[1].use()
            vao.render(moderngl.TRIANGLES, 3)
            source = target[0]
        for key in set(self.history) - used:
            for t, f in self.history.pop(key):
                f.release()
                t.release()

        if cfg and cfg["border"] != "none":
            source = self._draw_border(source, turn, cfg, painter, check, now)
        return self._finish(source, wants)

    def close(self):
        with self.face_lock:
            self.face.close()
            self.hair.close()
            self.person.close()
        if self.ctx:
            try:
                self._release_textures()
                self.ctx.release()
            except Exception:
                pass
        self.ctx = self.size = self.border_layer = self.border_map = self.video = None
        self.planes, self.view_targets = [], {}
        self.programs, self.history = {}, {}
