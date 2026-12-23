# DIYILC beta testing

Use [official downloads](https://jride-dev.github.io/DIYILC/#download) and the [Windows 11 x64 installation guide](../INSTALL.md). Choose one format. Verify the file against SHA256SUMS.txt for that release. These beta packages are unsigned.

## Suggested test session

1. Create a new project, place a resistor, capacitor, pot and switch, and connect terminals.
2. Add a pickup and check four-conductor cable breakout and shield independence.
3. Check schematic, physical 2D and 3D views; select the same component in each.
4. Save a `.diyilc` project, close the program and reopen it.
5. Open a KiCad schematic or exported netlist, review pin mappings, then generate and compare the layout.
6. Import a PDF or PNG schematic and inspect unresolved symbols and proposed nets. **Do not trust automatic proposals without reviewing them.**
7. Test opening a saved `.diyilc` file from Windows Explorer.
8. Try an uninstall/reinstall only after keeping a separate backup of your projects.

## Reporting a bug

Open a [GitHub Issue](https://github.com/Jride-Dev/DIYILC/issues/new) with:

- Version/build (Help → About).
- Windows version, graphics adapter and approximate RAM.
- What you were doing, and a minimal reproduction.
- Expected vs actual behavior.
- Screenshot if it helps (avoid personal data).
- Whether the problem persists after restarting.

DIYILC also has **Help → Report a problem** and **Help → Export diagnostics**. Those tools produce a local ZIP which you can review before sharing. Project content is not automatically attached. Logs and stack traces may disclose local file paths; inspect them before uploading.

## Severity

- **Blocker:** project loss/corruption, wrong electrical connectivity silently accepted, installer damaging files, reproducible startup failure.
- **High:** crash, unusable wiring interactions, incorrect import mapping.
- **Medium:** confusing workflow, rendering or persistence defect with workaround.
- **Low:** cosmetic issue or minor text/layout error.

Avoid using generated amplifier layouts as construction/safety instructions. No high-voltage compliance or circuit operation is certified.
