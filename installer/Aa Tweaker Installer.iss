; Aa Tweaker - Inno Setup installer script (bootstrapper)
;
; Tiny installer: it does NOT bundle the 30 MB app. During setup it
; downloads FontChanger.exe from the GitHub Release, so the installer
; stays ~1-2 MB and the whole project remains open source.
;
; To publish a new version:
;   1. Build the app:     pyinstaller --onefile --windowed --uac-admin ^
;                           --name FontChanger --icon assets\app.ico ^
;                           --add-data "assets\app.ico;." font_changer.py
;   2. Upload dist\FontChanger.exe as an asset of a GitHub Release.
;   3. Recompile this script with ISCC.exe "Aa Tweaker Installer.iss"
;
;   Download URL used: {#AppExeUrl}  (GitHub "latest release" asset)

[Setup]
AppName=Aa Tweaker
AppVersion=1.0.0
AppVerName=Aa Tweaker 1.0.0
AppPublisher=Aa
DefaultDirName={autopf}\Aa Tweaker
DefaultGroupName=Aa Tweaker
DisableProgramGroupPage=yes
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
OutputBaseFilename=Aa Tweaker Installer
OutputDir=..\dist
SetupIconFile=..\assets\app.ico
WizardStyle=modern
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard_small.bmp
Compression=lzma2/max
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayIcon={app}\Aa-Tweaker.ico
UninstallDisplayName=Aa Tweaker
MinVersion=10.0.17763
VersionInfoVersion=1.0.0
VersionInfoCompany=Aa
VersionInfoDescription=Aa Tweaker
VersionInfoProductName=Aa Tweaker
VersionInfoProductVersion=1.0.0

; >>> Set this to your real GitHub repo (owner/repo) before publishing. <<<
#define AppExeUrl "https://github.com/YOUR_GITHUB_USER/Aa-Tweaker/releases/latest/download/FontChanger.exe"

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; download the app from the GitHub Release at install time
Source: "{#AppExeUrl}"; DestDir: "{app}"; DestName: "FontChanger.exe"; Flags: external ignoreversion
; local app icon (bundled, tiny)
Source: "..\assets\app.ico"; DestDir: "{app}"; DestName: "Aa-Tweaker.ico"; Flags: ignoreversion

[Icons]
Name: "{group}\Aa Tweaker"; Filename: "{app}\FontChanger.exe"; IconFilename: "{app}\Aa-Tweaker.ico"; WorkingDir: "{app}"
Name: "{autodesktop}\Aa Tweaker"; Filename: "{app}\FontChanger.exe"; IconFilename: "{app}\Aa-Tweaker.ico"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\FontChanger.exe"; Description: "Launch Aa Tweaker"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"