# ORACLE Studio DS03 / MATRIX GRID Studio — experimental source candidate
Proposed versions: ORACLE Studio 1.0.5 and MATRIX GRID Studio 0.1.0.
The SwiftUI Studio adopts a high-contrast, near-black and green Matrix palette, with a matching light scheme and retained contrast handling. NEO names the intelligence view. The secure Keychain workflow, report schemas, state files and bundle identifiers are unchanged.
The new shared native source introduces a Matrix Grid navigation view, storage
headroom and a separate build gate display. The standalone GRID bundle uses
identifier org.oraclegrid.community.matrixgrid.studio and starts in the GRID view.
No invented metrics, node enrollment, live remote execution or secret display.
Only a bounded allowlisted local diagnostic snapshot is read. It is labelled
with its observation time; a visible peer is not an enrolled worker.
`python3 refresh_grid.py` invokes only the existing reviewed local host doctor
and exports the harmless fields into ORACLE's state/matrix-grid-studio.json.
`python3 -m unittest -v test_refresh_grid.py` runs the adapter regression suite.
Swift UI compilation, signing, preview rendering and interactive review are
required before a release. Preserve the current app bundles and icon; no
automatic replacement. Build only via the exclusive ORACLE lease and live
compilation gate, with 25 GiB reserve and runtime checks.
