# DIYILC — Do-It-Yourself Instrument Layout Creator

![DIYILC](docs/assets/branding/DIYILC_Logo_1260x640.png)

An offline electronics schematic and physical layout editor for guitars, bass guitars, effects pedals, amplifiers and general audio electronics. Inspect one editable project in logical schematic, physical 2D and interactive VTK 3D views.

**[Official website](https://jride-dev.github.io/DIYILC/)** · [Documentation portal](https://jride-dev.github.io/DIYILC/#documentation) · [Downloads and update instructions](https://jride-dev.github.io/DIYILC/#download)

<!-- beta-downloads -->
## Windows 11 x64 • 0.9.0-beta.8

**[Download Windows Installer — Recommended](https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.8/DIYILC-Setup-0.9.0-beta.8-x64.exe)** · [Download Portable ZIP](https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.8/DIYILC-Portable-0.9.0-beta.8-x64.zip) · [Installation Instructions](INSTALL.md)

Choose **one** format. Both packages are unsigned. [Check SHA-256](https://github.com/Jride-Dev/DIYILC/releases/download/v0.9.0-beta.8/SHA256SUMS.txt) before running. Skip GitHub's Source code archives.

| Format | What to do | Updates |
|---|---|---|
| Installer | Close DIYILC, run Setup and approve administrator access if trusted. | Upgrades in place and preserves projects and settings. |
| Portable ZIP | Extract All into a new empty folder. Keep _internal beside DIYILC.exe. | Use a fresh folder and update your shortcuts. |

For portable, extract to `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8` and run `%LOCALAPPDATA%\Programs\DIYILC-Portable-0.9.0-beta.8\DIYILC\DIYILC.exe`. Keep projects outside the program folder. [Updating](docs/beta/UPDATING.md)

[Getting Started](docs/beta/QUICK_START.md) · [User Documentation](docs/README.md) · [Report a Bug](https://github.com/Jride-Dev/DIYILC/issues/new/choose) · [Discussions](https://github.com/Jride-Dev/DIYILC/discussions) · [Release Notes](https://github.com/Jride-Dev/DIYILC/releases/tag/v0.9.0-beta.8)
<!-- /beta-downloads -->

## Features

- Linked schematic, physical 2D and interactive 3D editing with stable component/terminal identities.
- Generic and manufacturer-specific component catalog with property-level evidence.
- Realistic models: **46 accepted GLB assets**, with original CAD preserved. Unresolved packages remain provisional.
- Individual wires, colors, jackets, shields and independently routed multi-conductor pickup cables.
- Structured KiCad schematic/netlist import and source-to-layout connectivity comparison.
- PDF, SVG, PNG and JPG/JPEG import, optional offline OCR and assisted symbol/value/electrical reconstruction.
- Provisional nets with explicit confirm/reject/split/merge and manual correction.
- Generate editable perfboard placements and jumper routes from supported reviewed circuits.
- Resolve build questions with source crops, part previews and board checks. Missing evidence keeps assembly instructions locked.
- Local .diyilc projects, undo/redo, SVG/PNG export and user-controlled diagnostics.

## Start here

1. Follow [installation](docs/getting-started/installation.md) and verify the installer checksum.
2. Use [quick start](docs/beta/QUICK_START.md) to create a project, place parts and connect terminals.
3. Inspect schematic, 2D and 3D views; save and reopen your project.
4. Review imported terminals, crossings and proposed nets before confirming them.

For a generated perfboard layout, see [Resolve build questions](docs/guided_build_review.md) for a pictured walkthrough of schematic review, part selection and assembly checks.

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

No circuit simulation, PCB fabrication readiness or high-voltage construction certification is provided. Windows 10 is unverified. Validation results are specific to the build linked above. See [the release checklist](docs/BETA_PUBLICATION.md) and [known limitations](docs/beta/KNOWN_LIMITATIONS.md).

## Documentation and community

- [Documentation](docs/README.md) · [GitHub Wiki](https://github.com/Jride-Dev/DIYILC/wiki) · [Maintained Wiki sources](docs/wiki-source/Home.md)
- [Beta testing](docs/BETA_TESTING.md) · [Troubleshooting](docs/troubleshooting/README.md)
- [Contributing](CONTRIBUTING.md) · [Roadmap](docs/ROADMAP.md) · [Changelog](CHANGELOG.md)
- [Issues](https://github.com/Jride-Dev/DIYILC/issues/new/choose) · [Security](SECURITY.md) · [Code of conduct](CODE_OF_CONDUCT.md)
- [Support development](docs/SUPPORT.md) · [Ko-fi](https://ko-fi.com/jride). Donations are optional. PayPal and Stripe remain pending.

## Development and license

Use Python 3.14 on Windows x64 for the validated environment. See [developer setup](docs/developers/README.md). All Windows packages use scripts/build_windows.ps1 and one active dist/DIYILC/DIYILC.exe.

[GNU GPL v3](LICENSE). Third-party works retain their own notices; see [licensing](docs/developers/licensing.md).
