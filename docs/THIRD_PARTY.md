# Third-party notices

The MIT license in [LICENSE](../LICENSE) covers original ImageShift source. It does not replace the licenses of the following dependencies or apply to the entire binary bundle. See [NOTICES.txt](NOTICES.txt) for license texts.

| Component | Upstream sources and license information |
| --- | --- |
| CPython 3.12.14 | [Python](https://www.python.org/downloads/source/) · PSF |
| PySide6 Essentials / Shiboken6 / Qt 6.9.3 | [Qt for Python](https://code.qt.io/cgit/pyside/pyside-setup.git/tree/?h=v6.9.3), [Qt source archives](https://download.qt.io/archive/qt/6.9/6.9.3/) · LGPLv3 and module-specific terms |
| NumPy 2.5.5 | [NumPy](https://github.com/numpy/numpy/tree/v2.5.5) · BSD and bundled notices |
| Pillow 13.0.0 | [Pillow](https://github.com/python-pillow/Pillow/tree/13.0.0) · HPND and bundled notices |
| pillow-heif 1.9.0 | [pillow-heif](https://github.com/bigcat88/pillow_heif/tree/v1.9.0) · BSD-3-Clause for its source. The Windows wheel identifies its binary license as GPLv2. |
| libheif 1.23.7, libde265 1.1.3, x265 4.3 | [libheif](https://github.com/strukturag/libheif/tree/v1.23.7) · LGPLv3, [libde265](https://github.com/strukturag/libde265/tree/v1.1.3) · LGPLv3, [x265](https://github.com/Multicorewareinc/x265/tree/4.3) · GPLv2 |
| PyInstaller 6.22.3 | [PyInstaller](https://github.com/pyinstaller/pyinstaller/tree/v6.22.3) · GPL with bootloader exception |
| AndroidX HeifWriter 1.1.0 | [Android Open Source Project](https://dl.google.com/dl/android/maven2/androidx/heifwriter/heifwriter/1.1.0/heifwriter-1.1.0-sources.jar) · Apache 2.0 |

See [BUILD.md](BUILD.md) for local build steps. Python packages can be replaced in the virtual environment before rebuilding the application. No release signing key is included.
