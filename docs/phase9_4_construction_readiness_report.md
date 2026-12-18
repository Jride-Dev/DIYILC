# Phase 9.4 • Construction readiness

**VH-ONE remains a planning preview.** The modeled board matches all 22 transcribed contact groups. Its physical parts, ratings, mounting and 22 individual image marks still need review. No component moved and none of the 43 jumpers changed.

[Phase 9.4 review](https://github.com/Jride-Dev/DIYILC/pull/11) builds on [Phase 9.3 PR #10](https://github.com/Jride-Dev/DIYILC/pull/10), which was open when the work started. Review #10 first. Local development started from `26c165c1e55f3ea233cc9ba3d5522316326227c9`. Its application, scripts, tests and tools matched the public head `1f4fd434753444921d5098efb2304f41405c2cbf`. Phase 9.4 uses branch `codex/phase9.4-construction-readiness`, local runtime commit `6b737b2a8cd45a2d18e5df502c603539e00f2a84` and equivalent public runtime commit `5ce129ad8937aa9c835736e5ecf1d37d5ee287ea`. Version 0.9.0-beta.7 is a development build. The public beta.4 release is unchanged.

## Using the inspector

Open a mixed perfboard in **Build → Construction readiness** or use the DIY button. Select a row to see the evidence, action and related object in the existing 3D view. Use **Show source** to locate the actual mark. A highlighted jumper provides net context. A raster junction does not necessarily correspond to a physical solder joint.

![Inspector showing an open source junction](phase9_4/Junction.png)

[Capacitor requirements](phase9_4/C10.png) · [Highlighted C10 in VTK](phase9_4/C10-location-3d.png) · [DIY planning view](phase9_4/board.png)

The screenshots show the local verification copy after supplying a separate drawing transcription. It has 52 open checks, comprising 22 visual items, 27 component decisions, two stock reviews and the final physical inspection. Opening the original without a reference adds a separate comparison request. Status summaries and information rows are excluded from that count.

## Why 22 appeared twice

The original 1750 × 744 image has SHA-256 `50f1510cd2d183ba1f1fe8d803ea31ee32623c0fde58638a6fe67c8e1011e6c1`. I reproduced the five stored warnings from the Phase 9.3 board. The first came from the selected-page candidate counter. It counted open non-text detections and ignored aggregate text records. The board also stored 27 confirmed components and 43 confirmed paths. The 22 proposed net summaries, 65 terminal summaries and two fragment summaries were separate metadata. **Zero of the 22 counted items were pending net summaries or physical routing failures.** None had a recorded human disposition. Removing these flags just because the net count matched would discard evidence.

The following inventory uses page 1 source pixels, rounded for display. IDs are prefixes from this saved session. D means a detector-classified likely connected dot. X means a likely unconnected crossing. F means a fragment without two confirmed endpoints. The drawing interpretation is an engineering review aid. The application keeps each candidate open until a user decides.

| Item | Evidence ID | X, Y | Type | Drawing location and question |
|---:|---|---|:---:|---|
|1|09100b8d|441.9, 613.8|D|C2 return at lower ground rail|
|2|0b9c68c2|1043.4, 391.7|D|C5, R7 and U2 input branch|
|3|232b9586|415.6, 156.5|D|R6 filtered supply to U1 and the decoupling branch|
|4|2e6d093d|598.3, 43.8|F|Right +9 V arrow stroke, no terminal attachments|
|5|2eeedbd5|598.3, 43.8|X|Arrow tip classified as a crossing. Check symbol ink before treating it as a wire.|
|6|33f0e269|1135.3, 169.6|D|C6 branch at U2 supply|
|7|5a59e646|598.3, 43.8|F|Left +9 V arrow stroke, no terminal attachments|
|8|661dffd2|1160.5, 613.8|D|C7 return at ground rail|
|9|8355c83a|767.8, 119.3|F|C10 source_2 toward ground glyph, one attached terminal|
|10|8f06c490|885.9, 613.8|D|Gain return at lower rail|
|11|9ed7a1eb|389.4, 156.5|D|C4 and C11 filtered supply branch|
|12|a891d61a|1094.8, 207.9|F|C6 source_2 toward ground glyph, one attached terminal|
|13|b8b0536d|767.8, 64.6|D|C10 at upper supply rail|
|14|c6872b84|598.3, 64.6|D|+9 V arrow stem at supply rail|
|15|c87a8d56|1082.8, 613.8|D|U2 ground return at bottom rail|
|16|cc17fc06|363.1, 496.7|D|C14 return and U1 ground branch|
|17|dab9c9af|1082.8, 496.7|D|U2 input reference and ground branch|
|18|dbac7837|821.4, 613.8|D|Lower rail at ground glyph|
|19|e8138f90|1318.0, 418.0|D|U2 output, R4 and C9 branch|
|20|e969b357|977.8, 391.7|D|Gain wiper at C15 and C5|
|21|eb4a74c6|363.1, 444.2|D|C14 return at U1 reference input|
|22|eef90f23|245.0, 247.3|D|C11 and C4 return at ground glyph|

The original aggregate warning is derived from these decisions. The inspector separates them by evidence and coordinates. Reopening, switching modes and comparison do not approve them. A stale provisional flag with no pending detections clears. Applying a metadata-only review preserves route IDs, explicit labels, domains and placements. Generated display numbers can change order after JSON persistence, so comparison uses contact groups and explicit labels. Electrical edits that would change the partition require a separate replacement preview. The current board remains intact in that case.

## Values, reference evidence and physical checks

- The old scalar parser treated the trailing A in 10KA as an invalid resistance unit. Potentiometer parsing accepts prefix or suffix A/B and SI shorthand. Gain now has 10,000 Ω, raw marking 10KA and an unresolved A convention. A known convention is displayed when supplied. No audio or linear curve is inferred. The original source snapshot stays intact. The legacy upgrade logs the normalization and recount in the board audit.
- The old image warning reflected missing independent evidence. **Compare reference** accepts a separate structured KiCad source or a JSON object with a `nets` array of disjoint arrays of `reference:pin` strings. Use the same source terminal names. For example, see [the audio transcription](../src/diyilc/assets/schematics/board_audio.expected.json). The comparison records file name, SHA-256 and groups. The user must establish that the transcription is independent. Matching groups alone cannot verify values, polarity or function. The application never selects a reference by image similarity.
- For this engineering check the independently authored groups in [check_vhone.py](../tools/check_vhone.py) were translated from drawing-side labels to source contacts. Its polarity assertions checked all seven electrolytics. The analyzer produced the same 22 groups across 65 terminals. Both LM386 pin maps remained 1 through 8. A separate mismatched-reference regression changed membership while keeping the count fixed. It correctly blocked the guide.
- The old fit warning covered all material choices. The inspector now separates W for resistors and controls, V for capacitors, A for connectors and wire, board material, pitch, drill size, pin order, polarity, wire insulation and final thermal and mounting review. Record actual part identification and evidence only when the displayed dimensions and mounting agree. Review requires a positive rating and expected maximum where applicable. Unknown stresses remain open. A capacitor across an explicitly named supply and ground cannot be reviewed below that supply.
- The remaining device warning included both generic DIPs and the Gain control. A chip family alone cannot unlock guidance. [TI SNAS545D, §6.3](https://www.ti.com/lit/ds/symlink/lm386.pdf) gives recommended supply ranges of 4–12 V for LM386N-1/-3 and 5–18 V for LM386N-4. The selected device is checked against pin 6 and the existing ground map. The manufacturer's nominal body and pin functions do not establish installed height, actual formed leads or socket fit. The physical model stays generic until the user verifies the displayed assumptions. No manufacturer package is independently certified here.
- The existing graph and board validator check endpoints, contact equivalence, missing and extra jumpers, pad isolation, crossing layers, exposed ends, envelopes, orientation and board limits. The inspector reports the graph separately from placement and routing. Part evidence is tied to its value, footprint, map and attached nets. Changing one footprint invalidates its evidence. Replanning compares completion evidence for the actual affected geometry. Unchanged steps can retain checkmarks. Expert placement and manual routing remain editable.

## Independent low-voltage exercise

The separate [structured audio example](../src/diyilc/assets/schematics/board_audio.xml) contains 10 parts and 26 contacts across eight groups. The updated native exercise verifies that the former blanket checkbox cannot enable the guide. It enters **simulated test data** through the same part, board and wire dialogs a user sees. Those inputs apply only to the test copy. All 18 jumpers and 30 interactive steps passed, including object selection, previous, replay, completion, save/reload and DIY/Expert switching.

![Actual unpowered guide at the BYPASS jumper](phase9_4/audio-step-14.png)

[Component-side placement step](phase9_4/audio-step-4.png)

The checklist uses the saved physical locations. Components are ordered by height and reference. Jumper steps identify the net, source, destination, bends and depth. A1 is lower left from the component face and lower right from underneath. The labels stay attached to holes. Orbit and zoom remain available. Checkmarks track software progress only.

## Limits

Image evidence can be ambiguous at ground glyphs and arrowheads. A highlighted related route is a navigation aid. This release does not infer an exact solder joint from a raster point, automatically reroute a changed source graph or certify arbitrary footprints. User-specified parts must match supported envelopes. No automated thermal, voltage-stress, creepage, fault, solder-quality or circuit-operation analysis is provided. The test exercises were unpowered software checks. No physical build or construction safety certification is claimed.

## Validation

- The unmodified baseline passed 712 tests in 365.94 s. Focused board, assembly, readiness and importer tests passed 88 of 88. The staged Windows script ran the complete suite with 727 passes in 481.56 s.
- The local native run selected C10, U1, Gain, a junction and board stock, verified the active selection, opened the matching C10 source candidate and switched modes without changing the saved model. Screenshots above come from the actual Qt/VTK windows.
- Build `cfa09b0f151a43f5bf3ccd75e6f28e99` passed staged and active Phase 9 smoke runs. Each recorded 46 accepted GLBs with matching hashes, 10 parts, 18 jumpers, eight nets and 30 of 30 steps marked. No CAD or GLB geometry was added or replaced.
- The only active Windows distribution is `F:\DIYILC\dist\DIYILC`. The unsigned local executable has SHA-256 `C308A35B6FF58E63F88572C10E3AD48DB4E10F61569EB3028E1330E3B79A040F`.
- The [PR checks](https://github.com/Jride-Dev/DIYILC/pull/11/checks) and [validation summary](https://github.com/Jride-Dev/DIYILC/pull/11) track the separate installer upgrade and extracted portable ZIP tests. CI outputs are test artifacts only. No public release was authorized.
