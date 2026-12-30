; Author and Copyright © Harald Hanöfner
; MIT License
;
; Inno Setup installer script (UTF-8; without BOM it needs version 6.3 or later)

; Settings of this project
#define MyAppName "TMOrganizer"
#define MyAppExeName "tmorganizer.exe"
#define MyAppPublisher "Harald Hanöfner"
#define MyAppLicense "LICENSE.txt"

; Derived from 'pyproject.toml' and the folders of 'dev/scripts/build_dist.py'
#define MyAppVersion StringChange(ReadIni(AddBackslash(SourcePath) + "pyproject.toml", "project", "version"), '"', '')
#define MyAppOutputDir AddBackslash(SourcePath) + "dist\" + LowerCase(MyAppName) + "-" + MyAppVersion
#define MyAppSourceDir MyAppOutputDir + "\win-app"
#if !FileExists(MyAppSourceDir + "\" + MyAppExeName)
  #error No app of this version, run dev/scripts/build_dist.py --win-app
#endif

[Setup]
AppId={{1F396DA5-B3D1-4031-BB7D-9C412A4A6A39}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf64}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=no
OutputDir={#MyAppOutputDir}
; The update of the app downloads this name, see 'conf.py'
OutputBaseFilename={#LowerCase(MyAppName)}-{#MyAppVersion}-win-installer
LicenseFile={#MyAppLicense}
SetupIconFile={#MyAppSourceDir}\resources\app.ico
; Must be numeric, but MyAppVersion can be '2.9.0rc1': use the exe's file version
VersionInfoVersion={#GetVersionNumbersString(MyAppSourceDir + "\" + MyAppExeName)}
Compression=lzma
SolidCompression=yes
DisableDirPage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[CustomMessages]
en.MyUninstallCaption=Further preparations
en.MyUninstallDescription=Uninstall the old version
en.MyUninstallMsg=Click Next to start the uninstaller of the old %1 version. The user settings remain unchanged.
en.VcRedistInstallMsg=Install "Microsoft Visual C++ Redistributable Package" ...
de.MyUninstallCaption=Weitere Vorbereitungen
de.MyUninstallDescription=Deinstallieren der alten Version
de.MyUninstallMsg=Klicken Sie auf "Weiter" um die Deinstallation der alten %1 Version zu starten. Die Benutzereinstellungen bleiben unverändert.
de.VcRedistInstallMsg=Installiere "Microsoft Visual C++ Redistributable Package" ...

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "quicklaunchicon"; Description: "{cm:CreateQuickLaunchIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked;

[Files]
Source: "{#MyAppSourceDir}\*"; DestDir: "{app}"; Excludes: "config\options"; Flags: ignoreversion recursesubdirs createallsubdirs;
Source: "extra\VC_redist.x64.exe"; DestDir: {tmp}; Flags: deleteafterinstall

[Dirs]
Name: "{app}"; Permissions: users-modify

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{autoappdata}\Microsoft\Internet Explorer\Quick Launch\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: quicklaunchicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.tmo"; ValueType:  string; ValueData: "{#MyAppName}.tmofile"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\{#MyAppName}.tmofile"; ValueType:  string; ValueData: "{#MyAppName}-File"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\{#MyAppName}.tmofile\DefaultIcon"; ValueType:  string; ValueData: "{app}\resources\app-file.ico"
Root: HKA; Subkey: "Software\Classes\{#MyAppName}.tmofile\shell"; ValueType:  string; ValueData: "Open"
Root: HKA; Subkey: "Software\Classes\{#MyAppName}.tmofile\shell\open\command"; ValueType:  string; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Run]
Filename: "{tmp}\VC_redist.x64.exe"; Parameters: "/quiet /norestart"; StatusMsg: "{cm:VcRedistInstallMsg}"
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
