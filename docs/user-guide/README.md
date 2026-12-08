# Projects and linked views

[Documentation home](../README.md) · [Components](../components/README.md) · [Wiring](../wiring/README.md)

File > New (Ctrl+N), Open (Ctrl+O), Save (Ctrl+S) and Save As (Ctrl+Shift+S) manage .diyilc projects in your chosen folder. Registered projects also open by Explorer double-click. Retain source documents and project backups.

.diyilc is the JSON project format. Stable component/terminal IDs link the graph and physical representations. Do not rename IDs by hand. Older schemas load through migrations; newer saves may not open in old executables. See [project format](../project_format.md).

The toolbar selector offers 2D Layout, 3D Layout, Split View and Schematic. They represent the same project. Schematic emphasizes logical identities; physical views show placement. Imported selections link source identity where mapping exists. File > Show original schematic source exposes provenance; Components > Compare layout with imported source compares connectivity.

2D: wheel zooms, middle-drag pans, drag a selected part to move it. 3D: left-drag orbits, middle-drag pans, wheel zooms; click to inspect. View > Fit project (F) and Reset 3D camera restore framing. Perspective/Orthographic changes projection. View > Terminal labels (2D and 3D) exposes labels.

Edit > Undo (Ctrl+Z), Redo (Ctrl+Y) and Rotate 90° (Ctrl+R) operate on changes. File > Export SVG/PNG creates diagrams rather than fabrication outputs. A visually close wire does not prove a shared net; inspect endpoints and [comparison](../schematics/README.md).
