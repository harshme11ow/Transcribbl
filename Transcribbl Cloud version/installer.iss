#define AppName "Transcribbl"
#define AppVersion "1.0"
#define AppExe "Transcribbl.exe"
#define AppUserModelID "Transcribbl.App.1.0"

[Setup]
AppId={{819E55B7-A914-48E5-932A-59B97BDC1657}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Harshaa Rajarajan and Becca Golden
DefaultDirName={localappdata}\Programs\{#AppName}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile=app_icon.ico
WizardSmallImageFile=build\installer\wizard_icon.png
WizardImageFile=build\installer\wizard_side.png
WizardImageBackColor=#f3f6fb
OutputDir=installer_output
OutputBaseFilename=Transcribbl_Setup_v{#AppVersion}
Compression=lzma2
SolidCompression=yes

[Files]
Source: "dist\Transcribbl\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; AppUserModelID: "{#AppUserModelID}"

[Run]
Filename: "{app}\{#AppExe}"; Description: "Launch {#AppName}"; Flags: nowait postinstall skipifsilent
