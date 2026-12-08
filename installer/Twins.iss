; Twins 安装包（Inno Setup 6）
; 精简版（默认）：程序 + 自带运行时 + FlowHMR 运行时 + ffmpeg/yt-dlp，模型首次使用时下载
; 全量版（ISCC /DFULL）：连同 models 与全部 runtime_* 一起打包，约 20 GB
; 产物：installer\output\Twins-<版本>-setup.exe

#define AppName "Twins"
#define AppVersion "1.0.0"
#define AppPublisher "ilanglanglang"
#define AppExe "Twins.exe"

[Setup]
AppId={{7F3C1B2E-9A4D-4C6B-8E51-2B7D9C0A5E31}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
OutputDir=output
OutputBaseFilename=Twins-{#AppVersion}-setup
SetupIconFile=..\assets\brand\twins.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} {#AppVersion}
Compression=lzma2/normal
; 5 GB 级数据必须用独立 64 位压缩进程，否则 32 位编译器会因内存不足产出损坏的压缩块
LZMAUseSeparateProcess=yes
LZMADictionarySize=65536
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog commandline
MinVersion=10.0.17763
CloseApplications=yes
RestartApplications=no
; 7 GB 级别的包需要足够的临时空间做签名前校验
DiskSpanning=no

[Languages]
Name: "chinese"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce
Name: "assoc"; Description: "把 .mp4 / .mov 关联到 Twins"; GroupDescription: "文件关联"; Flags: unchecked

[Files]
Source: "..\{#AppExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\launch_source.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\*.cmd"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\mocap\*"; DestDir: "{app}\mocap"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__,*.pyc"
Source: "..\assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\tools\*"; DestDir: "{app}\tools"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__,*.pyc"
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\config\*"; DestDir: "{app}\config"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\requirements\*"; DestDir: "{app}\requirements"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\third_party\*"; DestDir: "{app}\third_party"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\native_compat\*"; DestDir: "{app}\native_compat"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\prebuilt\*"; DestDir: "{app}\prebuilt"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\blender_addon\*"; DestDir: "{app}\blender_addon"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\unreal_plugin\*"; DestDir: "{app}\unreal_plugin"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist
Source: "..\runtime\*"; DestDir: "{app}\runtime"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_flow\*"; DestDir: "{app}\runtime_flow"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\.setup\git-runtime-state.json"; DestDir: "{app}\.setup"; Flags: ignoreversion
Source: "..\.setup\git-components.json"; DestDir: "{app}\.setup"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\.setup\camera-alignment.json"; DestDir: "{app}\.setup"; Flags: ignoreversion skipifsourcedoesntexist
Source: "..\.setup\runtime-verification\*"; DestDir: "{app}\.setup\runtime-verification"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist

#ifdef FULL
Source: "..\models\*"; DestDir: "{app}\models"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\runtime_exmr\*"; DestDir: "{app}\runtime_exmr"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_character\*"; DestDir: "{app}\runtime_character"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_gui\*"; DestDir: "{app}\runtime_gui"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_hand\*"; DestDir: "{app}\runtime_hand"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_htd\*"; DestDir: "{app}\runtime_htd"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
Source: "..\runtime_camera_alignment\*"; DestDir: "{app}\runtime_camera_alignment"; Flags: ignoreversion recursesubdirs createallsubdirs skipifsourcedoesntexist; Excludes: "__pycache__,*.pyc"
#endif

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"
Name: "{group}\Twins 控制台 (CLI)"; Filename: "{app}\RGBMoCapCLI.cmd"; WorkingDir: "{app}"
Name: "{group}\导入链接"; Filename: "{app}\导入链接.cmd"; WorkingDir: "{app}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\Twins.Video"; ValueType: string; ValueName: ""; ValueData: "Twins 视频"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\Twins.Video\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\Twins.Video\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.mp4\OpenWithProgids"; ValueType: string; ValueName: "Twins.Video"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\.mov\OpenWithProgids"; ValueType: string; ValueName: "Twins.Video"; ValueData: ""; Flags: uninsdeletevalue; Tasks: assoc

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\__pycache__"
Type: filesandordirs; Name: "{app}\mocap\__pycache__"
Type: filesandordirs; Name: "{app}\downloads"

[Messages]
chinese.WelcomeLabel2=即将在您的电脑上安装 [name/ver]。%n%n这是 Twins：Windows 桌面 AI 动捕工作站（Final Cut Dark 界面）。%n%n安装约需 6–8 GB 磁盘空间，模型在首次使用对应管线时按需下载。
english.WelcomeLabel2=This will install [name/ver] on your computer.%n%nTwins is a Windows desktop AI motion-capture workstation. Setup needs about 6-8 GB; model weights download on first use.
