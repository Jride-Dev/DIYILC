# Resolve build questions

This walkthrough uses the Phase 9.5 development build. Start with a generated perfboard layout. Save a copy if you want to try different parts without changing your original.

In DIY Mode, click **Resolve build questions** on the left or use the **Build** menu. Pick any question in the list. **Next** moves through the list. Moving past a question leaves it open.

## 1. Check the drawing

Start at **Check the schematic**. The ring shows where to look. Follow the lines out of the ring. Drag to pan, use **+** or **−** to zoom, and click **Fit** to return to the mark.

* A supply arrow can produce several short lines. Choose **Yes, one supply symbol** only if the strokes belong to the same arrow.
* For a short line below a capacitor, check whether it ends at the symbol or continues as a separate wire.
* For a meeting point, check every wire. **Yes, existing connection** means the wiring already accounts for the branch. If the paths need changing, open the editor from the question.

Choose **Not sure** if the drawing is unclear. **Show automatic decisions** lets you inspect marks explained by the existing wiring and your reference. On an answered mark, **Not sure** reopens it. **Technical details** opens the full inspector.

## 2. Compare a real part with its preview

Pick a group under **Choose your components**. The first list selects a part on the drawing. The second lists compatible shapes or chip versions. A footprint is the space and hole pattern the part needs on the board.

![Chip version selector and preview with pin 1 indicated](phase9_5/chip.png)

Read the full marking on your chip, including the suffix. A generic LM386 label alone cannot identify the version. Use **Choose this package** when the marking, lead spacing and pin order agree. Tick the group box only if that footprint fits every listed part.

Use **Record actual part** for the part you have. Compare dimensions and ratings with its data sheet. The rating is the part's limit. The stress is what that position in the circuit requires. Leave unknowns open. A common footprint can hold parts with different limits.

![Gain control preview and terminal arrangement](phase9_5/gain.png)

For a knob like Gain, compare the mounting, shaft and three terminals. Check the moving contact (wiper) and both ends against the drawing. If your control differs, keep the question open.

## 3. Check direction and routing

Select a polarized capacitor and choose **On the board**. Match the plus and minus signs to the actual lead markings. Use **Source** to compare the drawing. Stop if they disagree.

![Polarity signs on the placed capacitor and hole addresses](phase9_5/orientation.png)

Under **Check board and wiring**, compare the board outline and hole spacing with your stock. Choose **Insulated jumpers** and select an overlap. Two wires can cross in this view at different depths. Check the real insulation and clearance before accepting the layout.

![Two jumper routes in the solder-side view](phase9_5/wire.png)

## 4. Save or continue

Use **Save progress** before closing. Reopen the project and choose **Resolve build questions** again. Changes to wiring or parts can reopen affected checks.

![Review summary with the outstanding tasks and recorded part count](phase9_5/summary.png)

**Review the build** shows what still needs attention. This example has matching contact groups and zero actual parts recorded, so the guide stays locked. Use **Construction readiness** for individual findings in DIY or Expert Mode.

When all required checks pass, choose **Generate instructions** and **Open build guide**. This separate practice circuit shows step 14 of 30. Follow the indicated side of the board. **Replay** repeats a step. **Mark complete** records your progress. The guide covers unpowered assembly and cannot verify your solder joints or certify operation.

![Independent practice board at step 14 with Replay and Mark complete](phase9_5/audio-step-14.png)
