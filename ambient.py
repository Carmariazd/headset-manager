"""
헤드셋 매니저 (Headset Manager) - 예전 이름: 주변 소리 (Ambient Sound)

기능
  - 작업 표시줄 트레이 아이콘 (클릭으로 켜기/끄기, 우클릭 메뉴)
  - 단축키(기본 Ctrl+Alt+A)로 켜기/끄기
  - 설정 창: 슬라이더로 바로 조절 (settings.json에 자동 저장)
  - AI 잡음 제거 (RNNoise): 쉬~ 소리, 선풍기, 에어컨 소리 제거
  - 목소리는 일정한 크기로 키워서 들려주고, 키보드처럼 목소리가 아닌 소리는 줄임
  - 목소리가 감지되면 다른 프로그램(음악, 게임 등) 볼륨을 자동으로 낮춤

실행:  run.bat          (트레이 아이콘으로 실행, 콘솔 창 없음)
       run_meter.bat    (콘솔에서 감지 상태 보기)
종료:  트레이 아이콘 우클릭 → 종료, 또는 Ctrl+Alt+Q
"""

import argparse
import atexit
import ctypes
import importlib.util
import json
import os
import queue
import sys
import threading
import time
import traceback
from pathlib import Path

# 숫자 계산 라이브러리(OpenBLAS)가 CPU 코어마다 작업 공간을 미리 잡아 약 1GB를 낭비하지 않게 1개로 제한.
# 이 프로그램은 행렬 계산을 거의 안 해서 속도·결과는 같음 (numpy를 불러오기 전에 정해야 함)
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np
from scipy.signal import butter, sosfilt, sosfilt_zi

FROZEN = getattr(sys, "frozen", False)      # exe로 실행 중인지


def _data_dir():
    """설정·기록 파일 위치.
    - Python으로 실행: 이 파일 옆
    - exe 옆에 settings.json이 있으면 그 폴더 (폴더째 들고 다니는 방식)
    - 그 밖의 exe (설치 버전): %APPDATA%\\HeadsetManager  (예전 %APPDATA%\\AmbientSound의 설정을 처음 한 번 옮겨 옴)
    """
    if not FROZEN:
        return Path(__file__).resolve().parent
    exe_dir = Path(sys.executable).resolve().parent
    if (exe_dir / "settings.json").exists():
        return exe_dir
    base = Path(os.environ.get("APPDATA", str(exe_dir)))
    d = base / "HeadsetManager"
    old = base / "AmbientSound"
    d.mkdir(parents=True, exist_ok=True)
    if not (d / "settings.json").exists() and (old / "settings.json").exists():
        import shutil
        for n in ("settings.json", "ducked.json"):
            if (old / n).exists():
                shutil.copy2(old / n, d / n)
    return d


APP_DIR = _data_dir()
APP_VERSION = "1.0.13"                  # 프로그램 버전 (설치 파일 버전도 이 값을 씀 - build.py가 읽어 감)
SETTINGS_FILE = APP_DIR / "settings.json"
LOG_FILE = APP_DIR / "headset_manager.log"

# ─────────────── 언어 (한국어 / 영어) ───────────────
LANG = "ko"


def L(ko, en):
    """지금 언어에 맞는 글자."""
    return en if LANG == "en" else ko


def detect_lang(setting):
    """설정이 'auto'면 Windows 표시 언어를 따라감 (한국어 Windows → 한국어, 그 밖에는 영어)."""
    if setting in ("ko", "en"):
        return setting
    try:
        return "ko" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x12 else "en"
    except Exception:
        return "ko"


def app_name():
    return L("헤드셋 매니저", "Headset Manager")

SAMPLE_RATE = 48000
BLOCK = 480                     # 10ms (RNNoise 처리 단위와 같음)

# ─────────────── 설정 창에서 바꿀 수 있는 값 ───────────────
# (키, 이름, 최소, 최대, 간격, 기본값, 단위, 설명)
SETTINGS_SPEC = [
    ("OUTPUT_GAIN", "전체 볼륨", 0.0, 3.0, 0.05, 1.0, "배", "주변 소리 전체 크기"),
    ("VOICE_TARGET_DB", "목소리 크기", -35, -8, 1, -19, "dB", "목소리를 이 크기로 맞춰요"),
    ("VOICE_MAX_BOOST_DB", "작은 목소리 최대 증폭", 0, 36, 1, 30, "dB", "멀리서 하는 말을 최대 얼마나 키울지"),
    ("NOISE_CUT_DB", "키보드·소음 줄이기", -40, 0, 1, -20, "dB", "목소리가 아닌 소리를 줄이는 양 (0이면 그대로)"),
    ("DENOISE", "AI 잡음 제거", 0.0, 1.0, 0.05, 1.0, "", "쉬~ 소리, 선풍기, 에어컨 소리 제거 강도 (0이면 끔)"),
    ("PRESENCE", "목소리 또렷하게", 0.0, 2.0, 0.05, 0.6, "", "목소리 대역을 강조하는 양"),
    ("LOWPASS_HZ", "고음 자르기", 3000, 12000, 250, 7000, "Hz", "이보다 높은 소리를 줄여요 (낮출수록 먹먹)"),
    ("LOOKAHEAD_MS", "미리 듣기", 0, 80, 5, 40, "ms", "길수록 첫소리가 덜 씹히지만 지연이 늘어요"),
    ("SPEECH_FRACTION", "목소리 판단 기준", 0.15, 0.7, 0.05, 0.35, "", "낮을수록 목소리를 잘 잡지만 소음도 잡혀요"),
    ("DUCK_LEVEL", "목소리 중 다른 앱 볼륨", 0.0, 1.0, 0.05, 0.2, "배", "1이면 다른 앱 볼륨을 건드리지 않아요"),
]
SPEC_EN = {   # (이름, 단위, 설명)
    "OUTPUT_GAIN": ("Overall volume", "x", "Overall volume of the voices played to your headset"),
    "VOICE_TARGET_DB": ("Voice level", "dB", "Voices are evened out to this level"),
    "VOICE_MAX_BOOST_DB": ("Max boost for quiet voices", "dB", "How much distant speech may be boosted"),
    "NOISE_CUT_DB": ("Reduce keyboard / noise", "dB", "How much non-voice sound is reduced (0 = unchanged)"),
    "DENOISE": ("AI noise removal", "", "Strength of hiss, fan and air-conditioner removal (0 = off)"),
    "PRESENCE": ("Voice clarity", "", "How much the voice band is emphasized"),
    "LOWPASS_HZ": ("High cut", "Hz", "Sounds above this are reduced (lower = more muffled)"),
    "LOOKAHEAD_MS": ("Look-ahead", "ms", "Longer catches the start of words better but adds delay"),
    "SPEECH_FRACTION": ("Voice detection threshold", "", "Lower catches voices more easily but also noise"),
    "DUCK_LEVEL": ("Other apps while you talk", "x", "1 = leave other apps' volume unchanged"),
}
OTHER_DEFAULTS = {
    "LANGUAGE": "auto",             # 화면 언어: auto(Windows 언어를 따라감) / ko / en
    "DEVICE_NAME": "",              # 헤드셋(스피커) 이름 일부 (처음 실행 때 고르기, 트레이 메뉴에서 바꾸기)
    "MIC_NAME": "",                 # 마이크 이름 일부. 비어 있으면 헤드셋과 같은 장치
    "HOTKEY_TOGGLE": "ctrl+alt+a",
    "HOTKEY_QUIT": "ctrl+alt+q",
    "HOTKEY_PASS": "",                      # 헤드셋으로 주변 목소리 들려주기 켜기/끄기 (기본 없음)
    "HOTKEY_GAME_UP": "ctrl+volumeup",
    "HOTKEY_GAME_DOWN": "ctrl+volumedown",
    "HOTKEY_BROWSER_UP": "alt+volumeup",
    "HOTKEY_BROWSER_DOWN": "alt+volumedown",
    "HOTKEY_KEYPAD": "ctrl+alt",            # 키패드 0~9와 같이 누를 키 (숫자는 그대로)
    "HOTKEY_KP_TARGET": "ctrl+alt+enter",   # 키패드 숫자의 대상 게임 ↔ 브라우저
    "START_ON": False,              # 켜진 상태로 시작
    "PASSTHROUGH": False,           # 주변 목소리를 헤드셋으로 들려주기 (끄면 다른 앱 볼륨 줄이기만)
    "GAME_VOLUME": 1.0,             # 게임 소리 (브라우저 등을 뺀 나머지 앱의 볼륨, 단축키로 조절)
    "BROWSER_VOLUME": 1.0,          # 브라우저 소리 (브라우저 + 트레이 메뉴에서 체크한 프로그램)
    "GAME_EXCLUDE": [],             # 게임 소리 조절에서 직접 뺀 프로그램 (트레이 메뉴)
    "GAME_INCLUDE": [],             # 기본으로 빠지는 브라우저 중 다시 넣은 것
    "VOLUME_SKIP": [],              # 게임·브라우저 소리 조절에서 뺀 프로그램 (볼륨을 건드리지 않음, 목소리 때 줄이기는 그대로)
    "AUTO_SWITCH": True,            # 헤드셋 연결/해제 시 기본 스피커 자동 전환
    "FALLBACK_SPEAKER": "",         # 헤드셋을 뺐을 때 쓸 스피커 이름 일부 (비어 있으면 바꾸지 않음)
}

# 게임 소리 조절에서 기본으로 빼는 브라우저 (유튜브 등을 보는 프로그램)
BROWSERS = {"ego.exe": "ego", "chrome.exe": "Chrome", "msedge.exe": "Edge", "whale.exe": "Whale",
            "firefox.exe": "Firefox", "opera.exe": "Opera", "brave.exe": "Brave", "vivaldi.exe": "Vivaldi"}


def game_excluded(settings):
    """게임 소리 조절에서 뺄 프로그램 이름(소문자) = 기본 브라우저 + 직접 뺀 것 - 다시 넣은 것."""
    inc = {n.lower() for n in settings.GAME_INCLUDE}
    return ({n for n in BROWSERS if n not in inc} | {n.lower() for n in settings.GAME_EXCLUDE}) - inc


# ─────────────── 고정값 (보통 바꿀 필요 없음) ───────────────
LIMIT = 0.7                     # 너무 큰 소리 제한 (귀 보호)
GATE_DB_ABOVE_FLOOR = 4
VOICE_MAX_CUT_DB = -10
GAIN_ATTACK_S = 0.03
GAIN_RELEASE_S = 0.25
ONSET_S = 0.008
VOICE_DB_ABOVE_FLOOR = 8
VOICE_MIN_DB = -68
PITCH_MIN = 0.45
HF_RATIO_MAX_DB = 0
SPEECH_WINDOW_S = 0.35
VOICE_HOLD_S = 1.2
DUCK_ATTACK_S = 0.15
DUCK_RELEASE_S = 0.8


def log(*args):
    msg = " ".join(str(a) for a in args)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception:
        pass
    if sys.stdout is not None:
        try:
            print(msg, flush=True)
        except Exception:
            pass


def db(x):
    return 20 * np.log10(max(x, 1e-9))


class Settings:
    """settings.json과 연결된 설정값. 값을 바꾸면 오디오 처리에 바로 반영됨."""

    def __init__(self, path=SETTINGS_FILE):
        self.path = path
        self.values = {k: d for k, _, _, _, _, d, _, _ in SETTINGS_SPEC}
        self.values.update(OTHER_DEFAULTS)
        self._save_timer = None
        self._save_lock = threading.Lock()
        self.load()

    def __getattr__(self, key):
        values = self.__dict__.get("values", {})
        if key in values:
            return values[key]
        raise AttributeError(key)

    def set(self, key, value):
        self.values[key] = value
        self.save_later()

    def reset(self):
        for k, _, _, _, _, d, _, _ in SETTINGS_SPEC:
            self.values[k] = d
        self.save()

    def load(self):
        if self.path and self.path.exists():
            try:
                self.values.update(json.loads(self.path.read_text(encoding="utf-8")))
            except Exception as e:
                log("설정 파일을 읽지 못했어요:", e)

    def save(self):
        """임시 파일에 다 쓴 뒤 한 번에 바꿔 넣음 → 쓰는 도중 PC가 꺼져도 settings.json이 깨지지 않음."""
        if not self.path:
            return
        with self._save_lock:                      # 저장 예약 스레드와 동시에 쓰지 않게
            try:
                data = json.dumps(dict(self.values), indent=2, ensure_ascii=False)
                tmp = self.path.with_name(self.path.name + ".tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(data)
                    f.flush()
                    os.fsync(f.fileno())
                os.replace(tmp, self.path)
            except Exception as e:
                log("설정을 저장하지 못했어요:", e)

    def save_later(self, delay=0.5):
        if self._save_timer:
            self._save_timer.cancel()
        self._save_timer = threading.Timer(delay, self.save)
        self._save_timer.daemon = True
        self._save_timer.start()


class Denoiser:
    """RNNoise (pyrnnoise 패키지에 들어 있는 DLL을 직접 사용). 480샘플(10ms) 단위."""

    def __init__(self):
        if FROZEN:
            dll = os.path.join(sys._MEIPASS, "rnnoise.dll")        # exe에 함께 들어 있음
        else:
            spec = importlib.util.find_spec("pyrnnoise")
            if spec is None:
                raise RuntimeError("pyrnnoise가 설치되어 있지 않아요")
            dll = os.path.join(spec.submodule_search_locations[0], "rnnoise.dll")
        lib = ctypes.CDLL(dll)
        lib.rnnoise_create.argtypes = [ctypes.c_void_p]
        lib.rnnoise_create.restype = ctypes.c_void_p
        lib.rnnoise_destroy.argtypes = [ctypes.c_void_p]
        lib.rnnoise_process_frame.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_float),
                                              ctypes.POINTER(ctypes.c_float)]
        lib.rnnoise_process_frame.restype = ctypes.c_float
        lib.rnnoise_get_frame_size.restype = ctypes.c_int
        self.lib = lib
        self.n = lib.rnnoise_get_frame_size()
        self.state = lib.rnnoise_create(None)
        self.buf_in = np.zeros(self.n, dtype=np.float32)
        self.buf_out = np.zeros(self.n, dtype=np.float32)
        self.p_in = self.buf_in.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
        self.p_out = self.buf_out.ctypes.data_as(ctypes.POINTER(ctypes.c_float))

    def process(self, x):
        out = np.empty_like(x)
        prob = 0.0
        for i in range(0, len(x), self.n):
            seg = x[i:i + self.n]
            k = len(seg)
            self.buf_in[:k] = seg * 32768.0
            self.buf_in[k:] = 0
            prob = self.lib.rnnoise_process_frame(self.state, self.p_out, self.p_in)
            out[i:i + k] = self.buf_out[:k] / 32768.0
        return out, prob

    def __del__(self):
        try:
            self.lib.rnnoise_destroy(self.state)
        except Exception:
            pass


class Processor:
    """마이크 → 잡음 제거 → 목소리 강조 → 헤드셋, 그리고 목소리 감지. 오디오 콜백 안에서 동작."""

    def __init__(self, out_channels, settings, sr=SAMPLE_RATE):
        self.S = settings
        self.sr = sr
        self.out_channels = out_channels
        self.enabled = False
        self.voice_active = False          # 덕킹 스레드가 읽음 (목소리 중)
        self.t = 0.0
        self.last_cb = 0.0                 # 마지막으로 소리를 처리한 시각

        # 미터 표시용 상태
        self.level_db = -120.0
        self.floor_db = -60.0
        self.pitch = 0.0
        self.hf_db = 0.0
        self.frame_voiced = False
        self.speaking = False
        self.out_gain_db = 0.0
        self.vad = 0.0

        self._last_voice = -99.0
        self._last_speaking = -99.0
        self._gain = 0.0
        self._gate = 0.0
        self._g_db = 0.0
        self._lim = 1.0
        self.env_db = -80.0
        self._voiced_run = 0
        # 독 감지: 무선 헤드셋이 독에 있으면 동글이 마이크로 완전한 0을 보냄
        self.mic_alive = None              # None = 아직 모름, True = 착용 중, False = 독에 있음
        self._nz_run = 0
        self._last_signal = 0.0

        try:
            self.denoiser = Denoiser()
        except Exception as e:
            log("AI 잡음 제거를 사용할 수 없어요:", e)
            self.denoiser = None

        # 분석용 필터 (원래 마이크 소리 기준)
        self.sos_voice = butter(4, [300, 3400], btype="bandpass", fs=sr, output="sos")
        self.sos_hf = butter(4, [4500, min(12000, sr / 2 - 1000)], btype="bandpass", fs=sr, output="sos")
        self.zi_voice = sosfilt_zi(self.sos_voice) * 0
        self.zi_hf = sosfilt_zi(self.sos_hf) * 0
        # 출력용 필터 (잡음 제거된 소리 기준)
        self.sos_hp = butter(2, 100, btype="highpass", fs=sr, output="sos")
        self.zi_hp = sosfilt_zi(self.sos_hp) * 0
        self.zi_pres = sosfilt_zi(self.sos_voice) * 0
        self._lp_hz = None
        self._update_lowpass()

        self.ring = np.zeros(int(sr * 0.032))
        self.lag_lo = int(sr / 400)
        self.lag_hi = int(sr / 75)
        self.nfft = 1 << int(np.ceil(np.log2(len(self.ring) * 2)))
        self.hist = np.zeros(max(1, int(SPEECH_WINDOW_S * sr / BLOCK)), dtype=bool)
        self.hist_i = 0
        self.delay = np.zeros(0)
        self._update_delay()

        blk = BLOCK / sr
        self._a_att = 1 - np.exp(-blk / GAIN_ATTACK_S)
        self._a_rel = 1 - np.exp(-blk / GAIN_RELEASE_S)
        self._a_onset = 1 - np.exp(-blk / ONSET_S)
        self._a_tail = 1 - np.exp(-blk / 0.08)
        self._a_env_up = 1 - np.exp(-blk / 0.02)
        self._a_env_dn = 1 - np.exp(-blk / 0.3)
        self._onset_blocks = max(1, int(round(0.01 / blk)))

    def _update_lowpass(self):
        hz = float(self.S.LOWPASS_HZ)
        if hz != self._lp_hz:
            self._lp_hz = hz
            self.sos_lp = butter(4, min(hz, self.sr / 2 - 500), btype="lowpass", fs=self.sr, output="sos")
            self.zi_lp = sosfilt_zi(self.sos_lp) * 0

    def _update_delay(self):
        n = int(self.S.LOOKAHEAD_MS * self.sr / 1000)
        if n != len(self.delay):
            if n > len(self.delay):
                self.delay = np.concatenate([np.zeros(n - len(self.delay)), self.delay])
            else:
                self.delay = self.delay[len(self.delay) - n:]

    def _periodicity(self):
        w = self.ring - self.ring.mean()
        spec = np.fft.rfft(w, self.nfft)
        r = np.fft.irfft(spec * np.conj(spec))[: self.lag_hi + 1]
        if r[0] <= 0:
            return 0.0
        n = len(w)
        lags = np.arange(self.lag_lo, self.lag_hi + 1)
        rr = r[self.lag_lo:] / r[0] * n / (n - lags)
        return float(np.clip(rr.max(), 0, 1))

    def analyze(self, x):
        """원래 마이크 소리로 목소리 여부를 판단."""
        frames = len(x)
        self.t += frames / self.sr

        voice, self.zi_voice = sosfilt(self.sos_voice, x, zi=self.zi_voice)
        hf, self.zi_hf = sosfilt(self.sos_hf, x, zi=self.zi_hf)
        self.ring = np.roll(self.ring, -frames)
        self.ring[-frames:] = voice[-len(self.ring):]

        lvl = db(np.sqrt(np.mean(voice ** 2)))
        self.level_db = lvl
        self.hf_db = db(np.sqrt(np.mean(hf ** 2))) - lvl

        loud = lvl > self.floor_db + VOICE_DB_ABOVE_FLOOR and lvl > VOICE_MIN_DB
        self.pitch = self._periodicity() if loud else 0.0
        voiced = loud and self.pitch >= PITCH_MIN and self.hf_db < HF_RATIO_MAX_DB
        self.frame_voiced = voiced

        if lvl < self.floor_db:
            self.floor_db += (lvl - self.floor_db) * 0.1
        elif not voiced:
            self.floor_db += (lvl - self.floor_db) * 0.006
        self.floor_db = float(np.clip(self.floor_db, -85.0, -35.0))

        self.hist[self.hist_i] = voiced
        self.hist_i = (self.hist_i + 1) % len(self.hist)
        self.speaking = self.hist.mean() >= self.S.SPEECH_FRACTION

        if self.speaking:
            self._last_voice = self.t
            self._last_speaking = self.t
        self.voice_active = self.enabled and (self.t - self._last_voice) < VOICE_HOLD_S

        if voiced:
            a = self._a_env_up if lvl > self.env_db else self._a_env_dn
            self.env_db += (lvl - self.env_db) * a

    def callback(self, indata, outdata, frames, t, status):
        S = self.S
        self.last_cb = time.monotonic()
        x = indata[:, 0].astype(np.float64)
        self.analyze(x)
        if np.any(x != 0):
            self._nz_run += 1
            self._last_signal = self.t
        else:
            self._nz_run = 0
        if self.mic_alive is not True and self._nz_run >= 30:            # 0.3초 연속 소리 → 착용
            self.mic_alive = True
        elif self.mic_alive is not False and self.t - self._last_signal > 2.0:   # 2초 완전 무음 → 독
            self.mic_alive = False
        self._update_lowpass()
        self._update_delay()

        in_speech = (self.t - self._last_speaking) < 0.4
        self._voiced_run = self._voiced_run + 1 if self.frame_voiced else 0
        onset = self._voiced_run >= self._onset_blocks and not in_speech

        voice_db = float(np.clip(S.VOICE_TARGET_DB - self.env_db, VOICE_MAX_CUT_DB, S.VOICE_MAX_BOOST_DB))
        if in_speech or onset:
            tgt_db = voice_db
        elif self.frame_voiced:
            tgt_db = self._g_db
        else:
            tgt_db = float(S.NOISE_CUT_DB)
        if tgt_db < self._g_db:
            # 말하는 중엔 천천히, 말이 끝난 뒤엔 0.08초에 걸쳐, 갑작스러운 잡음은 빨리 줄임
            if in_speech:
                a = self._a_att
            elif self._g_db > 0:
                a = self._a_tail
            else:
                a = 0.5
        elif onset or self._g_db < tgt_db - 10:
            a = self._a_onset
        else:
            a = self._a_rel
        self._g_db += (tgt_db - self._g_db) * a
        self.out_gain_db = self._g_db

        open_gate = self.enabled and (in_speech or self.level_db > self.floor_db + GATE_DB_ABOVE_FLOOR)
        target = 1.0 if open_gate else (0.25 if self.enabled else 0.0)
        self._gate += (target - self._gate) * (0.6 if target > self._gate else 0.03)

        # 출력 신호: AI 잡음 제거 → 저음 정리 + 목소리 강조 → 고음 자르기 → 미리 듣기 지연
        k = float(S.DENOISE) if self.denoiser else 0.0
        if k > 0:
            d, self.vad = self.denoiser.process(x)
            src = d * k + x * (1 - k)
        else:
            src = x
        raw, self.zi_hp = sosfilt(self.sos_hp, src, zi=self.zi_hp)
        pres, self.zi_pres = sosfilt(self.sos_voice, src, zi=self.zi_pres)
        sig, self.zi_lp = sosfilt(self.sos_lp, raw + pres * S.PRESENCE, zi=self.zi_lp)
        if len(self.delay):
            buf = np.concatenate([self.delay, sig])
            sig, self.delay = buf[:frames], buf[frames:]

        g = self._gate * 10 ** (self._g_db / 20) * S.OUTPUT_GAIN
        peak = float(np.max(np.abs(sig))) * g
        lim_tgt = min(1.0, LIMIT / peak) if peak > 0 else 1.0
        self._lim = lim_tgt if lim_tgt < self._lim else self._lim + (lim_tgt - self._lim) * 0.02
        total = g * self._lim if S.PASSTHROUGH else 0.0

        ramp = np.linspace(self._gain, total, frames)
        self._gain = total
        y = np.clip(sig * ramp, -0.98, 0.98)
        outdata[:] = np.repeat(y[:, None], self.out_channels, axis=1).astype(np.float32)

    def state_code(self):
        if not self.enabled:
            return "off"
        if self.speaking or (self.t - self._last_speaking) < 0.4:
            return "voice"
        if self.level_db > self.floor_db + VOICE_DB_ABOVE_FLOOR:
            return "noise"
        return "quiet"

    def state_text(self):
        return {"off": L("꺼짐", "Off"), "voice": L("목소리", "Voice"), "noise": L("소음", "Noise"),
                "quiet": L("조용함", "Quiet")}[self.state_code()]


DUCK_FILE = APP_DIR / "ducked.json"      # 낮춰 둔 앱의 원래 볼륨 (강제 종료돼도 다음 실행 때 되돌리기)


def all_sessions():
    """연결된 모든 스피커의 앱 오디오 세션 [(장치 ID, 세션)]. (pycaw 기본 함수는 기본 스피커만 봄)"""
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioSession, AudioUtilities, IAudioSessionControl2, IAudioSessionManager2
    enum = AudioUtilities.GetDeviceEnumerator()
    coll = enum.EnumAudioEndpoints(0, 1)                  # 재생 장치, 사용 가능
    out = []
    for i in range(coll.GetCount()):
        try:
            dev = coll.Item(i)
            did = dev.GetId()
            mgr = dev.Activate(IAudioSessionManager2._iid_, CLSCTX_ALL, None).QueryInterface(IAudioSessionManager2)
            se = mgr.GetSessionEnumerator()
            for j in range(se.GetCount()):
                ctl = se.GetSession(j)
                if ctl is not None:
                    out.append((did, AudioSession(ctl.QueryInterface(IAudioSessionControl2))))
        except Exception:
            continue
    return out


class Ducker(threading.Thread):
    """다른 프로그램의 볼륨을 낮췄다가 되돌림 (Windows 볼륨 믹서 기준, 모든 스피커).

    - 게임·브라우저 그룹 앱: 볼륨을 항상 (그룹 소리 × 말할 때 줄이는 비율)로 맞춤.
      100%여도 맞춤 → 표시된 숫자와 실제 볼륨이 늘 같음 (Windows가 장치별로 기억해 둔 낮은 값, 줄이던 중
      다시 열린 세션 등이 낮은 채로 남지 않게)
    - 그 밖의 소리('조절 안 함' 앱, Windows 알림 소리): 원래 볼륨을 기억했다가 되돌림.
      ducked.json에도 저장 → 프로그램이 강제로 꺼져도 다음 실행 때 되돌림"""

    def __init__(self, proc):
        super().__init__(daemon=True)
        self.proc = proc
        self.level = 1.0
        self.push = threading.Event()      # 게임/브라우저 소리를 바꿨으니 바로 적용
        self.push_groups = set()           # 바꾼 그룹 ('game', 'browser')
        self.release = set()               # 그룹을 옮긴 앱 이름: 0.5초를 기다리지 않고 바로 맞추는 신호
        self.originals = {}                # (장치 ID, 세션 ID) → 원래 볼륨
        self.running = True
        self.lock = threading.RLock()
        self.force_off = False             # 스피커 전환 중 등: 무조건 원래 볼륨

    @staticmethod
    def _key(did, s):
        try:
            sid = s.InstanceIdentifier
        except Exception:
            sid = f"pid:{s.ProcessId}"
        return f"{did}|{sid}"

    def _sessions(self):
        me = os.getpid()
        for did, s in all_sessions():
            if s.ProcessId == me or s.SimpleAudioVolume is None:
                continue
            yield did, s

    def _group(self, s):
        """'browser' = 브라우저 + 체크한 프로그램, 'game' = 나머지 앱, None = Windows 알림 소리 등 (조절 안 함)."""
        if s.ProcessId == 0:
            return None, ""
        try:
            name = s.Process.name().lower() if s.Process else ""
        except Exception:
            return None, ""
        if not name:
            return None, ""
        if name in {n.lower() for n in self.proc.S.values.get("VOLUME_SKIP", [])}:
            return None, name                          # 소리 조절에서 뺀 프로그램 (목소리 때 줄이기만)
        return ("browser" if name in game_excluded(self.proc.S) else "game"), name

    def _is_game(self, s):
        return self._group(s)[0] == "game"

    def app_names(self):
        """지금 소리를 낼 수 있는 앱 이름들 (트레이 메뉴용)."""
        out = set()
        for did, s in self._sessions():
            if s.ProcessId == 0:
                continue
            try:
                if s.Process:
                    out.add(s.Process.name())
            except Exception:
                pass
        return out

    def volume_of(self, group):
        key = "GAME_VOLUME" if group == "game" else "BROWSER_VOLUME"
        return float(np.clip(float(self.proc.S.values.get(key, 1.0)), 0.0, 1.0))

    @property
    def game_volume(self):
        return self.volume_of("game")

    @property
    def any_reduced(self):
        return self.volume_of("game") < 0.999 or self.volume_of("browser") < 0.999

    def _save(self):
        try:
            if self.originals:
                DUCK_FILE.write_text(json.dumps(self.originals), encoding="utf-8")
            elif DUCK_FILE.exists():
                DUCK_FILE.unlink()
        except Exception:
            pass

    def _apply(self, push=()):
        """앱 볼륨 = (게임/브라우저 소리) × 목소리 때 줄이는 비율. 그룹 앱은 늘 이 값으로 맞춤 (push는 바로 적용 신호일 뿐)."""
        with self.lock:
            changed = False
            vols = {g: self.volume_of(g) for g in ("game", "browser")}
            self.release = set()
            for did, s in self._sessions():
                k = self._key(did, s)
                vol = s.SimpleAudioVolume
                g, name = self._group(s)
                if g:
                    if self.originals.pop(k, None) is not None:
                        changed = True
                    want = vols[g] * self.level
                    if abs(vol.GetMasterVolume() - want) > 0.002:
                        vol.SetMasterVolume(want, None)
                    continue
                if self.level >= 0.999:
                    if k in self.originals:
                        vol.SetMasterVolume(self.originals.pop(k), None)
                        changed = True
                    continue
                if k not in self.originals:
                    self.originals[k] = vol.GetMasterVolume()
                    changed = True
                vol.SetMasterVolume(self.originals[k] * self.level, None)
            if self.level >= 0.999 and self.originals:
                self.originals.clear()     # 사라진 앱(장치가 바뀐 경우 등)은 더 되돌릴 수 없음
                changed = True
            if changed:
                self._save()

    def restore(self):
        self.level = 1.0
        try:
            self._apply()
        except Exception as e:
            log("볼륨 되돌리기 오류:", e)

    def restore_saved(self):
        """지난번에 강제로 꺼지면서 못 되돌린 볼륨 되돌리기 (시작할 때 한 번)."""
        if not DUCK_FILE.exists():
            return
        try:
            saved = json.loads(DUCK_FILE.read_text(encoding="utf-8"))
            n = 0
            for did, s in self._sessions():
                k = self._key(did, s)
                if k in saved:
                    s.SimpleAudioVolume.SetMasterVolume(float(saved[k]), None)
                    n += 1
            DUCK_FILE.unlink()
            log(f"지난번에 낮춘 볼륨 {n}개 되돌림")
        except Exception as e:
            log("저장된 볼륨 되돌리기 오류:", e)

    def _should_duck(self):
        p = self.proc
        if self.force_off or not p.voice_active:
            return False
        if time.monotonic() - p.last_cb > 0.5:        # 소리 처리가 멈춤 (장치 끊김 등)
            return False
        if p.mic_alive is False:                       # 헤드셋이 독에 있음
            return False
        return True

    def run(self):
        import comtypes
        comtypes.CoInitialize()
        self.restore_saved()
        dt = 0.05
        last = None
        tick = 0
        try:
            while self.running:
                duck = float(self.proc.S.DUCK_LEVEL)
                target = duck if self._should_duck() and duck < 0.99 else 1.0
                speed = DUCK_ATTACK_S if target < self.level else DUCK_RELEASE_S
                step = max(1.0 - duck, 0.05) * dt / max(speed, 1e-3)
                if abs(target - self.level) <= step:
                    self.level = target
                else:
                    self.level += step if target > self.level else -step
                if self.force_off and self.level < 1.0:
                    self.level = 1.0                   # 스피커 전환 중엔 천천히 말고 즉시
                push = set()
                if self.push.is_set():
                    self.push.clear()
                    push, self.push_groups = self.push_groups, set()
                tick += 1
                # 목소리 때 줄이는 중, 소리를 바꿨을 때, 그리고 0.5초마다 (새로 켠 앱·장치 전환 뒤 낮아진 볼륨 맞추기)
                if self.level != last or self.level < 1.0 or push or self.release or tick % 10 == 0:
                    try:
                        self._apply(push)
                    except Exception as e:
                        log("볼륨 조절 오류:", e)
                    last = self.level
                time.sleep(dt)
        finally:
            self.restore()
            comtypes.CoUninitialize()


# ───────────────────────── 오디오 장치 ─────────────────────────

def device_key(name):
    """'스피커(MCHOSE V9 Turbo+)' → 'MCHOSE V9 Turbo+'. 스피커와 마이크가 같은 장치인지 맞추는 데 씀."""
    if "(" in name and name.endswith(")"):
        return name[name.index("(") + 1:-1]
    return name


def mic_name(settings):
    return settings.MIC_NAME or settings.DEVICE_NAME


def find_device(kind, name):
    import sounddevice as sd
    wasapi = next(i for i, h in enumerate(sd.query_hostapis()) if "WASAPI" in h["name"])
    for i, d in enumerate(sd.query_devices()):
        if d["hostapi"] != wasapi or name.lower() not in d["name"].lower():
            continue
        if kind == "input" and d["max_input_channels"] > 0:
            return i
        if kind == "output" and d["max_output_channels"] > 0:
            return i
    raise RuntimeError(L(f"'{name}' {'마이크' if kind == 'input' else '스피커'}를 찾지 못했어요. 장치 연결을 확인하세요.",
                         f"Could not find the {'microphone' if kind == 'input' else 'speaker'} '{name}'. Check the connection."))


def open_stream(proc, out_ch):
    """48kHz로 처리. 장치가 44.1kHz 등 다른 샘플레이트면 Windows가 자동으로 변환."""
    import sounddevice as sd
    devices = (find_device("input", mic_name(proc.S)), find_device("output", proc.S.DEVICE_NAME))
    last = None
    for auto in (True, False):
        wasapi = sd.WasapiSettings(exclusive=False, auto_convert=auto)
        try:
            return sd.Stream(
                device=devices,
                samplerate=SAMPLE_RATE,
                blocksize=BLOCK,
                channels=(1, out_ch),
                dtype="float32",
                latency="low",
                extra_settings=(wasapi, wasapi),
                callback=proc.callback,
            )
        except Exception as e:
            last = e
    raise last


class DeviceWatcher(threading.Thread):
    """헤드셋 연결/해제와 독 상태를 감시하고, 기본 스피커를 자동으로 바꿈.

    - present: Windows에 헤드셋 장치(동글)가 있는지 → 오디오 연결/해제
    - worn:    헤드셋을 독에서 빼서 쓰는 중인지 (마이크 신호로 판단) → 기본 스피커 전환
    """

    def __init__(self, settings, on_change, mic_state, on_worn=None, before_switch=None):
        super().__init__(daemon=True)
        self.before_switch = before_switch  # 기본 스피커를 바꾸기 직전에 호출 (낮춘 볼륨 되돌리기)
        self.S = settings
        self.on_change = on_change         # on_change(present: bool)
        self.mic_state = mic_state         # () -> None/True/False
        self.on_worn = on_worn             # on_worn(worn: bool)
        self.running = True
        self.present = None
        self.worn = None
        self.startup = True                # 시작 후 아직 기본 스피커를 헤드셋 상태에 맞춰 보지 않음
        self.speakers = {}                 # 지금 사용 가능한 스피커 {id: 이름} (트레이 메뉴용)
        self.mics = {}                     # 지금 사용 가능한 마이크 {id: 이름}

    @staticmethod
    def _find(devs, name):
        return next((i for i, n in devs.items() if name and name.lower() in n.lower()), None)

    @staticmethod
    def set_default(dev_id):
        from pycaw.constants import ERole
        from pycaw.pycaw import AudioUtilities
        AudioUtilities.SetDefaultDevice(dev_id, roles=[ERole.eConsole, ERole.eMultimedia, ERole.eCommunications])

    @staticmethod
    def default_id():
        """지금 기본 스피커의 장치 ID (없으면 None)."""
        from pycaw.pycaw import AudioUtilities
        try:
            return AudioUtilities.GetDeviceEnumerator().GetDefaultAudioEndpoint(0, 1).GetId()   # 재생, 멀티미디어
        except Exception:
            return None

    def _sync_default(self, devs, headset, worn):
        """기본 스피커가 '정해 둔 두 장치 중 지금 상태와 반대쪽'일 때만 맞게 바꿈.
        사용자가 직접 고른 다른 스피커(예: 모니터 스피커)는 건드리지 않음."""
        if not self.S.AUTO_SWITCH or not self.S.FALLBACK_SPEAKER or headset is None:
            return
        fallback = self._find(devs, self.S.FALLBACK_SPEAKER)
        if fallback is None or fallback == headset:
            return
        target, other = (headset, fallback) if worn else (fallback, headset)
        if self.default_id() != other:
            return
        if self.before_switch:
            try:
                self.before_switch()
            except Exception as e:
                log("볼륨 되돌리기 오류:", e)
        self.set_default(target)
        log(f"시작할 때 기본 스피커를 헤드셋 상태에 맞춤 → {devs[target]}")

    def _scan(self, flow=0):
        """flow 0 = 재생 장치(스피커), 1 = 녹음 장치(마이크). 사용 가능한 것만."""
        import warnings
        from pycaw.pycaw import AudioUtilities
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            devs = AudioUtilities.GetAllDevices(data_flow=flow, device_state=1)
        return {d.id: d.FriendlyName or "" for d in devs}

    def run(self):
        import comtypes
        comtypes.CoInitialize()
        try:
            while self.running:
                try:
                    devs = self._scan(0)
                    self.speakers = devs
                    self.mics = self._scan(1)
                    headset = self._find(devs, self.S.DEVICE_NAME)
                    present = headset is not None and self._find(self.mics, mic_name(self.S)) is not None
                    if present != self.present:
                        log("헤드셋 장치 연결됨" if present else "헤드셋 장치 연결 해제됨")
                        self.present = present
                        self.on_change(present)

                    mic = self.mic_state()
                    worn = (mic is True) if present else False
                    if (not present or mic is not None) and worn != self.worn:
                        if self.S.AUTO_SWITCH and self.worn is not None:
                            target = headset if worn else self._find(devs, self.S.FALLBACK_SPEAKER)
                            if not worn and not self.S.FALLBACK_SPEAKER:
                                pass                           # 헤드셋을 뺐을 때 바꿀 스피커를 정하지 않음
                            elif target:
                                if self.before_switch:
                                    try:
                                        self.before_switch()
                                    except Exception as e:
                                        log("볼륨 되돌리기 오류:", e)
                                self.set_default(target)
                                log(f"기본 스피커 → {devs[target]}")
                            else:
                                log(f"'{self.S.FALLBACK_SPEAKER}' 스피커를 찾지 못해 전환하지 않았어요")
                        log("헤드셋 착용 (독에서 뺌)" if worn else "헤드셋 독에 있음")
                        self.worn = worn
                        if self.on_worn:
                            self.on_worn(worn)
                    # 시작할 때 한 번: 헤드셋 상태를 처음 알게 되면 기본 스피커가 상태와 맞는지 확인
                    # (헤드셋을 쓴 채로 PC를 끄고 독에 올린 뒤 켜면, 기본 장치가 헤드셋으로 남아 있음)
                    if self.startup and present and mic is not None:
                        self.startup = False
                        self._sync_default(devs, headset, worn)
                except Exception as e:
                    log("장치 감시 오류:", e)
                time.sleep(1.5)
        finally:
            comtypes.CoUninitialize()


# ───────────────────────── 자동 실행 ─────────────────────────
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "HeadsetManager"
OLD_RUN_NAME = "AmbientSound"          # 예전 이름 (옮길 때 지움)


def autostart_command():
    if FROZEN:
        return f'"{Path(sys.executable).resolve()}"'
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")
    return f'"{pyw if pyw.exists() else exe}" "{Path(__file__).resolve()}"'


def autostart_enabled():
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            winreg.QueryValueEx(k, RUN_NAME)
            return True
    except OSError:
        return False


def set_autostart(on):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        try:
            winreg.DeleteValue(k, OLD_RUN_NAME)          # 예전 '주변 소리' 자동 실행
        except OSError:
            pass
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, autostart_command())
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except OSError:
                pass


# ───────────────────────── 트레이 + 설정 창 ─────────────────────────

class VolumeOSD:
    """게임 소리·브라우저 소리를 같이 보여 주는 표시. 주 모니터 가운데 아래에 잠깐 뜸.
    방금 조절한 쪽은 밝게. 게임에서 포커스를 빼앗지 않고(활성화 안 함) 마우스 클릭도 통과시킴."""

    BG, ON, OFF, BAR_ON, BAR_OFF, TRACK = "#202020", "#ffffff", "#8a8a8a", "#2ecc71", "#4f7a60", "#3a3a3a"

    def __init__(self, root, scale):
        import tkinter as tk
        self.root, self.scale = root, scale
        px = self.px = lambda v: int(round(v * scale))
        self.w, self.h = px(430), px(96)
        t = tk.Toplevel(root)
        t.withdraw()
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.attributes("-alpha", 0.9)
        t.configure(bg=self.BG)
        self.c = tk.Canvas(t, width=self.w, height=self.h, bg=self.BG, highlightthickness=0)
        self.c.pack()
        self.win = t
        self._hide_job = None
        self._styled = False

    def _style(self):
        # 활성화하지 않음 + 작업 표시줄에 안 나옴 + 클릭 통과
        hwnd = ctypes.windll.user32.GetParent(self.win.winfo_id()) or self.win.winfo_id()
        GWL_EXSTYLE = -20
        ex = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, ex | 0x08000000 | 0x80 | 0x20 | 0x80000 | 0x8)
        self.hwnd = hwnd
        self._styled = True

    def show(self, rows, active=0, footer=""):
        """rows = [(이름, 0~1), ...]"""
        u32 = ctypes.windll.user32
        px, c = self.px, self.c
        sw, sh = u32.GetSystemMetrics(0), u32.GetSystemMetrics(1)      # 주 모니터 (DPI 인식 → 실제 픽셀)
        x, y = (sw - self.w) // 2, int(sh * 0.80)
        c.delete("all")
        bx0, bx1 = px(225), self.w - px(16)
        for i, (name, v) in enumerate(rows):
            on = i == active
            cy = px(20) + i * px(30)
            col = self.ON if on else self.OFF
            c.create_text(px(14), cy, text=("▶ " if on else "   ") + name, fill=col, anchor="w",
                          font=("Malgun Gothic", 12, "bold" if on else "normal"))
            c.create_text(bx0 - px(8), cy, text=f"{round(v * 100)}%", fill=col, anchor="e",
                          font=("Malgun Gothic", 12, "bold" if on else "normal"))
            c.create_rectangle(bx0, cy - px(4), bx1, cy + px(4), fill=self.TRACK, width=0)
            c.create_rectangle(bx0, cy - px(4), bx0 + int((bx1 - bx0) * v), cy + px(4),
                               fill=self.BAR_ON if on else self.BAR_OFF, width=0)
        if footer:
            c.create_text(self.w // 2, self.h - px(14), text=footer, fill=self.OFF, font=("Malgun Gothic", 9))
        self.win.geometry(f"{self.w}x{self.h}+{x}+{y}")
        if not self._styled:
            self.win.update_idletasks()
            self._style()
        u32.ShowWindow(self.hwnd, 4)                     # SW_SHOWNOACTIVATE
        c.update_idletasks()                             # 쌓인 일이 있어도 막대·숫자를 바로 다시 그림
        u32.SetWindowPos(self.hwnd, -1, x, y, self.w, self.h, 0x0010 | 0x0040)   # 맨 위, 활성화 안 함
        if self._hide_job:
            self.root.after_cancel(self._hide_job)
        self._hide_job = self.root.after(1500, self.hide)

    def hide(self):
        self._hide_job = None
        if self._styled:
            ctypes.windll.user32.ShowWindow(self.hwnd, 0)


def make_icon(on, connected=True):
    from PIL import Image, ImageDraw
    s = 64
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    color = (46, 204, 113, 255) if on and connected else (140, 140, 140, 255)
    d.arc((8, 6, 56, 54), 180, 360, fill=color, width=7)             # 헤드밴드
    d.rounded_rectangle((4, 30, 20, 58), 5, fill=color)              # 왼쪽 이어컵
    d.rounded_rectangle((44, 30, 60, 58), 5, fill=color)             # 오른쪽 이어컵
    if on and connected:                                             # 소리 표시
        d.arc((22, 34, 42, 54), 300, 60, fill=color, width=3)
    if not connected:                                                # 연결 안 됨: 빨간 사선
        d.line((6, 58, 58, 6), fill=(231, 76, 60, 255), width=7)
    return img


class App:
    def __init__(self, settings, start_on):
        import tkinter as tk
        self.tk = tk
        self.S = settings
        self.cmds = queue.Queue()
        prev = ctypes.windll.user32.GetForegroundWindow()
        self.root = tk.Tk()
        self.root.withdraw()
        self.root.update()
        if prev and ctypes.windll.user32.GetForegroundWindow() != prev:
            ctypes.windll.user32.SetForegroundWindow(prev)     # 숨은 창이 게임 등에서 포커스를 가져가지 않게
        self.root.title(app_name())
        self.ui_scale = max(1.0, self.root.winfo_fpixels("1i") / 96)    # 화면 배율 (200%면 2.0)
        # 설치/제거 프로그램이나 Windows 종료가 창 닫기를 요청하면 정상 종료 (다른 앱 볼륨 되돌리기)
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.win = None

        self.proc = Processor(2, settings)
        self.proc.enabled = start_on
        self.osd = VolumeOSD(self.root, self.ui_scale)
        self.kp_target, self._kp_job = "game", None      # 키패드 숫자로 맞출 대상
        self.ducker = Ducker(self.proc)
        atexit.register(self.ducker.restore)
        self.stream = None
        self.headset_present = False
        self._retry = 0
        self._audio_job = None             # 예약된 오디오 연결 시도
        self._menu_job = None              # 예약된 트레이 메뉴 다시 만들기
        self.watcher = DeviceWatcher(
            settings,
            on_change=lambda present: self.cmds.put(("device", present)),
            mic_state=lambda: self.proc.mic_alive if self.stream is not None else None,
            on_worn=lambda worn: self.cmds.put("icon"),
            before_switch=self._before_switch,
        )

    def _before_switch(self):
        """스피커를 바꾸기 전: 다른 앱 볼륨을 즉시 원래대로 (장치 감시 스레드에서 호출)."""
        self.ducker.force_off = True
        self.ducker.restore()
        threading.Timer(3.0, lambda: setattr(self.ducker, "force_off", False)).start()

    # --- 오디오 연결 (헤드셋을 빼고 꽂아도 다시 연결) ---
    def schedule_audio(self, ms):
        """ms 뒤에 오디오 연결 시도. 예약은 하나만 (다시 시도가 여러 갈래로 늘어나지 않게)."""
        if self._audio_job:
            self.root.after_cancel(self._audio_job)
        self._audio_job = self.root.after(ms, self.start_audio)

    def start_audio(self):
        self._audio_job = None
        if self.stream is not None or not self.headset_present:
            return
        import sounddevice as sd
        try:
            sd._terminate()                # 장치 목록 새로 읽기
            sd._initialize()
            self.proc.mic_alive = None
            self.proc._nz_run = 0
            self.proc._last_signal = self.proc.t
            self.stream = open_stream(self.proc, 2)
            self.stream.start()
            lat = self.stream.latency
            log(f"오디오 연결. 지연: 입력 {lat[0]*1000:.0f}ms + 미리 듣기 {self.S.LOOKAHEAD_MS}ms "
                f"+ 출력 {lat[1]*1000:.0f}ms")
            self._retry = 0
        except Exception as e:
            self.stream = None
            self._retry += 1
            if self._retry <= 10 or self._retry % 20 == 0:          # 기록이 너무 쌓이지 않게 (10번 뒤엔 10분마다)
                log(f"오디오 연결 실패 ({self._retry}번째):", e)
            # 처음 10번은 2초마다, 그 뒤로도 30초마다 계속 다시 시도 (절전에서 깨어날 때 등)
            self.schedule_audio(2000 if self._retry < 10 else 30000)
        self.update_icon()

    def stop_audio(self):
        if self.stream is not None:
            try:
                self.stream.abort()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
            log("오디오 연결 끊음")
        self.proc.voice_active = False     # 다른 앱 볼륨 되돌리기
        self.update_icon()

    @property
    def connected(self):
        return self.stream is not None

    # --- 공통 동작 ---
    def set_enabled(self, on):
        self.proc.enabled = on
        self.update_icon()
        import winsound
        threading.Thread(target=winsound.Beep, args=((1200, 80) if on else (600, 80)), daemon=True).start()
        if self.win is not None:
            self.win_enabled.set(on)

    def toggle(self):
        self.set_enabled(not self.proc.enabled)

    VOL_KEY = {"game": "GAME_VOLUME", "browser": "BROWSER_VOLUME"}

    def vol_change(self, group, delta=None, value=None, osd=True):
        """게임/브라우저 소리를 delta만큼 바꾸거나 value로 맞춤 (단축키). group='keypad'면 키패드 대상."""
        if group == "keypad":
            group = self.kp_target
            self._kp_touch()
        key = self.VOL_KEY[group]
        cur = float(self.S.values.get(key, 1.0))
        new = value if value is not None else cur + delta
        new = round(float(np.clip(new, 0.0, 1.0)), 2)
        self.S.values[key] = new
        self.S.save_later()
        self.ducker.push_groups.add(group)
        self.ducker.push.set()
        if osd:
            self.show_osd(group)
        self.update_menu_later()

    def update_menu_later(self, ms=500):
        """트레이 메뉴를 ms 뒤에 한 번만 다시 만듦. 메뉴 전체를 만드는 데 약 70ms가 걸려서,
        휠을 굴릴 때마다 만들면 할 일이 밀려 볼륨 표시 숫자가 휠을 멈춘 뒤에야 바뀌었음."""
        if self._menu_job:
            self.root.after_cancel(self._menu_job)
        self._menu_job = self.root.after(ms, self._update_menu_now)

    def _update_menu_now(self):
        self._menu_job = None
        if hasattr(self, "icon"):
            self.icon.update_menu()

    def show_osd(self, active):
        self.osd.show([(L("게임 소리", "Game"), float(self.S.GAME_VOLUME)),
                       (L("브라우저 소리", "Browser"), float(self.S.BROWSER_VOLUME))],
                      0 if active == "game" else 1,
                      L(f"키패드 숫자: {'게임' if self.kp_target == 'game' else '브라우저'}",
                        f"Numpad digits: {'Game' if self.kp_target == 'game' else 'Browser'}"))

    def kp_toggle(self):
        """Ctrl+Alt+키패드 Enter: 키패드 숫자로 맞출 대상을 게임 ↔ 브라우저로. 5초 동안 안 쓰면 게임으로."""
        self.kp_target = "browser" if self.kp_target == "game" else "game"
        self._kp_touch()
        self.show_osd(self.kp_target)

    def _kp_touch(self):
        if self._kp_job:
            self.root.after_cancel(self._kp_job)
            self._kp_job = None
        if self.kp_target != "game":
            self._kp_job = self.root.after(5000, self._kp_reset)

    def _kp_reset(self):
        self._kp_job = None
        self.kp_target = "game"

    def set_passthrough(self, on):
        self.S.set("PASSTHROUGH", bool(on))
        log("주변 목소리 들려주기:", "켬" if on else "끔")
        self.update_icon()
        if self.win is not None:
            self.win_pass.set(bool(on))

    def update_icon(self):
        if not hasattr(self, "icon"):
            return
        on = self.proc.enabled
        docked = self.watcher.worn is False
        self.icon.icon = make_icon(on, self.connected and not docked)
        if not self.connected:
            state = L("헤드셋 연결 안 됨", "Headset not connected")
        elif docked:
            state = L("헤드셋이 독에 있음", "Headset on dock")
        else:
            state = L("말하면 줄이기 켜짐", "Ducking on") if on else L("말하면 줄이기 꺼짐", "Ducking off")
        self.icon.title = f"{app_name()} {APP_VERSION}: {state} ({self.S.HOTKEY_TOGGLE.upper()})"
        self.icon.update_menu()

    def headset_menu(self):
        """헤드셋(주변 소리를 들려줄 스피커) 선택."""
        from pystray import MenuItem as Item
        names = sorted(set(self.watcher.speakers.values()))
        if not names:
            return [Item(L("(스피커 없음)", "(no speakers)"), None, enabled=False)]
        cur = self.S.DEVICE_NAME.lower()
        return [Item(n, (lambda n: lambda icon, item: self.cmds.put(("headset", device_key(n))))(n),
                     checked=lambda i, n=n: bool(cur) and cur in n.lower(), radio=True) for n in names]

    def mic_menu(self):
        """마이크 선택. 기본은 헤드셋과 같은 장치."""
        from pystray import Menu, MenuItem as Item
        names = sorted(set(self.watcher.mics.values()))
        cur = self.S.MIC_NAME.lower()
        items = [Item(L("헤드셋과 같은 장치 (자동)", "Same device as headset (auto)"), lambda icon, item: self.cmds.put(("mic", "")),
                      checked=lambda i: not self.S.MIC_NAME, radio=True), Menu.SEPARATOR]
        items += [Item(n, (lambda n: lambda icon, item: self.cmds.put(("mic", device_key(n))))(n),
                       checked=lambda i, n=n: bool(cur) and cur in n.lower(), radio=True) for n in names]
        return items

    def exclude_menu(self):
        """게임 소리 조절에서 뺄 프로그램 (체크 = 뺌). 지금 소리를 내는 앱 + 이미 뺀 앱."""
        from pystray import Menu, MenuItem as Item
        try:
            import comtypes
            comtypes.CoInitialize()
            running = self.ducker.app_names()
        except Exception as e:
            log("앱 목록 오류:", e)
            running = set()
        me = Path(sys.executable).name.lower()
        names = {n.lower(): n for n in running if n.lower() != me}
        for n in game_excluded(self.S):
            if n in names or n not in BROWSERS:          # 실행 중이 아닌 기본 브라우저는 목록에 안 보임
                names.setdefault(n, n)
        ex = game_excluded(self.S)

        def label(n):
            return f"{BROWSERS[n]} ({n})" if n in BROWSERS else names[n]     # 원래 대소문자로 보여 줌

        def toggle(n):
            return lambda icon, item: self.cmds.put(("exclude", n, n not in game_excluded(self.S)))

        items = [Item(L("체크한 프로그램은 '브라우저 소리'로 조절돼요 (Alt+볼륨 휠)",
                        "Checked apps follow the Browser volume (Alt + volume wheel)"), None, enabled=False),
                 Item(L("체크 안 한 프로그램은 '게임 소리'예요 (Ctrl+볼륨 휠)",
                        "Unchecked apps follow the Game volume (Ctrl + volume wheel)"), None, enabled=False),
                 Item(L("(주요 브라우저는 처음부터 체크돼 있어요)", "(Major browsers are checked by default)"), None, enabled=False),
                 Menu.SEPARATOR]
        if not names:
            items.append(Item(L("(지금 소리를 내는 프로그램 없음)", "(no apps playing sound right now)"), None, enabled=False))
        for key in sorted(names, key=lambda k: (k not in ex, label(k).lower())):
            items.append(Item(label(key), toggle(key), checked=lambda i, k=key: k in game_excluded(self.S)))
        return items

    def skip_menu(self):
        """게임·브라우저 소리 조절에서 뺄 프로그램 (체크 = 뺌). 지금 소리를 내는 앱 + 이미 뺀 앱."""
        from pystray import Menu, MenuItem as Item
        try:
            import comtypes
            comtypes.CoInitialize()
            running = self.ducker.app_names()
        except Exception as e:
            log("앱 목록 오류:", e)
            running = set()
        me = Path(sys.executable).name.lower()
        names = {n.lower(): n for n in running if n.lower() != me}
        skip = lambda: {n.lower() for n in self.S.values.get("VOLUME_SKIP", [])}
        for n in skip():
            names.setdefault(n, n)

        def label(n):
            return f"{BROWSERS[n]} ({n})" if n in BROWSERS else names[n]

        def toggle(n):
            return lambda icon, item: self.cmds.put(("skip", n, n not in skip()))

        items = [Item(L("체크한 프로그램은 게임·브라우저 소리 조절에서 빠져요",
                        "Checked apps are left out of Game/Browser volume control"), None, enabled=False),
                 Item(L("(볼륨은 지금 그대로, 목소리 낼 때 줄이기는 그대로 해요)",
                        "(their volume stays as is; they are still lowered while you talk)"), None, enabled=False),
                 Menu.SEPARATOR]
        if not names:
            items.append(Item(L("(지금 소리를 내는 프로그램 없음)", "(no apps playing sound right now)"), None, enabled=False))
        for key in sorted(names, key=lambda k: (k not in skip(), label(k).lower())):
            items.append(Item(label(key), toggle(key), checked=lambda i, k=key: k in skip()))
        return items

    def set_skip(self, name, on):
        name = name.lower()
        lst = [n for n in self.S.values.get("VOLUME_SKIP", []) if n.lower() != name]
        if on:
            lst.append(name)                      # 볼륨은 지금 그대로 둠
        else:
            self.ducker.release.add(name)         # 다시 넣으면 그 그룹 소리 크기로 맞춤
        self.S.values["VOLUME_SKIP"] = lst
        self.S.save_later()
        log(f"{'소리 조절에서 뺌' if on else '소리 조절에 다시 넣음'}: {name}")
        self.icon.update_menu()

    def set_excluded(self, name, on):
        name = name.lower()
        exc = [n for n in self.S.GAME_EXCLUDE if n.lower() != name]
        inc = [n for n in self.S.GAME_INCLUDE if n.lower() != name]
        if on:
            if name not in BROWSERS:
                exc.append(name)
        elif name in BROWSERS:
            inc.append(name)
        self.S.values["GAME_EXCLUDE"], self.S.values["GAME_INCLUDE"] = exc, inc
        self.S.save_later()
        self.ducker.release.add(name)           # 옮긴 그룹의 소리 크기로 맞춤
        log(f"{'브라우저 소리로 옮김' if on else '게임 소리로 옮김'}: {name}")
        self.icon.update_menu()

    def reconnect(self):
        """장치를 바꿨을 때: 오디오를 끊고 장치 감시가 새 장치로 다시 연결하게 함."""
        self.stop_audio()
        self.watcher.present = None
        self.watcher.worn = None           # 장치를 바꾼 직후엔 스피커 자동 전환을 하지 않음
        self.update_icon()

    def fallback_menu(self):
        """헤드셋을 뺐을 때 쓸 스피커 선택 메뉴 (지금 연결된 스피커 목록)."""
        from pystray import MenuItem as Item
        hs = self.S.DEVICE_NAME.lower()
        names = sorted({n for n in self.watcher.speakers.values() if not hs or hs not in n.lower()})
        cur = self.S.FALLBACK_SPEAKER.lower()

        def pick(name):
            return lambda icon, item: self.cmds.put(("fallback", name))

        items = [Item(L("(바꾸지 않음)", "(don't switch)"), pick(""), checked=lambda i: not cur, radio=True)]
        if not names:
            items.append(Item(L("(다른 스피커 없음)", "(no other speakers)"), None, enabled=False))
        return items + [Item(n, pick(n), checked=lambda i, n=n: bool(cur) and cur in n.lower(), radio=True)
                        for n in names]

    def quit(self):
        self._quitting = True
        try:
            self.icon.stop()
        except Exception:
            pass
        self.root.quit()

    # --- 트레이 ---
    def build_tray(self):
        import pystray
        from pystray import Menu, MenuItem as Item
        post = lambda c: (lambda icon, item: self.cmds.put(c))
        T = lambda ko, en: (lambda i: L(ko, en))                        # 언어를 바꾸면 바로 바뀌는 메뉴 글자

        menu = Menu(
            Item(lambda i: f"{app_name()} {APP_VERSION}", None, enabled=False),     # 설치된 버전
            Item(T("⚙ 설정 창 열기...", "⚙ Open settings..."), post("window"), default=True),   # 트레이 아이콘 왼쪽 클릭도
            Menu.SEPARATOR,
            Item(T("말하면 다른 소리 줄이기", "Lower other sounds while I talk"), post("toggle"),
                 checked=lambda i: self.proc.enabled),
            Item(T("헤드셋으로 주변 목소리 들려주기", "Play nearby voices in my headset"), post("passthrough"),
                 checked=lambda i: bool(self.S.PASSTHROUGH)),
            Menu.SEPARATOR,
            Item(lambda i: L(f"게임 소리 {round(float(self.S.GAME_VOLUME) * 100)}% → 100%로 되돌리기",
                             f"Game volume {round(float(self.S.GAME_VOLUME) * 100)}% → reset to 100%"),
                 lambda icon, item: self.cmds.put(("vol", "game", None, 1.0))),
            Item(lambda i: L(f"브라우저 소리 {round(float(self.S.BROWSER_VOLUME) * 100)}% → 100%로 되돌리기",
                             f"Browser volume {round(float(self.S.BROWSER_VOLUME) * 100)}% → reset to 100%"),
                 lambda icon, item: self.cmds.put(("vol", "browser", None, 1.0))),
            Menu.SEPARATOR,
            Item(T("프로그램별 소리", "Per-app sound"), Menu(
                Item(T("브라우저 소리로 조절할 프로그램", "Apps controlled as Browser volume"), Menu(self.exclude_menu)),
                Item(T("소리 조절에서 뺄 프로그램", "Apps left out of volume control"), Menu(self.skip_menu)))),
            Item(T("장치", "Devices"), Menu(
                Item(T("헤드셋 선택", "Headset"), Menu(self.headset_menu)),
                Item(T("마이크 선택", "Microphone"), Menu(self.mic_menu)),
                Item(T("헤드셋을 뺐을 때 쓸 스피커", "Speaker to use when the headset is off"), Menu(self.fallback_menu)),
                Item(T("헤드셋 연결 시 스피커 자동 전환", "Switch speakers automatically"), post("autoswitch"),
                     checked=lambda i: bool(self.S.AUTO_SWITCH)),
                Item(T("장치 고르기 창 열기...", "Open device setup..."), post("setup")))),
            Menu.SEPARATOR,
            Item(T("종료", "Quit"), post("quit")),
        )
        self.icon = pystray.Icon("headset_manager", make_icon(self.proc.enabled), app_name(), menu)
        self.icon.run_detached()
        self.update_icon()

    def poll(self):
        """명령 큐 처리 (50ms마다). 명령 하나에서 오류가 나도 다음 명령과 다음 차례는 계속 처리."""
        try:
            while True:
                try:
                    c = self.cmds.get_nowait()
                except queue.Empty:
                    break
                try:
                    if self._handle_cmd(c) == "quit":
                        return
                except Exception:
                    log(f"명령 처리 오류 ({c!r}):\n" + traceback.format_exc())
            # 스트림이 오류로 멈췄으면 다시 연결
            if self.stream is not None and not self.stream.active:
                log("오디오가 멈춰서 다시 연결해요")
                self.stop_audio()
                if self.headset_present:
                    self.schedule_audio(1500)
        except Exception:
            log("명령 처리 오류:\n" + traceback.format_exc())
        finally:
            if not getattr(self, "_quitting", False):
                self.root.after(50, self.poll)

    def _handle_cmd(self, c):
        """명령 하나 처리. 종료 명령이면 'quit'."""
        if isinstance(c, tuple) and c[0] == "device":
            self.headset_present = c[1]
            if c[1]:
                self._retry = 0
                self.schedule_audio(1500)   # 장치가 자리 잡을 때까지 잠깐 기다림
            else:
                self.stop_audio()
        elif isinstance(c, tuple) and c[0] in ("headset", "mic"):
            key = "DEVICE_NAME" if c[0] == "headset" else "MIC_NAME"
            if self.S.values.get(key) != c[1]:
                self.S.set(key, c[1])
                log(f"{'헤드셋' if c[0] == 'headset' else '마이크'} 변경 → {c[1] or '헤드셋과 같은 장치'}")
                self.reconnect()
        elif isinstance(c, tuple) and c[0] == "fallback":
            self.S.set("FALLBACK_SPEAKER", c[1])
            self.icon.update_menu()
        elif c == "icon":
            self.update_icon()
        elif isinstance(c, tuple) and c[0] == "vol":
            self.vol_change(c[1], delta=c[2], value=c[3])
        elif c == "kp_toggle":
            self.kp_toggle()
        elif isinstance(c, tuple) and c[0] == "exclude":
            self.set_excluded(c[1], c[2])
        elif isinstance(c, tuple) and c[0] == "skip":
            self.set_skip(c[1], c[2])
        elif c == "passthrough":
            self.set_passthrough(not self.S.PASSTHROUGH)
        elif c == "hotkey_bound":
            self.update_icon()
        elif c == "starton":
            self.S.set("START_ON", not self.S.START_ON)
            self.icon.update_menu()
        elif isinstance(c, tuple) and c[0] == "lang":
            global LANG
            self.S.set("LANGUAGE", c[1])
            LANG = detect_lang(c[1])
            log("언어:", c[1], "→", LANG)
            reopen = self.win is not None
            self.close_settings()               # 열린 설정 창은 새 언어로 다시 열기
            self.root.title(app_name())
            self.update_icon()
            if reopen:
                self.open_settings("general")
        elif c == "autoswitch":
            self.S.set("AUTO_SWITCH", not self.S.AUTO_SWITCH)
            self.icon.update_menu()
        elif c == "toggle":
            self.toggle()
        elif c == "setup":
            self.first_setup()
        elif c == "settings":
            self.open_settings("sound")
        elif c == "window":
            self.open_settings()
        elif c == "autostart":
            on = not autostart_enabled()
            set_autostart(on)
            self.icon.update_menu()
            self.icon.notify(L("윈도우를 켤 때 자동으로 실행돼요.", "It will start with Windows.") if on
                             else L("자동 실행을 껐어요.", "It will no longer start with Windows."), app_name())
        elif c == "quit":
            self.quit()
            return "quit"

    # --- 처음 실행: 헤드셋·스피커 고르기 ---
    def first_setup(self):
        """헤드셋을 아직 고르지 않았으면 고르는 창을 띄움 (처음 실행할 때)."""
        tk = self.tk
        from tkinter import ttk
        import comtypes
        if getattr(self, "_setup_win", None) is not None:
            self._setup_win.lift()
            return
        comtypes.CoInitialize()
        speakers = sorted(set(self.watcher._scan(0).values()))
        mics = sorted(set(self.watcher._scan(1).values()))
        try:
            from pycaw.pycaw import AudioUtilities
            default = AudioUtilities.GetSpeakers().FriendlyName if hasattr(AudioUtilities.GetSpeakers(), "FriendlyName") else ""
        except Exception:
            default = ""
        px = lambda v: int(round(v * self.ui_scale))
        w = tk.Toplevel(self.root)
        self._setup_win = w
        w.title(L("헤드셋 매니저 - 처음 설정", "Headset Manager - Setup"))
        w.resizable(False, False)
        w.attributes("-topmost", True)
        f = ttk.Frame(w, padding=px(14))
        f.pack(fill="both")
        ttk.Label(f, text=L("쓸 장치를 골라 주세요. 나중에 트레이 메뉴의 '장치'에서 바꿀 수 있어요.",
                            "Choose your devices. You can change them later in the tray menu under 'Devices'.")).grid(
            row=0, column=0, columnspan=2, sticky="w", pady=(0, px(10)))
        AUTO_MIC = L("헤드셋과 같은 장치 (자동)", "Same device as headset (auto)")
        NO_SWITCH = L("(바꾸지 않음)", "(don't switch)")
        rows = [(L("헤드셋", "Headset"), speakers, default if default in speakers else (speakers[0] if speakers else "")),
                (L("마이크", "Microphone"), [AUTO_MIC] + mics, AUTO_MIC),
                (L("헤드셋을 뺐을 때 쓸 스피커", "Speaker when headset is off"), [NO_SWITCH] + speakers, NO_SWITCH)]
        vars_ = []
        for r, (label, values, cur) in enumerate(rows, start=1):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", padx=(0, px(10)), pady=px(4))
            v = tk.StringVar(value=cur)
            ttk.Combobox(f, textvariable=v, values=values, state="readonly", width=46).grid(row=r, column=1, pady=px(4))
            vars_.append(v)
        ttk.Label(f, text=L("무선 헤드셋은 동글(수신기)의 이름을 고르세요. 헤드셋과 마이크가 같은 장치면 마이크는 '자동'으로 두세요.",
                            "For a wireless headset, pick the dongle (receiver). If the mic is on the same device, leave it on 'auto'."),
                  foreground="#666").grid(row=4, column=0, columnspan=2, sticky="w", pady=(px(6), px(10)))

        def ok():
            hs, mic, fb = (v.get() for v in vars_)
            if not hs:
                return
            self.S.set("DEVICE_NAME", device_key(hs))
            self.S.set("MIC_NAME", "" if mic == AUTO_MIC else device_key(mic))
            self.S.set("FALLBACK_SPEAKER", "" if fb == NO_SWITCH else fb)
            self.S.save()
            log(f"처음 설정: 헤드셋 {hs}, 마이크 {mic}, 뺐을 때 스피커 {fb}")
            close()
            self.reconnect()
            self.icon.notify(L(f"설정했어요. {self.S.HOTKEY_TOGGLE.upper()}로 '말하면 줄이기'를 켜고 끌 수 있어요.",
                               f"All set. Press {self.S.HOTKEY_TOGGLE.upper()} to turn ducking on or off."), app_name())

        def close():
            self._setup_win = None
            w.destroy()

        b = ttk.Frame(f)
        b.grid(row=5, column=0, columnspan=2, sticky="e")
        ttk.Button(b, text=L("나중에", "Later"), command=close).pack(side="right")
        ttk.Button(b, text=L("확인", "OK"), command=ok).pack(side="right", padx=px(8))
        w.protocol("WM_DELETE_WINDOW", close)
        w.update_idletasks()
        w.geometry(f"+{(w.winfo_screenwidth() - w.winfo_width()) // 2}+{(w.winfo_screenheight() - w.winfo_height()) // 3}")
        w.focus_force()

    # --- 설정 창 (탭 4개: 일반 / 프로그램별 소리 / 장치 / 소리 세부) ---
    TABS = ("general", "apps", "devices", "hotkeys", "sound")

    def open_settings(self, tab=None):
        """설정 창. 바꾸면 바로 적용·저장 (확인 버튼 없음). tab: 처음 보여 줄 탭."""
        tk = self.tk
        from tkinter import ttk
        if self.win is not None:
            self.win.deiconify()
            self.win.lift()
            self.win.focus_force()
            if tab in self.TABS:
                self.nb.select(self.TABS.index(tab))
            return
        w = tk.Toplevel(self.root)
        self.win = w
        w.title(f"{app_name()} {APP_VERSION}")
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self.close_settings)
        px = lambda v: int(round(v * self.ui_scale))      # 화면 배율에 맞춘 픽셀 크기
        self._px = px
        self._meter_w, self._meter_h = px(520), px(14)
        nb = ttk.Notebook(w)
        nb.pack(fill="both", expand=True, padx=px(8), pady=(px(8), 0))
        self.nb = nb
        pages = {}
        for key, ko, en in (("general", "일반", "General"), ("apps", "프로그램별 소리", "Per-app sound"),
                            ("devices", "장치", "Devices"), ("hotkeys", "단축키", "Hotkeys"),
                            ("sound", "소리 세부", "Sound details")):
            f = ttk.Frame(nb, padding=px(12))
            nb.add(f, text=L(ko, en))
            pages[key] = f
        self._build_general(pages["general"])
        self._build_apps(pages["apps"])
        self._build_devices(pages["devices"])
        self._build_hotkeys(pages["hotkeys"])
        self._build_sound(pages["sound"])
        bottom = ttk.Frame(w)
        bottom.pack(fill="x", padx=px(12), pady=px(8))
        ttk.Button(bottom, text=L("닫기", "Close"), command=self.close_settings).pack(side="right")
        if tab in self.TABS:
            nb.select(self.TABS.index(tab))
        self._sync_window()
        self.update_meter()
        w.update_idletasks()
        w.geometry(f"+{(w.winfo_screenwidth() - w.winfo_width()) // 2}+{(w.winfo_screenheight() - w.winfo_height()) // 4}")
        w.focus_force()

    # ── 일반 ──
    def _build_general(self, f):
        tk, px = self.tk, self._px
        from tkinter import ttk
        self.win_enabled = tk.BooleanVar(value=self.proc.enabled)
        ttk.Checkbutton(f, text=L("말하면 다른 소리 줄이기", "Lower other sounds while I talk") +
                        f"  ({self.S.HOTKEY_TOGGLE.upper()})", variable=self.win_enabled,
                        command=lambda: self.set_enabled(self.win_enabled.get())).grid(row=0, column=0, columnspan=4, sticky="w")
        self.win_pass = tk.BooleanVar(value=bool(self.S.PASSTHROUGH))
        ttk.Checkbutton(f, text=L("헤드셋으로 주변 목소리 들려주기", "Play nearby voices in my headset"), variable=self.win_pass,
                        command=lambda: self.set_passthrough(self.win_pass.get())).grid(row=1, column=0, columnspan=4, sticky="w",
                                                                                         pady=(px(4), px(10)))
        self.win_vol = {}
        for r, (group, ko, en) in enumerate((("game", "게임 소리", "Game volume"), ("browser", "브라우저 소리", "Browser volume")), start=2):
            ttk.Label(f, text=L(ko, en), width=14).grid(row=r, column=0, sticky="w", pady=px(4))
            var = tk.IntVar(value=round(float(self.S.values[self.VOL_KEY[group]]) * 100))
            lbl = ttk.Label(f, width=5, anchor="e")

            def on_move(v, group=group, var=var, lbl=lbl):
                val = int(round(float(v)))
                lbl.config(text=f"{val}%")
                if abs(val / 100 - float(self.S.values[self.VOL_KEY[group]])) > 0.004:
                    self.vol_change(group, value=val / 100, osd=False)

            ttk.Scale(f, from_=0, to=100, variable=var, length=px(260), command=on_move).grid(row=r, column=1, padx=px(8))
            lbl.grid(row=r, column=2)
            ttk.Button(f, text=L("100%로", "100%"), width=7,
                       command=lambda group=group: self.vol_change(group, value=1.0, osd=False)).grid(row=r, column=3, padx=(px(8), 0))
            lbl.config(text=f"{var.get()}%")
            self.win_vol[group] = (var, lbl)
        ttk.Separator(f).grid(row=4, column=0, columnspan=4, sticky="we", pady=px(10))
        self.win_starton = tk.BooleanVar(value=bool(self.S.START_ON))
        ttk.Checkbutton(f, text=L("실행할 때 '말하면 줄이기' 켜기", "Turn on ducking at start"), variable=self.win_starton,
                        command=lambda: self.S.set("START_ON", bool(self.win_starton.get()))).grid(row=5, column=0, columnspan=4, sticky="w")
        self.win_auto = tk.BooleanVar(value=autostart_enabled())

        def toggle_auto():
            try:
                set_autostart(bool(self.win_auto.get()))
            except Exception as e:
                log("자동 실행 설정 오류:", e)
            self.icon.update_menu()
        ttk.Checkbutton(f, text=L("윈도우 시작 시 자동 실행", "Start with Windows"), variable=self.win_auto,
                        command=toggle_auto).grid(row=6, column=0, columnspan=4, sticky="w", pady=px(4))
        langs = [("auto", L("자동 (Windows 언어)", "Automatic (Windows language)")), ("ko", "한국어"), ("en", "English")]
        row = ttk.Frame(f)
        row.grid(row=7, column=0, columnspan=4, sticky="w", pady=(px(6), 0))
        ttk.Label(row, text="언어 / Language").pack(side="left")
        cur = self.S.values.get("LANGUAGE", "auto")
        var = tk.StringVar(value=dict(langs).get(cur, langs[0][1]))
        cb = ttk.Combobox(row, textvariable=var, values=[n for _, n in langs], state="readonly", width=26)
        cb.pack(side="left", padx=px(8))

        def on_lang(_e=None):
            code = next(c for c, n in langs if n == var.get())
            self.cmds.put(("lang", code))
        cb.bind("<<ComboboxSelected>>", on_lang)

    # ── 프로그램별 소리 ──
    APP_GROUPS = (("game", "게임 소리", "Game"), ("browser", "브라우저 소리", "Browser"), ("skip", "조절 안 함", "Not controlled"))

    def _app_group(self, name):
        if name in {n.lower() for n in self.S.values.get("VOLUME_SKIP", [])}:
            return "skip"
        return "browser" if name in game_excluded(self.S) else "game"

    def _set_app_group(self, name, group):
        if group == "skip":
            if self._app_group(name) != "skip":
                self.set_skip(name, True)
            return
        if self._app_group(name) == "skip":
            self.set_skip(name, False)
        self.set_excluded(name, group == "browser")

    def _build_apps(self, f):
        from tkinter import ttk
        px = self._px
        ttk.Label(f, text=L("지금 소리를 내는 프로그램과 이미 정해 둔 프로그램이에요. 프로그램마다 어느 소리로 조절할지 골라요.",
                            "Apps playing sound now and apps you already set. Choose how each app is controlled."),
                  wraplength=px(470)).pack(anchor="w")
        ttk.Label(f, text=L("게임 소리 = Ctrl+볼륨 휠, 브라우저 소리 = Alt+볼륨 휠, 조절 안 함 = 볼륨을 건드리지 않음 (말할 때 줄이기는 그대로)",
                            "Game = Ctrl + volume wheel, Browser = Alt + volume wheel, Not controlled = volume left as is (still lowered while you talk)"),
                  foreground="#666", wraplength=px(470)).pack(anchor="w", pady=(px(2), px(8)))
        self.apps_box = ttk.Frame(f)
        self.apps_box.pack(fill="both", expand=True)
        ttk.Button(f, text=L("목록 새로 고침", "Refresh list"), command=self._fill_apps).pack(anchor="e", pady=(px(8), 0))
        self._fill_apps()

    def _fill_apps(self):
        tk, px = self.tk, self._px
        from tkinter import ttk
        for c in self.apps_box.winfo_children():
            c.destroy()
        try:
            import comtypes
            comtypes.CoInitialize()
            running = self.ducker.app_names()
        except Exception as e:
            log("앱 목록 오류:", e)
            running = set()
        me = Path(sys.executable).name.lower()
        names = {n.lower(): n for n in running if n.lower() != me}
        for n in list(self.S.GAME_EXCLUDE) + list(self.S.values.get("VOLUME_SKIP", [])):
            names.setdefault(n.lower(), n)
        if not names:
            ttk.Label(self.apps_box, text=L("(지금 소리를 내는 프로그램 없음)", "(no apps playing sound right now)"),
                      foreground="#666").pack(anchor="w")
            return
        labels = [L(ko, en) for _, ko, en in self.APP_GROUPS]
        for r, key in enumerate(sorted(names, key=lambda k: names[k].lower())):
            shown = f"{BROWSERS[key]} ({key})" if key in BROWSERS else names[key]
            ttk.Label(self.apps_box, text=shown, width=30).grid(row=r, column=0, sticky="w", pady=px(2))
            var = tk.StringVar(value=labels[[g for g, _, _ in self.APP_GROUPS].index(self._app_group(key))])
            cb = ttk.Combobox(self.apps_box, textvariable=var, values=labels, state="readonly", width=16)
            cb.grid(row=r, column=1, padx=px(8), pady=px(2))
            cb.bind("<<ComboboxSelected>>",
                    lambda e, key=key, var=var: self._set_app_group(key, self.APP_GROUPS[labels.index(var.get())][0]))

    # ── 장치 ──
    def _build_devices(self, f):
        tk, px = self.tk, self._px
        from tkinter import ttk
        speakers = sorted(set(self.watcher.speakers.values()))
        mics = sorted(set(self.watcher.mics.values()))
        AUTO_MIC = L("헤드셋과 같은 장치 (자동)", "Same device as headset (auto)")
        NO_SWITCH = L("(바꾸지 않음)", "(don't switch)")

        def current(key, options, empty):
            cur = self.S.values.get(key, "").lower()
            if not cur:
                return empty
            return next((o for o in options if cur in o.lower()), self.S.values.get(key, ""))

        rows = [("DEVICE_NAME", L("헤드셋", "Headset"), speakers, None),
                ("MIC_NAME", L("마이크", "Microphone"), [AUTO_MIC] + mics, AUTO_MIC),
                ("FALLBACK_SPEAKER", L("헤드셋을 뺐을 때 쓸 스피커", "Speaker when headset is off"), [NO_SWITCH] + speakers, NO_SWITCH)]
        for r, (key, label, options, empty) in enumerate(rows):
            ttk.Label(f, text=label).grid(row=r, column=0, sticky="w", pady=px(4))
            var = tk.StringVar(value=current(key, options, empty or ""))
            cb = ttk.Combobox(f, textvariable=var, values=options, state="readonly", width=44)
            cb.grid(row=r, column=1, padx=px(8), pady=px(4))

            def on_pick(_e=None, key=key, var=var, empty=empty):
                v = var.get()
                if key == "DEVICE_NAME" and v:
                    self.cmds.put(("headset", device_key(v)))
                elif key == "MIC_NAME":
                    self.cmds.put(("mic", "" if v == empty else device_key(v)))
                elif key == "FALLBACK_SPEAKER":
                    self.cmds.put(("fallback", "" if v == empty else v))
            cb.bind("<<ComboboxSelected>>", on_pick)
        self.win_switch = tk.BooleanVar(value=bool(self.S.AUTO_SWITCH))
        ttk.Checkbutton(f, text=L("헤드셋 연결 시 스피커 자동 전환 (독에 올리면 위 스피커로, 빼면 헤드셋으로)",
                                  "Switch speakers automatically (dock → speaker above, undock → headset)"),
                        variable=self.win_switch,
                        command=lambda: (self.S.set("AUTO_SWITCH", bool(self.win_switch.get())), self.icon.update_menu())
                        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(px(10), 0))
        ttk.Label(f, text=L("무선 헤드셋은 동글(수신기)의 이름을 고르세요.", "For a wireless headset, pick the dongle (receiver)."),
                  foreground="#666").grid(row=4, column=0, columnspan=2, sticky="w", pady=(px(6), 0))

    # ── 단축키 ──
    def _hk_name(self, combo, mods_only=False):
        """'ctrl+alt+volumeup' → 'Ctrl+Alt+볼륨 휠 위'."""
        if not combo:
            return L("(없음)", "(none)")
        names = {"ctrl": "Ctrl", "alt": "Alt", "shift": "Shift", "win": "Win", "enter": "Enter",
                 "volumeup": L("볼륨 휠 위", "Volume up"), "volumedown": L("볼륨 휠 아래", "Volume down"),
                 "volumemute": L("음소거", "Mute"), "space": "Space", "tab": "Tab", "esc": "Esc", "home": "Home",
                 "end": "End", "insert": "Insert", "delete": "Delete", "pageup": "PageUp", "pagedown": "PageDown",
                 "left": "←", "right": "→", "up": "↑", "down": "↓"}
        parts = []
        for p in combo.split("+"):
            if p.startswith("num") and p[3:].isdigit():
                parts.append(L(f"키패드 {p[3:]}", f"Numpad {p[3:]}"))
            else:
                parts.append(names.get(p, p.upper()))
        text = "+".join(parts)
        return text + (L(" + 키패드 0~9", " + Numpad 0-9") if mods_only else "")

    def _build_hotkeys(self, f):
        tk, px = self.tk, self._px
        from tkinter import ttk
        ttk.Label(f, text=L("[바꾸기]를 누른 뒤 원하는 키 조합을 누르세요. 바꾸면 바로 적용돼요.",
                            "Click [Change], then press the key combination you want. Changes apply immediately."),
                  wraplength=px(520)).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, px(8)))
        self.hk_labels = {}
        for r, (key, ko, en, action) in enumerate(self.HOTKEYS, start=1):
            ttk.Label(f, text=L(ko, en)).grid(row=r, column=0, sticky="w", pady=px(3))
            lbl = ttk.Label(f, text="", width=26, relief="solid", anchor="center", padding=(px(4), px(2)))
            lbl.grid(row=r, column=1, padx=px(8), pady=px(3))
            ttk.Button(f, text=L("바꾸기", "Change"), width=8,
                       command=lambda key=key: self._hk_capture(key)).grid(row=r, column=2, pady=px(3))
            ttk.Button(f, text=L("지우기", "Clear"), width=8,
                       command=lambda key=key: self._hk_set(key, "")).grid(row=r, column=3, padx=(px(4), 0), pady=px(3))
            self.hk_labels[key] = lbl
        self.hk_msg = ttk.Label(f, text="", foreground="#c0392b", wraplength=px(520))
        self.hk_msg.grid(row=len(self.HOTKEYS) + 1, column=0, columnspan=4, sticky="w", pady=(px(8), 0))
        ttk.Button(f, text=L("모두 기본값으로", "Reset all to defaults"),
                   command=self._hk_reset).grid(row=len(self.HOTKEYS) + 2, column=0, columnspan=4, sticky="e", pady=(px(8), 0))
        self._hk_refresh()

    def _hk_refresh(self):
        for key, lbl in self.hk_labels.items():
            lbl.config(text=self._hk_name(self.S.values.get(key, ""), mods_only=(key == "HOTKEY_KEYPAD")),
                       foreground="")

    def _hk_capture(self, key):
        """키 조합을 기다림. 기다리는 동안은 이 프로그램의 단축키를 잠깐 해제 (그래야 눌러서 고를 수 있음)."""
        import hotkeys
        if getattr(self, "_capturing", None):
            return
        self._capturing = key
        hotkeys.clear()
        self.hk_msg.config(text="")
        self.hk_labels[key].config(text=L("키를 누르세요... (Esc = 취소)", "Press keys... (Esc = cancel)"), foreground="#2e86de")
        self.win.focus_force()
        self.win.bind("<KeyPress>", self._hk_key)
        self.win.bind("<FocusOut>", self._hk_focus_out)

    def _hk_focus_out(self, _e=None):
        """키를 기다리는 중에 설정 창을 벗어나면(다른 창 클릭, Alt+Esc 등) 기다리기를 취소하고 단축키를 다시 켬.
        안 그러면 창이 뒤로 숨은 채로 이 프로그램의 단축키가 계속 꺼져 있음."""
        def check():
            if not getattr(self, "_capturing", None) or self.win is None:
                return
            try:
                inside = self.win.focus_get() is not None      # 이 프로그램 안 다른 칸으로 옮긴 것뿐이면 그대로
            except Exception:
                inside = False
            if not inside:
                log("단축키 고르기 취소 (설정 창을 벗어남)")
                self._hk_done()
        self.win.after(100, check)                       # 포커스가 옮겨 간 뒤에 확인

    def _hk_key(self, e):
        key = self._capturing
        if not key:
            return
        u32 = ctypes.windll.user32
        down = lambda vk: bool(u32.GetAsyncKeyState(vk) & 0x8000)
        mods = [m for m, vk in (("ctrl", 0x11), ("alt", 0x12), ("shift", 0x10)) if down(vk)]
        if down(0x5B) or down(0x5C):
            mods.append("win")
        vk = e.keycode
        if vk in (0x10, 0x11, 0x12, 0x5B, 0x5C, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5):
            return "break"                                   # 아직 보조 키만 누름 → 기다림
        if vk == 0x1B and not mods:                          # Esc = 취소
            self._hk_done()
            return "break"
        import hotkeys
        rev = {v: k for k, v in hotkeys.VK.items()}
        rev[0x1B] = "esc"                                     # 'escape'가 아니라 'esc'로 (이름 표시와 맞춤)
        if 0x41 <= vk <= 0x5A or 0x30 <= vk <= 0x39:
            name = chr(vk).lower()
        elif 0x70 <= vk <= 0x87:
            name = f"f{vk - 0x6F}"
        else:
            name = rev.get(vk)
        if key == "HOTKEY_KEYPAD":                          # 같이 누를 키만 (숫자는 키패드 0~9 그대로)
            if not mods:
                self.hk_msg.config(text=L("Ctrl, Alt, Shift, Win 중 하나 이상과 키패드 숫자를 같이 눌러 주세요.",
                                          "Press at least one of Ctrl, Alt, Shift or Win together with a numpad digit."))
                return "break"
            if "shift" in mods:                              # Shift+키패드 숫자는 Windows가 방향키(End, ↓ 등)로 바꿔 버림
                self.hk_msg.config(text=L("Shift는 키패드 숫자와 같이 쓸 수 없어요 (Windows가 방향키로 바꿔요). 다른 키를 골라 주세요.",
                                          "Shift can't be used with numpad digits (Windows turns them into arrow keys). Choose other keys."))
                return "break"
            if mods == ["alt"]:                              # Alt+키패드 숫자는 Windows 특수 문자 입력(Alt 코드)
                self.hk_msg.config(text=L("Alt 하나만으로는 안 돼요 (Windows 특수 문자 입력과 겹쳐요). Ctrl이나 Win을 같이 눌러 주세요.",
                                          "Alt alone can't be used (it conflicts with Windows Alt codes). Add Ctrl or Win."))
                return "break"
            self._hk_done()
            self._hk_set(key, "+".join(mods))
            return "break"
        if name is None:
            self.hk_msg.config(text=L("이 키는 쓸 수 없어요. 다른 키를 눌러 주세요.", "This key can't be used. Try another one."))
            return "break"
        if not mods:
            self.hk_msg.config(text=L("Ctrl, Alt, Shift, Win 중 하나 이상과 같이 눌러 주세요 (다른 프로그램에서 그 키를 못 쓰게 되지 않게).",
                                      "Press it together with Ctrl, Alt, Shift or Win (so other apps can still use the key)."))
            return "break"
        self._hk_done()
        self._hk_set(key, "+".join(mods + [name]))
        return "break"

    def _hk_done(self):
        if self.win is not None:
            self.win.unbind("<KeyPress>")
            self.win.unbind("<FocusOut>")
        self._capturing = None
        self.rebind_hotkeys()
        if self.win is not None:
            self._hk_refresh()

    def _hk_combos(self, key, combo):
        """이 설정이 실제로 등록하는 조합들."""
        if not combo:
            return []
        if key == "HOTKEY_KEYPAD":
            return [f"{combo}+num{n}" for n in range(10)]
        return [combo]

    def _hk_set(self, key, combo):
        """단축키 바꾸기: 이 프로그램 안에서 겹치는지, 다른 프로그램이 쓰는지 확인한 뒤 저장하고 바로 다시 등록."""
        import hotkeys
        norm = lambda c: "+".join(sorted(c.split("+")[:-1]) + c.split("+")[-1:]) if c else ""
        mine = {norm(c): k for k2, *_ in self.HOTKEYS if k2 != key
                for k in [k2] for c in self._hk_combos(k2, self.S.values.get(k2, ""))}
        new = self._hk_combos(key, combo)
        clash = next((mine[norm(c)] for c in new if norm(c) in mine), None)
        if clash:
            name = next(L(ko, en) for k, ko, en, _ in self.HOTKEYS if k == clash)
            self.hk_msg.config(text=L(f"'{name}'에서 이미 쓰는 단축키예요.", f"Already used for '{name}'."))
            self._hk_refresh()
            return
        if new:
            hotkeys.clear()                                   # 이 프로그램 것은 잠깐 풀고 다른 프로그램이 쓰는지만 확인
            busy = [c for c in new if not hotkeys.is_free(c)]
            if busy:
                self.rebind_hotkeys()
                self.hk_msg.config(text=L(f"{self._hk_name(busy[0])}은(는) 이미 다른 프로그램이 쓰고 있어요. 다른 조합을 골라 주세요.",
                                          f"{self._hk_name(busy[0])} is already used by another app. Choose another one."))
                self._hk_refresh()
                return
        self.S.set(key, combo)
        log(f"단축키 바꿈: {key} = {combo or '(없음)'}")
        self.hk_msg.config(text="")
        self.rebind_hotkeys()
        self._hk_refresh()

    def _hk_reset(self):
        for key, *_ in self.HOTKEYS:
            self.S.values[key] = OTHER_DEFAULTS.get(key, "")
        self.S.save()
        self.hk_msg.config(text="")
        self.rebind_hotkeys()
        self._hk_refresh()

    # ── 소리 세부 (예전 '소리 세부 설정' 창) ──
    def _build_sound(self, f):
        tk, px = self.tk, self._px
        from tkinter import ttk
        pad = {"padx": px(6), "pady": px(3)}
        self.meter_text = ttk.Label(f, text="", anchor="w")
        self.meter_text.grid(row=0, column=0, columnspan=3, sticky="we")
        self.meter = tk.Canvas(f, height=self._meter_h, width=self._meter_w, highlightthickness=0, bg="#2b2b2b")
        self.meter.grid(row=1, column=0, columnspan=3, pady=(px(2), px(8)))
        self.vars = {}
        r = 1
        for r, (key, label, lo, hi, step, default, unit, desc) in enumerate(SETTINGS_SPEC, start=2):
            if LANG == "en":
                label, unit, desc = SPEC_EN[key]
            ttk.Label(f, text=label, width=26 if LANG == "en" else 20).grid(row=r, column=0, sticky="w", **pad)
            var = tk.DoubleVar(value=self.S.values[key])
            val_lbl = ttk.Label(f, width=9, anchor="e")

            def on_change(v, key=key, var=var, lbl=val_lbl, step=step, unit=unit):
                val = round(round(float(v) / step) * step, 4)
                if float(step).is_integer():
                    val = int(val)
                self.S.set(key, val)
                lbl.config(text=f"{val}{unit}")

            sc = ttk.Scale(f, from_=lo, to=hi, variable=var, length=px(280), command=on_change)
            sc.grid(row=r, column=1, **pad)
            val_lbl.grid(row=r, column=2, sticky="e", **pad)
            on_change(var.get())
            self.vars[key] = var
            self._tooltip(sc, desc)
        if self.proc.denoiser is None:
            ttk.Label(f, text=L("※ AI 잡음 제거를 불러오지 못했어요 (기록 파일 참고)", "※ AI noise removal could not be loaded (see the log file)"),
                      foreground="#c0392b").grid(row=r + 1, column=0, columnspan=3, **pad)
        ttk.Button(f, text=L("기본값으로", "Defaults"), command=self.reset_settings).grid(row=r + 2, column=2, sticky="e", pady=(px(8), 0))

    def _sync_window(self):
        """창을 연 채로 단축키·트레이 메뉴로 바꾼 값을 창에도 보여 줌 (0.5초마다)."""
        if self.win is None:
            return
        try:
            if self.win_enabled.get() != self.proc.enabled:
                self.win_enabled.set(self.proc.enabled)
            if self.win_pass.get() != bool(self.S.PASSTHROUGH):
                self.win_pass.set(bool(self.S.PASSTHROUGH))
            for group, (var, lbl) in self.win_vol.items():
                v = round(float(self.S.values[self.VOL_KEY[group]]) * 100)
                if var.get() != v:
                    var.set(v)
                    lbl.config(text=f"{v}%")
            if self.win_starton.get() != bool(self.S.START_ON):
                self.win_starton.set(bool(self.S.START_ON))
            if self.win_switch.get() != bool(self.S.AUTO_SWITCH):
                self.win_switch.set(bool(self.S.AUTO_SWITCH))
        except Exception as e:
            log("설정 창 갱신 오류:", e)
        self._sync_job = self.win.after(500, self._sync_window)

    def _tooltip(self, widget, text):
        tk = self.tk
        tip = {}

        def show(e):
            hide(e)                                 # 이미 떠 있는 풍선은 먼저 닫음
            t = tk.Toplevel(widget)
            t.wm_overrideredirect(True)
            t.geometry(f"+{e.x_root + 12}+{e.y_root + 12}")
            tk.Label(t, text=text, bg="#ffffe0", relief="solid", borderwidth=1, padx=6, pady=2).pack()
            tip["w"] = t

        def hide(e):
            if tip.get("w"):
                tip["w"].destroy()
                tip["w"] = None

        widget.bind("<Enter>", show)
        widget.bind("<Leave>", hide)

    def reset_settings(self):
        """소리 세부 슬라이더만 기본값으로 (다른 설정은 그대로)."""
        for key, _, _, _, _, default, _, _ in SETTINGS_SPEC:
            self.S.values[key] = default
        self.S.save()
        self.close_settings()
        self.open_settings("sound")

    def close_settings(self):
        if getattr(self, "_capturing", None):
            self._capturing = None
            self.rebind_hotkeys()
        if self.win is not None:
            for job in ("_sync_job", "_meter_job"):        # 예약해 둔 화면 갱신 취소 (다시 열 때 겹치지 않게)
                if getattr(self, job, None):
                    try:
                        self.win.after_cancel(getattr(self, job))   # 예약한 창으로 취소해야 창을 닫을 때 오류가 안 남
                    except Exception:
                        pass
                    setattr(self, job, None)
            self.S.save()
            self.win.destroy()
            self.win = None

    def update_meter(self):
        if self.win is None:
            return
        p = self.proc
        c = self.meter
        c.delete("all")
        frac = min(1.0, max(0.0, (p.level_db + 80) / 60))
        code = p.state_code()
        if not self.connected:
            state = L("헤드셋 연결 안 됨", "Headset not connected")
        elif self.watcher.worn is False:
            state = L("헤드셋이 독에 있음", "Headset on dock")
        else:
            state = p.state_text()
        color = {"voice": "#2ecc71", "noise": "#e67e22"}.get(code, "#7f8c8d") if self.connected else "#7f8c8d"
        c.create_rectangle(0, 0, self._meter_w * frac, self._meter_h, fill=color, width=0)
        duck = L(" · 다른 앱 볼륨 낮춤", " · other apps lowered") if p.voice_active and self.S.DUCK_LEVEL < 0.99 else ""
        if not self.connected or self.watcher.worn is False:
            self.meter_text.config(text=state)
        else:
            out = (L("출력", "out") + f" {p.out_gain_db:+4.0f}dB") if self.S.PASSTHROUGH else L("들려주기 끔", "playback off")
            self.meter_text.config(text=f"{state}  {L('입력', 'in')} {p.level_db:5.0f}dB  {out}{duck}")
        self._meter_job = self.win.after(100, self.update_meter)

    # --- 실행 ---
    # (설정 키, 한국어, 영어, 동작) — 설정 창 [단축키] 탭 순서
    HOTKEYS = (
        ("HOTKEY_TOGGLE", "말하면 다른 소리 줄이기 켜기/끄기", "Lower other sounds while I talk on/off", "toggle"),
        ("HOTKEY_PASS", "헤드셋으로 주변 목소리 들려주기 켜기/끄기", "Play nearby voices on/off", "passthrough"),
        ("HOTKEY_GAME_UP", "게임 소리 올리기 (2%)", "Game volume up (2%)", ("vol", "game", 0.02, None)),
        ("HOTKEY_GAME_DOWN", "게임 소리 내리기 (2%)", "Game volume down (2%)", ("vol", "game", -0.02, None)),
        ("HOTKEY_BROWSER_UP", "브라우저 소리 올리기 (2%)", "Browser volume up (2%)", ("vol", "browser", 0.02, None)),
        ("HOTKEY_BROWSER_DOWN", "브라우저 소리 내리기 (2%)", "Browser volume down (2%)", ("vol", "browser", -0.02, None)),
        ("HOTKEY_KEYPAD", "키패드 0~9로 바로 맞추기 (같이 누를 키)", "Set with numpad 0-9 (modifier keys)", None),
        ("HOTKEY_KP_TARGET", "키패드 숫자의 대상 바꾸기 (게임↔브라우저)", "Switch numpad target (Game↔Browser)", "kp_toggle"),
        ("HOTKEY_QUIT", "종료", "Quit", "quit"),
    )

    def _bind_hotkeys(self):
        """Windows에 직접 등록 (관리자 권한 프로그램이 앞에 있어도 동작). 설정 창 [단축키] 탭에서 바꿀 수 있음.
        처음 기본값(켜기/끄기, 종료)이 다른 프로그램과 겹치면 대안 조합으로."""
        import hotkeys
        hotkeys.log = log
        defaults = OTHER_DEFAULTS
        put = lambda c: (lambda: self.cmds.put(c))

        def bound(key):
            def f(combo):
                if combo != self.S.values.get(key):
                    self.S.values[key] = combo
                    self.S.save_later()
                    if hasattr(self, "icon"):
                        self.icon.notify(L(f"단축키가 다른 프로그램과 겹쳐서 {combo.upper()}(으)로 바꿨어요.",
                                           f"The hotkey was taken by another app, so it was changed to {combo.upper()}."), app_name())
                self.cmds.put("hotkey_bound")
            return f
        alts = {"HOTKEY_TOGGLE": ("ctrl+alt+shift+a", "ctrl+alt+z"), "HOTKEY_QUIT": ("ctrl+alt+shift+q",)}
        for key, _, _, action in self.HOTKEYS:
            combo = self.S.values.get(key, "")
            if not combo or action is None:
                continue
            # 기본값 그대로일 때만 대안 조합 사용 (직접 고른 단축키는 그대로)
            alt = alts.get(key, ()) if combo == defaults.get(key) else ()
            hotkeys.add(combo, put(action), alternatives=alt, on_bound=bound(key) if alt else None)
        mods = self.S.values.get("HOTKEY_KEYPAD", "")
        if mods:
            for n in range(10):
                hotkeys.add(f"{mods}+num{n}", put(("vol", "keypad", None, (n or 10) / 10)))

    def rebind_hotkeys(self):
        """단축키를 모두 해제하고 지금 설정으로 다시 등록 (바꾼 뒤 바로 적용)."""
        import hotkeys
        hotkeys.clear()
        self._bind_hotkeys()
        self.update_icon()

    def run(self):
        self._bind_hotkeys()
        self.build_tray()
        log("시작" + (" (exe)" if FROZEN else ""))
        # 자동 실행이 켜져 있으면 지금 실행한 프로그램을 가리키도록 맞춤 (Python 버전 → exe로 옮긴 경우 등)
        if FROZEN and autostart_enabled():
            try:
                set_autostart(True)
            except Exception as e:
                log("자동 실행 경로 갱신 실패:", e)
        self.ducker.start()
        self.watcher.start()
        if not self.S.DEVICE_NAME:
            self.root.after(800, self.first_setup)       # 처음 실행: 헤드셋·스피커 고르기
        else:
            self.icon.notify(L(f"트레이에서 실행 중이에요. {self.S.HOTKEY_TOGGLE.upper()}로 '말하면 줄이기'를 켜고 끌 수 있어요.",
                               f"Running in the tray. Press {self.S.HOTKEY_TOGGLE.upper()} to turn ducking on or off."), app_name())
        self.root.after(50, self.poll)
        try:
            self.root.mainloop()
        finally:
            self.watcher.running = False
            self.stop_audio()
            self.ducker.running = False
            self.ducker.join(timeout=2)
            self.ducker.restore()
            self.S.save()
            log("종료")


def run_meter(settings, start_on):
    """콘솔 모드: 감지 상태를 글자로 보여줌."""
    import hotkeys
    proc = Processor(2, settings)
    proc.enabled = start_on
    ducker = Ducker(proc)
    atexit.register(ducker.restore)
    quit_event = threading.Event()
    hotkeys.add(settings.HOTKEY_TOGGLE, lambda: setattr(proc, "enabled", not proc.enabled))
    hotkeys.add(settings.HOTKEY_QUIT, quit_event.set)
    print(f"단축키: {settings.HOTKEY_TOGGLE.upper()} = 켜기/끄기, {settings.HOTKEY_QUIT.upper()} = 종료")
    with open_stream(proc, 2) as stream:
        lat = stream.latency
        print(f"지연: 입력 {lat[0]*1000:.0f}ms + 미리 듣기 {settings.LOOKAHEAD_MS}ms + 출력 {lat[1]*1000:.0f}ms")
        print(f"AI 잡음 제거: {'사용' if proc.denoiser else '사용 불가'}")
        ducker.start()
        try:
            while not quit_event.is_set():
                bar = "#" * int(max(0, proc.level_db + 80) / 2.5)
                print(f"\r[{proc.state_text():<3}] 레벨 {proc.level_db:6.1f}dB  바닥 {proc.floor_db:6.1f}  "
                      f"음높이 {proc.pitch:4.2f}  출력 {proc.out_gain_db:+5.1f}dB  {bar:<32}", end="", flush=True)
                time.sleep(0.1)
        except KeyboardInterrupt:
            pass
        finally:
            ducker.running = False
            ducker.join(timeout=2)
            ducker.restore()
    print("\n종료했습니다.")


def enable_dpi_awareness():
    """고해상도 화면(배율 125%, 200% 등)에서 메뉴와 창이 흐릿하게 늘어나지 않게 함."""
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # 모니터별 v2
        return
    except Exception:
        pass
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def single_instance():
    """이미 실행 중이면 False."""
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW(None, False, "Local\\HeadsetManager")
    if kernel32.GetLastError() == 183:          # ERROR_ALREADY_EXISTS
        return False
    h = kernel32.OpenMutexW(0x00100000, False, "Local\\AmbientSoundMode")   # 예전 '주변 소리'가 실행 중
    if h:
        kernel32.CloseHandle(h)
        return False
    return True


def message(text):
    ctypes.windll.user32.MessageBoxW(None, text, app_name(), 0x40)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meter", action="store_true", help="콘솔에서 감지 상태 보기")
    ap.add_argument("--on", action="store_true", help="켜진 상태로 시작")
    args = ap.parse_args()

    global LANG
    enable_dpi_awareness()
    settings = Settings()
    LANG = detect_lang(settings.values.get("LANGUAGE", "auto"))
    start_on = args.on or bool(settings.START_ON)
    if not single_instance():
        message(L("헤드셋 매니저(또는 예전 '주변 소리')가 이미 실행 중이에요. 작업 표시줄 오른쪽 아래 트레이 아이콘을 확인하세요.",
                  "Headset Manager (or the old Ambient Sound) is already running. Check the tray icon at the bottom right."))
        return
    try:
        if args.meter:
            run_meter(settings, start_on)
        else:
            App(settings, start_on).run()
    except Exception as e:
        log(traceback.format_exc())
        message(L(f"오류로 종료했어요:\n{e}\n\n자세한 내용은 {LOG_FILE}를 확인하세요.",
                  f"Closed because of an error:\n{e}\n\nSee {LOG_FILE} for details."))


if __name__ == "__main__":
    if sys.stdout is not None:
        sys.stdout.reconfigure(encoding="utf-8")
    main()
