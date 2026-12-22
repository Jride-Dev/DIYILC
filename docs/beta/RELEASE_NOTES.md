# Beta release notes

## 0.9.0-beta.8

Review proposed schematic paths and terminal connections, generate an editable perfboard layout and inspect placements and jumpers. Choose Resolve build questions to compare the drawing with actual parts. Instructions stay locked when required evidence is missing. The guide covers supported unpowered examples. Review every connection and physical part independently.

[Install](INSTALLATION.md) · [Portable](PORTABLE_INSTALLATION.md) · [Update](UPDATING.md) · [Troubleshooting](TROUBLESHOOTING.md)

## 0.9.0-beta.4

Use the installer to upgrade an existing Windows beta. Keep a backup of your projects. Save test edits to a new file, since older versions may reject files containing assembly progress.

- Try DIY and Expert modes on the same layout. Test Save/Open and undo after an edit.
- The guided example supports a narrow range of low-level resistor networks on isolated perfboard.
- Inspect output RC branches and their transformer connections. The 3D checklist is for review only. Tube amplifier installation and power-up remain outside the guide.

## Windows beta features

This beta prepares the existing editor for external installation and testing. It adds consistent build metadata, Windows application/project registration, local welcome/help, diagnostics export and offline feedback packaging.

Existing capabilities include component placement, independent wire and pickup-cable routing, accepted 3D assets, editable 2D/3D/logical views, Save/Open, KiCad structured import and PDF/SVG/PNG/JPEG visual import. OCR models are bundled and optional; ordinary startup does not load them, and recognition never downloads weights silently.

Raster connectivity reconstruction remains experimental. Physical amplifier layouts are not safety certified; circuit simulation and PCB fabrication are not implemented. Some component evidence and geometry remain provisional.

Installation requires Windows administrator consent, but ordinary use does not. AppData and external user projects survive uninstall. See INSTALLATION.md for unsigned-build warnings and the release report for actual acceptance results, source commit, installer hash and remaining blockers.
