# Electrical connectivity

Select a component and choose a terminal under **Trace net**. The 2D view highlights terminals and wires on the selected net. The 3D view highlights wires and terminals. Toggle **View → 3D terminal labels** to see lug names in that view. The trace follows the current switch positions. Switch position and physical rotation are independent.

The analyzer considers physical wires and closed switch contacts ideal conductors. It keeps resistor, capacitor, pickup-coil and potentiometer terminal identities distinct. Crossing wire drawings have no electrical effect. Multiple wires may share a terminal. Add a Solder splice from the Wiring category to join wires at a point away from a component. The CLI lists the conductive nets and reports the number of unwired terminals. Import validation rejects invalid terminal references. The analyzer also reports floating endpoints if given an in-memory project with invalid references.

Run `diyilc project analyze examples/intentional_output_short.diyilc` to list the nets. Use `--isolate ID:tip,ID:sleeve` with the jack's printed component ID to require isolation. A direct bridge returns exit code 2. The intentionally shorted example is structurally valid.

## Generic switch conventions

| Definition | Contact convention |
| --- | --- |
| SPST | Open, closed |
| SPDT | One common switches between two throws |
| DPDT ON-ON | Each common switches between its own two throws |
| DPDT ON-OFF-ON | Each pole selects its first throw, opens, then selects its second throw |
| Pickup toggle | Output connects to neck, both pickups, then bridge. The ground lug is separate. |
| Tele-style three-way dual-pole blade | Both poles select throw 1, 2, then 3. A0 and B0 are their respective commons. |
| Strat-style five-way dual-pole blade | Both poles select throw 1, 1+2, 2, 2+3, then 3. A0 and B0 are their respective commons. |

The contacts describe nominal topology. Verify any actual switch's lug assembly with its drawing or continuity meter. Legacy projects keep their embedded switch definitions and geometry. New definitions have separate identifiers where the terminal layout differs.

Pickup terminal IDs represent coil ends and applicable shield or metalwork grounds. Magnetic polarity and winding direction default to unspecified. The examples have not been electrically bench-tested. The project keeps the original format version and reads older wires by defaulting the optional conductor material to blank.

In Wire mode, select a source terminal, click bends in the 2D layout, and click the destination terminal. Select an existing wire to edit its precise XYZ waypoints in Properties. 2D routing clicks respect grid snapping.

Browse the component library by category, or search across categories. Drag a part into the 2D canvas to place it. In Wire mode, drag from terminal to terminal for a quick connection. Click the terminals and intermediate bends for a routed lead.

Wire properties offer a color picker and a gauge selector from 4/0 through 40 AWG. When a larger conductor exceeds the current outer diameter, the editor increases the outer diameter to fit it.

Place a Ground symbol from Wiring and connect its terminal to the intended ground net. Each placed symbol has its own terminal. Physically separate symbols require explicit wiring to share continuity.
