# Third-party licenses

BiByCam is distributed under the [GPL v3](LICENSE), or any later version. It uses the components below, each under its own license. Only the face, hair and person models are included in this repository. The Windows package and the Linux AppImage also include the others, except OBS Studio, with their license texts in the `licenses` folder.

| Component | Use | License |
|---|---|---|
| [scrcpy](https://github.com/Genymobile/scrcpy) | Server that captures the camera on the phone | Apache 2.0 |
| [adb](https://developer.android.com/tools/adb) | Communication with the phone, bundled with scrcpy | Apache 2.0 (Android source code) |
| [OBS Studio](https://github.com/obsproject/obs-studio) | Provides the virtual webcam (optional, not included) | GPL v2 or later |
| [PySide6 / Qt](https://doc.qt.io/qtforpython-6/) | Interface | LGPL v3, GPL v2 or GPL v3; the package uses it under the GPL v3 |
| [PyAV](https://github.com/PyAV-Org/PyAV) | Video decoding | BSD 3-Clause |
| [FFmpeg](https://ffmpeg.org/legal.html) | Bundled with PyAV | LGPL/GPL, depending on the build; the PyAV package includes x265, which is GPL |
| [OpenCV](https://github.com/opencv/opencv) | Image processing | Apache 2.0 |
| [Face Landmarker model](https://ai.google.dev/edge/mediapipe/solutions/vision/face_landmarker) (`models/face_landmarker.task`, by Google, unmodified) | Finds the face for the face effects. Runs in OpenCV; the MediaPipe library is not used | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| [Hair Segmenter model](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) (`models/hair_segmenter.tflite`, by Google, unmodified) | Finds the hair for the hair effects. Also runs in OpenCV | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| [Selfie Segmenter model](https://huggingface.co/litert-community/MediaPipe-ImageSegmenter-Selfie-Square) (`models/selfie_segmenter.tflite`, by Google, unmodified) | Finds the people, to remove the background. Also runs in OpenCV | [Apache 2.0](https://www.apache.org/licenses/LICENSE-2.0) |
| [NumPy](https://github.com/numpy/numpy) | Math | BSD 3-Clause and other permissive licenses |
| [ModernGL](https://github.com/moderngl/moderngl) and glcontext | Effects on the graphics card | MIT |
| [Python](https://www.python.org/) | Runs the app in the Windows package and the AppImage | PSF License |
| [PyInstaller](https://github.com/pyinstaller/pyinstaller) | Starts the app in the Windows package and the AppImage | GPL v2 or later, with an exception that allows any license for the packaged app |

## Source code

BiByCam: <https://github.com/BielyDev/bibycam>. The versions of the libraries are in `requirements.txt`, and nothing was modified. The sources are at the links above; for the libraries inside PyAV (FFmpeg, x264, x265 and others), see [pyav-ffmpeg](https://github.com/PyAV-Org/pyav-ffmpeg), and for Qt, <https://download.qt.io/official_releases/qt/>.

`scripts/obs_webcam.py` was written for this project and follows the shared memory layout of the OBS Studio virtual camera.

This project is not affiliated with scrcpy, OBS Studio, Android or the other projects mentioned.
