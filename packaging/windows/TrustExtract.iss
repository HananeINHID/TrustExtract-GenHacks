#ifndef ProjectRoot
#define ProjectRoot AddBackslash(SourcePath) + "..\.."
#endif
#define BundleDir ProjectRoot + "\build\windows\dist\TrustExtract"
#define ModelDir ProjectRoot + "\local-ai\model_artifacts\fine_tuned\xlm_roberta"

[Setup]
AppId={{C623CE04-0DA9-49D3-89A0-7083323E72AC}
AppName=TrustExtract
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\TrustExtract
DefaultGroupName=TrustExtract
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#ProjectRoot}\release
OutputBaseFilename=TrustExtract-Setup
Compression=lzma2/fast
SolidCompression=no
DiskSpanning=no
WizardStyle=modern
UninstallDisplayIcon={app}\TrustExtract.exe

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#BundleDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#ModelDir}\config.json"; DestDir: "{app}\model"; Flags: ignoreversion
Source: "{#ModelDir}\label2id.json"; DestDir: "{app}\model"; Flags: ignoreversion
Source: "{#ModelDir}\model.safetensors"; DestDir: "{app}\model"; Flags: ignoreversion
Source: "{#ModelDir}\tokenizer.json"; DestDir: "{app}\model"; Flags: ignoreversion
Source: "{#ModelDir}\tokenizer_config.json"; DestDir: "{app}\model"; Flags: ignoreversion

[Icons]
Name: "{group}\TrustExtract"; Filename: "{app}\TrustExtract.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\TrustExtract"; Filename: "{app}\TrustExtract.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\TrustExtract.exe"; Description: "Launch TrustExtract"; Flags: nowait postinstall skipifsilent
