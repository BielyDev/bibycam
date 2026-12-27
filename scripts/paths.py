# SPDX-License-Identifier: GPL-3.0-or-later
"""Where the app keeps its own files and the user's settings."""
import os
import sys
from pathlib import Path

PACKAGED = getattr(sys, "frozen", False)  # running from BiByCam.exe instead of the source code
# folder with shaders, languages, models and images
APP = Path(sys._MEIPASS) if PACKAGED else Path(__file__).resolve().parent.parent
# the packaged version can be updated by replacing its folder, so the settings stay outside it
USER = Path(os.environ["APPDATA"], "BiByCam") if PACKAGED else APP
USER.mkdir(parents=True, exist_ok=True)
