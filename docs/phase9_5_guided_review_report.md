# Phase 9.5 guided construction review

[Beginner walkthrough with six native views](guided_build_review.md) · [Pull request #12](https://github.com/Jride-Dev/DIYILC/pull/12) · [Windows checks and packaging logs](https://github.com/Jride-Dev/DIYILC/pull/12/checks)

## Source and scope

Development version 0.9.0-beta.8 on `codex/phase9.5-guided-construction-review`. The public runtime commit is `59d0fccae36c76ff1c16459b8783d02a3f5dd98a`. The local staged build used `223260de60e2c38b3107fd57a91e5245b5b0deb0`. Git comparison found identical source, scripts, tests and tools. The public commit descends from validated Phase 9.4 head `5b5525bd13600e4d3eafdfd23a84d0813bc35c5d`. Review in order [#10](https://github.com/Jride-Dev/DIYILC/pull/10), [#11](https://github.com/Jride-Dev/DIYILC/pull/11), then #12. No publication or merge. The published beta.4 downloads remain unchanged.

## One set of checks

**Resolve build questions** in the DIY dock and Build menu presents the existing construction inspector's findings as drawing, parts and physical tasks. The summary links progress to the existing guide gate. The inspector still exposes individual findings, including automatic decisions and the underlying editor. SchematicIR, visual candidates, the project wiring and BoardPlan remain authoritative. There is no parallel set of completion flags.

Review stores source decisions with evidence fingerprints, part records with fit signatures and the last question and part. The guided and technical views edit the same project. The usual project save, undo snapshots and readiness checks apply. Changed support or a withdrawn reference reopens affected automatic decisions. **Not sure** on a completed mark reopens it and prevents automatic reacceptance. A requested topology change goes through the source editor and existing validation.

## VH-ONE on the original Phase 9.4 board

The local native exercise uses the original embedded drawing (SHA-256 `50f1510cd2d183ba1f1fe8d803ea31ee32623c0fde58638a6fe67c8e1011e6c1`). Run `python tools/check_guided_vhone.py <reviewed-project> <separate-output-directory>` with the application environment. Original projects, input pages and cropped drawings stay local. The independent expected contact sets in the VH-ONE exercise are separate from recognition output.

| What remains | Phase 9.4 checks | Guided opening, underlying checks | Open tasks |
|---|---:|---:|---:|
| Source | 22 | 9 | 7 |
| Parts | 27 | 27 | 7 |
| Board, jumpers, final inspection | 3 | 3 | 3 |
| Total | 52 | 39 | 17 |

The 17 tasks exclude the summary and guide controls. A group can require multiple answers. Only 13 checks cleared automatically. No terminal contacts were added or removed. The original 65 contacts in 22 groups, all 27 placed parts and all 43 routed jumpers survived the exercise. Independent contact comparison, pose and wire equality, project reload and mode switching passed.

### What the 22 detections mean

Numbers below refer to the initial inspector order. They are diagnostic labels, never recognition inputs.

| Original marks | Evidence and disposition |
|---|---|
| 1, 2, 3, 6, 8, 10, 11, 13, 15, 16, 17, 19, 21 | Already covered three-way junctions. Available under **Show automatic decisions**. |
| 4, 5, 7 | One question about three strokes sharing the supply arrow tip. The user decides whether they belong to the symbol. |
| 9, 12 | Separate short lines near C10 and C6. Confirm each termination separately. |
| 14, 18, 20, 22 | Four individual meeting points lack sufficient automatic support. Inspect each branch. |

Automatic coverage requires a matching independent reference partition, a matching modeled circuit, an untouched unresolved mark, a filled core relative to line thickness and three distinct arms. The recorded paths must agree, contain the observed segments and reach confirmed terminal anchors on the same page in one existing net. Missing evidence, competing contacts, gaps or a prior correction prevent automatic acceptance. The recorded decision describes an existing branch and performs no electrical union. A matching partition alone cannot establish what an intersection means.

### Selecting parts and checking the board

Seven groups cover six film, seven polarized and two ceramic capacitors, one Gain control, two posts, seven axial resistors and two amplifier chips. Grouping considers kind, current footprint and compatible pin-preserving alternatives. Preview size, pin orientation, spacing and the actual board position before applying a choice. The footprint change goes through the existing board refit. The initial board already had 25 usable planning footprints. The two chip positions need an exact version, one group choice only if both match.

Actual records include identification, mounting, dimensions, data-sheet reference and applicable rating and stress. A common footprint never supplies missing ratings. Sharing actual evidence is limited to compatible passive parts with matching normalized value and part number where present, after the user explicitly checks common mounting and stress. Check individual positions when these differ.

The VTK view shows the part, lead polarity and hole addresses, board perimeter, jumper route and selectable overlaps. Ten projected overlaps were available for inspection on this drawing. Overlap navigation cannot create a junction. Physical clearance, mounting and actual insulation still require inspection.

### Measured interaction and remaining blockers

The initial save retains all nine open detections. In a separate scripted trial, Qt controls accepted seven source questions and one group package choice for both chips. No path edits or technical-inspector interactions were needed for those answers. Elapsed time to the blocked guide was **17.65 seconds**, including navigation, skipping and returning, screenshots and reopening the progress copy. This measures scripted interactions through the blocked summary. There is no measured human completion time or total click reduction for a fully verified hardware build.

The trial left **32 open checks**. All 27 actual part records, board stock, jumper material and final fit remain outstanding. The two additional findings concern U1 supply and the corresponding supply/ground review. In the LM386N-1 trial U2 has a labeled +9 V feed. U1 pin 6 is downstream of R6. The upstream label does not establish that voltage. No operating point or hardware evidence was invented. **VH-ONE remains locked for construction.**

## Independent practice circuit

The Phase 9.4 low-voltage reference has 10 parts, 18 jumpers and eight nets. Its source is already reviewed. The exercise checks the reference, package and supply in the technical flow, enters simulated part and material evidence through the guided controls and checks the gate before and after review. All 30 steps, replay, saved progress and mode changes worked. This is an unpowered software dry run. It does not establish operation, safe use or actual fit.

## Validation

The unchanged baseline passed 727 tests. The focused guided, readiness and board run passed 46. New cases cover evidence withdrawal, prior edits, weak dots, crossings, split paths, page boundaries, grouped decisions, incompatible packages, saved progress, part invalidation, projected crossings and native crop navigation.

The permanent Windows script with `--phase9-smoke-test` passed **742 tests in 354.88 seconds**. Staged and active frozen runs passed native Qt, VTK, recognition and board checks, verified the hashes of **46 accepted assets** each and completed 30/30 practice steps each. Local evidence ID `ee856356aa23480fb8b96a7b97ab4939`. The sole active development executable is `F:\DIYILC\dist\DIYILC\DIYILC.exe`, SHA-256 `7129EB223DDD4135FA6B684385F971D1FDA46A79FCAA32CDCB4B764AE0ABAEC7`.

The separate Windows Actions job performs installer upgrade and extracted portable ZIP tests on the public PR. See [PR validation results and artifact links](https://github.com/Jride-Dev/DIYILC/pull/12) for the result on the current head. A local executable pass alone does not establish installer or ZIP acceptance.

## Limits

Automatic coverage intentionally excludes uncertain crossings, unmatched drawings and incomplete path evidence. Grouping cannot establish part ratings, enclosure fit, circuit behavior or the voltage behind a resistor. Complex edits still need the technical inspector. The measurements cover two boards, with private source review exercised locally. No general recognition or human speed claim follows from this trial.
