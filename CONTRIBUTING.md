# Contributing to DIYILC

DIYILC is in beta. Please start with a [GitHub Issue](https://github.com/Jride-Dev/DIYILC/issues) before proposing large new features.

## Issues

Provide the exact application version, reproducible steps, expected behavior, observed behavior and—if available—screenshots or a diagnostic ZIP. Scrub private file paths and personal information before posting logs. Do not upload customer schematics or copyrighted files without permission.

Electrical correctness bugs are high priority: distinguish **source schematic**, **reviewed electrical graph** and **physical rendering** when reporting a mismatch.

## Pull requests

1. Open an issue describing the bug or change.
2. Create a focused branch from the current source branch.
3. Make the smallest safe change; preserve stable IDs, project compatibility and offline behavior.
4. Add tests for connection mapping, persistence and UI behavior as applicable.
5. Open a PR explaining what changed, why it is safe, how it was tested, and any remaining limitations.
6. Keep screenshots/evidence free of customer data and unlicensed manufacturer material.

**Source publication:** See the current [publication record](docs/developers/publication.md). Local validation and public source/release availability are separate claims.

## Development environment and evidence

Follow [developer setup](docs/developers/README.md) for Python 3.14, PySide6 and VTK dependencies, source structure and commands. Use a focused `codex/` or feature branch rather than developing directly on main. Preserve the maintainer's F:\DIYILC root.

Run focused regression tests, then `.venv\Scripts\python.exe -m pytest -q` for release. The frozen beta baseline is 604 tests. Use actual Qt mouse/key interactions for UI changes, independent expected nets/terminal mappings for electrical changes and property-level manufacturer evidence/original CAD for geometry. Photographs establish appearance, not dimensions. Match surrounding Python conventions and avoid unrelated refactors.

The workflow is issue → development branch → implementation → tests → draft PR → review → merge → release. Include compatibility impact, actual screenshots and remaining limitations. Stable component/terminal IDs and legacy project loading must survive changes.

Use semantic pre-release versions such as 0.9.0-beta.1 and source-provenance tags such as v0.9.0-beta.1. All Windows packages use scripts/build_windows.ps1, staging, asset checks, candidate/active smoke tests and rollback. Keep one active executable. Documentation changes do not require rebuilding the frozen installer.

## Release hygiene

Never commit generated executable trees, large build/temp directories, customer projects, signing keys or credentials. Installer binaries belong on **GitHub Releases**, not in source-control history. Source commit, version and installer SHA-256 should match release notes and metadata.

## Licensing

The repository currently includes the GNU GPL v3 license. Contributors should respect third-party model, font, library, circuit-drawing and CAD licenses. Do not assume reference photographs confer rights to redistribute design artwork.
