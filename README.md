<div align="center">

<img src="images/BiByCam.png" alt="BiByCam" width="128">

# BiByCam

**Your Android phone, or any camera, as a webcam on Windows and Linux.**<br>
No watermark, up to 4K, with live adjustments, effects and borders.

[![Latest release](https://img.shields.io/github/v/release/BielyDev/bibycam?label=release&color=FFA578)](https://github.com/BielyDev/bibycam/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/BielyDev/bibycam/total?color=FFA578)](https://github.com/BielyDev/bibycam/releases)
[![License: GPL v3](https://img.shields.io/badge/license-GPL%20v3-371B25)](LICENSE)
![Windows and Linux](https://img.shields.io/badge/Windows%20%7C%20Linux-371B25)

[**Download on itch.io**](https://bielydev.itch.io/bibycam) · [**Download on GitHub**](https://github.com/BielyDev/bibycam/releases/latest) · [Report a problem](https://github.com/BielyDev/bibycam/issues)

</div>

---

## Download

| System | File | How to open |
|---|---|---|
| **Windows 10 or 11** | `BiByCam-Windows.zip` | Extract the whole folder and open `BiByCam.exe` |
| **Linux** (x86_64) | `BiByCam-x86_64.AppImage` | Allow it to run and open it: nothing else to install |

Get them on [itch.io](https://bielydev.itch.io/bibycam) or in the [releases](https://github.com/BielyDev/bibycam/releases). The phone needs **Android 12 or newer** with **USB debugging** turned on, or just an updated browser, for the connection through the browser.

## Features

**Camera**
- Detects the phone's cameras and only offers what each one supports, up to 4K
- Connect by USB cable, Wi-Fi, or the phone's browser by scanning a code, with nothing to install on the phone
- Cameras connected to the computer too: webcams, capture cards and virtual cameras of other programs
- Switch camera, quality, fps and rotation; the camera's own zoom, up to about 4×; mirroring and flashlight
- Zoom, flashlight, rotation and adjustments change live; camera, quality and fps reopen the camera while keeping the last image

**Image and effects**
- Brightness, gamma, contrast, saturation and temperature in real time
- GLSL effects on the graphics card: noise reduction, sharpen, bloom, vignette, Color Ramp and more
- Background removal: a solid color, for Chroma Key, or blur
- Face effects: makeup, eye and hair color, lighting, outline, anime blush and a privacy mask for the eyes or the whole face
- Your own effects, written inside the app with the result on the camera, and folders to organize the list

**Border and crop**
- Straight, rounded, circle or custom border: heart, star, hexagon and other shapes, two colors, neon glow and your own frame image
- Animated border: a running light, a pulse or a rainbow, around any shape
- Crop over the camera image: square, vertical or any area you choose, with the border around the crop

**Streaming and calls**
- Virtual webcam for Discord, Zoom and other apps
- Clean window, with only the image, to capture in streaming programs
- Photos and videos with the effects included, saved in the BiByCam folders inside Pictures and Videos (the videos have no sound)

**Comfort**
- Profiles: two built in (Live and Natural) plus your own, with camera, quality, fps, rotation, zoom, image, border and effects, saved automatically
- Keyboard shortcuts for the camera, photos, recording and more
- Undo and redo (Ctrl+Z and Ctrl+Y) for the image, effects, border, crop and profile changes
- Themes (Apricot, Dark, Light and BiByTuber) and languages (English, Português, Español, Français, Deutsch, Italiano, Русский, 日本語, 한국어 and 简体中文)
- Image, effects and border in separate tabs, and the last state is saved automatically

## Getting started

### Windows

1. Download `BiByCam-Windows.zip`, extract the whole folder and open `BiByCam.exe`. It already includes everything needed to use the phone's camera.
2. Connect the phone over USB and accept the debugging prompt. For another way to connect, click the button at the top, next to the list of cameras.

Windows may show a "Windows protected your PC" notice, because the `.exe` has no paid digital signature. To open it anyway, choose **More info** and **Run anyway**.

Settings and profiles are kept in `%APPDATA%\BiByCam`, so you can update the app by replacing its folder.

### Linux (experimental)

It was used with a real phone on Zorin OS 18, over the USB cable and Wi-Fi. In automatic tests, the AppImage opens on Ubuntu, Debian, Fedora and Arch, and the virtual webcam works on Ubuntu. If something does not work, please open an issue.

You need a 64-bit PC (x86_64) with Ubuntu 22.04, Debian 12, Fedora 36 or newer, or another system of the same age.

1. Download `BiByCam-x86_64.AppImage`.
2. Allow it to run: right-click it, open **Properties** and turn on **Allow executing file as program**, or run `chmod +x BiByCam-x86_64.AppImage`.
3. Open it. It already includes Python, the libraries and `adb`: nothing else needs to be installed.

To have it in the menu of apps, use [Gear Lever](https://flathub.org/apps/it.mijorus.gearlever) or AppImageLauncher. Settings and profiles are kept in `~/.config/BiByCam`.

If the system blocks access to the phone on the cable, set the phone's USB mode to **File transfer**, or install the Android udev rules: `android-sdk-platform-tools-common` on Ubuntu and Debian, `android-tools` on Fedora, `android-udev` on Arch. The connection through the browser needs none of this.

#### Virtual webcam

To appear as a webcam in Discord, Zoom and other apps, install `v4l2loopback` (`v4l2loopback-dkms` on Ubuntu, Debian and Arch, with the headers of your kernel on Arch; RPM Fusion on Fedora), create the virtual webcam, and then choose **BiByCam** in the app:

```
sudo modprobe v4l2loopback exclusive_caps=1 card_label=BiByCam
```

This lasts until the computer restarts. To have it always:

```
echo v4l2loopback | sudo tee /etc/modules-load.d/bibycam.conf
echo "options v4l2loopback exclusive_caps=1 card_label=BiByCam" | sudo tee /etc/modprobe.d/bibycam.conf
```

With Secure Boot on, the system may ask you to sign the module before loading it.

<details>
<summary><b>From the source code, on Linux</b></summary>

`BiByCam-Linux.tar.gz` has only the source code: `BiByCam.sh` downloads the libraries to `~/.local/share/bibycam` the first time. It needs Python 3.12 or newer and these packages:

| System | Command |
|---|---|
| Ubuntu, Debian and Mint | `sudo apt install python3-venv adb libegl1 libgl1 libxcb-cursor0 libxcb-icccm4 libxcb-keysyms1 libxcb-shape0 libxkbcommon-x11-0` |
| Fedora | `sudo dnf install android-tools libglvnd-egl libglvnd-glx xcb-util-cursor xcb-util-wm xcb-util-keysyms libxkbcommon-x11` |
| Arch and Manjaro | `sudo pacman -S python android-tools android-udev libglvnd xcb-util-cursor xcb-util-wm xcb-util-keysyms libxkbcommon-x11` |

</details>

## Ways to connect

| | What you need | Good for |
|---|---|---|
| **USB cable** | USB debugging on the phone | The best quality and the lowest delay |
| **Wi-Fi** | The cable once, to set it up | Moving around without a cable |
| **Browser** (experimental) | An updated browser, on the same network | No USB debugging, nothing to install |
| **Camera of the PC** | A camera connected to the computer | Using the effects without a phone |

The cable and Wi-Fi need Android 12 or newer. The browser was tested on Android; it may work on an iPhone, but nobody has tested it yet.

### Wi-Fi connection (experimental)

1. Connect the phone with the cable, with the PC on the same Wi-Fi network.
2. Choose **Wi-Fi** in the button at the top, then **Set up over the USB cable**. When the image appears, you can unplug the cable.

This lasts until the phone restarts. Only use it on networks you trust: while active, the phone accepts debugging requests over the network. The Wi-Fi quality can be changed in the settings.

### Connection through the browser (experimental)

1. With the phone and the computer on the same network, choose **Browser** in the button at the top and turn on the camera.
2. If Windows asks about the firewall, allow BiByCam in the type of network you use. If you are not sure, allow both private and public networks. On Linux with a firewall, allow the TCP port 48765.
3. Scan the code with the phone and open the address.
4. The browser warns that the connection is not private, because the certificate was made by your own computer. Check that the address is the one shown in BiByCam, and choose to continue.
5. Tap **Start the camera** and allow the camera. Keep the page open and the screen on.

The video goes encrypted, straight to your computer, without passing through the internet. The address changes every time BiByCam opens, and the page only exists while this connection is in use. The flashlight works if the browser allows it, and the zoom is made by the app. The quality of the video is the Wi-Fi one, in the settings.

If the phone cannot open the page, check the firewall, and whether the network isolates the devices, as guest networks usually do.

### Using a camera of the computer

Choose **Camera of the PC** in the button at the top, and then the camera. No phone is needed. The first time, some cameras take a few seconds to tell which qualities they support; if you change something in the camera, use **Detect the cameras again** in the settings.

The zoom is made by the app, and there is no flashlight. Profiles keep the camera, quality, fps and zoom of the phone, so changing the profile does not change the camera of the computer. On Windows, OBS Virtual Camera is not listed, because it is where BiByCam sends its image. On Linux, your user may need to be in the `video` group, and the virtual devices of v4l2loopback are not listed.

## Using the image in other apps

- **OBS Studio:** click **Open a clean window for OBS** and add a **Window Capture** in OBS. The window cannot be minimized.
- **Discord, Zoom and others, on Windows:** BiByCam sends the image to the virtual webcam that comes with [OBS Studio](https://obsproject.com/). With OBS installed, choose **OBS Virtual Camera** in the app; OBS does not need to be open. Without it, everything else keeps working.
- **Discord, Zoom and others, on Linux:** create the [virtual webcam](#virtual-webcam) and choose **BiByCam** in the app.

## Guide

### Profiles and border

Everything you change is saved automatically to the selected profile. The **+** creates a profile from the current image. In the three-dot menu, built-in profiles have **Reset profile**, and yours have **Rename** and **Delete**.

The border can be straight, rounded, a circle or **Custom**. The custom one has other shapes, two colors, a neon glow and a frame image: a PNG or WebP with a transparent part, where the camera shows. It is stretched to the size of the camera image, and a copy is kept in the `BiByCam/Borders` folder inside Documents. For a transparent background in OBS, pick a strong green background and use the Chroma Key filter.

**Animation** makes a light run around the border, or makes the border pulse or turn into a rainbow, in any of the shapes. It is a shader: to add your own, save a `.glsl` file in the `BiByCam/Borders` folder. The format is the one in [Creating an effect](#creating-an-effect), with these values: `iBorderWidth` and `iBorderLength` (of the whole outline), in pixels, and `iBorder`, where `atan(b.y, b.x)` is the way around the outline, clockwise from the top, and `b.z` is the distance to it in pixels, negative inside. The files in `shaders/border/` are examples. The values of the face, hair and people, and `iPrevious`, are not available there.

### Crop

The buttons over the camera image choose the crop: **Whole**, **1:1**, **9:16** or **Custom crop**. In **Custom crop**, drag the sides and corners of the rectangle, or its middle to move it, and click **Done**. While you adjust, the virtual webcam goes on with the last crop. The effects and the border use only the cropped image, and each profile keeps its own crop.

### Keyboard shortcuts

Choose them in **Settings** > **Shortcuts**: turn the camera on or off, virtual camera, photo, recording, mirror, next crop and next profile. No shortcut comes turned on. They can be F1 to F24 alone, or a combination with Ctrl or Alt, such as Alt+G. On Windows either Alt key works, except where the right one writes a character.

On Windows they work with any program in front, and while BiByCam is open no other program receives those keys. On Linux they only work while the BiByCam window is in front.

### Performance

The adjustments, effects and border are made by the graphics card, and BiByCam only makes the images that are being used: with the window minimized, there is no preview to make. Face, hair and background effects are the heaviest, because they need the processor.

In **Settings** > **General** > **Performance**:

- **Hair effects**: how often the hair is looked for. **Economical** uses less of the processor, and **Best** follows fast movement.
- **Automatic light mode**: when the computer is overloaded, lowers the detail of the face search and then the fps, instead of stuttering, and goes back when there is room. It comes turned off.

### Folders of effects

In **EFFECTS**, **+** > **New folder** groups effects of the list. A folder can be closed, moved, renamed and turned on or off as a whole. Drag an effect by its name to change its order, or to put it in a folder or take it out; folders can be dragged too. The three-dot menu does the same. Effects are drawn from top to bottom, so moving one to a folder may change the result.

### Removing the background

**Remove Background**, in the Enhance group, keeps the people and covers the rest with a color. Lower **Color over the background** to see the background blurred instead. The virtual webcam cannot send transparency: for a transparent background in OBS, keep the green and add the Chroma Key filter. Things you hold may be removed too, and parts of the background may show for a moment, so do not rely on it to hide something private.

Leave it after the effects that adjust the image and before the ones that move it, such as Mirror.

### Privacy mask

**Privacy Mask**, in the Face group, hides the eyes or the whole face with pixels, blur or a solid color. While no face is found, it covers the whole image, unless you turn that off. It follows only one face, so other people in the image are not hidden. Pixels and blur can sometimes be partly undone: for the best protection, use the solid color. Leave it at the top of the list, so the other effects, such as Mirror, only receive the image already covered, and check the image before going live: if the graphics card rejects the effects, the image appears without them.

## Customizing

### Creating an effect

In **EFFECTS**, choose **+** > **Create effect**, or **Duplicate and edit** in the three-dot menu of an effect. The code is saved while you type, and the camera shows the result. The files are in the `BiByCam/Effects` folder inside Documents, where you can also save effects made elsewhere. The format is the same as Shadertoy:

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
- `iHair` has the hair of the person whose face was found, in `.r`, from 0 to 1.
- `iPerson` has everyone in the image, in `.r`: 1 on the people and 0 on the background.
- For effects that follow the face, with positions in pixels like `fragCoord`: `iFacePresence` (0 without a face, 1 with one), `iFaceWidth`, `iFaceCenter` (x, y, tilt), `iEyes` (x, y of each eye), `iIrises` (x, y of each iris), `iIrisSize` (its radius) and `iMouth` (x, y, width, opening). `iFaceMap` sticks a drawing to the skin, even when the head turns: in `texelFetch(iFaceMap, ivec2(fragCoord), 0)`, `.xy` is the position on the face opened flat (0 to 1, with the nose near 0.5, 0.45) and `.z` is 1 on the face. They refer to the camera image, so effects that move the image, such as Caricature and Mirror, work best at the end of the list.
- `iResolution`, `iTime`, `iTimeDelta`, `iFrame` and `iMouse` (always zero) are also available.
- The image updates when you save the file. If there is an error, it appears in the panel and the last good version keeps running.
- Shadertoy shaders with several passes (Buffer A, B...) or other textures do not work.

### Adding a language

Copy a file from the `languages` folder, change the `language` name and translate the right-hand texts, keeping the parts in braces such as `{name}`. The new language appears in the settings.

## Common problems

| Message | What to do |
|---|---|
| The camera is in use | Close scrcpy, DroidCam or Phone Link |
| Virtual camera busy | Stop the virtual camera in the other program that is using it, such as OBS |
| Connect the phone with the USB cable | Check the cable and USB debugging |
| Linux blocked access to the phone | Install the udev rules, add your user to the `plugdev` group if your system has it, and reconnect the cable |
| The phone does not open the page of the code | Put both on the same network and allow BiByCam in the firewall |
| Windows says `adb.exe` is in use when you replace or delete the app folder | Close BiByCam and end `adb.exe` in the Task Manager |

## Limitations

- The app has only been tested on one phone model. It should adapt to others by itself, but there may be differences.
- Some manufacturers do not make every camera, resolution or fps available to other apps.
- Any fps can be typed, up to the highest the camera offers. Many phones only offer 30 fps to other apps and keep 60 and 120 for slow motion, which BiByCam does not use.
- If a camera or quality is missing, use **Detect the cameras again** in the settings.

## For developers

### Running from the source code

You need [Python 3.12+](https://www.python.org/downloads/) with the `py` launcher and [scrcpy](https://github.com/Genymobile/scrcpy), installed with Scoop or with its folder in the `PATH`. Open `BiByCam.bat`: the first time, or when `requirements.txt` changes, it prepares the environment in `%USERPROFILE%\.bibycam`.

To build the Windows package, use a Python environment of its own:

```
pip install -r requirements.txt pyinstaller
python scripts/build.py
```

The zip is created in the `dist` folder. `python scripts/build_linux.py` creates the Linux package, also from Windows.

The AppImage is built on Linux, with the [release of scrcpy for Linux](https://github.com/Genymobile/scrcpy/releases) (`scrcpy-linux-x86_64`, which includes `adb`) with its folder in the `PATH`, and the same Python environment:

```
python scripts/build_appimage.py
```

It only opens on systems with the same glibc as the one that built it, or newer, so the release one is built on Ubuntu 22.04 by the **AppImage** workflow of GitHub Actions, which also opens it on Ubuntu, Debian, Fedora and Arch with none of the packages above.

On Linux, install scrcpy and open `BiByCam.sh`.

<details>
<summary><b>Folders and files</b></summary>

- `scripts/`: the code
- `shaders/`: the effects, with the animations of the border in `border/`
- `languages/`: the translations
- `models/`: the face, hair and person models
- `images/`: the icon
- `web/`: the page the phone opens in the browser connection
- `tests/`: checks that run on Linux, in GitHub Actions

In `scripts/`:

- `bibycam.py`: interface
- `capture.py`: phone connection, decoding and virtual webcam
- `device.py`: detection of each phone's cameras
- `pc_camera.py`: cameras connected to the computer
- `browser_camera.py`: the camera of a phone through its browser
- `certificate.py`: the certificate of that page
- `qr.py`: the code the phone scans
- `effects.py`: reads and runs the shaders
- `face.py`: finds the face for the face effects, with the model in `models/`
- `hair.py`: finds the hair for the hair effects
- `person.py`: finds the people, to remove the background
- `history.py`: undo and redo
- `effect_drag.py`: dragging the effects of the panel
- `hotkeys.py`: the keyboard shortcuts
- `border.py`: image shape and frame
- `obs_webcam.py`: sends images to the OBS Virtual Camera, on Windows
- `linux_webcam.py`: sends images to the virtual webcam of v4l2loopback, on Linux
- `webcam_errors.py`: problems shared by both virtual webcams
- `system.py`: other differences between Windows and Linux
- `picture.py`: a frame of the camera and the adjustments to apply to it
- `recorder.py`: photos and video recording
- `workload.py`: measures whether the computer keeps up, for the light mode
- `theme.py`: colors and styles of each theme
- `i18n.py`: interface languages
- `legacy.py`: converts settings from older versions
- `paths.py`: where the app's files and the settings are
- `build.py`, `build_linux.py` and `build_appimage.py`: build the packages

</details>

## License

[GPL v3](LICENSE) or later, without any warranty. The components used and their licenses are listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Capturing on the phone uses the [scrcpy](https://github.com/Genymobile/scrcpy) server, which is included in the packages but not in this repository. This project is not affiliated with scrcpy or OBS Studio.
