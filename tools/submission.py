"""Build the Git-safe hand-in from an explicit list. Never scan local student files."""

import argparse
import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import nbformat

from deploy.prepare import add_entry
from fmcg.paths import OUT, ROOT

SOURCE = ROOT / "notebooks/23_monitoring_validation.ipynb"
EVIDENCE = ROOT / "reports/Monitoring.ipynb"
FILES = (
    "reports/FMCG.pdf",
    "reports/FMCG.pptx",
    "reports/FMCG_Beamer.pdf",
    "reports/Monitoring.ipynb",
    "docs/data-dictionary.md",
    "docs/LINKS.md",
)
URLS = {
    "https://fmcg-planning-demo.onrender.com/",
    "https://fmcg-planning-demo.onrender.com/api/docs",
    "https://github.com/daevt/fmcg/tree/role/ba-main",
}


def check_notebook(executed):
    original = nbformat.read(SOURCE, as_version=4)
    nbformat.validate(executed)
    for cell, source in zip(executed.cells, original.cells, strict=True):
        if (cell.cell_type, cell.source) != (source.cell_type, source.source):
            raise ValueError("Notebook 23 changed. Run it again before exporting.")
        if cell.cell_type != "code":
            continue
        if not cell.execution_count or not cell.outputs:
            raise ValueError("Missing monitoring evidence")
        for out in cell.outputs:
            if out.output_type == "stream" and out.name == "stdout":
                continue
            if out.output_type != "execute_result" or set(out.data) - {"text/plain", "text/html"}:
                raise ValueError("Unexpected output, error or diagnostic in monitoring evidence")
    output = executed.cells[1].outputs[0].text
    version = output.split()[1]
    macros = (ROOT / "reports/results.tex").read_text(encoding="utf-8")
    if not output.startswith("research ") or rf"\newcommand{{\BARelease}}{{{version}}}" not in macros:
        raise ValueError("Monitoring evidence must match the research release in the report")
    if not any("retain" in o.get("text", "") for c in executed.cells for o in c.get("outputs", [])):
        raise ValueError("Missing final review decision")


def refresh():
    run = nbformat.read(OUT / "executed" / SOURCE.name, as_version=4)
    check_notebook(run)
    # Keep only reproducible cell metadata and the current run's visible results.
    clean = nbformat.read(SOURCE, as_version=4)
    for cell, result in zip(clean.cells, run.cells, strict=True):
        if cell.cell_type == "code":
            cell.outputs = result.outputs
            cell.execution_count = result.execution_count
    nbformat.write(clean, EVIDENCE)


def check_slides(path):
    with ZipFile(path) as deck:
        rels = ElementTree.fromstring(deck.read("ppt/slides/_rels/slide1.xml.rels"))
        targets = {r.get("Id"): r.get("Target") for r in rels if r.get("TargetMode") == "External"}
        slide = ElementTree.fromstring(deck.read("ppt/slides/slide1.xml"))
        links = {
            targets.get(
                el.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
            )
            for el in slide.iter()
            if el.tag.endswith("}hlinkClick")
        }
        if not URLS.issubset(links):
            raise ValueError("Missing dashboard, API or research link on the cover")


def build(target):
    check_notebook(nbformat.read(EVIDENCE, as_version=4))
    check_slides(ROOT / "reports/FMCG.pptx")
    target.parent.mkdir(exist_ok=True, parents=True)
    hashes = {}
    with ZipFile(target, "w") as archive:
        for file in FILES:
            data = (ROOT / file).read_bytes()
            if file.endswith((".md", ".ipynb")):
                data = data.replace(b"\r\n", b"\n")
            hashes[Path(file).name] = hashlib.sha256(data).hexdigest()
            add_entry(archive, Path(file).name, data)
        add_entry(archive, "SHA256.json", json.dumps(hashes, indent=2) + "\n")
    return hashes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Import the verified run of notebook 23")
    if parser.parse_args().refresh:
        refresh()
    destination = ROOT / "artifacts/FMCG-reference.zip"
    print(f"Packed {len(build(destination))} documents in {destination}")
