"""
Windows에 직접 등록하는 단축키 (RegisterHotKey).

키보드 입력을 엿보는 방식(keyboard 라이브러리)은
  - 관리자 권한 창(예: 관리자 권한 반디뷰)이 앞에 있으면 동작하지 않고
  - 프로그램이 바쁠 때 응답이 늦으면 Windows가 아무 말 없이 감시를 해제함.
RegisterHotKey는 둘 다 영향을 받지 않음.

  hotkeys.add("ctrl+alt+s", callback)   # callback은 단축키 전용 스레드에서 호출됨 → 큐에 넣기만 할 것
  hotkeys.clear()                       # 이 프로그램이 등록한 단축키를 모두 해제 (바꾼 뒤 다시 등록할 때)
  hotkeys.is_free("ctrl+shift+f9")      # 다른 프로그램이 쓰고 있지 않은지
"""

import ctypes
import ctypes.wintypes as wt
import queue
import threading
import time

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
WM_HOTKEY = 0x0312
MOD = {"alt": 0x1, "ctrl": 0x2, "control": 0x2, "shift": 0x4, "win": 0x8}
MOD_NOREPEAT = 0x4000
VK = {"space": 0x20, "enter": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B, "home": 0x24, "end": 0x23,
      "insert": 0x2D, "delete": 0x2E, "pageup": 0x21, "pagedown": 0x22, "left": 0x25, "up": 0x26,
      "right": 0x27, "down": 0x28, "`": 0xC0, "-": 0xBD, "=": 0xBB, "[": 0xDB, "]": 0xDD, ";": 0xBA,
      "'": 0xDE, ",": 0xBC, ".": 0xBE, "/": 0xBF, "\\": 0xDC,
      "volumeup": 0xAF, "volumedown": 0xAE, "volumemute": 0xAD,       # 키보드 볼륨 휠·버튼
      **{f"num{d}": 0x60 + d for d in range(10)}}                    # 숫자 키패드 (Num Lock 켜짐)

_pending = queue.Queue()
_callbacks = {}
_fallbacks = []                 # 예전 방식(keyboard 라이브러리)으로 등록한 단축키 (clear 때 함께 해제)
_thread = None
_lock = threading.Lock()
log = print


def parse(combo):
    mods, vk = 0, None
    for part in combo.lower().replace(" ", "").split("+"):
        if part in MOD:
            mods |= MOD[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part.startswith("f") and part[1:].isdigit():
            vk = 0x70 + int(part[1:]) - 1
        elif part in VK:
            vk = VK[part]
    if vk is None:
        raise ValueError(f"알 수 없는 단축키: {combo}")
    return mods, vk


def _fallback(combo, callback):
    """Windows 등록에 실패하면(다른 프로그램이 이미 씀) 예전 방식으로."""
    try:
        import keyboard
        _fallbacks.append(keyboard.add_hotkey(combo, callback))
        log(f"단축키 {combo}: 다른 프로그램이 이미 써서 예전 방식으로 등록")
    except Exception as e:
        log(f"단축키 {combo} 등록 실패: {e}")


def _clear_fallbacks():
    """예전 방식으로 등록한 단축키 해제 (안 하면 다시 등록할 때마다 쌓여서 한 번 눌러도 여러 번 실행됨)."""
    if not _fallbacks:
        return
    try:
        import keyboard
    except Exception:
        _fallbacks.clear()
        return
    for h in _fallbacks:
        try:
            keyboard.remove_hotkey(h)
        except Exception as e:
            log(f"예전 방식 단축키 해제 실패: {e}")
    _fallbacks.clear()


def _loop():
    msg = wt.MSG()
    next_id = 1
    while True:
        # 새로 추가된 단축키 등록 (등록은 메시지를 받는 이 스레드에서 해야 함)
        while True:
            try:
                item = _pending.get_nowait()
            except queue.Empty:
                break
            if item[0] == "clear":                   # 모두 해제
                for hid in list(_callbacks):
                    user32.UnregisterHotKey(None, hid)
                _callbacks.clear()
                _clear_fallbacks()
                item[1].set()
                continue
            if item[0] == "test":                    # 비어 있는 조합인지 잠깐 등록해 봄
                _, c, out = item
                try:
                    mods, vk = parse(c)
                    ok = bool(user32.RegisterHotKey(None, 0xBFFF, mods | MOD_NOREPEAT, vk))
                    if ok:
                        user32.UnregisterHotKey(None, 0xBFFF)
                except ValueError:
                    ok = False
                out.put(ok)
                continue
            _, combo, cb, alternatives, on_bound = item
            if not combo:                            # 단축키 없음
                continue
            bound = None
            for c in [combo] + list(alternatives):      # 다른 프로그램이 쓰고 있으면 대안 조합으로
                try:
                    mods, vk = parse(c)
                except ValueError as e:
                    log(e)
                    continue
                if user32.RegisterHotKey(None, next_id, mods | MOD_NOREPEAT, vk):
                    _callbacks[next_id] = cb
                    next_id += 1
                    bound = c
                    break
            if bound is None:
                _fallback(combo, cb)
                bound = combo
            elif bound != combo:
                log(f"단축키 {combo}: 다른 프로그램이 이미 써서 {bound}(으)로 바꿈")
            if on_bound:
                try:
                    on_bound(bound)
                except Exception as e:
                    log("단축키 알림 오류:", e)
        # 단축키 메시지 처리
        while user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 1):        # PM_REMOVE
            if msg.message == WM_HOTKEY:
                cb = _callbacks.get(msg.wParam)
                if cb:
                    try:
                        cb()
                    except Exception as e:
                        log("단축키 처리 오류:", e)
        time.sleep(0.02)


def add(combo, callback, alternatives=(), on_bound=None):
    """combo를 등록. 다른 프로그램이 이미 쓰고 있으면 alternatives를 차례로 시도.
    on_bound(실제로 등록된 조합)은 단축키 스레드에서 호출됨 (큐에 넣는 정도만 할 것)."""
    _pending.put(("add", combo, callback, alternatives, on_bound))
    _start()


def _start():
    global _thread
    with _lock:
        if _thread is None:
            _thread = threading.Thread(target=_loop, daemon=True, name="hotkeys")
            _thread.start()


def clear(timeout=2.0):
    """이 프로그램이 등록한 단축키를 모두 해제 (끝날 때까지 기다림)."""
    done = threading.Event()
    _pending.put(("clear", done))
    _start()
    done.wait(timeout)


def is_free(combo, timeout=2.0):
    """combo를 지금 등록할 수 있는지 (다른 프로그램이 이미 쓰고 있으면 False). 이 프로그램이 쓰는 것도 False."""
    out = queue.Queue()
    _pending.put(("test", combo, out))
    _start()
    try:
        return out.get(timeout=timeout)
    except queue.Empty:
        return False
