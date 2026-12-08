# DIYILC — Do-It-Yourself Instrument Layout Creator

**DIYILC** is an offline desktop application for designing and inspecting electronic wiring layouts. It began with guitar and bass electronics and is expanding to effects pedals, amplifiers, and other audio circuits.

> **Current status: Windows beta 0.9.0-beta.1.** Electrical and physical layout tools are functional, but automatic recognition of arbitrary schematic images is experimental. This is testing software, not a circuit simulator or electrical safety certification tool.

## Features

- Editable electrical wiring projects with linked **schematic**, **physical 2D**, and **interactive 3D** views.
- Component catalog for pickups, switches, pots, resistors, capacitors, jacks and other electronic parts, with generic and manufacturer-specific entries.
- Individual electrical terminals, multiple conductors, shields and wire/cable routing.
- KiCad structured schematic/netlist imports, including connection review and comparison.
- PDF, SVG, PNG and JPEG schematic import with offline OCR, proposed symbols and paths, and assisted manual correction.
- Portable `.diyilc` projects; editing and import do not require an online account.
- Built-in logs and optional user-controlled diagnostics/feedback export.

## Beta availability

A **Windows 11 x64** installer named `DIYILC-Setup-0.9.0-beta.1-x64.exe` was built and tested locally on December 8, 2026. **The installer has not yet been published to GitHub Releases.** Do not confuse repository source archives with the installable application.

Check [Releases](https://github.com/Jride-Dev/DIYILC/releases) for future pre-release downloads. Until an asset appears there, there is no GitHub-hosted installer link.

The first installer is unsigned; testers should independently confirm its source and checksum before running it. The validated local installer SHA-256 is:

```text
B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945
```

See [Beta testing](docs/BETA_TESTING.md) and [Release notes](docs/RELEASE_NOTES.md).

## First steps

1. Install from a **verified** installer once an official release asset is available.
2. Start DIYILC and create or open a `.diyilc` project.
3. Choose components and connect their terminals using the wiring tools.
4. Inspect the same project in schematic, 2D, and 3D views.
5. Save, close, and reopen the project to check persistence.
6. Use **Help → Report a problem** or **Help → Export diagnostics** when reporting a bug.

For schematic images, verify proposed symbols, terminals, net labels, crossings and connections before trusting generated layouts.

## Important limitations

- **Unassisted image-to-circuit reconstruction is not complete.** PDF/image recognition provides proposals that require review.
- Correct connectivity in a diagram **does not** prove a circuit will operate or that a layout is safe to build.
- Amplifier high-voltage clearances, grounding, insulation and discharge procedures are **not validated**.
- PCB copper routing/fabrication and electrical circuit simulation are not available.
- Some generic physical packages, manufacturer details, and component dimensions remain provisional.
- Windows 10 and broad hardware compatibility have not yet been verified.
- The current repository default branch is a minimal project entry point; the validated local application source and installer are **not yet synchronized/published here**. A source publication plan is needed before promising reproducible public builds.

## Documentation

- [Beta testing and bug reports](docs/BETA_TESTING.md)
- [Release notes / known limitations](docs/RELEASE_NOTES.md)
- [Project roadmap](docs/ROADMAP.md)
- [Contributing and development workflow](CONTRIBUTING.md)
- [License](LICENSE)

## Development status

The locally validated 0.9.0-beta.1 build passed **604 automated tests** plus installer/upgrade/uninstall, non-elevated user, and clean Windows 11 sandbox acceptance. These results describe that tested build, not a GitHub-hosted artifact or an assurance of compatibility on every PC.

**License:** GNU General Public License v3.0; see [LICENSE](LICENSE). Bundled third-party runtime assets also have their own licensing notices.

This project is actively under development. Please use GitHub Issues for reproducible bugs and feature requests.
