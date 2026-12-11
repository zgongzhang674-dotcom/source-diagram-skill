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
