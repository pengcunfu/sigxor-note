; SigxorNote installer (NSIS 3, Unicode).
;
; Per-user install to %LOCALAPPDATA%\Programs\SigxorNote, no elevation needed.
; User data stays in Documents\FNSoftware\SigxorNote and is only removed when the
; user confirms during uninstall. Older data directories (SigNote / SuiLanNote)
; are imported read-only on first launch and never deleted by the installer.
;
; 开始菜单目录为 $SMPROGRAMS\SigxorNote，只创建「燧岚笔记」一个启动快捷方式（BRAND-05），
; 不创建英文搜索别名「Sigxor Note」快捷方式；不创建卸载快捷方式（卸载走 Windows「设置 > 应用」）；
; 桌面快捷方式为可选组件且默认不勾选。安装与卸载同步清理旧标识 SigNote、更早的 SuiLanNote、
; 旧显示名「燧岚笔记」与旧英文别名快捷方式遗留的快捷方式、安装目录、自启值与卸载项。
;
; 本文件必须保存为 UTF-8 with BOM，否则 makensis 按 ANSI 解析中文会乱码。
;
; Build with:
;   makensis /DAPP_VERSION=0.1.0 /DSOURCE_EXE=... /DOUTFILE=... installer.nsi

Unicode True
ManifestDPIAware true
ManifestSupportedOS Win10

!include "MUI2.nsh"
!include "x64.nsh"

!ifndef APP_VERSION
    !error "APP_VERSION is required"
!endif
!ifndef SOURCE_EXE
    !error "SOURCE_EXE is required"
!endif
!ifndef OUTFILE
    !error "OUTFILE is required"
!endif
!ifndef APP_EXE
    !define APP_EXE "SigxorNote.exe"
!endif
!ifndef LICENSE_FILE
    !define LICENSE_FILE "..\LICENSE"
!endif
!ifndef NOTICE_FILE
    !define NOTICE_FILE "..\NOTICE"
!endif
!ifndef ICON_FILE
    !define ICON_FILE "..\SigxorNote\Resources\icon.ico"
!endif

!define APP_NAME "SigxorNote"
!define APP_DISPLAY_NAME "燧岚笔记"
!define APP_SEARCH_ALIAS "Sigxor Note"
!define APP_LEGACY_APP_NAME "SigNote"
!define APP_OLDER_APP_NAME "SuiLanNote"
!define APP_LEGACY_EXE "SigNote.exe"
!define APP_OLDER_EXE "SuiLanNote.exe"
!define APP_LEGACY_DISPLAY_NAME "燧岚笔记"
!define PRODUCT_PUBLISHER "燧岚"
!define UNINST_EXE "Uninstall.exe"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"
!define LEGACY_UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_LEGACY_APP_NAME}"
!define OLDER_UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_OLDER_APP_NAME}"
!define RUN_KEY "Software\Microsoft\Windows\CurrentVersion\Run"
!define LEGACY_INSTALL_DIR "$LOCALAPPDATA\Programs\${APP_LEGACY_APP_NAME}"
!define OLDER_INSTALL_DIR "$LOCALAPPDATA\Programs\${APP_OLDER_APP_NAME}"
!define MD_PROGID "SigxorNote.md"
!define LEGACY_MD_PROGID "SigNote.md"
!define OLDER_MD_PROGID "SuiLanNote.md"
!define SHORTCUT_DESC "SigxorNote 燧岚笔记：所见即所得 Markdown 笔记软件"

Name "${APP_DISPLAY_NAME} ${APP_VERSION}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
InstallDirRegKey HKCU "${UNINST_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 64
BrandingText "${PRODUCT_PUBLISHER}"

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey /LANG=2052 "ProductName" "${APP_NAME}"
VIAddVersionKey /LANG=2052 "FileDescription" "${APP_DISPLAY_NAME} 安装程序"
VIAddVersionKey /LANG=2052 "FileVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "ProductVersion" "${APP_VERSION}"
VIAddVersionKey /LANG=2052 "CompanyName" "${PRODUCT_PUBLISHER}"
VIAddVersionKey /LANG=2052 "LegalCopyright" "© 2026 pengcunfu <contact@fireneb.com>"

!define MUI_ABORTWARNING
!define MUI_ICON "${ICON_FILE}"
!define MUI_UNICON "${ICON_FILE}"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "运行 ${APP_DISPLAY_NAME}"
!define MUI_LICENSEPAGE_TEXT_TOP "请阅读以下许可协议。"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${LICENSE_FILE}"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "SimpChinese"

; ---------------------------------------------------------------------------
; Init: verify 64-bit Windows, check runtimes.
; ---------------------------------------------------------------------------
Function .onInit
    SetRegView 64
    SetShellVarContext current

    ${IfNot} ${RunningX64}
        MessageBox MB_ICONSTOP "本程序仅支持 64 位 Windows 10 / 11。" /SD IDOK
        Abort
    ${EndIf}

    ; The host is framework-dependent: warn when the .NET 10 Desktop Runtime is missing.
    ClearErrors
    FindFirst $0 $1 "$PROGRAMFILES64\dotnet\shared\Microsoft.WindowsDesktop.App\10.*"
    ${If} ${Errors}
        MessageBox MB_YESNO|MB_ICONQUESTION \
            "未检测到 .NET 10 Desktop Runtime。$\r$\n$\r$\n程序运行需要它，安装程序将继续。是否现在打开下载页面？" \
            /SD IDNO IDNO +2
        ExecShell "open" "https://dotnet.microsoft.com/download/dotnet/10.0"
    ${Else}
        FindClose $0
    ${EndIf}

    ; The Vue shell requires the WebView2 Runtime; the installer warns but continues.
    ClearErrors
    ReadRegStr $2 HKLM "SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
    ${If} $2 == ""
        ReadRegStr $2 HKLM "SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
    ${EndIf}
    ${If} $2 == ""
        ReadRegStr $2 HKCU "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}" "pv"
    ${EndIf}
    ${If} $2 == ""
        MessageBox MB_YESNO|MB_ICONEXCLAMATION \
            "未检测到 Microsoft Edge WebView2 Runtime。$\r$\n$\r$\n界面需要它，安装程序将继续。是否现在打开下载页面？" \
            /SD IDYES IDNO +2
        ExecShell "open" "https://go.microsoft.com/fwlink/p/?LinkId=2124703"
    ${EndIf}
FunctionEnd

; ---------------------------------------------------------------------------
; Silent install (upgrade): start the app after install, matching the
; default-checked "run" option on the interactive finish page.
; ---------------------------------------------------------------------------
Function .onInstSuccess
    IfSilent 0 +2
    Exec '"$INSTDIR\${APP_EXE}"'
FunctionEnd

; ---------------------------------------------------------------------------
; Cleanup of legacy entries (BRAND-08): old identifier SigNote, older SuiLanNote
; and old display-name shortcuts. Shared by install and uninstall.
; ---------------------------------------------------------------------------
!macro CleanupLegacyEntries
    ; Old identifier SigNote
    nsExec::ExecToLog 'taskkill /IM "${APP_LEGACY_EXE}" /T'
    Pop $0
    Sleep 300
    nsExec::ExecToLog 'taskkill /IM "${APP_LEGACY_EXE}" /F /T'
    Pop $0
    Delete "$DESKTOP\${APP_LEGACY_APP_NAME}.lnk"
    Delete "$DESKTOP\${APP_LEGACY_APP_NAME} (Sigxor Note).lnk"
    Delete "$SMPROGRAMS\${APP_LEGACY_APP_NAME}\*.lnk"
    RMDir "$SMPROGRAMS\${APP_LEGACY_APP_NAME}"
    DeleteRegValue HKCU "${RUN_KEY}" "${APP_LEGACY_APP_NAME}"
    DeleteRegKey HKCU "${LEGACY_UNINST_KEY}"
    Delete "${LEGACY_INSTALL_DIR}\${APP_LEGACY_EXE}.bak"
    Delete "${LEGACY_INSTALL_DIR}\${APP_LEGACY_EXE}.rollback"
    Delete "${LEGACY_INSTALL_DIR}\${APP_LEGACY_EXE}"
    Delete "${LEGACY_INSTALL_DIR}\NOTICE"
    Delete "${LEGACY_INSTALL_DIR}\LICENSE"
    Delete "${LEGACY_INSTALL_DIR}\${UNINST_EXE}"
    RMDir "${LEGACY_INSTALL_DIR}"
    DeleteRegValue HKCU "Software\Classes\.md\OpenWithProgids" "${LEGACY_MD_PROGID}"
    DeleteRegValue HKCU "Software\Classes\.markdown\OpenWithProgids" "${LEGACY_MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\${LEGACY_MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\Applications\${APP_LEGACY_EXE}"

    ; Older identifier / display name SuiLanNote
    nsExec::ExecToLog 'taskkill /IM "${APP_OLDER_EXE}" /T'
    Pop $0
    Sleep 300
    nsExec::ExecToLog 'taskkill /IM "${APP_OLDER_EXE}" /F /T'
    Pop $0
    Delete "$DESKTOP\${APP_OLDER_APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_OLDER_APP_NAME}\*.lnk"
    RMDir "$SMPROGRAMS\${APP_OLDER_APP_NAME}"
    DeleteRegValue HKCU "${RUN_KEY}" "${APP_OLDER_APP_NAME}"
    DeleteRegKey HKCU "${OLDER_UNINST_KEY}"
    Delete "${OLDER_INSTALL_DIR}\${APP_OLDER_EXE}.bak"
    Delete "${OLDER_INSTALL_DIR}\${APP_OLDER_EXE}.rollback"
    Delete "${OLDER_INSTALL_DIR}\${APP_OLDER_EXE}"
    Delete "${OLDER_INSTALL_DIR}\NOTICE"
    Delete "${OLDER_INSTALL_DIR}\LICENSE"
    Delete "${OLDER_INSTALL_DIR}\${UNINST_EXE}"
    RMDir "${OLDER_INSTALL_DIR}"
    DeleteRegValue HKCU "Software\Classes\.md\OpenWithProgids" "${OLDER_MD_PROGID}"
    DeleteRegValue HKCU "Software\Classes\.markdown\OpenWithProgids" "${OLDER_MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\${OLDER_MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\Applications\${APP_OLDER_EXE}"

    ; Old Chinese display-name shortcuts (folder / desktop shortcut created by older versions)
    Delete "$DESKTOP\${APP_LEGACY_DISPLAY_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_LEGACY_DISPLAY_NAME}\*.lnk"
    RMDir "$SMPROGRAMS\${APP_LEGACY_DISPLAY_NAME}"

    ; Old English search-alias desktop shortcut (BRAND-05: alias shortcut no longer created)
    Delete "$DESKTOP\${APP_SEARCH_ALIAS}.lnk"
!macroend

; ---------------------------------------------------------------------------
; Install
; ---------------------------------------------------------------------------
Section "主程序" SecMain
    SectionIn RO
    SetShellVarContext current

    ; Close the running app (gracefully first, then force) only when installation
    ; actually begins, so opening the installer never kills a running instance.
    nsExec::ExecToLog 'taskkill /IM "${APP_EXE}" /T'
    Pop $0
    Sleep 1200
    nsExec::ExecToLog 'taskkill /IM "${APP_EXE}" /F /T'
    Pop $0
    Sleep 300

    SetOutPath "$INSTDIR"
    SetOverwrite on

    File "/oname=${APP_EXE}" "${SOURCE_EXE}"
    File "/oname=NOTICE" "${NOTICE_FILE}"
    File "/oname=LICENSE" "${LICENSE_FILE}"

    WriteUninstaller "$INSTDIR\${UNINST_EXE}"

    ; 清理旧标识与旧显示名遗留入口（BRAND-08）
    !insertmacro CleanupLegacyEntries

    ; 清理本目录可能残留的旧快捷方式（旧卸载快捷方式 / 旧标识名快捷方式 / 旧英文搜索别名快捷方式）
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_SEARCH_ALIAS}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\卸载.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_DISPLAY_NAME}.lnk"

    ; 开始菜单目录统一为 SigxorNote（无空格）；只放「燧岚笔记」一个启动快捷方式
    ; （BRAND-05），不再创建英文搜索别名「Sigxor Note」快捷方式，不创建卸载快捷方式。
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_DISPLAY_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL "" "${SHORTCUT_DESC}"

    WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP_DISPLAY_NAME}"
    WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${PRODUCT_PUBLISHER}"
    WriteRegStr HKCU "${UNINST_KEY}" "Comments" "SigxorNote 燧岚笔记 Markdown 笔记软件"
    WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
    WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" "$INSTDIR\${UNINST_EXE}"
    WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" "$INSTDIR\${UNINST_EXE} /S"
    WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
SectionEnd

; /o：桌面快捷方式为可选组件，默认不勾选，安装器不得默认在桌面创建快捷方式
Section /o "创建桌面快捷方式" SecDesktop
    SetShellVarContext current
    CreateShortCut "$DESKTOP\${APP_DISPLAY_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL "" "${SHORTCUT_DESC}"
SectionEnd

Section "关联 .md 文件" SecAssociate
    SetShellVarContext current

    ; ProgID：SigxorNote.md，供「打开方式」与默认程序调用。
    WriteRegStr HKCU "Software\Classes\${MD_PROGID}" "" "燧岚笔记 Markdown 文档"
    WriteRegStr HKCU "Software\Classes\${MD_PROGID}" "FriendlyTypeName" "Markdown 文档"
    WriteRegStr HKCU "Software\Classes\${MD_PROGID}\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "Software\Classes\${MD_PROGID}\shell\open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'

    ; 注册到「打开方式」列表（Applications\SigxorNote.exe）。
    WriteRegStr HKCU "Software\Classes\Applications\${APP_EXE}" "FriendlyAppName" "${APP_DISPLAY_NAME}"
    WriteRegStr HKCU "Software\Classes\Applications\${APP_EXE}\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "Software\Classes\Applications\${APP_EXE}\shell\open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'
    WriteRegStr HKCU "Software\Classes\Applications\${APP_EXE}\SupportedTypes" ".md" ""
    WriteRegStr HKCU "Software\Classes\Applications\${APP_EXE}\SupportedTypes" ".markdown" ""

    ; .md 默认程序与 OpenWithProgids（保留其它程序在「打开方式」中的入口）。
    WriteRegStr HKCU "Software\Classes\.md" "" "${MD_PROGID}"
    WriteRegStr HKCU "Software\Classes\.md" "Content Type" "text/markdown"
    WriteRegStr HKCU "Software\Classes\.md" "PerceivedType" "text"
    WriteRegStr HKCU "Software\Classes\.md\OpenWithProgids" "${MD_PROGID}" ""
    WriteRegStr HKCU "Software\Classes\.markdown" "" "${MD_PROGID}"
    WriteRegStr HKCU "Software\Classes\.markdown\OpenWithProgids" "${MD_PROGID}" ""

    ; 通知资源管理器刷新文件关联。
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, i 0, i 0)'
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
    !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "${APP_DISPLAY_NAME} 主程序、开始菜单快捷方式与卸载程序。"
    !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "在桌面上创建 ${APP_DISPLAY_NAME} 快捷方式。"
    !insertmacro MUI_DESCRIPTION_TEXT ${SecAssociate} "将 .md / .markdown 文件默认用 ${APP_DISPLAY_NAME} 打开（双击文件直接编辑）。"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------------------
; Uninstall
; ---------------------------------------------------------------------------
Section "Uninstall"
    SetRegView 64
    SetShellVarContext current

    nsExec::ExecToLog 'taskkill /IM "${APP_EXE}" /T'
    Pop $0
    Sleep 800
    nsExec::ExecToLog 'taskkill /IM "${APP_EXE}" /F /T'
    Pop $0
    Sleep 300

    Delete "$DESKTOP\${APP_DISPLAY_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_DISPLAY_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_SEARCH_ALIAS}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\卸载.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
    RMDir "$SMPROGRAMS\${APP_NAME}"

    ; 清理旧标识与旧显示名遗留入口（BRAND-08）
    !insertmacro CleanupLegacyEntries

    Delete "$INSTDIR\${APP_EXE}"
    Delete "$INSTDIR\NOTICE"
    Delete "$INSTDIR\LICENSE"
    Delete "$INSTDIR\${UNINST_EXE}"
    RMDir "$INSTDIR"

    DeleteRegValue HKCU "${RUN_KEY}" "${APP_NAME}"
    DeleteRegKey HKCU "${UNINST_KEY}"

    ; 仅在默认程序仍指向本程序（或旧标识 ProgID）时移除 .md / .markdown 关联，避免误删用户后来选择的其它程序。
    ReadRegStr $0 HKCU "Software\Classes\.md" ""
    ${If} $0 == "${MD_PROGID}"
        DeleteRegValue HKCU "Software\Classes\.md" ""
    ${ElseIf} $0 == "${LEGACY_MD_PROGID}"
        DeleteRegValue HKCU "Software\Classes\.md" ""
    ${EndIf}
    ReadRegStr $0 HKCU "Software\Classes\.markdown" ""
    ${If} $0 == "${MD_PROGID}"
        DeleteRegValue HKCU "Software\Classes\.markdown" ""
    ${ElseIf} $0 == "${LEGACY_MD_PROGID}"
        DeleteRegValue HKCU "Software\Classes\.markdown" ""
    ${EndIf}
    DeleteRegValue HKCU "Software\Classes\.md\OpenWithProgids" "${MD_PROGID}"
    DeleteRegValue HKCU "Software\Classes\.markdown\OpenWithProgids" "${MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\${MD_PROGID}"
    DeleteRegKey HKCU "Software\Classes\Applications\${APP_EXE}"
    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, i 0, i 0)'

    MessageBox MB_YESNO|MB_ICONQUESTION \
        "是否同时删除用户配置与数据？$\r$\n$\r$\n包括 文档\FNSoftware\SigxorNote（工作区笔记、设置、会话与缓存）。$\r$\n旧版本数据目录（SigNote / SuiLanNote）保持不动。$\r$\n选择「否」将保留这些数据，重新安装后可继续使用。" \
        /SD IDNO IDNO +2
    RMDir /r "$DOCUMENTS\FNSoftware\SigxorNote"
SectionEnd
