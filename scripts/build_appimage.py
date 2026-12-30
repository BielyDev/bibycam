# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the Linux AppImage: dist/BiByCam-x86_64.AppImage, a single file with Python, the libraries and adb.

Runs on Linux. Needs the release of scrcpy for Linux (scrcpy-linux-x86_64, with adb inside) with its folder in
the PATH and, in the Python that runs this file:
    pip install -r requirements.txt pyinstaller
The AppImage opens on systems with the same glibc as the one that built it, or newer: build it on an old one.
"""
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import PyInstaller.__main__

import build
import capture
import paths

NAME = build.NAME
ROOT = paths.APP
TOOL = "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
# they come from the graphics driver of each computer: copies of them break the effects
DRIVER = ("libGL.so", "libEGL.so", "libGLX.so", "libGLdispatch.so", "libOpenGL.so", "libgbm.so", "libdrm.so")
DESKTOP = f"""[Desktop Entry]
Type=Application
Name={NAME}
Comment=Phone camera as a webcam, with live effects
Exec={NAME}
Icon=bibycam
Categories=AudioVideo;Video;
Terminal=false
"""
APP_RUN = f"""#!/bin/sh
here=$(dirname "$(readlink -f "$0")")
exec "$here/{NAME}/{NAME}" "$@"
"""


def icon(target):
    """The largest image of the .ico, as a PNG."""
    from PySide6.QtGui import QGuiApplication, QImageReader
    _ = QGuiApplication.instance() or QGuiApplication(["build", "-platform", "offscreen"])
    reader = QImageReader(str(ROOT / "images/BiByCam.ico"))
    best = None
    for _ in range(max(reader.imageCount(), 1)):
        image = reader.read()
        if not image.isNull() and (best is None or image.width() > best.width()):
            best = image
        if not reader.jumpToNextImage():
            break
    if best is None or not best.save(str(target)):
        sys.exit("Could not read images/BiByCam.ico")


def appimagetool(work):
    found = shutil.which("appimagetool")
    if found:
        return found
    tool = work / "appimagetool"
    if not tool.exists():
        urllib.request.urlretrieve(TOOL, tool)
        tool.chmod(0o755)
    return str(tool)


def main():
    if sys.platform != "linux":
        sys.exit("The AppImage is built on Linux.")
    dist = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist").resolve()
    work = ROOT / "build"
    app_dir = work / "AppDir"
    shutil.rmtree(app_dir, ignore_errors=True)
    PyInstaller.__main__.run([
        str(ROOT / "scripts/bibycam.py"), "--name", NAME, "--windowed", "--onedir", "--noconfirm", "--clean",
        "--distpath", str(app_dir), "--workpath", str(work / "pyinstaller"), "--specpath", str(work),
        "--hidden-import", "glcontext", "--exclude-module", "tkinter",
        *(part for name in build.DATA for part in ("--add-data", f"{ROOT / name}{os.pathsep}{name}"))])
    folder = app_dir / NAME
    inside = folder / "_internal"
    for unused in inside.glob("cv2/opencv_videoio_ffmpeg*"):  # videos are handled by PyAV
        unused.unlink()
    for library in inside.rglob("*.so*"):
        if library.name.startswith(DRIVER):
            library.unlink()

    adb, server, version = capture.find_scrcpy()
    scrcpy = inside / "scrcpy"
    scrcpy.mkdir()
    shutil.copy2(adb, scrcpy / "adb")
    shutil.copy2(server, scrcpy / "scrcpy-server")
    (scrcpy / "VERSION").write_text(version, "utf-8")
    build.add_licenses(folder / "licenses")

    (app_dir / "AppRun").write_text(APP_RUN, "utf-8")
    (app_dir / "AppRun").chmod(0o755)
    (app_dir / "bibycam.desktop").write_text(DESKTOP, "utf-8")
    icon(app_dir / "bibycam.png")

    dist.mkdir(parents=True, exist_ok=True)
    package = dist / f"{NAME}-x86_64.AppImage"
    # an AppImage itself, so it runs without FUSE too
    environment = dict(os.environ, ARCH="x86_64", APPIMAGE_EXTRACT_AND_RUN="1")
    subprocess.run([appimagetool(work), "--no-appstream", str(app_dir), str(package)], env=environment, check=True)
    shutil.rmtree(work, ignore_errors=True)
    print(package)


if __name__ == "__main__":
    main()
