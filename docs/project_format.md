# Project and component format

A `.diyilc` file is UTF-8 JSON. Current schema version 3 stores project metadata, definition snapshots keyed by permanent catalog definition ID, components keyed by unique immutable instance UUID, and wires keyed by connection UUID.

A component definition distinguishes its stable type ID, definition ID and revision; optional physical package, electrical specification and manufacturer/product identity; and graphical rendering metadata. Packages own millimeter dimensions, terminal coordinates, mechanical options, verification status and orientation. Electrical specifications own SI default values, terminal roles, explicit per-detent contact matrices, revision and verification status. Human-readable labels do not determine any permanent identity.

Each project stores a shared definition snapshot per definition ID, preserving historical behavior independently of future catalog changes. Instances carry position, orientation, electrical/custom label overrides and optional physical package overrides. A package change must retain the exact terminal ID set. Overrides are instance-local; other instances sharing a definition keep their original package and electrical values. Snapshot geometry/contact fields remain as compatibility adapters for legacy definitions and renderers.

Coordinates and diameters use millimeters. Orientation is roll, pitch and yaw in degrees, applied in that order. XY/yaw represent editor placement. Resistance uses ohms and capacitance uses farads. Switch position is a separate one-based detent value. Changing rotation does not change contacts. Wires reference component instance ID plus terminal ID; their optional route controls use world coordinates. AWG determines conductor diameter independently of insulated diameter.

Schema 1 and 2 files migrate explicitly to version 3 without remapping definitions, terminal IDs, wire endpoints, routes, transforms, UUIDs or saved switch positions. Embedded legacy geometry and electrical states remain authoritative. Unknown future versions, missing definitions, invalid endpoint references and unknown fields are rejected. Saving validates and atomically replaces the destination using a temporary file alongside it. Older Phase 3/4 executables cannot read schema 3 saves; keep original project files when using older and current executables.

See [Phase 4 verification report](phase4_report.md) for catalog IDs, provisional geometry, verified electrical behavior and remaining hardware checks. Generic example layouts are not bench-tested wiring instructions.

## Schema 3 engineering and wiring extensions

Definitions may carry property-level `EngineeringData`: exact manufacturer/model/variant identity; source URLs, revisions and measurement conditions; individually scoped evidence; explicit pickup coils, conductors and pole pieces; and renderer identifiers. Projects retain shared historical definition snapshots. Instance overrides do not inherit verification for the values they replace.

Wire records independently store physical insulation base/stripe colors, longitudinal/spiral stripe dimensions, construction/material and diagram dash styling. Nominal conductor diameter and area are serialized derived fields recalculated from AWG on reading, independently of insulated diameter. Unknown non-derived fields are still rejected. Wire routes remain world-space bends between stable terminal references.

Cables reference separate individually addressable wire IDs and an optional distinct shield wire ID. Named nets connect only explicitly assigned terminals with the same name and domain; identical ground symbols or wire crossings do not imply a connection. Resistive, capacitive and pickup-coil paths remain non-ideal connections rather than zero-ohm conductive merges.

See [Phase 5 report](phase5_report.md) and [validation evidence](phase5_validation.json) for current scope, compatibility and verification gaps.
