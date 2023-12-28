; Author: Hanöfner Harald (C) Copyright 2016-2019
; License: MIT License
;
; Inno Setup installer script

#define MyAppName "TMOrganizer"
#define MyAppExeName "tmorganizer.exe"
#define MyAppVersion "2.2.0"
#define MyAppPublisher "Hanöfner Harald"
#define MyAppSourceDir "build"
#define MyAppOutputDir "build"
#define MyAppLicense "LICENSE.txt"

[Setup]
AppId={{1F396DA5-B3D1-4031-BB7D-9C412A4A6A39}
AppName={#MyAppName}
AppVerName={#MyAppName}
AppPublisher={#MyAppPublisher}
DefaultDirName={commonpf64}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=no
OutputDir={#MyAppOutputDir}
OutputBaseFilename={#LowerCase(MyAppName)}-{#MyAppVersion}-setup-x64
LicenseFile={#MyAppLicense}
SetupIconFile={#MyAppSourceDir}\resources\app.ico
Compression=lzma
SolidCompression=yes
VersionInfoVersion={#MyAppVersion}
UsePreviousAppDir=no
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[CustomMessages]
en.MyUninstallCaption=Further preparations
en.MyUninstallDescription=Uninstall the old version
en.MyUninstallMsg=Click Next to start the uninstaller of the old %1 version. The user settings remain unchanged.
en.VcRedistInstallMsg=Install "Microsoft Visual C++ 2017 Redistributable Package" ...
de.MyUninstallCaption=Weitere Vorbereitungen
de.MyUninstallDescription=Deinstallieren der alten Version
de.MyUninstallMsg=Klicken Sie auf "Weiter" um die Deinstallation der alten %1 Version zu starten. Die Benutzereinstellungen bleiben unverändert.
de.VcRedistInstallMsg=Installiere "Microsoft Visual C++ 2017 Redistributable Package" ...

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked; OnlyBelowVersion: 0,6.1

[Files]
Source: "{#MyAppSourceDir}\*"; DestDir: "{app}"; Excludes: "config\options"; Flags: ignoreversion recursesubdirs createallsubdirs;
Source: "extra\vc_redist.x64.exe"; DestDir: {tmp}; Flags: deleteafterinstall

[Dirs]
Name: "{app}"; Permissions: users-modify

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{commonappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Registry]
Root: HKCR; Subkey: ".tmo"; ValueType:  string; ValueData: "{#MyAppName}.tmofile"; Flags: uninsdeletekey
Root: HKCR; Subkey: "{#MyAppName}.tmofile"; ValueType:  string; ValueData: "{#MyAppName}-File"; Flags: uninsdeletekey
Root: HKCR; Subkey: "{#MyAppName}.tmofile\DefaultIcon"; ValueType:  string; ValueData: "{app}\resources\app-file.ico"
Root: HKCR; Subkey: "{#MyAppName}.tmofile\shell"; ValueType:  string; ValueData: "Open"
Root: HKCR; Subkey: "{#MyAppName}.tmofile\shell\open\command"; ValueType:  string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{tmp}\vc_redist.x64.exe"; Parameters: "/quiet /norestart"; StatusMsg: "{cm:VcRedistInstallMsg}"
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; =============================================================================
; Extra code for more specific things ...
; =============================================================================

[Code]
var
  UninstPath: string;
  UninstallPage: TOutputMsgWizardPage;

// Get the uninstall path of the last installation
function GetUninstallerPath: string;
var
  RegKey: string;
begin
  Result := '';
  RegKey := ExpandConstant('Software\Microsoft\Windows\CurrentVersion\Uninstall\{#SetupSetting("AppId")}_is1');
  if not RegQueryStringValue(HKEY_LOCAL_MACHINE, RegKey, 'UninstallString', Result) then
    RegQueryStringValue(HKEY_CURRENT_USER, RegKey, 'UninstallString', Result);
end;

// Perform the uninstalling after clicking next on the appropriate page
function NextButtonClick(CurPageID: Integer): Boolean;
var
  ResultCode: Integer;
begin
  if UninstPath <> '' then begin
    if CurPageID = UninstallPage.ID then begin
      Exec(UninstPath, '/SILENT', '', SW_SHOW, ewWaitUntilTerminated, ResultCode);
    end;
  end;
  Result := True;
end;

// Create and insert the uninstalling page if necessary
procedure InitializeWizard;
begin
  UninstPath := RemoveQuotes(GetUninstallerPath);
  if UninstPath <> '' then begin
    UninstallPage := CreateOutputMsgPage(wpSelectTasks,
      CustomMessage('MyUninstallCaption'), CustomMessage('MyUninstallDescription'),
      FmtMessage(CustomMessage('MyUninstallMsg'), ['{#SetupSetting("AppName")}']));
  end;
end;
