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

**Repository synchronization note:** The GitHub default branch presently has only a minimal repository skeleton. The locally validated full application source has not yet been published here. Maintainers must first synchronize the source before external code PRs can be reviewed against the real codebase. Documentation and issues can proceed meanwhile.

## Release hygiene

Never commit generated executable trees, large build/temp directories, customer projects, signing keys or credentials. Installer binaries belong on **GitHub Releases**, not in source-control history. Source commit, version and installer SHA-256 should match release notes and metadata.

## Licensing

The repository currently includes the GNU GPL v3 license. Contributors should respect third-party model, font, library, circuit-drawing and CAD licenses. Do not assume reference photographs confer rights to redistribute design artwork.
