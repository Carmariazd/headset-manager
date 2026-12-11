# 헤드셋 매니저 (Headset Manager)

**⬇ 내려받기 / Download**: [Releases](https://github.com/Carmariazd/headset-manager/releases/latest) → `HeadsetManager_Setup_<버전>.exe`

[한국어](#한국어) · [English](#english) · 라이선스 / License: MIT ([LICENSE](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md))

---

## 한국어

![헤드셋을 쓰고 벗으면 소리가 헤드셋과 스피커 사이에서 자동으로 바뀝니다](docs/images/switch_ko.png)

### 만든 이유
무선 헤드셋을 사용하면서, 헤드셋을 쓰고 벗을 때마다 Windows의 소리 출력 장치를 헤드셋과 스피커 사이에서 직접 바꿔야 하는 것이 불편했습니다. 헤드셋을 벗으면 스피커로, 다시 쓰면 헤드셋으로 자동으로 바뀌게 하려고 이 프로그램을 만들었습니다. 이후 게임과 영상을 함께 즐길 때 필요한 소리 조절 기능을 더했습니다.

이 프로그램은 처음부터 끝까지 **바이브 코딩**(AI와 대화하며 코드를 작성하는 방식)으로 만들었습니다.

### 동작 원리
별도의 장치 없이 **헤드셋에 달린 마이크**를 이용해 동작합니다.
- **헤드셋 상태 감지**: 무선 헤드셋을 독(거치대)에 올리거나 헤드셋 전원이 꺼지면, 수신기(동글)는 마이크로 완전한 무음을 보냅니다. 헤드셋 연결이 끊겨 장치가 사라지는 경우도 함께 감지합니다. 이 상태가 되면 기본 스피커로, 다시 헤드셋을 사용하면 헤드셋으로 소리 출력을 바꿉니다.
- **목소리 감지**: 마이크로 들어오는 소리가 사람의 목소리인지 판단해, 말하는 동안 게임과 영상 소리를 잠시 줄입니다.
- 마이크 소리는 이 PC 안에서 판단에만 사용하며, 저장하거나 인터넷으로 보내지 않습니다.

### 주요 기능
- **헤드셋 상태에 따른 스피커 자동 전환**: 헤드셋을 독에 올리거나 전원이 꺼지거나 연결이 끊기면 스피커로, 다시 사용하면 헤드셋으로 바꿉니다.
- **말하면 다른 소리 줄이기**: 목소리가 감지되면 게임·영상 소리를 잠시 줄입니다.
- **게임 소리 · 브라우저 소리 따로 조절**: 단축키, 키보드 볼륨 휠, 키패드로 조절하고 화면에 크기를 표시합니다.
- **프로그램별 소리**: 프로그램마다 게임 소리 / 브라우저 소리 / 조절 안 함 중 하나를 고릅니다.
- **헤드셋으로 주변 목소리 들려주기** (선택): 마이크 소리를 AI 잡음 제거를 거쳐 헤드셋으로 들려줍니다.
- **설정 창**과 **단축키 바꾸기**, **한국어 / 영어** 화면을 지원합니다.

소리 크기를 조절하면 화면 아래에 잠깐 표시됩니다.

![게임 소리와 브라우저 소리 크기 표시](docs/images/osd_ko.png)

설정 창의 '일반' 탭입니다.

<img src="docs/images/settings_ko.png" alt="설정 창 일반 탭" width="600">

### 설치
- `HeadsetManager_Setup_<버전>.exe`를 실행합니다. 설치 화면의 언어는 한국어와 영어 중에서 고를 수 있습니다.
- 설치 파일은 지금 설치된 버전을 알려 주며, 같거나 낮은 버전을 설치할 때는 한 번 더 확인합니다.
- 설정과 기록은 `%APPDATA%\HeadsetManager`에 저장되며, 새 버전을 설치해도 유지됩니다.
- 처음 실행하면 헤드셋, 마이크, 헤드셋을 사용하지 않을 때 쓸 스피커를 고르는 창이 나타납니다.
  1. 헤드셋: 사용하는 헤드셋을 고릅니다. 무선 헤드셋은 동글(수신기)의 이름을 고릅니다.
  2. 마이크: 헤드셋에 달린 마이크를 쓰면 "헤드셋과 같은 장치 (자동)"으로 둡니다.
  3. 헤드셋을 뺐을 때 쓸 스피커: 헤드셋을 사용하지 않을 때 소리를 낼 스피커를 고릅니다. "(바꾸지 않음)"으로 두면 스피커로 자동 전환되지 않습니다.

### 사용 방법
- **트레이 아이콘 왼쪽 클릭**: 설정 창을 엽니다.
- **트레이 아이콘 오른쪽 클릭**: 메뉴를 엽니다.

```
헤드셋 매니저 1.0.11               ← 설치된 버전
⚙ 설정 창 열기...
──────────
✔ 말하면 다른 소리 줄이기
   헤드셋으로 주변 목소리 들려주기
──────────
게임 소리 ○% → 100%로 되돌리기
브라우저 소리 ○% → 100%로 되돌리기
──────────
프로그램별 소리 ▶
장치 ▶
──────────
종료
```

### 설정 창
여러 설정을 연달아 바꿀 수 있으며, 바꾼 내용은 바로 적용되고 저장됩니다.
- **일반**: 말하면 줄이기, 주변 목소리 들려주기, 게임·브라우저 소리, 실행할 때 켜기, Windows 시작 시 자동 실행, 언어
- **프로그램별 소리**: 프로그램마다 게임 소리 / 브라우저 소리 / 조절 안 함
- **장치**: 헤드셋, 마이크, 헤드셋을 사용하지 않을 때 쓸 스피커, 스피커 자동 전환
- **단축키**: [바꾸기]를 누른 뒤 원하는 키 조합을 누르면 바로 적용됩니다. [지우기], [모두 기본값으로]도 있습니다.
- **소리 세부**: 상태 막대와 소리 조절 슬라이더

### 기본 단축키
| 단축키 | 동작 |
|---|---|
| Ctrl+Alt+A | 말하면 다른 소리 줄이기 켜기/끄기 |
| Ctrl+Alt+Q | 종료 (다른 프로그램의 볼륨도 원래대로 되돌림) |
| Ctrl + 볼륨 휠 | 게임 소리 2%씩 |
| Alt + 볼륨 휠 | 브라우저 소리 2%씩 |
| Ctrl + Alt + 키패드 1 ~ 9 | 10% ~ 90%로 바로 맞춤 (기본 대상: 게임 소리) |
| Ctrl + Alt + 키패드 0 | 100% |
| Ctrl + Alt + 키패드 Enter | 키패드 숫자의 대상을 게임 ↔ 브라우저로 바꿈 (5초 뒤 게임으로 돌아옴) |
| (없음) | 헤드셋으로 주변 목소리 들려주기 켜기/끄기 |

- 모든 단축키는 설정 창의 [단축키] 탭에서 바꿀 수 있습니다.
- 단축키는 Windows에 직접 등록되어, 관리자 권한으로 실행한 프로그램이 앞에 있어도 동작합니다.
- 키패드 숫자는 Num Lock이 켜져 있을 때 동작합니다.

### 게임 소리 · 브라우저 소리
- **브라우저 소리**: 브라우저(ego, Chrome, Edge, Whale, Firefox, Opera, Brave, Vivaldi)와 사용자가 지정한 프로그램
- **게임 소리**: 그 밖의 모든 프로그램
- **조절 안 함**: 볼륨을 바꾸지 않습니다. 말할 때 줄이는 기능은 그대로 적용됩니다.
- 각 프로그램의 Windows 볼륨은 항상 표시된 크기(100% 포함)에 맞춰집니다. 줄여 둔 값은 다시 실행해도 유지되며, 새로 실행한 프로그램에도 같은 크기가 적용됩니다. 특정 프로그램의 볼륨을 따로 조절하려면 '프로그램별 소리'에서 '조절 안 함'으로 둡니다.

### 언어
- 처음에는 Windows 표시 언어를 따릅니다(한국어 Windows는 한국어, 그 밖에는 영어).
- 설정 창 → 일반 → **언어 / Language**에서 바꿀 수 있습니다.

### 알아 두기
- **보안 경고**: 코드 서명을 하지 않은 프로그램이어서 Windows SmartScreen이나 일부 백신이 경고할 수 있습니다. 이 경우 "추가 정보 → 실행"을 누르면 됩니다. 소스(`ambient.py`)를 직접 확인하고 `run.bat`으로 실행할 수도 있습니다.
- **단축키 겹침**: 등록한 단축키는 다른 프로그램에서 동작하지 않습니다. 겹치는 경우 설정 창의 [단축키] 탭에서 바꾸거나 지울 수 있습니다.
- **헤드셋 상태 감지**는 헤드셋이 독에 있거나 꺼졌을 때 마이크로 완전한 무음을 보내는 무선 헤드셋, 또는 연결이 끊기면 장치가 사라지는 헤드셋에서 동작합니다. 헤드셋을 사용하지 않을 때 쓸 스피커를 고르기 전에는 스피커를 바꾸지 않습니다.
- 마이크 음소거 버튼이 마이크를 완전한 무음으로 만드는 헤드셋은 음소거할 때도 스피커가 바뀔 수 있습니다.
- Windows 10/11 64비트에서 동작합니다.

### 소스로 실행 · 직접 만들기 (개발자용)
- Python 3.12와 `pip install -r requirements.txt`로 필요한 라이브러리를 설치한 뒤 `run.bat`을 실행하면 트레이에서 실행됩니다.
- `build.bat`을 실행하면 실행 파일과 설치 파일을 만듭니다. 버전은 `ambient.py`의 `APP_VERSION` 값 하나만 바꾸면 됩니다.

---

## English

![Audio output switches automatically between headset and speakers](docs/images/switch_en.png)

### Why I made this
I use a wireless headset, and switching the Windows audio output between my headset and speakers every time I put it on or took it off was tedious. I built this program so the output switches to the speakers when I take the headset off and back to the headset when I put it on. Sound controls that help when playing games and watching videos were added afterwards.

The whole program was built with **vibe coding** (writing code by talking with an AI).

### How it works
It works with **the microphone on your headset** — no extra hardware is needed.
- **Headset state detection**: when a wireless headset is placed on its dock or turned off, the dongle sends complete silence on the microphone. A headset that disconnects and disappears as a device is detected as well. In that state the output switches to your speakers, and back to the headset when you use it again.
- **Voice detection**: the app checks whether the microphone input is a human voice and lowers game and video sound while you talk.
- The microphone is analyzed only on this PC. Nothing is recorded or sent over the internet.

### Features
- **Automatic speaker switching by headset state**: switches to the speakers when the headset is docked, turned off or disconnected, and back to the headset when you use it again.
- **Lower other sounds while you talk**: game and video sound is lowered while your voice is detected.
- **Separate Game and Browser volume**: adjust with hotkeys, the keyboard volume wheel or the numpad, with an on-screen display.
- **Per-app sound**: choose Game / Browser / Not controlled for each app.
- **Play nearby voices in your headset** (optional): the microphone is cleaned with AI noise removal and played in the headset.
- **Settings window**, **customizable hotkeys**, and a **Korean / English** interface.

When you change the volume, a small display appears at the bottom of the screen.

![Game and Browser volume display](docs/images/osd_en.png)

The General tab of the Settings window.

<img src="docs/images/settings_en.png" alt="Settings window, General tab" width="600">

### Install
- Run `HeadsetManager_Setup_<version>.exe`. The setup language can be Korean or English.
- The installer shows the installed version and asks again before installing the same or an older version.
- Settings and logs are stored in `%APPDATA%\HeadsetManager` and are kept across updates.
- On first run, a window asks for your headset, microphone and the speaker to use when the headset is not in use.
  1. Headset: pick your headset. For a wireless headset, pick the dongle (receiver).
  2. Microphone: if you use the headset's own mic, leave it on "Same device as headset (auto)".
  3. Speaker when headset is off: pick the speaker to play sound when you're not using the headset. If you leave it on "(don't switch)", it will not switch to your speakers automatically.

### Usage
- **Left-click the tray icon**: opens the settings window.
- **Right-click the tray icon**: opens the menu.

```
Headset Manager 1.0.11             ← installed version
⚙ Open settings...
──────────
✔ Lower other sounds while I talk
   Play nearby voices in my headset
──────────
Game volume ○% → reset to 100%
Browser volume ○% → reset to 100%
──────────
Per-app sound ▶
Devices ▶
──────────
Quit
```

### Settings window
Change several settings in a row; changes apply and are saved immediately.
- **General**: ducking, nearby voices, Game/Browser volume, turn on at start, start with Windows, language
- **Per-app sound**: Game / Browser / Not controlled for each app
- **Devices**: headset, microphone, speaker when the headset is not in use, automatic switching
- **Hotkeys**: click [Change] and press the key combination you want; it applies immediately. [Clear] and [Reset all to defaults] are available.
- **Sound details**: status meter and sound sliders

### Default hotkeys
| Hotkey | Action |
|---|---|
| Ctrl+Alt+A | Lower other sounds while I talk on/off |
| Ctrl+Alt+Q | Quit (restores other apps' volume) |
| Ctrl + volume wheel | Game volume ±2% |
| Alt + volume wheel | Browser volume ±2% |
| Ctrl + Alt + Numpad 1 – 9 | Set to 10% – 90% (default target: Game) |
| Ctrl + Alt + Numpad 0 | 100% |
| Ctrl + Alt + Numpad Enter | Switch the numpad target Game ↔ Browser (back to Game after 5 s) |
| (none) | Play nearby voices on/off |

- Every hotkey can be changed in the settings window → Hotkeys tab.
- Hotkeys are registered with Windows, so they work even when an elevated (admin) app is in front.
- Numpad digits work while Num Lock is on.

### Game and Browser volume
- **Browser**: browsers (ego, Chrome, Edge, Whale, Firefox, Opera, Brave, Vivaldi) and apps you assign
- **Game**: every other app
- **Not controlled**: the volume is not changed; it is still lowered while you talk.
- Each app's Windows volume always follows the shown value (including 100%). Lowered values are kept across restarts and applied to newly started apps. To control an app's volume yourself, set it to "Not controlled" under Per-app sound.

### Language
- By default it follows the Windows display language (Korean Windows → Korean, otherwise English).
- Change it in the settings window → General → **언어 / Language**.

### Good to know
- **Security warnings**: the program is not code-signed, so Windows SmartScreen or some antivirus software may warn. Click "More info → Run anyway". You can also review the source (`ambient.py`) and run it with `run.bat`.
- **Hotkey conflicts**: registered hotkeys don't reach other apps. Change or clear a conflicting one in the settings window → Hotkeys tab.
- **Headset state detection** works with wireless headsets that send complete silence on the microphone when docked or turned off, and with headsets that disappear as a device when disconnected. Speakers are not switched until you choose a speaker to use when the headset is not in use.
- On headsets whose mute button makes the microphone completely silent, muting may also switch the speakers.
- Runs on Windows 10/11 64-bit.

### Run from source / build (developers)
- Install Python 3.12 and the libraries with `pip install -r requirements.txt`, then run `run.bat` to start it in the tray.
- Run `build.bat` to build the executable and the installer. Change only `APP_VERSION` in `ambient.py` to bump the version.
