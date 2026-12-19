# Phase 9.3 • Physical assembly from a schematic

[Pull request #10](https://github.com/Jride-Dev/DIYILC/pull/10) follows merged [PR #9](https://github.com/Jride-Dev/DIYILC/pull/9). The local development build is 0.9.0-beta.6. Public downloads remain at beta.4.

## What changed for VH-ONE

The original raster drawing produced a floating arrangement of 27 generic envelopes. The same source now produces a **provisional isolated-pad board** with two separated amplifier sections. No part had to be dragged onto the board and no individual route had to be drawn.

| Measurement | Original concept | Physical proposal |
| --- | ---: | ---: |
| Unresolved box models | 27 | 0 |
| Components on a board | 0 | 27 |
| Source contact groups matched | 22 of 22 | 22 of 22 |
| Conductors | 43 | 43 |
| Total path length in the model | 7,240.3 mm | 838.6 mm |
| Guided build enabled | No | No |

The length comparison measures model centerlines between endpoints and control points. The earlier concept had arbitrary spacing. This is neither a cut list nor a measured saving on a real amplifier.

**Before** • Original provisional layout from the native importer

![VH-ONE before planning](phase9_3/before-3d.png)

**After** • Physical preview from the same image

![VH-ONE on perfboard](phase9_3/iso-3d.png)

[Component face](phase9_3/top-3d.png) · [Solder face](phase9_3/bottom-3d.png)

These are VTK captures from the running application. The source raster and personal projects remain outside the repository.

### Evidence and unresolved items

The native exercise used the original page with SHA-256 beginning `50f1510cd2d183ba`. Auto-trace proposed 27 parts, 22 nets and six clarifications. Qt events exercised review, **Plan perfboard**, package choice, preview and acceptance. The physical analyzer's terminal groups, translated back to drawing contacts, matched the independent transcription in [check_vhone.py](../tools/check_vhone.py) across all 65 terminals. No extra or missing groups were observed. The exercise opened Schematic, 2D Layout and 3D Layout, saved and reopened, and compared the model across a mode change.

The test chose provisional DIP-8 for both LM386s, ceramic discs for C14 and C15, six film capacitors, seven radial electrolytics, seven axial resistors, one board trimmer and two wire posts. The IC centers are at (26.67, 31.75) and (77.47, 31.75) mm. Of 43 jumpers, 39 stayed at the first depth and four used the second. Two planner runs from saved IR took 192 and 133 ms locally, excluding recognition and rendering.

An alternate framing of the same source (hash beginning `c30931ed7c688554`) returned five clarifications, 23 unresolved items, the same 22 correct physical groups and the same routed length. This is a repeatability check on one drawing.

**Why the guide stays locked** • The image review retains 22 unresolved items. Gain retains the original 10KA string without a normalized value. IC variants, actual capacitor pitches and ratings, control mounting, post destinations, solder access and thermal margins still require independent review. Matching a drawing cannot establish correct operation. No construction advice for this amplifier is implied.

## Reproduce a guided dry run

1. Choose **DIY Mode → Build from a schematic**. Open [board_audio.xml](../src/diyilc/assets/schematics/board_audio.xml), a separate structured 5 V audio test network.
2. Choose isolated perfboard and the 42 × 26 grid. Inspect the part preview, dimensions, local hole coordinates and pin assignments. Preview without checking the hardware box to inspect the locked proposal. Only record physical review after actually performing it.
3. Apply the preview. Inspect the parts list and use the component, solder, isometric, wiring and current-step cameras. Use Expert mode for split view, editing and source comparison.
4. On a sufficiently reviewed design, use Next, Previous, Replay, Mark complete and technical details. Keep the assembly unpowered.

![Running native guide showing an actual jumper](phase9_3/audio-step-14.png)

The separate test fixture was authored for topology validation and held apart from VH-ONE placement development. It has a single LM386N-1, two resistors, four nonpolarized capacitors and three two-contact headers. [The regression test](../tests/test_board.py) spells out the eight expected groups independently of the router and source parser. The resulting 26 terminals and 18 jumpers matched all eight groups including supply and ground. The 270.2 mm of modeled paths used two depths. Two local planning passes took 22 and 21 ms.

The native [exercise](../src/diyilc/board_exercise.py) simulates a user's review checkbox on test data. It follows 30 steps from board preparation through 10 placements, 18 connections and final inspection. It checks the selected object at each step, marks all 30, goes back, replays, saves and reopens, then changes modes and checks both views share one project. This demonstrates the software workflow. No hardware was assembled, measured, powered or certified. The fixture is an internal test network and has no independent laboratory validation.

## Implementation and constraints

**One project.** The optional BoardPlan on format-8 Assembly records stock, choices, evidence, checks and review state. SchematicIR, original source evidence, diagram coordinates, terminal maps, named nets and normal Project wires remain authoritative. There is no additional electrical engine. Both the original attenuator wizard and manual concept review remain available. Stripboard, turret, eyelet, point-to-point and PCB planning are unavailable in the new selector.

**Package review.** Compatible families are filtered by source kind, pin count and functions. Exact supported LM386N variants take priority. An unqualified LM386 requires a choice. A conflicting known pin function blocks mapping. Polarized capacitors, jacks and trimmers need explicit roles. The [TI LM386 data sheet](https://www.ti.com/lit/ds/symlink/lm386.pdf), pages 1 and 3, supports the selected PDIP family, nominal 6.35 × 9.6 mm body and pin functions. The 7.62 mm formed row spacing, lead formation, height and fit are planning assumptions. Generic DIP, socket, control and jack choices block guided assembly. No automatic manufacturer identity follows from an electrical value.

The audit covered 282 catalog definitions and 46 accepted original GLBs. The seven axial parts reuse the existing metal-film resistor body with value bands and formed leads. The other footprints use procedural shapes where the available fixed leads or geometry did not establish a suitable match. No new manufacturer assets are counted. Stock, jumper lengths and grouped references, values, package names and outstanding checks appear in the parts list. It provides no purchase quantities beyond model counts, prices or inferred ratings.

**Substrate and placement.** A 42 × 26 board measures 106.68 × 66.04 × 1.6 mm with 2.54 mm pitch, 1 mm holes and separate 1.9 mm copper rings underneath. Other choices are 24 × 16, 54 × 26 and 64 × 26. A1 is lower left from the component face. Adjacent pads have no automatic electrical connection. Perimeter clearance reserves edge space. Specific enclosure mounts and fasteners are outside the model.

The deterministic placement search seats indexed ICs in separate zones, then prioritizes parts with already placed neighbors. It evaluates grid-aligned footprints in quarter turns, weighs pin distances by net size, favors edge access for connectors and controls and reserves body and lead envelopes. Axial parts get extra clearance. This heuristic has no thermal solver, wattage-based heat model or global optimality guarantee.

**Routes and checks.** A nearest-end chain limits generated branches to two wires per joint. Bounded A* searches unoccupied orthogonal lanes at z = −3.6, −5.2 and −6.8 mm. Joints are at −2 mm. Separate exits fan away from shared contacts. Changes in depth and direction cost extra. Other pads, occupied cells, shared edges and the perimeter are excluded. A crossing at another depth adds no electrical connection. Wire color follows its assigned electrical function.

Validation checks insertion, bounds, body spacing, pad uniqueness, wire endpoints, assignments, net identity and scope, insulation, stripped ends, lane occupancy and graph agreement. Placement, routing, source comparison and clearance results are distinct. Checks model discrete corridors and envelopes. They cannot assess solder fillets, tool access, bend radii, vibration, current carrying capacity or high-voltage clearance. A failed search leaves the current project untouched. Planning is cancellable in a Qt worker with a 64-part and 180-contact limit. Rendering still takes place on the UI thread.

**Editing.** Retain placements and routes for a compatible refit, or explicitly preview a replacement. Rerouting retains endpoint identities and requires approval before replacing bends. Expert edits invalidate the guide and checks. A fingerprint covers geometry, electrical data, packages and review evidence. Replanning requires review again. On regeneration the mixed-board guide resets progress conservatively. An initial regression exposed unstable order after JSON serialization. Sorting by physical height, reference and connection endpoints fixed it. A separate reversed-polarity layout exhausted the greedy routing search. A bounded retry now reserves a route for the blocked connection first. The same case routed on retest and the reversed capacitor correctly blocked instructions. Difficult layouts can still require a different placement.

## Validation and release boundary

The baseline contained 695 tests on the 23 shipped projects and other features. An initial local run also collected a personal draft as an example, producing 696 passes and a failure on the draft. Both parameterized example suites now use the shipped list. The personal file was preserved. The first development build stopped before activation with 711 passes and one failure because the new XML sample lacked a separate expected JSON file. The fixture now includes that independent oracle. All 52 focused board and importer tests passed on retest. The legacy structured smoke entry point now checks the actual eleven fixture names instead of an obsolete count of eight.

Local runtime source `4d1a533172cdc03264c5488474fa991efa9a8f91` and public runtime source `a48f374be2db0ab3935e3558a254519503b4bf4d` have matching application, tests, scripts and tools trees. The public branch is based directly on public main. The original image and private Git history were excluded.

The full rerun passed **712 tests in 314.62 seconds**. The permanent Windows build script ran the Phase 9 smoke chain twice, in staging and after activation. Both JSON records for build `e39dce03c36d43d39ec488bd8ac4bf87` report success, 46 accepted assets hash-verified, 10 parts, 18 jumpers, eight nets, 30 steps and 30 marked. The Windows product version is 0.9.0-beta.6. The unsigned active executable at `F:\DIYILC\dist\DIYILC\DIYILC.exe` has SHA-256 `DF7CEF5D5FEDF24124FDB6A6490F6B174233633925289B91D81A3286D983FEA7`. Only one active distribution remains.

The [PR checks](https://github.com/Jride-Dev/DIYILC/pull/10/checks) and [PR validation summary](https://github.com/Jride-Dev/DIYILC/pull/10) record the separate GitHub Actions results for the Windows installer upgrade test and extracted portable ZIP. CI artifacts are unsigned test builds. This change does not publish a release.

### Remaining work

- Verify more component variants, including manufacturer-specific lead geometry and panel hardware. Improve thermal and joint access checks before extending guidance.
- Add additional independently sourced complete circuits. The two VH-ONE images represent the same circuit and the separate XML exercise has a small scope.
- Improve congestion recovery and incremental route repair. Preserve the distinction between an editable proposal, matched connectivity, modeled clearance and a hardware-verified assembly.
