; MultiConverter installer (Inno Setup 6.3+ or 7).
; Built by installer/build_release.py (CI) or installer.bat (local Windows build).
; Installs per user: no administrator rights needed.

#define AppName "MultiConverter"
#define AppExe "MultiConverter.exe"
#define Author "Vladislav"
#define AppURL "https://github.com/VladislavLytkin/MultiConverter"
#ifndef MyVersion
  #define MyVersion "0.0.0"
#endif
#ifndef SourceDir
  #error SourceDir is not set - run installer.bat or installer/build_release.py
#endif
#ifndef OutDir
  #define OutDir "."
#endif
#ifndef OutBase
  #define OutBase "MultiConverter-Setup-" + MyVersion
#endif
#define Art SourcePath + "artwork\"

[Setup]
AppId={{8F3C2A51-6B1E-4D7A-9C55-2E41B7D0A9F3}
AppName={#AppName}
AppVersion={#MyVersion}
AppVerName={#AppName} {#MyVersion}
AppPublisher={#Author}
AppPublisherURL={#AppURL}
AppSupportURL={#AppURL}/issues
AppUpdatesURL={#AppURL}/releases
AppCopyright=Made by {#Author}
AppComments=Local file converter. Made by {#Author}
VersionInfoCompany={#Author}
VersionInfoCopyright=Made by {#Author}
VersionInfoDescription={#AppName} Setup
VersionInfoProductName={#AppName}
VersionInfoVersion={#MyVersion}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
PrivilegesRequired=lowest
DisableDirPage=yes
DisableProgramGroupPage=yes
LicenseFile={#SourcePath}..\LICENSE
OutputDir={#OutDir}
OutputBaseFilename={#OutBase}
#ifdef IconFile
SetupIconFile={#IconFile}
#endif
WizardImageFile={#Art}wizard-100.bmp,{#Art}wizard-150.bmp,{#Art}wizard-200.bmp
WizardSmallImageFile={#Art}wizard-small-100.bmp,{#Art}wizard-small-150.bmp,{#Art}wizard-small-200.bmp
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
; Shown at the bottom of every wizard page
BeveledLabel=Made by {#Author}
en.WelcomeLabel2=This will install [name/ver] on your computer.%n%nMultiConverter turns files from one format into another: code, notebooks and documents into PDF, images into the format you need. It can also compress and merge PDFs. Everything runs locally.%n%nMade by {#Author}
ru.WelcomeLabel2=Программа установит [name/ver] на этот компьютер.%n%nMultiConverter превращает файлы из одного формата в другой: код, ноутбуки и документы в PDF, картинки в нужный формат, умеет сжимать и склеивать PDF. Всё работает локально.%n%nMade by {#Author}
en.FinishedLabel=[name] is installed.%n%nStart it from the desktop shortcut or the Start menu, then simply drag files into the window.%n%nMade by {#Author}
ru.FinishedLabel=Готово! [name] установлен.%n%nЗапускать его можно ярлыком на рабочем столе или через меню «Пуск». Файлы можно просто перетаскивать в окно программы.%n%nMade by {#Author}

[CustomMessages]
en.ShellMenu=Add MultiConverter to the Explorer right-click menu
ru.ShellMenu=Добавить MultiConverter в меню правой кнопки мыши в Проводнике
en.Extras=Extras:
ru.Extras=Удобства:
en.AppComment=File converter. Made by {#Author}
ru.AppComment=Конвертер файлов. Made by {#Author}
en.ShellStatus=Adding Explorer menu entries...
ru.ShellStatus=Добавляю пункты в меню Проводника...

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "shellmenu"; Description: "{cm:ShellMenu}"; GroupDescription: "{cm:Extras}"

[InstallDelete]
; Remove the previous version's libraries so no incompatible files are left behind
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:AppComment}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "{cm:AppComment}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--register-shell"; Tasks: shellmenu; Flags: runhidden waituntilterminated; StatusMsg: "{cm:ShellStatus}"
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#AppExe}"; Parameters: "--unregister-shell"; Flags: runhidden waituntilterminated; RunOnceId: "UnregisterShell"
