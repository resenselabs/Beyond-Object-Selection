# Figure sources and reproduction

Every figure in the paper is drawn by code in this repository. No image-generation model, photograph, or scanned material was used.

| Paper figure | Generator | Inputs |
| --- | --- | --- |
| 1. Illustrative 3D room (E02) | `room/render_room_figure.py` (Matplotlib polygons, orthographic projection) | `room/scene_geometry.json` (authored layout) and 32 E02 records from `experiment/`, listed in `room/source_manifest.json` |
| 2. Hybrid framework | `framework/render.mjs` (Graphviz via `@viz-js/viz` 3.31.0, PNG via `@resvg/resvg-js` 2.6.2) | `framework/hybrid_framework_v6.dot` |
| 3. Recorded workflow outcomes | `analysis/analyze_multiturn.py` → `workflow_outcomes.png` | `experiment/runs/evaluation_primary_v4/`, `experiment/cases.json` |
| 4. Binary-channel clarification | `analysis/analyze_multiturn.py` → `binary_clarifications.png` | same as Figure 3 |

## Room geometry and the seated figure

- The room, furniture and seated mannequin in Figure 1 are authored geometry. They are visual context only: the simulator never uses them, and their coordinates are not measurements.
- The mannequin does not represent a participant.
- Only the annotations come from data. `trace_data.py` checks the input hashes and the recorded E02 action/response sequences before anything is drawn.
- The renderer also exports an editable OBJ/MTL mesh.

## Reproduce

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r figures/requirements.txt
.venv/bin/python figures/reproduce_figures.py --output /tmp/bos_figures              # Figures 1, 3, 4
.venv/bin/python figures/reproduce_figures.py --output /tmp/bos_figures2 --framework # also Figure 2 (Node.js + npm)
```

- The output directory must be new and outside the repository. Nothing in the repository is modified, and no model is called.
- `--framework` runs `npm ci` from the pinned lockfile, so it needs registry access.
- The script compares each output with the SHA-256 in `figure_sources.json` and writes `figure_reproduction_report.json`.

On macOS with Python 3.14.7, matplotlib 3.11.2, numpy 2.5.4, Pillow 13.0.0 and Node.js 22.23.1, every reference output was byte-identical:
- room PNG, OBJ, MTL and validation report;
- framework SVG, PNG and layout;
- both heatmaps.

Matplotlib's SVG output contains random clip-path IDs and a date, so the room SVG is not hash-checked. Figure 2's PNG uses the system Arial font. On systems without Arial the text may rasterize differently, although the DOT node positions are fixed.

## Published versions are crops

The paper's images are crops and rescales of the outputs above, made during manuscript layout. Titles, footers and legends were removed because the captions carry them. The crop boxes in `figure_sources.json` were **fitted afterwards** by comparing the outputs with the published images. They are not the original editing steps.

`reproduce_figures.py` writes approximate crops to `published_crops/`. These differ slightly from the published files (mean absolute pixel difference 0.4–3.0 on a 0–255 scale, mostly in anti-aliasing), so they are not byte-identical.
