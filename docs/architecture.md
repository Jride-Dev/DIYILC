# Architecture

Use PySide6 QGraphicsView for the 2D editor and Kitware VTK's QVTKRenderWindowInteractor for the 3D viewport. The VTK adapter explicitly supports PySide6. Kitware distributes Windows and Linux wheels. Use Python 3.14 for the local desktop build. PyInstaller's Qt and VTK hooks collect the platform plugin and native libraries in an onedir distribution. A windowed OpenGL smoke test on each target remains necessary. Headless operations import neither Qt nor VTK and require no display, EGL or OSMesa.

The Pydantic project owns component instances, embedded definition snapshots and terminal-to-terminal wires. Qt uses the XY plane in millimeters with positive Y down. VTK uses the same world coordinates with Z as height. Moving or rotating in 2D updates XY and yaw while preserving height, roll and pitch. Renderers derive wire endpoints from the current transforms. Control points are world coordinates. The desktop holds a single selection ID shared by both viewports.

3D geometry is procedural and generic. The renderer can later substitute CAD geometry while retaining local terminal anchors and stable component IDs. Instrument cavities, clearance, collision, bend constraints, slack, materials, exploded views and measurements belong in later phases.

https://github.com/Kitware/VTK/blob/master/Wrapping/Python/vtkmodules/qt/QVTKRenderWindowInteractor.py
https://docs.vtk.org/en/latest/advanced/available_python_wheels.html
https://pyinstaller.org/en/stable/hooks-config.html

## Phase 5 engineering records

Schema 3 retains the shared project/terminal architecture and adds standalone property-level evidence models. Explicit pickup pole pieces are independent of electrical coil identity. Renderer adapters consume the same package/terminal and pole geometry records. Bounded immutable caches share physical wire paths between the vector, Qt and VTK renderers; VTK additionally groups styled wire meshes by color to avoid an actor per dash. Selection/transforms remain per-instance.

Electrical connectivity merges only direct conductors, explicit scoped named nets and selected contact states. Non-ideal resistor/capacitor/coil paths are available as separate typed connections. No DSP or analog simulation is implied. Manufacturer definitions are curated offline with source references and per-property verification; runtime use does not require cloud services or source-document downloads.
