# DIYILC Release Notes

## 0.9.0-beta.2 — December 9, 2026

Portable Windows 11 x64 recognition test build: [download and instructions](releases/v0.9.0-beta.2.md).

- Separate OCR, reference, value, symbol geometry and terminal evidence with competing ownership/conflict review.
- Improved resistor/capacitor association and LM386 IC-body/terminal proposals; explicit source labels remain separate from physical pin functions.
- Suppressed raw contour noise remains inspectable rather than asserted as components.
- 628 automated tests, staged/active application smoke tests, and all 46 accepted assets preserved.
- Real-world recognition remains partial. One independently held SVG failed import; public diagram classification failures remain documented. No automatic electrical confirmation was added.

The beta.1 installer/release is unchanged. Beta.2 portable validation does not claim a new installer or clean-machine installer acceptance. See the [recognition report](phase8_8a_recognition_report.md) for measured scope and limitations.

## 0.9.0-beta.1 — December 8, 2026

**Status:** Published [GitHub prerelease v0.9.0-beta.1](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.1). Uploaded installer downloaded and SHA256 verified. Its tag points to audited public source with preserved application inputs.

### Included

- Windows installer built using Inno Setup 7.1.1, with Start Menu shortcuts, optional desktop shortcut, file association and uninstallation.
- Offline electrical editor with linked schematic, physical 2D and VTK 3D views.
- Component and wiring catalog, including editable cable/conductor routes.
- Structured KiCad schematic/netlist import and net comparison.
- Assisted PDF/SVG/PNG/JPEG import, optional local OCR and provisional path/net proposals.
- In-app diagnostics ZIP and feedback-package export.
- Preservation of user projects and settings across tested reinstall, upgrade and uninstall flows.

### Validation

604 automated tests passed. Fresh installation, upgrade, uninstall, file association, non-elevated launch and clean Windows 11 sandbox checks passed. This does not guarantee every GPU/Windows configuration.

### Known limitations

- Arbitrary real-world scanned schematic recognition is not reliably autonomous; verify all proposed connections.
- High-voltage amplifier physical layouts are **not** safety validated.
- No circuit simulation or PCB fabrication-ready output.
- Many physical part dimensions/packages are provisional; 46 original accepted component assets are preserved.
- Windows 10 has not been tested.
- Initial installer is unsigned; branding icon is temporary.

### Locally validated installer

`DIYILC-Setup-0.9.0-beta.1-x64.exe`

Size: **164,907,379 bytes**

SHA-256: `B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945`

Download only from the official project prerelease and verify the checksum. The source tag identifies an additive snapshot of the original validated application commit d267a2ffdaab2e51961ec8522cd2e4feadb98572; unrelated local development history is preserved locally. See [source publication](developers/publication.md).
