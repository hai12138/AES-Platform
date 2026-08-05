; AES Lab 1.0.0 Windows x86_64 Installer (Inno Setup 6)
;
; Requirements implemented:
; - user-level install (no admin), custom install dir, custom data dir
; - no global PATH change, no auto-start, no MCP registration, no Skill
;   install, no network access
; - optional desktop / start menu shortcuts
; - Repair = re-run this installer (same version, data preserved)
; - Upgrade = same AppId; data directory preserved
; - Uninstall keeps data by default; deleting data requires explicit
;   confirmation on the uninstaller page (double confirmation)
; - transactional rollback: post-install health verification; on failure the
;   freshly installed application is uninstalled automatically

#define AppName "AES Lab"
#ifndef AppVersion
#define AppVersion "1.0.0-rc.4"
#endif
#define AppPublisher "AES Lab"
#define AppId "{{F2C0B2E9-2D1A-4A6E-8C44-AESLAB1D0V01}"
#ifndef SourceDir
#define SourceDir "..\dist\standalone\AES-Lab-1.0.0-rc.4-win-x64"
#endif
#ifndef OutputBaseFilename
#define OutputBaseFilename "AES-Lab-1.0.0-rc.4-win-x64-setup"
#endif
#define OutputDir "..\dist"

[Setup]
AppId={#AppId}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
AppComments=AES Lab - Agent Engineering Standard Laboratory
AppContact=https://github.com/agile-ai-lab/aes-lab
DefaultDirName={localappdata}\Programs\AES-Lab
DefaultGroupName=AES Lab
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir={#OutputDir}
OutputBaseFilename=AES-Lab-{#AppVersion}-win-x64-setup
SetupLogging=yes
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\aes-lab.exe
UninstallDisplayName={#AppName} {#AppVersion}
CloseApplications=no
ChangesEnvironment=no
ChangesAssociations=no
ShowLanguageDialog=no
AlwaysRestart=no
UsePreviousAppDir=yes
UsePreviousTasks=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "startmenuicon"; Description: "Create a Start Menu shortcut"; GroupDescription: "Additional shortcuts:"; Flags: checkedonce
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion; Excludes: "data,*.log"

[Icons]
Name: "{autoprograms}\AES Lab\AES Lab"; Filename: "{app}\aes-lab.exe"; WorkingDir: "{app}"; Tasks: startmenuicon
Name: "{autodesktop}\AES Lab"; Filename: "{app}\aes-lab.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[UninstallDelete]
; Remove the runtime-generated data-dir pointer (not tracked by [Files]);
; the actual user data directory is intentionally preserved.
Type: files; Name: "{app}\data-dir.txt"
Type: dirifempty; Name: "{app}"

[Code]
var
  DataDirPage: TInputDirWizardPage;
  DeleteData: Boolean;
  UninstallDataDir: String;

const
  DATA_DIR_FILE = 'data-dir.txt';

function GetDefaultDataDir: String;
begin
  Result := ExpandConstant('{localappdata}\AES-Lab\Data');
end;

procedure InitializeWizard;
var
  ParamDataDir: String;
begin
  DataDirPage := CreateInputDirPage(
    wpSelectProgramGroup,
    'Select Data Directory',
    'Where should AES Lab store its data?',
    'AES Lab stores your projects, database, backups and settings in this ' +
      'directory. It is preserved across upgrades and repairs, and is kept ' +
      'when you uninstall the application (unless you explicitly delete it).',
    False,
    'Data Directory');
  DataDirPage.Add('');
  DataDirPage.Values[0] := GetDefaultDataDir;
  ParamDataDir := ExpandConstant('{param:DATA_DIR|}');
  if ParamDataDir <> '' then
    DataDirPage.Values[0] := ParamDataDir;
end;

function VerifyInstalledApplication: Boolean;
var
  ResultCode: Integer;
  AppExe: String;
  Params: String;
begin
  Result := False;
  // aes-lab.exe is the windowed desktop launcher (opens the browser and stays
  // running), so the post-install health verification uses the CLI entry
  // aes.exe instead of launching the GUI during setup.
  AppExe := ExpandConstant('{app}\aes.exe');
  Params := 'system health --install-root "' + DataDirPage.Values[0] + '"';
  Log('verify exe: ' + AppExe);
  if FileExists(AppExe) then
    Log('verify exe exists: True')
  else
    Log('verify exe exists: False');
  Log('verify params: ' + Params);
  if Exec(AppExe, Params, '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    Log('verify exec started; result code: ' + IntToStr(ResultCode));
    Result := (ResultCode = 0);
  end
  else
    Log('verify exec failed to start; last error: ' + SysErrorMessage(DLLGetLastError));
end;

procedure RollbackFreshInstall;
var
  Uninstaller: String;
  ResultCode: Integer;
begin
  Uninstaller := ExpandConstant('{app}\unins000.exe');
  if FileExists(Uninstaller) then
    Exec(Uninstaller, '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', '', SW_HIDE,
      ewWaitUntilTerminated, ResultCode);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  DataDir: String;
  AppDir: String;
begin
  Result := '';
  DataDir := DataDirPage.Values[0];
  AppDir := ExpandConstant('{app}');
  if CompareText(DataDir, AppDir) = 0 then
  begin
    Result := 'The data directory must be different from the application ' +
      'directory. Please choose another data directory.';
    Exit;
  end;
  if DirExists(DataDir) then
  begin
    if not DirExists(DataDir + '\data') and not DirExists(DataDir + '\config') then
    begin
      // Existing folder that is not an AES Lab data directory: require the
      // user to confirm rather than silently mixing data.
      if MsgBox('The selected data directory already exists but does not look ' +
        'like an AES Lab data directory. Continue?', mbConfirmation,
        MB_YESNO) <> IDYES then
        Result := 'Installation cancelled.';
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  DataDir: String;
  DataDirFile: String;
  Lines: TArrayOfString;
  Ok: Boolean;
begin
  if CurStep = ssPostInstall then
  begin
    DataDir := DataDirPage.Values[0];
    DataDirFile := ExpandConstant('{app}\') + DATA_DIR_FILE;
    SetArrayLength(Lines, 1);
    Lines[0] := DataDir;
    SaveStringsToUTF8FileWithoutBOM(DataDirFile, Lines, False);
    Log('AES Lab data directory: ' + DataDir);
    Ok := VerifyInstalledApplication();
    if not Ok then
    begin
      RollbackFreshInstall();
      RaiseException('AES Lab installation verification failed. The ' +
        'installation has been rolled back. No partial installation was left ' +
        'behind. See the setup log for details.');
    end;
  end;
end;

// ---------------------------------------------------------------------------
// Uninstaller: keep data by default; explicit double confirmation to delete.
// ---------------------------------------------------------------------------

function InitializeUninstall: Boolean;
var
  DataDirFile: String;
  DataDirRaw: AnsiString;
begin
  Result := True;
  UninstallDataDir := '';
  DataDirFile := ExpandConstant('{app}\') + DATA_DIR_FILE;
  if FileExists(DataDirFile) and LoadStringFromFile(DataDirFile, DataDirRaw) then
    UninstallDataDir := Trim(Utf8Decode(DataDirRaw));
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    if UninstallDataDir <> '' then
    begin
      if UninstallSilent() then
        // Silent/scripted uninstall always preserves data.
        DeleteData := False
      else
        // Second confirmation (the standard uninstall confirmation already
        // appeared). Default answer is NO: data is preserved.
        DeleteData :=
          MsgBox('Delete the AES Lab data directory too?' + Chr(13) + Chr(10) +
            UninstallDataDir + Chr(13) + Chr(10) + Chr(13) + Chr(10) +
            'Choose No to keep your data so you can reinstall later.',
            mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES;
    end;
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    if DeleteData and (UninstallDataDir <> '') then
      DelTree(UninstallDataDir, True, True, True);
  end;
end;
