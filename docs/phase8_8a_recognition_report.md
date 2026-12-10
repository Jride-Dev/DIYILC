# Phase 8.8A — recognition overhaul

Development version: **0.9.0-beta.2**. The published 0.9.0-beta.1 installer and release tag remain unchanged. Work stays in F:\DIYILC on codex/phase8.8a-recognition-overhaul. No additional application checkout or permanent distribution is created.

## Baseline and failure reproduction

Before changing recognition, the existing regression suite passed **604 tests in 290.27 seconds**. Local baseline commit is 91de2d5; application baseline is d267a2ffdaab2e51961ec8522cd2e4feadb98572. The published beta source tag remains eaea73a548b3a13ce4ae3cb4253def0ed2c169c9.

The matching two-stage LM386 source was found as the user's local VH-ONE-Schematic-Parts_page_11.png. It contains the reported R5/100R near C13, C11/100uF, and U1/U2 LM386 devices. Its original pixels and unmodified baseline output were retained under build/phase88a before implementation. Redistribution rights for the user source are not established: it and its derived local acceptance screenshots are not committed as public corpus assets.

The baseline produced 23 referenced candidates; R5 and C11 became battery candidates from parallel-plate evidence, R2 carried neighboring plate evidence, and both LM386 devices remained unknown. Initial raster import queued 100 unverified contours as components. Root causes were fixed-offset body search below labels, disconnected ownership decisions, broad OCR rectangles, a 640-pixel OCR detector limit, lack of complete IC-body detection, and treating arbitrary contours as component candidates. The original baseline measurement is not recomputed using corrected code.

## Pipeline changes

Recognition geometry is independent of OCR/reference/value inputs. Original grayscale ink, coherent chromatic stroke layers and achromatic strokes are analyzed without assigning electrical meaning to colors. Bodies are proposed from alternating resistor centerlines, IEC enclosures with opposing leads, capacitor plates with dielectric gaps and two outward attachments, explicit polarity marks, closed triangular/rectangular IC bodies and connector ports. Source transforms remain reversible. Similar native labeled-block diagrams retain their existing compatibility workflow; this is not a second electrical engine.

Reference/body and value ownership retain competing assignments, enforce one proposed owner per OCR token and record disagreements. Reference conventions are hints; V references explicitly retain source/tube alternatives. Duplicate OCR regions are grouped, spatially distinct duplicate references remain unresolved, and multi-unit IC references retain source-unit versus device identities. No physical package/pinout is inferred. Separate evidence records preserve OCR, reference, geometry, value, terminals and conductive paths. No calibrated probability is claimed.

The existing SI parser now accepts case variations in unit suffixes while preserving SI-prefix case distinctions. RapidOCR remains optional/lazy/offline with verified existing local weights; detector resolution is increased to 1280. No new recognition framework, model weights or runtime dependency is added. Existing cancellation, worker timeouts and memory limits remain in force.

## Geometry, masking and terminals

Original pixels are never erased for recognition. Semantic-text overlaps and uncertain geometry are retained separately. Unverified contours are inspectable as UNKNOWN evidence rather than asserted components. The review queue hides these raw regions by default; Inspect suppressed geometry exposes them. Independent unowned symbol candidates still require review and are not silently accepted.

IC terminals come from observed line/body-boundary attachments; duplicate stroke hypotheses are merged. Explicit visible numbers may own terminal proposals; unreadable terminals keep source-local names. A source number is not a manufacturer pin-function/package assertion. Polarity is proposed only from a visible adjacent mark. Manual position/identity corrections, undo/redo and serialized evidence remain available. Confirmed/rejected/corrected work survives reanalysis. No connection is confirmed by geometry or component recognition.

The benchmark compares original pixels, the former broad OCR-box masking and a semantic-text-separated diagnostic image. Ink retention and body/terminal counts are reported separately; ink count is not conductor precision. There is no independently authored geometry-only wire oracle for the private source, so no wire-preservation accuracy is invented. Interrupted conductors are not automatically bridged.

## Review and acceptance

The existing workspace displays family, value, geometry/text evidence, terminal count, conflicts and review state. Conflicting classification and suppressed-geometry filters are provided. Text reassignment preserves previous ownership/corrections and refuses silent reassignment from a confirmed owner or another reference/pin. Existing Component/Pin/Trace/Junction tools remain.

Actual Qt mouse/key acceptance on independently authored CC0 artwork recognizes R5, C11 and U1/U2, explicitly reviews them, produces editable Schematic/2D/3D layouts and survives Save/Open. Each IC has eight source-boundary terminal proposals. The generated layout is explicitly provisional and has no confirmed conductors; it is not a reconstructed working amplifier or independent electrical validation.

The recorded four-device family/value review comparison uses the original private-source baseline candidates and the corrected proposals in the actual Qt workspace: **14 → 4 operations; 6 → 0 family/value corrections**. Scope is only R5, C11, U1 and U2 classification/value inspection. Terminal mapping, connection tracing, final electrical review and package dialogs are excluded. This is not a claim of complete-circuit reconstruction in four clicks.

## Corpus and measurement scope

The versioned corpus adds an independently authored LM386 symbol fragment with manually specified expected regions/terminals; a licensed public-domain op-amp diagram with manual subset annotations; and a separately held public-domain summing-amplifier evaluation source and independently inspected annotations. The op-amp image was inspected during development and is diagnostic validation, not an untouched holdout. Earlier licensed guitar, pedal, tube and transistor fixtures remain development/regression cases. Provenance, licenses and split assignments are maintained in tests/fixtures/recognition88a.

The private source oracle covers 26 reference-labeled devices. Its gain potentiometer, ground glyphs and power references are separate/unscored for reference-subset precision. The authored fragment has a complete component oracle; real-world subset annotations do not justify whole-document precision. Recognition outputs never supply expected answers. The evaluation source is first run after feature freeze; no detector tuning follows its results.

## Final measurements and build verification

Detector feature freeze: e448cd8. Subsequent trace-context and labeled-block compatibility fixes are in 1f5d7b6 and 1955bb1; they do not tune the detector against evaluation results. Independent localization matching uses IoU >= 0.15; these are region associations, not pixel-perfect segmentation.

| Source | Proposed components | Localized targets | Correct family | Correct reference | Correct scored value |
| --- | ---: | ---: | ---: | ---: | ---: |
| Private LM386, original baseline | 23 | 12/26 | 2/12 | 10/12 | 2/11 |
| Private LM386, updated | 29 | 26/26 | 26/26 | 26/26 | 24/24 |
| Authored CC0 fragment | 7 | 7/7 | 7/7 | 7/7 | 5/5 |
| Public-domain op-amp diagnostic | 12 | 6/7 | 5/6 | 4/6 | 1/1 |

Value denominators in the table cover localized targets with annotated values: baseline 11, updated 24. Counting missed regions as unsuccessful value extraction gives baseline 2/24 versus updated 24/24 across the private oracle's complete value-bearing subset.

The complete authored oracle has 7/7 component precision and recall. Family scoring uses compatible electrical families (for example polarized/nonpolar capacitors and IC/op-amp); it does not establish polarity, exact device identity or physical package correctness. The private and public real-world annotations cover target subsets, so whole-document precision is **not measured**. The private source also produces an incorrect resistor hypothesis at the unscored gain potentiometer and two unscored ground hypotheses. Do not interpret 26/26 annotated families as perfect whole-source recognition. No netlist oracle is scored by these component benchmarks.

The original raster queue exposed 100 arbitrary contours as components; those raw contours now remain separately inspectable geometry. The updated private-source component queue contains 29 geometric/text hypotheses, not 100 arbitrary contour assertions. No duplicate reference proposals remain in this source. This reduction is distinct from classification accuracy.

The authored independent terminal oracle scores **24/24 proposed positions within 10 source units**, including eight source-boundary attachments per LM386. Only three explicit numeric pin labels per IC were read/associated: U1 2/3/5 and U2 2/3/5 in the authored case; U1 3/5/8 and U2 2/3/5 in the private case. Remaining terminals keep anonymous source IDs. No independent private-source terminal-position or pin-label accuracy percentage is claimed.

Mask diagnostics retained 38,255 ink pixels in the original, 24,090 after broad legacy text-box erasure, and 28,562 in the semantic-text-separated diagnostic. The corresponding body/terminal counts are 29/66, 25/53 and 29/66. Production detects from the intact original. These counts do not establish wire precision or recovery of hidden conductors.

The summing-amplifier held-out source was first executed after e448cd8 and **failed import: Unsupported/unsafe SVG element defs**. It is an explicit unsuccessful evaluation, not excluded from a success denominator or repaired after observing the result. Existing bass-preamp/fuzz-pedal images produce 34/43 hypotheses with substantial wrong classifications; guitar/transistor/tube cases produce only 1/1/3 unreferenced hypotheses and remain incomplete. They have no complete independent component-position oracle, so no full recognition accuracy is reported.

Measured frozen-detector worker times/peak working sets: private 4.620 s / 283,324,416 bytes; authored 1.266 s / 136.6 MB; public op-amp 2.098 s / 223.5 MB; bass preamp 5.171 s / 333,758,464 bytes; fuzz pedal 25.748 s / approximately 337 MB. Timings are single runs, not latency percentiles. Fuzz recognition approaches the existing 30-second GUI deadline. Workers remain cancellable, isolated and limited to 768 MiB; normal startup does not initialize OCR. No new weights/framework/dependencies were installed.

The first full build caught two tracing regressions before packaging and left the active distribution untouched. Unidentified machine-body terminals were entering reviewed terminal partitions; they now require a source identity or explicit review. Raster diagrams containing labeled electrical blocks also retain the established block-recognition route. The targeted regression rerun passed **97 tests** including actual Qt pedal/amplifier/guitar source-review workflows, rather than weakening their independent graph or operation-count assertions.

The final-code benchmark rerun retained all component metrics and the same held-out import failure. Its private/authored/op-amp worker times were 4.598/1.310/2.061 seconds; the fuzz-pedal case took 26.455 seconds. These are single observations with other validation activity on the machine. Detailed counts, scopes and both timing runs are in [benchmark-summary.json](evidence/phase88a/benchmark-summary.json).

### Final regression and executable validation

**628 passed, zero failures/errors/skips, in 285.39 seconds**: the 604-test baseline plus 24 new cases. The seeded anonymous-terminal guard was also independently rerun after its final edit: one test passed in 0.26 seconds. The JUnit record is [regression-tests.xml](evidence/phase88a/regression-tests.xml).

The permanent scripts/build_windows.ps1 workflow packaged source **1955bb1c20916b1cb7b9848c39c3e9140d895c8d**, smoke-tested its staged executable, verified assets, activated it and passed the active executable smoke. Both stages ran actual Qt component review, provisional layout generation and Save/Open, plus the existing pickup/cable, structured import, pedal/amplifier/guitar net-review, offline RapidOCR and support-export acceptance. The existing independently checked pedal/amplifier/guitar workflows used **45/19/28 review operations**, respectively, with zero false confirmed connections and no manual conductor traces. These established guided fixtures are separate from the incomplete real-world recognition cases above.

Active executable: **F:\DIYILC\dist\DIYILC\DIYILC.exe**, version **0.9.0-beta.2**. SHA256: **647E1B344F1B9EDAE20564435EA17E8999146E1545EB6B6BDC518549A5DB8E48**. Runtime tree size changed from **612,648,946** to **612,781,565 bytes**, an exact increase of **132,619 bytes**. No runtime dependencies or OCR model files were added. One active distribution remains; build-owned staging/work/test/rollback directories were cleaned by the permanent script after successful activation.

All **46 accepted GLBs and 46 original CAD files** match the pre-change SHA256 manifest; both packaged smoke stages independently verified all 46 accepted assets. The user's tests/testing.diyilc is unchanged. The published beta installer still hashes to B87690B2B43E55C15F1773863EC1EE5F65CD706E2EC822CB001727CC39AB5945 and the published beta tag remains eaea73a548b3a13ce4ae3cb4253def0ed2c169c9. No installer replacement or public release/tag publication was performed. [Build and preservation evidence](evidence/phase88a/build-validation.json).

### Actual screenshots

These are captures of running Qt interfaces, not generated mockups. The artwork in the packaged recognition capture is the independently authored CC0 fixture. The matching private-source R5-selected overlay is retained locally at build/phase88a/private-lm386-source-overlay.png; it is not redistributed without source permission.

![Packaged source recognition overlay](evidence/phase88a/packaged-source-overlay.png)

![Packaged editable schematic with unknown IC functions retained](evidence/phase88a/packaged-Schematic.png)

![Packaged editable physical 2D layout](evidence/phase88a/packaged-2D-Layout.png)

Qt's QWidget.grab capture does not capture the native VTK framebuffer and produced a black 3D panel in the packaged smoke screenshot. A separate same-source Qt/VTK viewer opened the **project saved by the active packaged executable** and captured the native window after fitting/rendering. It displays all four components as unresolved generic envelopes; this does not establish physical package dimensions or pin mapping. [Native render check](evidence/phase88a/render-check.json).

![Native Qt/VTK view of the project saved by the active executable](evidence/phase88a/native-3D-Layout.png)

## Remaining limitations and Phase 8.8B

Installer follow-up: beta.2 now also has a recommended setup EXE that upgrades the existing installation through its registered managed-file uninstaller. Fresh installation, two repairs, beta.1 upgrade, obsolete-file cleanup, user-data preservation and uninstall passed in a clean Windows Sandbox (41 native steps). See [installer validation](releases/0.9.0-beta.2-installer-validation.md). The original application measurement/build above remains historical; subsequent installer payload freeze ef1a87febfc5aa602846096c95695976c19f65dc and current executable hashes are recorded in active_release.json and the installer evidence. The optional portable ZIP remains the original validated portable artifact; users choose one format.

Connected monochrome resistor geometry, nonstandard references, curved/unequal capacitor plates, pickups/shields, switches, dense tube circuitry and IC functional pin labels remain incomplete. Some ground/annotation shapes and potentiometers still need correction. Unreadable source pin labels require manual review; physical package selection remains separate. Real-world failures remain visible in benchmark results. Priorities for 8.8B are independent corpus expansion, connected-symbol segmentation, source pin-label OCR and full reviewed terminal/net reconstruction. No circuit-operation, fabrication or high-voltage safety claims are made.
