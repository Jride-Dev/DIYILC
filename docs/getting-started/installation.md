# Install DIYILC beta

[Documentation home](../README.md) · [Quick start](../beta/QUICK_START.md)

Target: **Windows 11 x64**, with an OpenGL-capable graphics driver. Windows 10 and every GPU configuration are not validated. No separate Python/Qt/VTK installation or online account is required. Optional OCR is packaged for offline use.

## Obtain and verify

Use the verified [0.9.0-beta.1 prerelease](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.1). Source ZIPs are not installers. The validated DIYILC-Setup-0.9.0-beta.1-x64.exe is **164,907,379 bytes**. Verify:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\DIYILC-Setup-0.9.0-beta.1-x64.exe'
```

Expected SHA256:

```text
B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945
```

Compare with official SHA256SUMS.txt. This beta is unsigned and Windows may show unknown-publisher or SmartScreen warnings. No trusted signature or SmartScreen approval is claimed. Follow your organization's software policy.

## Install and launch

Run the verified setup, approve administrator consent, choose the per-machine directory (default Program Files\DIYILC Beta) and optional shortcut. Launch Start > DIYILC Beta > DIYILC without elevation. Choose New Project or File > New.

Only .diyilc is registered; existing associations are preserved. Use Windows Open with if needed. PDF/image/KiCad sources stay in File > Import workflows.

## Upgrade and uninstall

Save and close first. Compatible updates reuse the beta identity/directory; a newer installed version blocks downgrade. Keep independent project backups. Projects stay where you save them.

Use Windows Installed apps to uninstall. See [uninstallation](../beta/UNINSTALLATION.md) for retained settings/projects. Never store work in the installation directory.
