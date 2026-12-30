# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the Windows package: dist/BiByCam-Windows.zip.

Needs scrcpy installed and, in the Python that runs this file:
    pip install -r requirements.txt pyinstaller
"""
import importlib.metadata
import re
import shutil
import sys
from pathlib import Path

import PyInstaller.__main__

import capture
import paths

NAME = "BiByCam"
ROOT = paths.APP
VERSION = re.search(r'^VERSION = "(.+)"', (ROOT / "scripts/bibycam.py").read_text("utf-8"), re.M)[1]
DATA = ("shaders", "languages", "models", "images", "web")
SCRCPY = ("adb.exe", "AdbWinApi.dll", "AdbWinUsbApi.dll", "scrcpy-server")
LIBRARIES = ("av", "numpy", "opencv-python-headless", "moderngl", "glcontext", "PySide6-Essentials", "shiboken6",
             "pyinstaller")


def version_file():
    """The details Windows shows in the properties of the .exe."""
    numbers = tuple(int(n) for n in VERSION.split(".")) + (0,)
    texts = {"ProductName": NAME, "FileDescription": NAME, "FileVersion": VERSION, "ProductVersion": VERSION,
             "OriginalFilename": f"{NAME}.exe", "LegalCopyright": "BielyDev. GPL v3 or later."}
    rows = ", ".join(f"StringStruct({k!r}, {v!r})" for k, v in texts.items())
    file = ROOT / "build" / "version.txt"
    file.parent.mkdir(exist_ok=True)
    file.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={numbers}, prodvers={numbers}), kids=["
        f"StringFileInfo([StringTable('040904B0', [{rows}])]), "
        "VarFileInfo([VarStruct('Translation', [1033, 1200])])])", "utf-8")
    return file


def add_scrcpy(folder):
    """Only what the camera needs: adb and the server that runs on the phone."""
    adb, _, version = capture.find_scrcpy()
    folder.mkdir()
    for file in SCRCPY:
        shutil.copy2(Path(adb).with_name(file), folder)
    (folder / "VERSION").write_text(version, "utf-8")


def first(*files):
    return next((f for f in files if f.exists()), files[0])


def add_licenses(folder):
    folder.mkdir()
    for file in ("LICENSE", "THIRD_PARTY_LICENSES.md"):
        shutil.copy2(ROOT / file, folder.parent)
    scrcpy = Path(capture.find_scrcpy()[1]).parent  # the Linux release calls it LICENSE
    shutil.copy2(first(scrcpy / "LICENSE.txt", scrcpy / "LICENSE"), folder / "scrcpy.txt")
    python = Path(sys.base_prefix)
    shutil.copy2(first(python / "LICENSE.txt", python / f"lib/python{sys.version_info.major}.{sys.version_info.minor}/LICENSE.txt",
                       python / f"share/doc/python{sys.version_info.major}.{sys.version_info.minor}/copyright"),
                 folder / "Python.txt")
    for library in LIBRARIES:
        for file in importlib.metadata.files(library):
            if re.search(r"dist-info/.*(LICEN[CS]E|COPYING|NOTICE)", file.as_posix(), re.I):
                inside = re.sub(r"^.*?dist-info/(licenses/)?", "", file.as_posix())
                target = folder / library / inside
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file.locate(), target)


def main():
    dist = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist").resolve()  # an open app locks its folder
    PyInstaller.__main__.run([
        str(ROOT / "scripts/bibycam.py"), "--name", NAME, "--windowed", "--onedir", "--noconfirm", "--clean",
        "--icon", str(ROOT / "images/BiByCam.ico"), "--version-file", str(version_file()),
        "--distpath", str(dist), "--workpath", str(ROOT / "build"), "--specpath", str(ROOT / "build"),
        "--hidden-import", "glcontext", "--exclude-module", "tkinter",
        *(part for name in DATA for part in ("--add-data", f"{ROOT / name};{name}"))])
    shutil.rmtree(ROOT / "build", ignore_errors=True)  # it has an unfinished .exe that does not open
    folder = dist / NAME
    for unused in folder.glob("_internal/cv2/opencv_videoio_ffmpeg*.dll"):  # videos are handled by PyAV
        unused.unlink()
    add_scrcpy(folder / "_internal/scrcpy")
    add_licenses(folder / "licenses")
    print(shutil.make_archive(str(dist / f"{NAME}-Windows"), "zip", dist, NAME))


if __name__ == "__main__":
    main()
