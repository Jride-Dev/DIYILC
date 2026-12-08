# Wires, pickup cables, grounding and shielding

[Documentation home](../README.md) · [Components](../components/README.md)

Select a hookup-wire entry or Components > Wire (W). Click a source gold terminal, optional bends and destination. Escape cancels routing. Select a wire to inspect endpoint IDs, color, gauge, insulation and diagram appearance. Drag bend/endpoint handles in 2D; use labels when reassigning endpoints. Color and proximity do not establish connectivity.

For supported pickups, Create Pickup Cable in the context menu creates independent conductors from the identified definition. Route each conductor and shield with cable controls. Jackets group routing without shorting wires. Components > Create cable from wires groups existing wires with a template and separately assigned shield.

Four-conductor wiring preserves both coil starts/finishes. Series/split/parallel needs correct coil/switch mapping. Keep shield independence and inspect junctions. Manufacturer colors apply only to supported identified variants; unknown pickups need explicit mapping.

Signal ground, chassis, protective earth, power ground and reference voltage remain distinct without source evidence. Shields are not automatically coil conductors or signal returns. Net names/scoping must match source evidence rather than visual contact.

Use Components > Validate structure and electrical topology and Compare layout with imported source. Recheck endpoints/nets after route edits. Connectivity is not circuit simulation, amplifier safety or grounding certification.
