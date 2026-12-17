# Quick start

For a guided example, choose **Build > Audio attenuator example**. Review the package dimensions and lead spacing before generating the ten-step perfboard guide. For model inspection only, choose **Build > Output network example**. Use the upper-right selector to switch between DIY and Expert mode. Reopen the start screen with **Build > Welcome**.

1. Choose **Design my own circuit** on the welcome screen or **File > New** in Expert mode.
2. Select a component in the catalog, then click its position in 2D Layout. Inspect its terminals, selected definition and source evidence. Unverified construction remains provisional.
3. Select a hookup-wire entry in the catalog. Click the first terminal, optional bends and the destination terminal. Escape cancels unfinished placement or routing. Inspect electrical connectivity before treating wires as confirmed.
4. For a supported pickup, use its Create Pickup Cable context command. Route each independent conductor and shield using the cable controls. Use a manufacturer-verified color assignment only for the identified pickup variant; unknown pickups require explicit mapping.
5. Switch the mode selector between 2D Layout, 3D Layout, Split View and Schematic. Fit and Reset 3D camera restore a useful view. Existing model geometry is reused; a realistic body is not proof of installation validity.
6. File > Save or Save as writes a .diyilc project to your chosen folder. Use Documents or another user folder, including another drive. The installation/distribution directory is not a project-storage location. File > Open and Explorer double-click reopen projects; paths with spaces are supported.
7. File > Import structured schematic opens supported KiCad XML/netlist/schematic sources. Review component definitions and pin mappings before generating a physical layout.
8. File > Import schematic image/PDF opens PDF, SVG, PNG and JPEG sources. Recognition and AUTO-TRACE create proposals. Review terminal positions, ownership, values, paths, junctions and named domains before confirmation. Unknown crossings and gaps must remain unresolved until corrected.

Use the bundled structured import example from the File menu. See Known Limitations before building hardware. Save original source files independently as well as the embedded project provenance.
