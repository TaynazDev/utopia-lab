; Uninstalling takes the app's own engine with it. The AI models are asked about: the terminal tool uses them too.
; Your songs (Music\utopia.lab) are never touched.
!macro customUnInstall
  ${ifNot} ${isUpdated}
    RMDir /r "$LOCALAPPDATA\utopia.lab\engine"
    IfFileExists "$LOCALAPPDATA\utopia.lab\models\*.*" 0 kept
      MessageBox MB_YESNO "Delete the AI models too? They take about 2 GB. Your songs stay where they are." /SD IDNO IDNO kept
      RMDir /r "$LOCALAPPDATA\utopia.lab\models"
    kept:
    RMDir "$LOCALAPPDATA\utopia.lab"
  ${endIf}
!macroend
