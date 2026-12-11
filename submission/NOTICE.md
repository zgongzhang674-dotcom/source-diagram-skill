# Attribution and reuse

This package is **Source Diagram**, a scientific-figure Skill. Its new integration,
instructions and examples are released under the MIT license in `LICENSE.txt`.

`scripts/vendor/panel_geometry.py` is copied **without modifications** from
[SakanaAI/AutoIllustrate](https://github.com/SakanaAI/AutoIllustrate), commit
`af1c9a43b8cbcf430089882b8f2b0f05ba25b217`, file `assets/panel_geometry.py`.
SHA-256: `4733b8a5f3ef16beea5a42f4db1b224d7c5dda036e4cbd2cd90882c6bac27402`.
It remains under Apache License 2.0; see `licenses/AutoIllustrate-Apache-2.0.txt`.
The upstream checkout has no separate NOTICE file. This is an independent
adaptation, with no implication of endorsement by Sakana AI.

Our adapter in `scripts/figure.py` uses its geometry functions with explicit
millimeter thresholds. It excludes enclosing compartments from leaf collisions,
includes labels and legends, and records all warnings. It does not disable errors
or copy upstream draw.io pixel thresholds into a physical-size diagram.

Other methodological sources, their pinned versions, and the distinction between
code reuse and conceptual adaptation are documented in `references/prior-art.md`.
No paper illustrations, reference dataset, external model weights, or formal
challenge answers are bundled. The examples are authored synthetic fixtures.

## Bioicons vector assets

Four individual SVGs in `assets/bioicons` come from
[duerrsimon/bioicons](https://github.com/duerrsimon/bioicons), commit
`30f1dd71314bf99d22668318769e5f91834660ee`. Each is designated CC0-1.0 by its
upstream `static/icons/cc-0/` path. The organoid, culture dish and 96-well plate
are by Marcel Tisch; the inverted microscope is by Divakar Badal.
This attribution is retained even though CC0 does not require it.

`assets/bioicons/SOURCES.json` contains the individual source URLs, author,
license URL, original SHA-256 and distributed SHA-256. Simple class CSS was
inlined to avoid cross-asset style collisions, optional external DOCTYPE removed,
and XML serialized; geometry and colors were retained. Runtime composition
prefixes IDs and references and scales/translates instances. Their CC0 status
is separate from the MIT license on this project's new code and examples.
