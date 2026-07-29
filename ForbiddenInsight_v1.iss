; ============================================================================
;  ForbiddenInsight_v1.iss
;  Forbidden Cheese Development
;
;  BUILD ORDER:
;    1. Activate venv, run PyInstaller (exe lands in dist\)
;    2. Open this .iss in Inno Setup -> Build menu -> Compile (Ctrl+F9)
;    3. Installer lands in ForbiddenInsight\Output\
;
;  NOTE: [Files] sources are RELATIVE to this .iss file's folder, so the
;  script works from any drive. Keep this .iss in the project root next to
;  ForbiddenInsight.py, with the built exe in the dist\ subfolder.
; ============================================================================

[Setup]
AppName=ForbiddenInsight
AppVersion=1.3
AppVerName=ForbiddenInsight 1.3
AppPublisher=Forbidden Cheese Development
AppPublisherURL=https://sites.google.com/view/forbidden-cheese
DefaultDirName={localappdata}\ForbiddenInsight
DefaultGroupName=ForbiddenInsight
OutputDir=Output
OutputBaseFilename=ForbiddenInsight_Setup_v1.3
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
WizardStyle=modern
WizardResizable=no
MinVersion=6.2

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce

[Files]
Source: "dist\ForbiddenInsight.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "ForbiddenInsight.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "ForbidLogo2.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "SplashVideo.mp4"; DestDir: "{app}"; Flags: ignoreversion
Source: "SplashSound.WAV"; DestDir: "{app}"; DestName: "SplashSound.wav"; Flags: ignoreversion
Source: "BGM.WAV"; DestDir: "{app}"; DestName: "BGM.wav"; Flags: ignoreversion

[Icons]
Name: "{group}\ForbiddenInsight"; Filename: "{app}\ForbiddenInsight.exe"; IconFilename: "{app}\ForbiddenInsight.ico"
Name: "{group}\Uninstall ForbiddenInsight"; Filename: "{uninstallexe}"
Name: "{userdesktop}\ForbiddenInsight"; Filename: "{app}\ForbiddenInsight.exe"; Tasks: desktopicon; IconFilename: "{app}\ForbiddenInsight.ico"

[Run]
Filename: "{app}\ForbiddenInsight.exe"; Description: "Launch ForbiddenInsight now"; Flags: nowait postinstall skipifsilent
