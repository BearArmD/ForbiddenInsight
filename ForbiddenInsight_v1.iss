; ============================================================================
;  ForbiddenInsight_v1.iss
;  Forbidden Cheese Development
;
;  BUILD ORDER:
;    1. Activate venv, run PyInstaller (exe lands in dist\)
;    2. Open this .iss in Inno Setup -> Build menu -> Compile
;    3. Installer lands in ForbiddenInsight\Output\
; ============================================================================

[Setup]
AppName=ForbiddenInsight
AppVersion=1.2
AppVerName=ForbiddenInsight 1.2
AppPublisher=Forbidden Cheese Development
AppPublisherURL=https://sites.google.com/view/forbidden-cheese
DefaultDirName={localappdata}\ForbiddenInsight
DefaultGroupName=ForbiddenInsight
OutputDir=Output
OutputBaseFilename=ForbiddenInsight_Setup_v1.2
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
Source: "D:\Forbid_Files\ForbiddenInsight\dist\ForbiddenInsight.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "D:\Forbid_Files\ForbiddenInsight\ForbiddenInsight.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "D:\Forbid_Files\ForbiddenInsight\ForbidLogo2.png"; DestDir: "{app}"; Flags: ignoreversion
Source: "D:\Forbid_Files\ForbiddenInsight\SplashVideo.mp4"; DestDir: "{app}"; Flags: ignoreversion
Source: "D:\Forbid_Files\ForbiddenInsight\SplashSound.wav"; DestDir: "{app}"; Flags: ignoreversion
Source: "D:\Forbid_Files\ForbiddenInsight\BGM.wav"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\ForbiddenInsight"; Filename: "{app}\ForbiddenInsight.exe"; IconFilename: "{app}\ForbiddenInsight.ico"
Name: "{group}\Uninstall ForbiddenInsight"; Filename: "{uninstallexe}"
Name: "{userdesktop}\ForbiddenInsight"; Filename: "{app}\ForbiddenInsight.exe"; Tasks: desktopicon; IconFilename: "{app}\ForbiddenInsight.ico"

[Run]
Filename: "{app}\ForbiddenInsight.exe"; Description: "Launch ForbiddenInsight now"; Flags: nowait postinstall skipifsilent