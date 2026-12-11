# DIYILC — Do-It-Yourself Instrument Layout Creator

![DIYILC](docs/assets/branding/DIYILC_Logo_1260x640.png)

An offline electronics schematic and physical layout editor for guitars, bass guitars, effects pedals, amplifiers and general audio electronics. Inspect one editable project in logical schematic, physical 2D and interactive VTK 3D views.

**[Official website](https://jride-dev.github.io/DIYILC/)** · [Documentation portal](https://jride-dev.github.io/DIYILC/#documentation) · [Downloads and update instructions](https://jride-dev.github.io/DIYILC/#download)

**0.9.0-beta.2 · Windows 11 x64 · Windows installer recommended · Experimental image recognition.**

## Beta availability

**[DOWNLOAD DIYILC FOR WINDOWS — INSTALLER](https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.2/DIYILC-Setup-0.9.0-beta.2-x64.exe)** — If DIYILC is already installed, close it and run this setup: it upgrades the same installation, removes the previous installer's managed program files, and preserves projects and settings. You do not need the portable ZIP or a separate installation. Administrator consent is required for setup; ordinary use does not require it.

**Optional portable download:** only if you do not want to install DIYILC, download DIYILC-Portable-0.9.0-beta.2-x64.zip. Extract the **entire ZIP** to `%LOCALAPPDATA%\Programs\DIYILC-Portable-beta.2`, then run `%LOCALAPPDATA%\Programs\DIYILC-Portable-beta.2\DIYILC\DIYILC.exe`. Keep `_internal` beside the EXE. Do not extract over an installed copy or run the EXE inside the ZIP. Save projects outside the program folder, for example `%USERPROFILE%\DIYILC Projects`.

Both downloads are unsigned and recognition remains experimental. Verify the matching SHA256SUMS.txt entry. GitHub source archives are not runnable builds. See [installation and update instructions](docs/releases/v0.9.0-beta.2.md) and the [recognition report](docs/phase8_8a_recognition_report.md). The earlier beta.1 release remains archived unchanged.

## Features

- Linked schematic, physical 2D and interactive 3D editing with stable component/terminal identities.
- Generic and manufacturer-specific component catalog with property-level evidence.
- Realistic models: **46 accepted GLB assets**, with original CAD preserved. Unresolved packages remain provisional.
- Individual wires, colors, jackets, shields and independently routed multi-conductor pickup cables.
- Structured KiCad schematic/netlist import and source-to-layout connectivity comparison.
- PDF, SVG, PNG and JPG/JPEG import, optional offline OCR and assisted symbol/value/electrical reconstruction.
- Provisional nets with explicit confirm/reject/split/merge and manual correction.
- Local .diyilc projects, undo/redo, SVG/PNG export and user-controlled diagnostics.

## Start here

1. Follow [installation](docs/getting-started/installation.md) and verify the installer checksum.
2. Use [quick start](docs/beta/QUICK_START.md) to create a project, place parts and connect terminals.
3. Inspect schematic, 2D and 3D views; save and reopen your project.
4. Review imported terminals, crossings and proposed nets before confirming them.

## Actual application views

### Logical schematic

![Schematic workspace](docs/assets/screenshots/schematic.png)

### Physical 2D

![2D layout](docs/assets/screenshots/layout-2d.png)

### Physical 3D

![3D guitar wiring](docs/assets/screenshots/layout-3d.png)

### Component catalog and split workspace

![Component catalog](docs/assets/screenshots/catalog.png)

### Assisted visual import

![Source and reconstructed circuit](docs/assets/screenshots/visual-import.png)

[Capture provenance](docs/assets/screenshots/README.md). These are real captures. The authored pedal fixture demonstrates connectivity review rather than circuit operation.

## Limits and testing

Arbitrary scanned schematic reconstruction remains incomplete. OCR, symbol classes, terminals and paths can be wrong. Unknown crossings and gaps need review. Appearance does not establish dimensions or pin numbering.

No circuit simulation, PCB fabrication readiness or high-voltage construction certification is provided. Windows 10 is unverified. The beta.2 application passed **628 automated tests** and staged/active executable smoke tests. The earlier beta.1 installer separately passed install/upgrade/uninstall, standard-user and clean Windows 11 Sandbox acceptance. This describes the tested builds, not every PC. See [known limitations](docs/beta/KNOWN_LIMITATIONS.md).

## Documentation and community

- [Documentation](docs/README.md) · [GitHub Wiki](https://github.com/Jride-Dev/DIYILC/wiki) · [Maintained Wiki sources](docs/wiki-source/Home.md)
- [Beta testing](docs/BETA_TESTING.md) · [Troubleshooting](docs/troubleshooting/README.md)
- [Contributing](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)
- [Issues](https://github.com/Jride-Dev/DIYILC/issues/new/choose) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md)
- [Support development](docs/SUPPORT.md) · [Ko-fi](https://ko-fi.com/jride). Donations are optional. PayPal and Stripe remain pending.

## Development and license

Use Python 3.14 on Windows x64 for the validated environment. See [developer setup](docs/developers/README.md). All Windows packages use scripts/build_windows.ps1 and one active dist/DIYILC/DIYILC.exe.

[GNU GPL v3](LICENSE). Third-party works retain their own notices; see [licensing](docs/developers/licensing.md).
