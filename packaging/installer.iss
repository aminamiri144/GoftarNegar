; Inno Setup script — per-user install, no admin required.
; Build the app first (from the repository root):
;   pyinstaller packaging\GoftarNegar.spec --noconfirm
; Then compile this file with Inno Setup 6.x:
;   ISCC.exe packaging\installer.iss
; Output: Output\GoftarNegar-Setup.exe
;
; نکته: برای نصب‌کنندهٔ کاملاً فارسی، اگر Inno Setup زبان Persian را داشته باشد
; می‌توانید خط Languages را به "compiler:Languages\Persian.isl" تغییر دهید.

#define MyAppName "گفتارنگار"
#define MyAppNameEn "GoftarNegar"
#define MyAppVersion "1.2.0"
#define MyAppPublisher "GoftarNegar"
#define MyAppURL "https://github.com/aminamiri144/GoftarNegar"
#define MyAppExeName "GoftarNegar.exe"

[Setup]
; Resolve all relative paths (dist\, assets\, Output\) from the repo root.
SourceDir=..
AppId={{7C4B2F1A-9D3E-4A61-8B2C-5F0E7A9D1C34}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
AppComments=Lightweight Persian speech-to-text for Windows
DefaultDirName={localappdata}\Programs\{#MyAppNameEn}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputBaseFilename={#MyAppNameEn}-Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\icons\goftar.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "autostart"; Description: "اجرای گفتارنگار هنگام ورود به ویندوز"; GroupDescription: "شروع خودکار:"; Flags: unchecked
Name: "desktopicon"; Description: "ساخت میان‌بر روی دسکتاپ"; GroupDescription: "میان‌برها:"

[Files]
Source: "dist\{#MyAppNameEn}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\حذف {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Value name stays "GoftarNegar" to match config.AUTOSTART_VALUE in the app.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "GoftarNegar"; ValueData: """{app}\{#MyAppExeName}"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "اجرای گفتارنگار"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'GoftarNegar');
  end;
end;
