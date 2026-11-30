# Weighted-alpha placement outputs

The retained result is regular_adsorption_sites.json, plus the exact staged
POSCAR needed for provenance. CSV, XYZ and HTML mirrors are retired.
Metadata records input path, engine/radius/input hashes, PBC, placement settings,
jitter and seed. Sites retain adsorption/anchor positions, normals, clearance,
source node/atom identities, topology policy and open-axis filtering.

Acceptance remains regular_p1_p2_with_p0_top_exception_v1:
P0 top surface exception; P1 regular classification; P2 valid regular topology.
Accept only placement.position, never fallback anchors. Clearance must meet gap.
Preserve rejected counts and raw/framework counts.

Both engine CLI versions use one subprocess runner, but their distinct command
semantics remain explicit: new -a is contact radius with --alpha-factor; legacy
-a is construction alpha with --precursor-radius. Never silently switch versions.
Debug may preserve the engine graph/logs; failures retain diagnostic logs.
