!macro customInit
  # .onInit otherwise keeps the installer cwd inside the previous installation.
  SetOutPath $TEMP
!macroend

!macro ludoCheckUninstallResult
  ${if} ${errors}
    MessageBox MB_OK|MB_ICONEXCLAMATION "$(uninstallFailed)" /SD IDOK
    DetailPrint `Uninstall was not successful. Not able to launch uninstaller!`
    SetErrorLevel 2
    Quit
  ${endif}

  ${if} $R0 != 0
    # electron-builder's default handler omits /SD and blocks even with /S.
    MessageBox MB_OK|MB_ICONEXCLAMATION "$(uninstallFailed): $R0" /SD IDOK
    DetailPrint `Uninstall was not successful. Uninstaller error code: $R0.`
    SetErrorLevel 2
    Quit
  ${endif}
!macroend

!macro customUnInstallCheck
  !insertmacro ludoCheckUninstallResult
!macroend

!macro customUnInstallCheckCurrentUser
  !insertmacro ludoCheckUninstallResult
!macroend
