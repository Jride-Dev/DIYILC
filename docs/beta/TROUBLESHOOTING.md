# Troubleshooting DIYILC on Windows 11

## Windows warns or blocks the file

These beta packages are unsigned. Windows may identify an unknown publisher or show SmartScreen. Check that the download came from [the official page](https://jride-dev.github.io/DIYILC/#download). If Windows or antivirus blocks or quarantines it, stop, check Windows Security > Protection history and contact your administrator or report the detection. Leave protections enabled. Do not run a file with a mismatched hash.

### Optional SHA-256 check

Download **SHA256SUMS.txt** from the same release. Open PowerShell in Downloads and run the command for your file.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\DIYILC-Setup-0.9.0-beta.8-x64.exe'
Get-FileHash -Algorithm SHA256 -LiteralPath '.\DIYILC-Portable-0.9.0-beta.8-x64.zip'
```

Compare all 64 characters under Hash with the line for that exact filename. Uppercase and lowercase are equivalent. A match verifies file integrity against that list. It cannot verify publisher identity or guarantee safety. [Microsoft's Get-FileHash reference](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/get-filehash).

## Setup or startup problems

| Symptom | What to try |
|---|---|
| Permission denied | Close DIYILC. Ask an administrator to install it, or use the portable format in a folder you can write to if policy permits. |
| Missing DLL, missing 3D models or incomplete ZIP | Extract the whole ZIP again into an empty folder. Check for _internal next to DIYILC.exe. For an installed copy rerun Setup. Avoid individual DLL downloads. |
| App will not start | Check Windows 11 x64, the filename, quarantine history and logs below. Try launching the correct EXE directly. |
| Old version starts | Check Help > About DIYILC. Right-click the shortcut, open Properties and inspect Target. Replace an outdated shortcut with one for the new EXE. |
| Project opens in the wrong program | Use File > Open. For .diyilc files, right-click > Open with > Choose another app or use Settings > Apps > Default apps. Rerun Setup if registration is missing. |
| Blank or black 3D view | Try File > Open Strat example and Fit. Check 2D view. Install appropriate driver updates from Windows Update or your graphics manufacturer and restart. Report the GPU and driver version if it persists. |

## Get help

Choose **Help > Open log folder** or paste `%LOCALAPPDATA%\DIYILC\logs` into File Explorer. **Help > Export diagnostics** lets you select logs. Review them for personal paths before sharing. **Help > Report a problem** prepares feedback. [Open a GitHub issue](https://github.com/Jride-Dev/DIYILC/issues/new/choose) with your version, download format, Windows version, steps, expected result and actual result. Exclude private projects and personal data.
