; Per-user x64 desktop installer. The build supplies explicit install and removal lists.
Unicode true
RequestExecutionLevel user
ManifestSupportedOS all
SetCompressor /SOLID zlib
CRCCheck force
SetOverwrite off
!include MUI2.nsh
!include LogicLib.nsh
!include x64.nsh
!include WinVer.nsh
!include version.nsh

!define PRODUCT "Meridian Inference Lab"
!define ROOT "$LOCALAPPDATA\Programs\${PRODUCT}"
!define LINK "$SMPROGRAMS\${PRODUCT}.lnk"
!define REG "Software\Microsoft\Windows\CurrentVersion\Uninstall\com.ahmetrida.meridian"
!define WEBVIEW "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

Name "${PRODUCT}"
OutFile "Meridian-Setup.exe"
InstallDir "${ROOT}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${PRODUCT}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "FileVersion" "${VERSION}.0"
VIAddVersionKey "FileDescription" "Meridian per-user setup (x64)"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 Ahmet Rida"
BrandingText "Meridian Inference Lab  ${VERSION}"
!define MUI_ICON "meridian.ico"
!define MUI_UNICON "meridian.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Install Meridian Inference Lab"
!define MUI_WELCOMEPAGE_TEXT "Setup installs Meridian ${VERSION} for your Windows account and creates a Start menu shortcut.$\r$\n$\r$\nThis unsigned installer does not install Ollama, download a model or start a benchmark. It uses your normal Meridian history. Close Meridian and back up your profile before continuing.$\r$\n$\r$\nInstall location:$\r$\n${ROOT}"
!insertmacro MUI_PAGE_WELCOME
!define MUI_LICENSEPAGE_CHECKBOX
!define MUI_LICENSEPAGE_TEXT_TOP "Review the Windows component conditions and the MIT licence. Connecting to Ollama requires a separate decision in Meridian."
!insertmacro MUI_PAGE_LICENSE "conditions.txt"
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Open Meridian Inference Lab from the Start menu. Read the local guides in the install folder before you connect to Ollama.$\r$\n$\r$\nTo remove the program, use Windows Settings > Apps > Installed apps. Your history, preferences, exports and models stay on the device."
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Remove the Meridian application and its shortcut? This keeps local results, preferences, exports and Ollama models."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro StopWith message
  MessageBox MB_ICONSTOP|MB_OK "${message}" /SD IDOK
  SetErrorLevel 1
  Quit
!macroend

; Refuse redirection before installing or removing any managed files.
!macro CheckDirectory folder
  System::Call 'kernel32::GetFileAttributesW(w "${folder}") i.r0'
  ; LogicLib's <> compares numbers. IntOp returns decimal text for the bit mask.
  ${If} $0 <> -1
    IntOp $0 $0 & 0x410
    ${If} $0 <> 0x10
      !insertmacro StopWith "A folder is redirected or occupied. Setup stopped to protect your files."
    ${EndIf}
  ${EndIf}
!macroend

Function .onInit
  SetShellVarContext current
  ${IfNot} ${IsNativeAMD64}
  ${OrIfNot} ${AtLeastWin11}
    !insertmacro StopWith "This installer requires Windows 11 on an x64 computer."
  ${EndIf}
  ; Use the 32-bit view for EdgeUpdate on 64-bit Windows.
  SetRegView 32
  ReadRegStr $0 HKLM "${WEBVIEW}" "pv"
  ${If} $0 == ""
  ${OrIf} $0 == "0.0.0.0"
    ReadRegStr $0 HKCU "${WEBVIEW}" "pv"
    ${If} $0 == ""
    ${OrIf} $0 == "0.0.0.0"
      !insertmacro StopWith "Microsoft Edge WebView2 Runtime is required. Check the Windows setup guide before continuing."
    ${EndIf}
  ${EndIf}
  ${IfNot} ${FileExists} "$WINDIR\Sysnative\vcruntime140.dll"
  ${OrIfNot} ${FileExists} "$WINDIR\Sysnative\vcruntime140_1.dll"
    !insertmacro StopWith "Microsoft Visual C++ v14 x64 Runtime is required. Check the Windows setup guide before continuing."
  ${EndIf}
  SetRegView 64
  ReadRegStr $0 HKCU "${REG}" "InstallLocation"
  ${If} $0 != ""
    !insertmacro StopWith "Meridian is already installed. Close it and use Installed apps to uninstall the old version first. This leaves your history in place."
  ${EndIf}
FunctionEnd

Section "Meridian"
  ; Never honour a custom /D path or overwrite an existing folder.
  StrCpy $INSTDIR "${ROOT}"
  !insertmacro CheckDirectory "$LOCALAPPDATA\Programs"
  CreateDirectory "$LOCALAPPDATA\Programs"
  ${If} ${FileExists} "${LINK}"
    !insertmacro StopWith "A Start menu shortcut already uses this name. No files have been replaced."
  ${EndIf}
  System::Call 'kernel32::CreateDirectoryW(w "$INSTDIR", p 0) i.r0'
  ${If} $0 = 0
    !insertmacro StopWith "Setup needs a new application folder. Check the install location. No existing folder has been replaced."
  ${EndIf}
  ClearErrors
  !include install-files.nsh
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortCut "${LINK}" "$INSTDIR\Meridian.exe"
  SetRegView 64
  WriteRegStr HKCU "${REG}" "DisplayName" "${PRODUCT}"
  WriteRegStr HKCU "${REG}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REG}" "DisplayIcon" "$INSTDIR\Meridian.exe"
  WriteRegStr HKCU "${REG}" "Publisher" "Ahmet Rida"
  WriteRegStr HKCU "${REG}" "URLInfoAbout" "https://github.com/ahmetrida/milab"
  WriteRegStr HKCU "${REG}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${REG}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegDWORD HKCU "${REG}" "NoModify" 1
  WriteRegDWORD HKCU "${REG}" "NoRepair" 1
  ${If} ${Errors}
    MessageBox MB_ICONSTOP|MB_OK "Setup could not finish. Check free space and folder permissions." /SD IDOK
    Abort
  ${EndIf}
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  SetRegView 64
  ReadRegStr $0 HKCU "${REG}" "InstallLocation"
  ${If} $INSTDIR != "${ROOT}"
  ${OrIf} $0 != "${ROOT}"
    !insertmacro StopWith "This is not the registered Meridian folder. No files were removed."
  ${EndIf}
  !insertmacro CheckDirectory "$LOCALAPPDATA\Programs"
  !insertmacro CheckDirectory "$INSTDIR"
  !include check-folders.nsh
  ClearErrors
  Delete "$INSTDIR\Meridian.exe"
  ${If} ${Errors}
    !insertmacro StopWith "Close Meridian and try again. Windows could not remove the program."
  ${EndIf}
  !include remove-files.nsh
  ${If} ${Errors}
    !insertmacro StopWith "Windows could not remove some program files. Close Meridian and try again."
  ${EndIf}
  Delete "${LINK}"
  DeleteRegKey HKCU "${REG}"
  Delete "$INSTDIR\Uninstall.exe"
  !include remove-folders.nsh
  RMDir "$INSTDIR"
SectionEnd
