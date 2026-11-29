"""HeadsetManager.exe (헤드셋 매니저, 예전 이름: 주변 소리) 빌드 스크립트.  실행: build.bat"""
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ambient  # noqa: E402

# 1) 아이콘 만들기 (트레이 아이콘과 같은 모양)
ico = HERE / "icon.ico"
ambient.make_icon(True).save(ico, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64)])

# 2) RNNoise DLL 위치
spec = importlib.util.find_spec("pyrnnoise")
dll = Path(spec.submodule_search_locations[0]) / "rnnoise.dll"

# 3) PyInstaller (빌드 중간 파일은 임시 폴더에, 결과는 OneDrive 밖에)
work = Path(tempfile.gettempdir()) / "headset_manager_build"
DIST = Path(os.environ.get("LOCALAPPDATA", str(HERE))) / "HeadsetManagerBuild" / "dist"
args = [
    sys.executable, "-m", "PyInstaller", str(HERE / "ambient.py"),
    "--name", "HeadsetManager",
    "--onedir",                 # 폴더 형태: 실행이 빠르고 백신 오탐이 적음
    "--windowed",               # 콘솔 창 없음
    "--noconfirm", "--clean",
    "--icon", str(ico),
    "--add-binary", f"{dll}{os.pathsep}.",
    "--hidden-import", "pystray._win32",
    "--hidden-import", "pycaw.pycaw",
    "--hidden-import", "comtypes.stream",
    "--exclude-module", "matplotlib",
    # 다른 프로그램(실시간 자막, 만화 번역)용으로 설치된 큰 라이브러리는 빼기
    "--exclude-module", "torch",
    "--exclude-module", "torchvision",
    "--exclude-module", "transformers",
    "--exclude-module", "tensorboard",
    "--exclude-module", "manga_ocr",
    "--exclude-module", "onnxruntime",
    "--exclude-module", "faster_whisper",
    "--exclude-module", "ctranslate2",
    "--exclude-module", "sympy",
    "--exclude-module", "pandas",
    "--exclude-module", "pyrnnoise",
    "--exclude-module", "audiolab",
    "--distpath", str(DIST),
    "--workpath", str(work / "work"),
    "--specpath", str(work),
]
print(" ".join(args))
subprocess.run(args, check=True)

out = DIST / "HeadsetManager"
for n in ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md"):     # 사용 설명서, 사용 조건, 함께 쓰는 프로그램 출처
    shutil.copy(HERE / n, out / n)
size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file()) / 1e6
print(f"\n완료: {out / 'HeadsetManager.exe'}  (폴더 크기 {size:.0f}MB)")

# 4) 설치 파일 (Inno Setup이 있으면)
iss = HERE / "installer.iss"
raw = iss.read_bytes()
if not raw.startswith(b"\xef\xbb\xbf"):          # 한글이 깨지지 않게 UTF-8 BOM 추가
    iss.write_bytes(b"\xef\xbb\xbf" + raw)
candidates = [Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Inno Setup 6/ISCC.exe",
              Path(os.environ.get("ProgramFiles(x86)", "")) / "Inno Setup 6/ISCC.exe",
              Path(os.environ.get("ProgramFiles", "")) / "Inno Setup 6/ISCC.exe"]
iscc = next((c for c in candidates if c.exists()), None)
if iscc:
    import re
    ver = re.search(r'^APP_VERSION = "([^"]+)"', (HERE / "ambient.py").read_text(encoding="utf-8"), re.M).group(1)
    subprocess.run([str(iscc), "/Q", f"/DDistDir={out}", f"/DAppVersion={ver}", str(iss)], check=True, cwd=HERE)
    setup = max((HERE / "installer").glob("HeadsetManager_Setup_*.exe"), key=lambda p: p.stat().st_mtime)
    print(f"설치 파일: {setup}  ({setup.stat().st_size / 1e6:.0f}MB)")
else:
    print("Inno Setup이 없어서 설치 파일은 만들지 않았어요 (winget install JRSoftware.InnoSetup)")
