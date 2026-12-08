# Beta release notes

This beta prepares the existing editor for external installation and testing. It adds consistent build metadata, Windows application/project registration, local welcome/help, diagnostics export and offline feedback packaging.

Existing capabilities include component placement, independent wire and pickup-cable routing, accepted 3D assets, editable 2D/3D/logical views, Save/Open, KiCad structured import and PDF/SVG/PNG/JPEG visual import. OCR models are bundled and optional; ordinary startup does not load them, and recognition never downloads weights silently.

Raster connectivity reconstruction remains experimental. Physical amplifier layouts are not safety certified; circuit simulation and PCB fabrication are not implemented. Some component evidence and geometry remain provisional.

Installation requires Windows administrator consent, but ordinary use does not. AppData and external user projects survive uninstall. See INSTALLATION.md for unsigned-build warnings and the release report for actual acceptance results, source commit, installer hash and remaining blockers.
