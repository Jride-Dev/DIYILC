# DIYILC — Do-It-Yourself Instrument Layout Creator

![DIYILC](docs/assets/branding/DIYILC_Logo_1260x640.png)

An offline electronics schematic and physical layout editor for guitars, bass guitars, effects pedals, amplifiers and general audio electronics. Inspect one editable project in logical schematic, physical 2D and interactive VTK 3D views.

**0.9.0-beta.2 · Windows 11 x64 · Portable recognition test build · Experimental image recognition.**

## Beta availability

**[DOWNLOAD THE UPDATED TEST BUILD](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.2)** — Windows 11 x64, version 0.9.0-beta.2. Download DIYILC-Portable-0.9.0-beta.2-x64.zip and SHA256SUMS.txt, extract the entire ZIP, then run DIYILC/DIYILC.exe. No installer or administrator access is required. Source archives are not runnable builds. This unsigned test build improves resistor/capacitor text ownership and LM386 recognition; recognition still requires review. See [test-build notes](docs/releases/v0.9.0-beta.2.md) and the [recognition report](docs/phase8_8a_recognition_report.md).

The earlier [0.9.0-beta.1 installer](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.1) remains available unchanged. Its installer acceptance results apply to beta.1; beta.2 is currently distributed as a portable build.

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
