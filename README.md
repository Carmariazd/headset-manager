# 헤드셋 매니저 (Headset Manager)

Windows 트레이 프로그램: 말하면 게임·영상 소리를 줄이고, 게임 소리와 브라우저 소리를 따로 조절하고, 헤드셋 독 상태에 따라 스피커를 바꿔요.
A Windows tray app: lowers game/video sound while you talk, controls Game and Browser volume separately, and switches speakers when your headset is docked.

**⬇ 내려받기 / Download**: [Releases](https://github.com/Carmariazd/headset-manager/releases/latest) → `HeadsetManager_Setup_<버전>.exe`

[한국어](#한국어) · [English](#english) · 라이선스 / License: MIT ([LICENSE](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md))

---

## 한국어

예전 이름: **주변 소리 (Ambient Sound)**. 1.0.9부터 이름이 바뀌었어요. 예전 버전 위에 그대로 설치하면 설정을 옮겨 오고 예전 프로그램은 지워요.

### 하는 일
- **말하면 다른 소리 줄이기**: 마이크로 목소리를 감지하면 게임·영상 소리를 잠깐 줄여요.
- **헤드셋으로 주변 목소리 들려주기** (선택): 마이크 소리를 AI 잡음 제거해서 헤드셋으로 들려줘요.
- **게임 소리 · 브라우저 소리 따로 조절**: 단축키, 볼륨 휠, 키패드로 조절하고 화면에 표시해요.
- **프로그램별 소리**: 브라우저 소리로 보낼 프로그램, 소리 조절에서 뺄 프로그램을 골라요.
- **헤드셋 독 감지**: 헤드셋을 독에 올리면 스피커로, 빼면 헤드셋으로 자동 전환해요.

### 설치
- `installer\HeadsetManager_Setup_<버전>.exe` 하나만 있으면 돼요. 설치 화면 언어는 한국어/영어 중에 골라요.
- 설치 파일은 지금 설치된 버전을 알려 줘요 (새 버전이면 업데이트, 같거나 낮은 버전이면 한 번 더 물어봐요).
- 설정과 기록은 `%APPDATA%\HeadsetManager`에 저장돼요. 새 버전을 설치해도 설정은 그대로 남아요.
- 서명하지 않은 프로그램이라 Windows SmartScreen 경고가 뜰 수 있어요. "추가 정보 → 실행"을 누르면 돼요.

### 트레이 메뉴
```
헤드셋 매니저 1.0.11               ← 설치된 버전
⚙ 설정 창 열기...                  (트레이 아이콘 왼쪽 클릭)
──────────
✔ 말하면 다른 소리 줄이기           (Ctrl+Alt+A)
   헤드셋으로 주변 목소리 들려주기
──────────
게임 소리 ○% → 100%로 되돌리기
브라우저 소리 ○% → 100%로 되돌리기
──────────
프로그램별 소리 ▶   브라우저 소리로 조절할 프로그램 / 소리 조절에서 뺄 프로그램
장치 ▶             헤드셋 / 마이크 / 헤드셋을 뺐을 때 쓸 스피커 / 스피커 자동 전환 / 장치 고르기 창
──────────
종료                                (Ctrl+Alt+Q)
```

### 설정 창
탭 4개에서 여러 설정을 연달아 바꿀 수 있어요. 바꾸면 바로 적용·저장되고, 단축키로 바꾼 값도 창에 바로 보여요.
- **일반**: 말하면 줄이기, 주변 목소리, 게임·브라우저 소리, 실행할 때 켜기, 자동 실행, 언어
- **프로그램별 소리**: 프로그램마다 게임 소리 / 브라우저 소리 / 조절 안 함
- **장치**: 헤드셋, 마이크, 뺐을 때 쓸 스피커, 자동 전환
- **단축키**: 기능마다 [바꾸기]를 누르고 원하는 키 조합을 누르면 바로 적용돼요. [지우기], [모두 기본값으로]도 있어요
- **소리 세부**: 상태 막대와 소리 슬라이더

### 언어
- 처음에는 Windows 언어를 따라가요 (한국어 Windows → 한국어, 그 밖에는 영어).
- 설정 창 → 일반 → **언어 / Language**에서 자동 · 한국어 · English를 고를 수 있어요.

### 단축키 (기본값, 설정 창 → 단축키 탭에서 바꿀 수 있어요)
| 단축키 | 동작 |
|---|---|
| Ctrl+Alt+A | 말하면 다른 소리 줄이기 켜기/끄기 |
| Ctrl+Alt+Q | 종료 (다른 프로그램 볼륨도 원래대로) |
| Ctrl + 볼륨 휠 | 게임 소리 2%씩 |
| Alt + 볼륨 휠 | 브라우저 소리 2%씩 |
| Ctrl + Alt + 키패드 1 ~ 9 | 10% ~ 90%로 바로 맞추기 (기본 대상: 게임 소리) |
| Ctrl + Alt + 키패드 0 | 100% |
| Ctrl + Alt + 키패드 Enter | 키패드 숫자의 대상을 게임 ↔ 브라우저로 (5초 뒤 게임으로 돌아옴) |
| (없음) | 헤드셋으로 주변 목소리 들려주기 켜기/끄기 |

- 단축키는 Windows에 직접 등록돼서 관리자 권한 프로그램이 앞에 있어도 동작해요.
- 키패드 숫자는 Num Lock이 켜져 있을 때만 동작해요.

### 게임 소리 · 브라우저 소리
- **브라우저 소리**: 브라우저(ego, Chrome, Edge, Whale, Firefox, Opera, Brave, Vivaldi) + 체크한 프로그램
- **게임 소리**: 그 밖의 모든 프로그램
- **소리 조절에서 뺀 프로그램**: 볼륨을 건드리지 않아요 (목소리 낼 때 줄이기는 그대로).
- 100%일 때는 앱 볼륨을 건드리지 않아요. 줄여 둔 값은 껐다 켜도 기억하고, 새로 켠 프로그램도 같은 크기로 맞춰요.

### 헤드셋 독 감지
무선 헤드셋을 독에 올리면 동글이 마이크로 완전한 무음을 보내요. 이걸로 독 상태를 알아내서 기본 스피커를 바꿔요 (약 2~4초).

### 알아 두기
- **개인 정보**: 마이크 소리는 이 PC 안에서만 목소리인지 판단하는 데 쓰고, 저장하거나 인터넷으로 보내지 않아요. 이 프로그램은 인터넷을 쓰지 않아요.
- **보안 경고**: 서명하지 않은 프로그램이라 Windows SmartScreen이나 일부 백신이 경고할 수 있어요. 걱정되면 소스(`ambient.py`)를 직접 확인하고 `run.bat`으로 실행해도 돼요.
- **단축키 겹침**: 등록한 단축키는 다른 프로그램에서 동작하지 않아요. 겹치면 설정 창 → 단축키 탭에서 다른 조합으로 바꾸거나 지울 수 있어요.
- **헤드셋 독 감지**는 독에 올리면 마이크가 완전한 무음이 되는 무선 헤드셋에서 동작해요. '헤드셋을 뺐을 때 쓸 스피커'를 고르기 전에는 스피커를 바꾸지 않아요.
- Windows 10/11 64비트용이에요.

### 소스로 실행·다시 만들기 (개발)
Python 3.12 + `pip install -r requirements.txt` → `run.bat`(트레이로 실행). `build.bat` → exe(`%LOCALAPPDATA%\HeadsetManagerBuild\dist\HeadsetManager`)와 설치 파일(`installer`). 버전은 `ambient.py`의 `APP_VERSION` 하나만 바꾸면 돼요.

### 변경 내역
- **1.0.11**: 단축키 바꾸기 (설정 창 → 단축키 탭: [바꾸기]를 누르고 원하는 키 조합을 누르면 바로 적용, 겹치면 알려 줌, 모두 기본값으로). '헤드셋으로 주변 목소리 들려주기 켜기/끄기' 단축키 추가 (기본 없음)
- **1.0.10**: 설정 창 (트레이 맨 위 '설정 창 열기' 또는 트레이 아이콘 왼쪽 클릭): 일반 / 프로그램별 소리 / 장치 / 소리 세부 탭에서 여러 설정을 연달아 바꿀 수 있음. 트레이 메뉴의 '설정 ▶'은 설정 창으로 옮김
- **1.0.9**: 이름을 **헤드셋 매니저 (Headset Manager)**로 바꿈 (설정·자동 실행 옮김, 예전 프로그램 정리). 한국어/영어 지원 (프로그램·설치 화면·설명서). 트레이 메뉴 정리 (프로그램별 소리 / 장치 / 설정으로 묶음). "주변 소리 켜기" → "말하면 다른 소리 줄이기"
- **1.0.8**: 소리 조절에서 뺄 프로그램, 트레이 맨 위 버전 표시, 설치할 때 버전 알림
- **1.0.7**: 메모리 사용량 약 1GB 줄임
- **1.0.6**: 브라우저 소리 조절 (Alt+볼륨 휠), 두 소리를 같이 보여 주는 표시, 키패드 대상 바꾸기
- **1.0.5**: 처음 실행할 때 장치 고르기 창, 브라우저를 게임 소리에서 기본으로 뺌
- **1.0.4**: 게임 소리 조절 (Ctrl+볼륨 휠, Ctrl+Alt+키패드)
- **1.0.3**: 주변 목소리 들려주기를 옵션으로, 관리자 권한 프로그램 앞에서도 단축키 동작
- **1.0.2**: 헤드셋을 독에 올리면 다른 앱 볼륨이 줄어든 채 남던 문제 수정

---

## English

Formerly **Ambient Sound**. Renamed in 1.0.9. Installing over an older version moves your settings and removes the old program.

### What it does
- **Lower other sounds while I talk**: when the mic detects your voice, game and video sound is lowered for a moment.
- **Play nearby voices in my headset** (optional): your mic is cleaned with AI noise removal and played in your headset.
- **Separate Game and Browser volume**: adjust with hotkeys, the volume wheel or the numpad, with an on-screen display.
- **Per-app sound**: choose apps that follow the Browser volume, or leave apps out of volume control.
- **Headset dock detection**: switches the default speaker when the headset is placed on / taken off its dock.

### Install
- Run `installer\HeadsetManager_Setup_<version>.exe`. The setup language can be Korean or English.
- The installer shows the installed version (updates a newer one, asks again for the same or an older one).
- Settings and logs are stored in `%APPDATA%\HeadsetManager` and are kept across updates.
- The program is not signed, so Windows SmartScreen may warn. Click "More info → Run anyway".

### Tray menu
```
Headset Manager 1.0.11             ← installed version
⚙ Open settings...                 (left-click the tray icon)
──────────
✔ Lower other sounds while I talk  (Ctrl+Alt+A)
   Play nearby voices in my headset
──────────
Game volume ○% → reset to 100%
Browser volume ○% → reset to 100%
──────────
Per-app sound ▶   Apps controlled as Browser volume / Apps left out of volume control
Devices ▶         Headset / Microphone / Speaker when the headset is off / Auto switch / Device setup
──────────
Quit                               (Ctrl+Alt+Q)
```

### Settings window
Four tabs let you change several settings in a row. Changes apply and save immediately, and hotkey changes show up live.
- **General**: ducking, nearby voices, Game/Browser volume, turn on at start, start with Windows, language
- **Per-app sound**: Game / Browser / Not controlled for each app
- **Devices**: headset, microphone, speaker when the headset is off, auto switch
- **Hotkeys**: click [Change] and press the key combination you want; it applies immediately. [Clear] and [Reset all to defaults] are there too
- **Sound details**: status meter and sound sliders

### Language
- By default it follows the Windows display language (Korean Windows → Korean, otherwise English).
- Change it in the settings window → General → **언어 / Language** (Automatic · 한국어 · English).

### Hotkeys (defaults; change them in the settings window → Hotkeys tab)
| Hotkey | Action |
|---|---|
| Ctrl+Alt+A | Turn "lower other sounds while I talk" on/off |
| Ctrl+Alt+Q | Quit (restores other apps' volume) |
| Ctrl + volume wheel | Game volume ±2% |
| Alt + volume wheel | Browser volume ±2% |
| Ctrl + Alt + Numpad 1 – 9 | Set to 10% – 90% (default target: Game) |
| Ctrl + Alt + Numpad 0 | 100% |
| Ctrl + Alt + Numpad Enter | Switch the numpad target Game ↔ Browser (back to Game after 5 s) |
| (none) | Play nearby voices on/off |

- Hotkeys are registered with Windows, so they work even when an elevated (admin) app is in front.
- Numpad digits work only while Num Lock is on.

### Game and Browser volume
- **Browser**: browsers (ego, Chrome, Edge, Whale, Firefox, Opera, Brave, Vivaldi) + apps you checked
- **Game**: every other app
- **Apps left out**: their volume is never changed (they are still lowered while you talk).
- At 100% app volumes are not touched. Lowered values are remembered across restarts and applied to newly started apps.

### Headset dock detection
When a wireless headset sits on its dock, the dongle sends complete silence on the mic. This is used to switch the default speaker (about 2–4 seconds).

### Good to know
- **Privacy**: the microphone is analyzed only on this PC to detect your voice. Nothing is recorded or sent anywhere; the app does not use the internet.
- **Security warnings**: the program is not code-signed, so Windows SmartScreen or some antivirus software may warn. You can review the source (`ambient.py`) and run it with `run.bat` instead.
- **Hotkey conflicts**: registered hotkeys don't reach other apps. If one conflicts, change or clear it in the settings window → Hotkeys tab.
- **Headset dock detection** works with wireless headsets whose mic goes completely silent on the dock. Speakers are not switched until you choose a "speaker to use when the headset is off".
- For Windows 10/11 64-bit.

### Run from source / build (developers)
Python 3.12 + `pip install -r requirements.txt` → `run.bat` (runs in the tray). `build.bat` → exe (`%LOCALAPPDATA%\HeadsetManagerBuild\dist\HeadsetManager`) and installer (`installer`). Change only `APP_VERSION` in `ambient.py` to bump the version.
