# Synthetic mission

Open any .jyds in Autoplot. Each reader is standalone: environment.py is the common source embedded by build.py (desktop Python 3). No runtime sibling imports are needed. The default interval is 2026-01-01T00:00:00Z/PT1200S. Use the same seed for all instruments.

Native cadence: plasma and ephemeris 1 Hz; magnetometer 16 Hz. stride selects native samples on a fixed grid, not averages. Requests exceeding allocation limits fail explicitly. For a year use a large stride (e.g. 14400 for plasma, 86400 for magnetometer). Automatic resolution negotiation is not implemented.

Magnetometer product: B, B0, Delta_B, Bmag, Cusp_Index. Ephemeris product: Position, MLAT, MLT, Altitude. Position is a toy circular inclined orbit; MLAT and MLT are geometric proxies, not magnetic coordinate transformations. Regions/events are nominal intervals; full overlapping events are returned, not clipped. Plasma rank 2 is the solid-angle-weighted mean of rank 3 for identical channel settings. Instrument noise is seeded by absolute sample index. Changing channel counts can change noise realization.

This is a phenomenological model, not a physical simulation. Not tested in Autoplot/Jython; verify getParam enumeration, createEvent and metadata behavior. No .vap yet.

Reader interfaces: titles, descriptions and literal getParam declarations precede all implementation code. Positive stride and channel-count constraints are exposed to the GUI, with runtime validation retained. Edit build.py to change the interfaces and environment.py to change the simulation, then regenerate the readers.

Version 4: All readers report progress in their outer sample or orbit loop,
check cancellation using CancelledOperationException, and finish the supplied
monitor in a finally block. Existing request limits and scientific model are unchanged.
