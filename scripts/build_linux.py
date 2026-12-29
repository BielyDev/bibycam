# SPDX-License-Identifier: GPL-3.0-or-later
"""Build the Linux package: dist/BiByCam-Linux.tar.gz. Runs on any system.

It has the source code and the scrcpy server; BiByCam.sh downloads the libraries on first use.
Needs scrcpy installed.
"""
import io
import sys
import tarfile
from pathlib import Path

import capture
import paths

ROOT = paths.APP
FILES = ("BiByCam.sh", "requirements.txt", "README.md", "LICENSE", "THIRD_PARTY_LICENSES.md")
FOLDERS = ("scripts", "shaders", "languages", "models", "images", "web")
UNUSED = ("build.py", "build_linux.py", "obs_webcam.py")
TEXT = (".sh", ".txt", ".md", ".py", ".glsl", ".json", ".html", "")


def main():
    dist = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "dist").resolve()
    dist.mkdir(parents=True, exist_ok=True)
    _, server, version = capture.find_scrcpy()
    content = {name: ROOT / name for name in FILES}
    for folder in FOLDERS:
        for file in sorted((ROOT / folder).rglob("*")):
            if file.is_file() and file.name not in UNUSED and "__pycache__" not in file.parts:
                content[file.relative_to(ROOT).as_posix()] = file
    content["scrcpy/scrcpy-server"] = Path(server)
    license_file = Path(server).with_name("LICENSE.txt")
    if license_file.exists():
        content["scrcpy/LICENSE.txt"] = license_file

    package = dist / "BiByCam-Linux.tar.gz"
    with tarfile.open(package, "w:gz") as tar:
        def add(name, data):
            info = tarfile.TarInfo(f"BiByCam/{name}")
            info.size, info.mode = len(data), 0o755 if name.endswith(".sh") else 0o644
            info.mtime = int(Path(__file__).stat().st_mtime)
            tar.addfile(info, io.BytesIO(data))

        for name, file in content.items():
            data = file.read_bytes()
            if file.suffix in TEXT and name != "scrcpy/scrcpy-server":
                data = data.replace(b"\r\n", b"\n")  # Linux does not run scripts with Windows line endings
            add(name, data)
        add("scrcpy/VERSION", version.encode())
    print(package)


if __name__ == "__main__":
    main()
