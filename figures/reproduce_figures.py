"""Regenerate the paper figures offline into a new directory and compare them with reference hashes.

Usage: python figures/reproduce_figures.py --output DIR [--framework]

Figures 1, 3 and 4 need only Python (figures/requirements.txt). --framework also renders
Figure 2 with Node.js; it runs `npm ci` and therefore needs registry access the first time.
The repository is never written to. No model is called.
"""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys

ROOT = Path(__file__).resolve().parent.parent
FIG = ROOT / "figures"
SOURCES = json.loads((FIG / "figure_sources.json").read_text())["figures"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stage_room(stage):
    """Copy the unchanged room generator and stage its 32 inputs from experiment/."""
    stage.mkdir()
    for name in ["render_room_figure.py", "trace_data.py", "scene_geometry.json", "source_manifest.json"]:
        shutil.copy2(FIG / "room" / name, stage / name)
    for record in json.loads((FIG / "room/source_manifest.json").read_text())["files"]:
        source, target = ROOT / record["source_relative_path"], stage / record["bundled_path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        if record["bundled_path"] == "inputs/case_e02.json":
            case = next(c for c in json.loads(source.read_text()) if c["case_id"] == "E02")
            target.write_text(json.dumps(case, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        else:
            shutil.copy2(source, target)
        if sha(target) != record["sha256"]:
            raise SystemExit("staged input does not match source_manifest.json: " + record["bundled_path"])


def compare(directory, expected):
    return {name: sha(directory / name) == digest if (directory / name).is_file() else "missing"
            for name, digest in expected.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", type=Path, required=True, help="new directory (must not exist)")
    parser.add_argument("--framework", action="store_true", help="also render Figure 2 with Node.js")
    args = parser.parse_args()
    out = args.output.resolve()
    if out.is_relative_to(ROOT):
        raise SystemExit("choose an output directory outside the repository")
    out.mkdir(parents=True, exist_ok=False)
    env = dict(os.environ, MPLCONFIGDIR=str(out / ".mplconfig"))
    dirs = {}

    stage_room(out / "room")
    subprocess.run([sys.executable, "-B", "render_room_figure.py"], cwd=out / "room", env=env,
                   check=True, stdout=subprocess.DEVNULL)
    dirs[1] = out / "room"

    subprocess.run([sys.executable, "-B", str(ROOT / "analysis/analyze_multiturn.py"),
                    "--run-dir", str(ROOT / "experiment/runs/evaluation_primary_v4"),
                    "--cases", str(ROOT / "experiment/cases.json"),
                    "--method", "llm", "--output-dir", str(out / "analysis_primary_v4")],
                   env=env, check=True, stdout=subprocess.DEVNULL)
    dirs[3] = dirs[4] = out / "analysis_primary_v4/figures"

    if args.framework:
        stage = out / "framework"
        shutil.copytree(FIG / "framework", stage)
        npm = shutil.which("npm") or "npm"
        subprocess.run([npm, "ci", "--ignore-scripts", "--no-audit", "--no-fund"], cwd=stage, check=True,
                       stdout=subprocess.DEVNULL)
        subprocess.run(["node", "render.mjs"], cwd=stage, check=True, stdout=subprocess.DEVNULL)
        dirs[2] = stage

    from PIL import Image  # installed with matplotlib
    crops = out / "published_crops"
    crops.mkdir()
    report = {"output": str(out), "figures": []}
    for fig in SOURCES:
        number = fig["paper_figure"]
        if number not in dirs:
            report["figures"].append({"paper_figure": number, "status": "skipped (use --framework)"})
            continue
        match = compare(dirs[number], fig["reference_outputs"])
        crop = fig["published_crop"]
        image = Image.open(dirs[number] / crop["from"]).convert("RGB")
        pad = 60  # some fitted boxes extend slightly past the image edge
        canvas = Image.new("RGB", (image.width + 2 * pad, image.height + 2 * pad), "white")
        canvas.paste(image, (pad, pad))
        box = tuple(v + pad for v in crop["box_xyxy"])
        canvas.resize(tuple(crop["size"]), Image.LANCZOS, box=box).save(crops / f"figure{number}.png")
        report["figures"].append({"paper_figure": number, "generator": fig["generator"],
                                  "reference_outputs_identical": match,
                                  "approximate_published_crop": f"published_crops/figure{number}.png"})
    (out / "figure_reproduction_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    mismatched = [f["paper_figure"] for f in report["figures"]
                  if "reference_outputs_identical" in f and not all(v is True for v in f["reference_outputs_identical"].values())]
    if mismatched:
        sys.exit(f"outputs differ from reference hashes for figure(s) {mismatched}; see README.md on platform fonts")


if __name__ == "__main__":
    main()
