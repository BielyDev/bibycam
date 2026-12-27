# BiByCam

Use an Android phone's camera as a webcam on Windows, over USB or Wi-Fi, with no watermark and with live image adjustments. Interface built with PySide6.

## Features

- Detects the phone's cameras and only offers what each one supports, up to 4K
- Switch camera, quality, fps and rotation
- Brightness, gamma, contrast, saturation and temperature in real time
- The camera's own zoom, up to about 4×
- Mirroring and flashlight
- GLSL effects on the graphics card: noise reduction, sharpen, bloom, vignette, Color Ramp and more
- Zoom, flashlight, rotation and adjustments change live; camera, quality and fps reopen the camera while keeping the last image
- Output through the OBS Virtual Camera, for Discord, Zoom, etc.
- Clean window to capture in OBS
- Profiles: two built in (Live and Natural) plus your own, with camera, quality, fps, rotation, zoom, image, border and effects, saved automatically
- Photos and videos with the effects included, saved in the BiByCam folders inside Pictures and Videos (the videos have no sound)
- Themes (Apricot, Dark, Light and BiByTuber) and languages (English, Português and Español)
- Collapsible sections, and the last state is saved automatically

## Requirements

- Windows 10 or 11
- Phone with Android 12 or newer and **USB debugging** turned on
- [Python 3.12+](https://www.python.org/downloads/) with the `py` launcher
- [scrcpy](https://github.com/Genymobile/scrcpy), installed with Scoop or with its folder in the `PATH`
- [OBS Studio](https://obsproject.com/), which provides the virtual webcam

## How to use

1. Connect the phone over USB and accept the debugging prompt.
2. Open `BiByCam.bat`. The first time, or when `requirements.txt` changes, it prepares the environment in `%USERPROFILE%\.bibycam`.
3. In your video app, choose **OBS Virtual Camera**.

For streaming, click **Open a clean window for OBS** and add a **Window Capture** in OBS. The window cannot be minimized.

## Wi-Fi connection (experimental)

1. Connect the phone with the cable, with the PC on the same Wi-Fi network.
2. Click **Wi-Fi**, then **Set up over the USB cable**. When the image appears, you can unplug the cable.

This lasts until the phone restarts. Only use it on networks you trust: while active, the phone accepts debugging requests over the network. The Wi-Fi quality can be changed in the settings.

## Profiles and border

Everything you change is saved automatically to the selected profile. The **+** creates a profile from the current image. In the three-dot menu, built-in profiles have **Reset profile**, and yours have **Rename** and **Delete**.

The border can be straight, rounded or a circle. For a transparent background in OBS, pick a strong green background and use the Chroma Key filter.

## Adding a language

Copy a file from the `languages` folder, change the `language` name and translate the right-hand texts, keeping the parts in braces such as `{name}`. The new language appears in the settings.

## Creating an effect

Save a `.glsl` file in the `BiByCam/Effects` folder inside Documents (**+** > **Open my effects folder**) and add it with the **+** in **EFFECTS**. The format is the same as Shadertoy:

```glsl
// Name shown in the panel
// Category: Colors
uniform float strength; // Strength [0, 1] = 0.5

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec3 c = texture(iChannel0, uv).rgb;
    fragColor = vec4(mix(c, 1.0 - c, strength), 1.0);
}
```

- `// Category:` picks the group in the **+** menu. The app uses Enhance, Colors, Light and Lens, Face, Retro, Fun and Funny Face, from the most technical to the silliest, but any other name creates a new group. Without this line, the effect goes to Other.
- `// Order:` is the position in the group, also from the most technical to the silliest. The existing effects use 10, 20, 30..., so there is room in between. Without this line, the effect goes to the end.
- Each `uniform float` becomes a control. The comment sets its name, minimum, maximum and default value.
- `uniform vec3 tint; // Color = #ff8800` becomes a color picker.
- `iChannel0` is the camera image, with the previous effects in the list already applied.
- `iPrevious` is this effect's result on the previous frame.
- `iFace` has the areas of the face: skin in `.r`, lips in `.g`, inside of the mouth in `.b` and eyes in `.a`, from 0 to 1. The face is only looked for when an active effect uses these values, and everything runs on your computer.
- For effects that follow the face, with positions in pixels like `fragCoord`: `iFacePresence` (0 without a face, 1 with one), `iFaceWidth`, `iFaceCenter` (x, y, tilt), `iEyes` (x, y of each eye) and `iMouth` (x, y, width, opening). `iFaceMap` sticks a drawing to the skin, even when the head turns: in `texelFetch(iFaceMap, ivec2(fragCoord), 0)`, `.xy` is the position on the face opened flat (0 to 1, with the nose near 0.5, 0.45) and `.z` is 1 on the face. They refer to the camera image, so effects that move the image, such as Caricature and Mirror, work best at the end of the list.
- `iResolution`, `iTime`, `iTimeDelta`, `iFrame` and `iMouse` (always zero) are also available.
- The image updates when you save the file. If there is an error, it appears in the panel and the last good version keeps running.
- Shadertoy shaders with several passes (Buffer A, B...) or other textures do not work.

## Common problems

| Message | What to do |
|---|---|
| The camera is in use | Close scrcpy, DroidCam or Phone Link |
| Virtual camera busy | Stop the virtual camera in OBS |
| Connect the phone with the USB cable | Check the cable and USB debugging |

## Limitations

- The app has only been tested on a Galaxy A54. It should adapt to other phones by itself, but there may be differences.
- Some manufacturers do not make every camera, resolution or fps available to other apps.
- If a camera or quality is missing, use **Detect the cameras again** in the settings.

## Code

- `bibycam.py`: interface
- `capture.py`: phone connection, decoding, image adjustments and virtual webcam
- `device.py`: detection of each phone's cameras
- `effects.py`: reads and runs the shaders
- `face.py`: finds the face for the face effects, with the model in `models/`
- `border.py`: image shape and frame
- `obs_webcam.py`: sends images to the OBS Virtual Camera
- `recorder.py`: photos and video recording
- `theme.py`: colors and styles of each theme
- `i18n.py`: interface languages
- `legacy.py`: converts settings from older versions

## License

[GPL v3](LICENSE) or later, without any warranty. The components used and their licenses are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Capturing on the phone uses the [scrcpy](https://github.com/Genymobile/scrcpy) server, which is not included in this repository. This project is not affiliated with scrcpy or OBS Studio.
