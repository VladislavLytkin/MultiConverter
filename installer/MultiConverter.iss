; Установщик MultiConverter (Inno Setup 6 или 7).
; Собирается командой installer.bat — вручную запускать не нужно.
; Ставится в профиль пользователя: права администратора не нужны.

#define AppName "MultiConverter"
#define AppExe "MultiConverter.exe"
#define Author "Vladislav"
#ifndef MyVersion
  #define MyVersion "0.0.0"
#endif
#ifndef SourceDir
  #error Не передан SourceDir — запусти installer.bat
#endif
#ifndef OutDir
  #define OutDir "."
#endif

[Setup]
AppId={{8F3C2A51-6B1E-4D7A-9C55-2E41B7D0A9F3}
AppName={#AppName}
AppVersion={#MyVersion}
AppVerName={#AppName} {#MyVersion}
AppPublisher={#Author}
AppCopyright=Made by {#Author}
AppComments=Конвертер файлов. Made by {#Author}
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
OutputDir={#OutDir}
OutputBaseFilename=MultiConverter-Setup-{#MyVersion}
#ifdef IconFile
SetupIconFile={#IconFile}
#endif
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"

[Messages]
; Подпись внизу каждой страницы мастера
BeveledLabel=Made by {#Author}
WelcomeLabel2=Программа установит [name/ver] на этот компьютер.%n%nMultiConverter превращает файлы из одного формата в другой: документы и код в PDF, картинки в нужный формат, умеет сжимать и склеивать PDF.%n%nMade by {#Author}
FinishedLabel=Готово! [name] установлен.%n%nЗапускать его можно ярлыком на рабочем столе или через меню «Пуск». Файлы можно просто перетаскивать в окно программы.%n%nMade by {#Author}

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "shellmenu"; Description: "Добавить MultiConverter в меню правой кнопки мыши в Проводнике"; GroupDescription: "Удобства:"

[InstallDelete]
; Убираем библиотеки прошлой версии, чтобы не осталось несовместимых файлов
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "Конвертер файлов. Made by {#Author}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Comment: "Конвертер файлов. Made by {#Author}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Parameters: "--register-shell"; Tasks: shellmenu; Flags: runhidden waituntilterminated; StatusMsg: "Добавляю пункты в меню Проводника..."
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#AppExe}"; Parameters: "--unregister-shell"; Flags: runhidden waituntilterminated; RunOnceId: "UnregisterShell"
