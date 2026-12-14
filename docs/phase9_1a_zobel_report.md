# Phase 9.1A • Tube amplifier output network review

Branch `codex/phase9.1a-tube-zobel` in the existing F:\DIYILC checkout. Development source `a9b971f`, version 0.9.0-beta.4. Phase 9.0 HEAD `94dd6d4` recorded an active beta.3 development build and 651 passing tests. Existing modified release files were excluded. No public beta, installer or downloadable ZIP was changed.

## What changed

- The symbol registry now recognizes loudspeakers and additional transformer names. Structured and reviewed visual imports retain the existing source, pin maps, identifiers, annotations and stored electrical values.
- The on-demand review indexes connected terminal sets from electrical.analyze. A two-terminal resistor and capacitor must share an exclusive two-pin junction and span distinct outside nets. The analysis never joins transformer pins. Source comparison runs separately. A component edit, disconnected path or changed map affects the next review.
- The inspector distinguishes annotated full-primary corrective filters and snubbers, partial primaries, secondary RC branches, speaker compensation candidates and unresolved purposes. Explicit tap roles, common and return labels, feedback labels, source fields and current values accompany proposals. The app does not identify function from a pair of values alone.
- Both modes use **Build → Review output RC networks**. **Build → Output network example** opens [the synthetic KiCad XML](../src/diyilc/assets/schematics/rc-output.xml). The technical view computes ideal RC impedance, exposes winding evidence, and optionally reflects a supplied complex load at the stated tap pair and frequency. It does not calculate amplifier stability.
- Engineering review shows rating conflicts, missing stress evidence, package status, actual terminal coordinates and model routes. Inspection steps reuse the Phase 9 step type and VTK viewport. Selecting a step highlights its project owner. The demo has two component steps and five wire steps. The two individual inspect buttons return to the existing Expert inspector.
- An Expert-only question about a missing simple pair needs an explicit design reference and expected transformer pin pair. No network is added. No placement, routing or value is automatically changed. Proposals and analysis are derived on demand, without a new project format.

See [the user and engineering guide](tube_amp_zobel_networks.md) for evidence conventions, application-specific assumptions, safety limits and manufacturer and design references.

## Independent cases

| Input | Expected behavior observed |
| --- | --- |
| Output secondary with a parallel speaker | R1 and C1 associated with T1 secondary, COM separate from chassis, NFB label retained |
| Primary annotated Snubber | Primary damping proposal |
| Flat KiCad drawing with speaker | Loudspeaker compensation proposal |
| Full primary annotated Conjunctive filter | Corrective function proposed even with reversed branch order |
| Ordinary connector with a misleading Zobel tag | Unresolved purpose |
| Unknown or mixed winding, center tap, unmarked primary | No confident full-winding function |
| Synthetic 2 W stress versus 1 W rating and 200 V peak versus 50 V rating | Both conflicts flagged, no construction clearance |
| Junction with a third connection or removed center wire | No simple pair |
| Synthetic PNG and PDF with scripted review marks | Confirmed paths produce a proposal, rejected center path removes it, provisional review blocks it |

[Regression cases](../tests/test_compensation.py) include save/reload, winding isolation, a component edit, coordinate changes, impedance at independent frequencies, ideal load reflection, missing-network evidence gates and a Qt review in both modes. [The example oracle](../src/diyilc/assets/schematics/rc-output.expected.json) lists source pins and nets separately. These are deterministic examples, not a measurement of real-world OCR or classification accuracy.

A separate read-only check opened eight existing structured and three visual example projects. Their project JSON before and after inspection was identical. A_passive and B_audio each produced one unresolved pair. The remaining nine produced no group. This is a compatibility check, not a labeled accuracy benchmark.

## Build evidence

The 55 focused tests passed. The full Windows build passed **671 tests in 309.69 seconds** with zero failures, errors or skips. The increase over the Phase 9.0 baseline comprises 19 new tests and one additional XML corpus case.

Both staged and active smoke tests from `scripts/build_windows.ps1 -SmokeFlag --phase9-smoke-test` passed. Each verified all 46 accepted assets, offline OCR and the ten-step perfboard journey, then identified R1 and C1 on the secondary, checked five wire associations, visited seven inspection steps and confirmed unchanged project JSON. The example deliberately uses provisional package envelopes.

[DIY review](phase9_1a/rc-0.png) · [Expert review](phase9_1a/rc-1.png) · [Provisional 3D layout](phase9_1a/rc-layout.png)

Local evidence ID `4e261c70429740d78f97c58d40de3738`. The only active distribution is `F:\DIYILC\dist\DIYILC`, 612,907,503 bytes, 29,210 bytes above Phase 9.0. No new runtime dependencies. Rechecked executable SHA-256 `75F30F1407B0BAAEA64EC16B82AD58F8A897CB56C1B09398D06A291C8D3FBC80`.

## Limits and remaining work

The review is available on imported circuits. It relies on explicit pin functions and a limited field vocabulary. It does not extract winding identity from arbitrary drawings, verify a citation's contents, infer a particular manufacturer package, or model multiple independent secondary sections and feedback loops in detail. A complex branch may be missed. Manual source corrections and provisional layouts call for renewed review.

This phase supplies **3D inspection only** for RC groups. It preserves existing placements and routes, including provisional geometry. No fully engineered tube-amplifier assembly was available. The implementation does not issue installation steps for an RC group, independently approve operating stress, calculate thermal or insulation clearances, or establish construction safety. Phase 9.0 low-level resistor perfboard instructions remain separate. A future installation workflow needs verified part and mounting records, an independently reviewed physical design and explicit engineering approval. No hardware was constructed, energized or tested.
