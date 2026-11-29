# Third-party notices / 함께 사용하는 소프트웨어의 출처와 사용 조건

Headset Manager itself is released under the MIT License (see `LICENSE`).
The installer bundles the following open-source components. Each keeps its own license.

헤드셋 매니저는 MIT 라이선스입니다. 설치 파일에는 아래 공개 소프트웨어가 함께 들어 있으며, 각각 자체 사용 조건을 따릅니다.

| Component | License | Source |
|---|---|---|
| Python | PSF License | https://www.python.org |
| NumPy | BSD-3-Clause (and others listed in its package) | https://numpy.org |
| SciPy | BSD-3-Clause | https://scipy.org |
| sounddevice | MIT | https://github.com/spatialaudio/python-sounddevice |
| PortAudio (bundled with sounddevice) | MIT | https://www.portaudio.com |
| pycaw | MIT | https://github.com/AndreMiras/pycaw |
| comtypes | MIT | https://github.com/enthought/comtypes |
| pystray | LGPL-3.0 | https://github.com/moses-palmer/pystray |
| Pillow | MIT-CMU (HPND) | https://python-pillow.org |
| pyrnnoise | Apache-2.0 | https://github.com/pengzhendong/pyrnnoise |
| RNNoise (rnnoise.dll, via pyrnnoise) | BSD-3-Clause | https://github.com/xiph/rnnoise |
| keyboard (fallback hotkeys, optional) | MIT | https://github.com/boppreh/keyboard |
| psutil | BSD-3-Clause | https://github.com/giampaolo/psutil |
| PyYAML | MIT | https://pyyaml.org |
| charset-normalizer | MIT | https://github.com/jawah/charset_normalizer |
| setuptools | MIT | https://github.com/pypa/setuptools |
| pyreadline3 | BSD-3-Clause | https://github.com/pyreadline3/pyreadline3 |
| Microsoft Visual C++ Runtime (vcruntime140.dll) | Microsoft redistributable license | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |
| Tcl/Tk (tkinter) | Tcl/Tk License (BSD-style) | https://www.tcl.tk |
| PyInstaller bootloader | GPL-2.0 with bootloader exception (allows distributing the built program under any license) | https://pyinstaller.org |

**pystray (LGPL-3.0)**: pystray is used unmodified as a separate Python module. Its source is available at the link above, and you may replace it with your own build by running Headset Manager from source (`run.bat`, see README).

**pystray (LGPL-3.0)**: pystray는 수정하지 않고 그대로 사용합니다. 원본은 위 주소에 있으며, 소스로 실행(`run.bat`)하면 직접 만든 pystray로 바꿔 사용할 수 있습니다.
