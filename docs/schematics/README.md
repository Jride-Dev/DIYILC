# Importing and reviewing schematics

[Documentation home](../README.md) · [Known limitations](../beta/KNOWN_LIMITATIONS.md)

## KiCad

File > Import structured schematic accepts supported KiCad schematic/netlist/XML sources. Review references, values, families and source pins. Choose compatible packages and map source pins explicitly to physical terminals. File > Open structured import example provides an example. Unresolved packages remain provisional.

## PDF, SVG, PNG and JPG/JPEG

Use File > Import schematic image/PDF. Analyze range selects pages; Include page controls membership. View rotation/Deskew view and crops retain alignment. Recognize All/Recognize crop proposes components/text. Optional offline OCR may be disabled; manual tracing remains available. Cancel analysis stops the worker.

AUTO-TRACE CIRCUIT proposes paths, attachments, junctions and partitions. Select proposals to inspect source overlays and preview. Filters expose unknown components, ambiguous values, electrical junctions, terminal mappings and ownership. Correct text, identity, source pin IDs, markers and domains before confirming.

Confirm Selected/Reject Selected batch review cannot silently override conflicts. Apply edits records corrections. Accept attachment/Reject attachment and Toggle crossing provide local correction. HIGHLIGHT NET inspects a partition; CONFIRM NET, REJECT NET, EDIT NET, SPLIT NET and MERGE NETS provide explicit review. Unknown crossings, gaps and conflicts stay unresolved.

Manual Component, Pin, Trace and Junction tools remain available. Undo/Redo restores corrections; Save reconstruction draft persists review. Region reanalysis retains reviewed corrections; inspect results.

## Generate and compare

Preview reviewed circuit shows source/reconstruction side by side. Generate Layout uses reviewed data. Generate Provisional Layout explicitly permits unresolved candidates and is not verified wiring. Review packages/pin maps, inspect Schematic/2D/3D, and use Components > Compare layout with imported source or File > Show original schematic source.

Net labels are scoped. Identical text on separate sheets does not automatically connect them. Source review, recognition accuracy, construction validity and circuit operation are separate claims. Real-world reconstruction still fails on evaluation examples; no general success percentage is claimed.
