# Output networks in tube amplifiers

## Start with the drawing

A resistor and capacitor in series can change how an amplifier responds to its speaker. At higher frequencies, the capacitor offers less opposition to alternating current. The branch can then have a greater effect on the load. Its purpose depends on **which two points the branch spans** and what the designer intended.

Open **Build → Output network example** to explore a synthetic circuit. For an imported project choose **Build → Review output RC networks**. The same review opens from the DIY panel. The highlighted boxes show the two parts in the reconstructed schematic. Open **Technical details** to see source evidence, component properties, impedance and the route checklist. The selector beneath the drawing visits individual parts and wires in 3D. **Inspect resistor** and **Inspect capacitor** select those existing parts in Expert mode. After editing, reopen the review to recalculate from the current project.

**Safety.** Tube amplifiers can retain lethal charge even after disconnection. Leave physical verification and service to qualified personnel. The 3D views show model coordinates and routes. They do not authorize installation, testing under power or modification. See the [Aiken Amplification safety notice](https://aikenamps.com/the-last-word-on-biasing).

## How the location changes the interpretation

| Observed connection | What the app can propose | What still needs evidence |
| --- | --- | --- |
| Same two nets as a speaker, or explicit speaker output and return labels | Loudspeaker impedance compensation | Measured driver impedance across frequency and design intent |
| An identified output secondary and common, with a speaker or matching annotation | Secondary Zobel candidate | Exact tap, actual load, output-stage design and stability analysis |
| Both identified primary ends with a snubber annotation | Primary damping network | Ringing mechanism and component stress |
| Both primary ends with a corrective or conjunctive annotation | Conjunctive filter | Intended response and transformer characteristics |
| Primary end to center tap | Partial primary | Which section and whether this is intentional |
| Unlabeled winding, mixed winding, unrelated signal nodes or conflicting annotations | Purpose unresolved | Pin functions, source review and design documentation |

A corrective filter and a primary snubber can share the same topology. A secondary can also share both speaker nets. The review gives priority to the observed transformer location and retains speaker evidence. An unmarked series pair in a tone circuit is insufficient evidence of a Zobel. A third terminal at the resistor–capacitor junction makes the branch more complex than this detector supports.

## What the numbers mean

For an ideal resistance R in ohms, capacitance C in farads and positive frequency f in hertz,

`Zrc(f) = R − j/(2πfC)`

The review shows complex impedance, magnitude and angle at 100 Hz, 1 kHz, 10 kHz and the selected frequency. These are branch quantities. For a parallel driver with known complex impedance, the two-branch equivalent would be `1 / (1/Zdriver(f) + 1/Zrc(f))`. Additional paths change that result. The application does not substitute nominal speaker impedance or present the branch curve as amplifier gain.

For an ideal transformer the load reflected to the primary is `(Np/Ns)² × Zload(f)`. Np and Ns must refer to the actual winding sections. In the synthetic example, the supplied 25:1 ratio and 7 + 2j Ω load at 1 kHz give 4375 + 1250j Ω for that load alone. This arithmetic example omits winding resistance, leakage, magnetizing current and capacitance. It is not a part recommendation.

A common terminal can float. Follow its actual net and domain. A feedback label identifies a connection to investigate, without establishing loop sign or phase margin. Moving an RC branch to another winding changes the impedance, voltage and dissipation problem. DIYILC does not propose that change.

## Supplying evidence

For an example of the supported field syntax, see [the KiCad XML fixture](../src/diyilc/assets/schematics/rc-output.xml).

- Use explicit pin functions such as PRI1, PRI2, CT, COM and 8ohm. The detector does not assign windings from pin numbering, lead color or proximity. Generic transformers need corroborating speaker evidence. A single transformer with multiple independent windings may need manual review.
- The component field **Function** accepts explicit terms such as Zobel, Boucherot, Snubber, Conjunctive filter or Corrective filter. The location must also agree. Unparsed notes remain source evidence.
- The transformer fields **Turns ratio**, **Ratio secondary pins** and **Load at frequency** use forms such as `25:1`, `4,5` and `1000 Hz 7+2j`. A reflected result requires a matching secondary pair and frequency.
- Use **Power** and **Dissipation** in W on the resistor, **Voltage** and **Peak voltage** in V on the capacitor, and **Stress source** for the supporting record. **Tolerance**, **Technology**, **Polarity** and the original value strings stay available. The comparison understands decimal W and V fields. A cited stress source still requires independent checking.
- An output transformer may have **Expected RC pins** and **Design reference** fields. Only a specific named pair and supporting document can raise an Expert question about a missing simple pair. Check the drawing revision and actual design. No part, wire or value is added.
- For reviewed visual imports, confirm the actual route endpoints and settle junctions first. Provisional or mismatched reconstructions block classification. Visual proximity and OCR alone never establish a branch.

## Physical review

Inspect the actual terminals, polarity, lead positions and project routes. A verified footprint covers only its documented geometry. A generic envelope, typed part number or source match cannot establish creepage, clearance, insulation, mounting strength or thermal suitability. Check the actual resistor power, pulse energy and derating, capacitor voltage including transients, ripple, technology and orientation against the specific part documentation. Missing stress evidence and even an apparently favorable numeric comparison require engineering review. No high-voltage construction planner is enabled.

## References and limits of applicability

### Manufacturer literature

- [RCA Receiving Tube Manual RC-20, Corrective Filters](https://www.worldradiohistory.com/BOOKSHELF-ARH/Technology/RCA-Books/RCA-Receiving-Tube-Manual-1960-RC-20.pdf#page=32) describes a primary-side series branch for a beam power tube or pentode under particular feedback conditions. This is the historical corrective-filter application called conjunctive here.
- [Hammond 1650FA data sheet](https://www.hammfg.com/files/parts/pdf/1650FA.pdf) illustrates a push-pull output transformer with multiple speaker taps. Its terminal data applies only to that model.
- [ST TDA7294, figure 1](https://www.st.com/resource/en/datasheet/tda7294.pdf) describes a load-dependent Boucherot cell for a solid-state IC. This demonstrates why the recommendation depends on the particular amplifier and supply.
- [Texas Instruments, Power Tips on R-C snubbers](https://www.ti.com/lit/ta/ssztbc7/ssztbc7.pdf) discusses parasitic resonance and dissipation in switching converters. Its example is background on damping, with no transferable tube-stage component prescription.

### General design literature

- [Rod Elliott, Impedance Compensation](https://sound-au.com/articles/z-compensation.htm) describes measured driver behavior and the limitations of simple voice-coil compensation.
- [Randall Aiken, Output Transformers Explained](https://www.aikenamps.com/index.php/output-transformers-explained) covers reflected impedance, turns ratio and high-frequency parasitics.
- [Randall Aiken, Designing for Global Negative Feedback](https://www.aikenamps.com/index.php/designing-for-global-negative-feedback) explains why feedback depends on the actual amplifier and output winding. A local impedance calculation cannot establish closed-loop stability.
