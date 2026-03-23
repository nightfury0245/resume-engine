[Setup]
AppName=Resume Engine Desktop
AppVersion=0.1.0
DefaultDirName={localappdata}\ResumeEngineDesktop
DefaultGroupName=Resume Engine Desktop
OutputDir=dist
OutputBaseFilename=resume-engine-desktop-installer
Compression=lzma
SolidCompression=yes

[Files]
Source: "dist\ResumeEngineDesktop.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Resume Engine Desktop"; Filename: "{app}\ResumeEngineDesktop.exe"
Name: "{group}\Uninstall Resume Engine Desktop"; Filename: "{uninstallexe}"
