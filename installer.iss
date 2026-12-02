; 헤드셋 매니저 (Headset Manager) 설치 파일 스크립트 - Inno Setup 6   (예전 이름: 주변 소리 / AmbientSound)
; build.bat이 exe를 만든 뒤 자동으로 컴파일해요. 결과: installer\HeadsetManager_Setup_<버전>.exe
; 설치 화면은 한국어 / 영어 (Windows 언어에 맞춰 먼저 골라져 있음)

#ifndef AppVersion
  #define AppVersion "1.0.12"   ; build.py가 ambient.py의 APP_VERSION을 넘겨줌
#endif
#define AppExe "HeadsetManager.exe"
#define OldExe "AmbientSound.exe"
#ifndef DistDir
  #define DistDir "dist\HeadsetManager"
#endif

[Setup]
; 예전 '주변 소리'와 같은 AppId → 그 위에 업데이트로 설치됨 (버전 확인, 설정 유지)
AppId={{6F3B2C1A-8D4E-4B7A-9C2F-3E5A1D7B9C04}
AppName={cm:MyAppName}
AppVersion={#AppVersion}
AppVerName={cm:MyAppName} {#AppVersion}
AppPublisher=HeadsetManager
DefaultDirName={autopf}\HeadsetManager
UsePreviousAppDir=no
DefaultGroupName={cm:MyAppName}
UsePreviousGroup=no
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=installer
OutputBaseFilename=HeadsetManager_Setup_{#AppVersion}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={cm:MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=no
ShowLanguageDialog=yes

[Languages]
Name: "korean"; MessagesFile: "compiler:Languages\Korean.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
korean.MyAppName=헤드셋 매니저
english.MyAppName=Headset Manager
korean.TaskGroup=추가 설정:
english.TaskGroup=Additional settings:
korean.TaskAutostart=윈도우를 켤 때 자동으로 실행
english.TaskAutostart=Start with Windows
korean.TaskDesktop=바탕화면에 바로가기 만들기
english.TaskDesktop=Create a desktop shortcut
korean.IconManual=사용 설명서
english.IconManual=User guide
korean.IconUninstall=헤드셋 매니저 제거
english.IconUninstall=Uninstall Headset Manager
korean.RunNow=지금 실행
english.RunNow=Run now
korean.VerUpdate=지금 설치된 버전: %1%n새 버전: %2%n%n새 버전으로 업데이트할게요.
english.VerUpdate=Installed version: %1%nNew version: %2%n%nIt will be updated to the new version.
korean.VerSame=이미 같은 버전(%1)이 설치돼 있어요.%n%n다시 설치할까요?
english.VerSame=The same version (%1) is already installed.%n%nInstall it again?
korean.VerOlder=지금 설치된 버전(%1)이 이 설치 파일(%2)보다 새 버전이에요.%n%n예전 버전으로 바꿀까요?
english.VerOlder=The installed version (%1) is newer than this installer (%2).%n%nReplace it with the older version?
korean.DelSettings=설정 파일도 지울까요?%n(다시 설치할 때 설정을 유지하려면 "아니요")
english.DelSettings=Delete the settings too?%n(Choose "No" to keep your settings for a reinstall)

[Tasks]
Name: "autostart"; Description: "{cm:TaskAutostart}"; GroupDescription: "{cm:TaskGroup}"
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; GroupDescription: "{cm:TaskGroup}"; Flags: unchecked

[Files]
Source: "{#DistDir}\*"; DestDir: "{app}"; Excludes: "settings.json,*.log"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; 예전 '주변 소리'의 바로가기 (시작 메뉴·바탕화면)
Type: filesandordirs; Name: "{autoprograms}\주변 소리"
Type: files; Name: "{autodesktop}\주변 소리.lnk"

[Icons]
Name: "{group}\{cm:MyAppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:IconManual}"; Filename: "{app}\README.md"
Name: "{group}\{cm:IconUninstall}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{cm:MyAppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "HeadsetManager"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:RunNow}"; Flags: nowait postinstall skipifsilent

[Code]
const
  UninstKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F3B2C1A-8D4E-4B7A-9C2F-3E5A1D7B9C04}_is1';

{ -- 설치된 버전 알려 주기 -- }

{ '1.0.10' 같은 버전 비교용: 앞에서부터 숫자 하나씩 }
function VersionPart(var S: String): Integer;
var
  P: Integer;
begin
  P := Pos('.', S);
  if P = 0 then begin
    Result := StrToIntDef(S, 0); S := '';
  end else begin
    Result := StrToIntDef(Copy(S, 1, P - 1), 0); Delete(S, 1, P);
  end;
end;

{ A가 크면 1, 같으면 0, 작으면 -1 }
function CompareVer(A, B: String): Integer;
var
  X, Y, I: Integer;
begin
  Result := 0;
  for I := 1 to 4 do begin
    X := VersionPart(A); Y := VersionPart(B);
    if X > Y then begin Result := 1; Exit; end;
    if X < Y then begin Result := -1; Exit; end;
  end;
end;

{ 설치 기록이 여러 곳(사용자별·모든 사용자)에 남아 있을 수 있어서 가장 높은 버전을 씀 }
procedure TakeHigher(Root: Integer; var Best: String);
var
  V: String;
begin
  if RegQueryStringValue(Root, UninstKey, 'DisplayVersion', V) then
    if (Best = '') or (CompareVer(V, Best) > 0) then
      Best := V;
end;

function InstalledVersion(): String;
begin
  Result := '';
  TakeHigher(HKCU, Result);
  TakeHigher(HKLM64, Result);
  TakeHigher(HKLM32, Result);
end;

function InitializeSetup(): Boolean;
var
  Old: String;
  C: Integer;
begin
  Result := True;
  Old := InstalledVersion();
  if Old = '' then
    Exit;
  C := CompareVer('{#AppVersion}', Old);
  if C > 0 then
    MsgBox(FmtMessage(CustomMessage('VerUpdate'), [Old, '{#AppVersion}']), mbInformation, MB_OK)
  else if C = 0 then
    Result := MsgBox(FmtMessage(CustomMessage('VerSame'), [Old]), mbConfirmation, MB_YESNO) = IDYES
  else
    Result := MsgBox(FmtMessage(CustomMessage('VerOlder'), [Old, '{#AppVersion}']),
                     mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
end;

{ 실행 중인 프로그램(새 이름·예전 이름)을 정상 종료 요청 → 안 되면 강제 종료 }
procedure StopApp();
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/IM {#AppExe} /IM {#OldExe}', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Sleep(1500);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM {#AppExe} /IM {#OldExe}', '', SW_HIDE, ewWaitUntilTerminated, Code);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopApp();
  Result := '';
end;

{ 예전 '주변 소리'가 설치돼 있던 폴더 지우기 (새 폴더는 HeadsetManager) }
procedure RemoveOldDir(Dir: String);
begin
  if (Dir <> '') and DirExists(Dir) and (CompareText(RemoveBackslash(Dir), RemoveBackslash(ExpandConstant('{app}'))) <> 0) then
    DelTree(Dir, True, True, True);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    { 예전 이름의 자동 실행은 항상 지움 (새 이름으로 등록) }
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'AmbientSound');
    if not WizardIsTaskSelected('autostart') then
      RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'HeadsetManager');
    RemoveOldDir(ExpandConstant('{commonpf}\AmbientSound'));
    RemoveOldDir(ExpandConstant('{localappdata}\Programs\AmbientSound'));
    { 다른 설치 방식(사용자별 ↔ 모든 사용자)으로 예전에 남은 설치 기록은 지움 (파일은 위에서 지웠음) }
    if IsAdminInstallMode then
      RegDeleteKeyIncludingSubkeys(HKCU, UninstKey)
    else begin
      RegDeleteKeyIncludingSubkeys(HKLM64, UninstKey);
    end;
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    StopApp();
    { 프로그램 안에서 켠 자동 실행도 지움 }
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'HeadsetManager');
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'AmbientSound');
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    if DirExists(ExpandConstant('{userappdata}\HeadsetManager')) or DirExists(ExpandConstant('{userappdata}\AmbientSound')) then
      if MsgBox(CustomMessage('DelSettings'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(ExpandConstant('{userappdata}\HeadsetManager'), True, True, True);
        DelTree(ExpandConstant('{userappdata}\AmbientSound'), True, True, True);
      end;
  end;
end;
