# Phase 9.0 • Guided audio attenuator build

Development branch `codex/phase9-diy-build-mode` • local source `38d5313` • 0.9.0-beta.3 development executable

## Try the example

Open **Build → Audio attenuator example**, or choose **Build from a schematic** and select [audio-pad.xml](../src/diyilc/assets/schematics/audio-pad.xml). Compare the dimensions with the parts on hand before confirming fit. Select **Generate build** to open the board. The selector in the upper right changes modes. **Build → Welcome** opens startup preferences again.

This is a narrow software acceptance example for a passive low-level signal circuit. No complete, identifiable ¼-watt amplifier specification was found in the checkout. The example is independently authored, with no inferred amplifier circuitry, supply or manufacturer ratings. It has not been assembled or electrically tested.

## Baseline and shared application

Local HEAD at audit was `1862a46`, a descendant of the Phase 8.8A recognition work. Source and local release records identified beta.2, newer than the beta.1 in the brief. The two existing modified release metadata files were left alone. No public release was changed.

The initial bare pytest invocation hit a Windows temporary-directory permission error and visual worker failures. With checkout source on PYTHONPATH and a unique test directory under build, the unchanged baseline passed **628 tests in 372.41 s**.

Both interfaces use the same Project, component snapshots, package overrides, Wire objects, imported SchematicIR, electrical.analyze, compare_source, Qt undo stack and VTK viewport. The optional assembly record stores the method, formed span, purchasing notes, warnings, instruction text, current step and user checkmarks. Ordinary v8 saves omit the extension. Legacy files remain loadable. Older clients may reject projects containing the new extension.

Mode, welcome preference and recent paths are local preferences. Changing modes does not convert the file. DIY hides the editing toolbar and expert docks and offers a guide with optional technical details. Expert restores the normal tools, including the component library, terminal and cable editors, physical and schematic views, source comparison, and visual recognition review.

## Import and parts

The start screen offers import, original design, open, recent projects, examples and local documentation. A single review page combines analysis, review, part selection, method and layout preview. Structured inputs use read_source. Unsupported structured designs can continue to ImportReview. PDF, SVG, PNG and JPEG use VisualWorkspace, including the existing crossing markers, decisions and OCR. They do not generate assembly instructions.

The planner accepts two or three catalog-matched generic axial resistors with explicit pins 1 and 2 mapped to a and b, complete two-terminal signal or return nets and no unresolved issues. It conservatively restricts symbol, property and net labels. The example uses two 10 kΩ shunts and a 4.7 kΩ series resistor. The grouped parts list exposes reference, count, family, original value, formed package, manufacturer, part number and status. Purchasing notes are editable. Supplier text cannot certify a manufacturer match. Ratings remain unspecified. Manufacturer selection for general projects remains in Expert mode.

## Physical model and checks

Only isolated-pad perfboard is enabled. Stripboard, turret, eyelet, point-to-point and PCB planning are disabled. The modeled board measures 27.94 × 27.94 × 1.6 mm with 121 holes on 2.54 mm centers, 1 mm drills and 1.9 mm isolated underside pads. VTK draws the perforations, copper annuli, formed leads, terminal locations, resistor bodies and routed wires. Expert 2D uses the same pad coordinates and optional pitch snap.

The planner spaces rows by body depth plus clearance, centers the 9 × 4 × 4 mm nonpolar bodies, and forms 0.6 mm leads to a selected 15.24 or 20.32 mm span. Each component reserves its full lead envelope. The checker rejects off-grid leads, edge violations, tilted or overlapping parts and incompatible packages. A breadth-first grid search reserves occupied terminals and previous jumper corridors. Horizontal and vertical paths run beneath the board at z = −3.5 mm with solder endpoints at −2 mm. Only the ordinary graph wires join pads. The example uses insulated 24 AWG jumpers, 1.4 mm outside diameter and 1.5 mm stripped ends.

Source comparison, physical routing, limited geometric checks and construction review are separate. Recalculating from the current model gates display of saved instructions. A stale plan blocks the guide. **Preview new jumper routes** works on a copy and requires approval before replacing paths. The preview retains placement, IDs and unrelated changes. Checkmarks survive only for unchanged instruction text. Undo and redo restore project snapshots.

## Electrical and interaction acceptance

The independent test oracle specifies the following three two-pin nets. No graph output was used to author these pairs.

| Net | First terminal | Second terminal |
| --- | --- | --- |
| IN | R1.a | R2.a |
| OUT | R2.b | R3.a |
| GND | R1.b | R3.b |

The tests independently enumerate occupied jumper grid cells for both spans and check bounds, orthogonality, separate paths, endpoint heights and source agreement. A second network tests two resistors. Fault cases include a missing wire, a changed mapping, a displaced body, an unsupported pin, a power label and a polarized part.

The ten steps cover board preparation, three fit operations and three jumper/check pairs. The guide highlights the selected part or wire, turns the board to the solder face and names both endpoints and bend coordinates. Users can orbit, pan, zoom, fit, reset, toggle board, parts and terminal labels, replay a step and mark progress. A checkmark records only a user action.

The Qt exercise starts at Welcome, imports the XML through the build button, checks grouped quantities, confirms one package fit, generates three routes, visits and marks 10/10 steps and saves. It reopens the same project, switches to Expert, edits R1 Y through the inspector from 5.08 to 2.54 mm, switches back, observes the block, approves the reroute and checks undo/redo and unchanged electrical membership. Zero unresolved electrical decisions and zero required Expert corrections on initial generation. Expert editing is a deliberate follow-up test.

The exercise counts **28 scripted operations**. These include 3 import/approval actions, 19 step actions, save, two mode changes, one field edit and two rerouting actions. File chooser paths are supplied by the harness. Reopen, view setup, selection and history calls are programmatic and excluded. No technical review dialog was needed. Timings are automated execution times. No human usability study was performed.

## Validation evidence

The first build gate caught the changed welcome preference default and a missing expected-net file for the new XML example. Restoring the prior dismissal behavior and adding the [independent pin-pair fixture](../src/diyilc/assets/schematics/audio-pad.expected.json) resolved both. The full build passed **651 tests in 355.16 seconds**, zero failures, errors or skips. This includes 628 existing tests, 21 assembly checks, one Qt journey and one additional case in the existing XML corpus suite.

`scripts/build_windows.ps1 -SmokeFlag --phase9-smoke-test` validated the staged and active executable. Both verified hashes for all **46 accepted assets**, exercised offline RapidOCR and Phase 8.8A component review, and completed the three-route assembly test in 1.66 s staged and 1.58 s active. These times cover the automated guide exercise only. The recognition check confirmed four source components and zero conductors, with no claim of full image reconstruction.

Local evidence under `docs/releases` uses build ID `51b2f861fdfb49689023873d2c6c1448`. The permanent development folder contains 612,878,293 bytes. The active DIYILC.exe SHA-256 was independently rechecked as `C682D6EDD32573676C77E12A44FE0069CD2C21428D195673F4744950370F3A03`. No installer or portable release was published.

### Active executable captures

[Welcome](phase9_build_mode/welcome.png) · [Package and method review](phase9_build_mode/wizard.png)

![DIY component placement](phase9_build_mode/diy.png)

![Guide showing the solder-side jumper](phase9_build_mode/guide.png)

![Expert split view of the same board](phase9_build_mode/expert.png)

## Scope and next milestone

The planner is deliberately limited to generic nonpolar resistors, one shared span per board and a small set of labels. Electrical verification checks the extracted structured circuit. It cannot establish correctness of the original design. The restricted router can reject feasible alternative placements. The model checks grid paths and envelopes, without certifying bend radii, actual insulation, solder workmanship, thermal limits, ratings, mains clearance or protective earth. No simulation, PCB fabrication or power-up approval is implied.

Next, validate the plan against measured parts and an independently inspected physical board, then add verified polarized footprints, connectors, multiple branch terminals and broader routing tests. Keep uncertain image traces and amplifier construction outside the automatic guide until separately validated.
