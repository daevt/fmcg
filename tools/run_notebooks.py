"""Execute a range of notebooks in isolated kernels, preserving private outputs."""

import argparse
import os
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

from fmcg.paths import OUT, ROOT


def run(first, last):
    if not 0 <= first <= last <= 23:
        raise ValueError("Use a notebook range within 00–23")
    output = OUT / "executed"
    output.mkdir(parents=True, exist_ok=True)
    os.environ["PYTHONPATH"] = os.pathsep.join([str(ROOT / "src"), str(ROOT)])
    os.environ.setdefault("MPLBACKEND", "module://matplotlib_inline.backend_inline")
    for i in range(first, last + 1):
        [source] = (ROOT / "notebooks").glob(f"{i:02d}_*.ipynb")
        print(f"Running {source.name}", flush=True)
        start = time.perf_counter()
        nb = nbformat.read(source, as_version=4)
        nbformat.validate(nb)
        runner = NotebookClient(nb, timeout=5400, kernel_name="python3")
        runner.execute(cwd=str(ROOT))
        nbformat.write(nb, Path(output, source.name))
        print(f"Passed {source.stem} in {time.perf_counter() - start:.1f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=int, nargs="?", default=0)
    parser.add_argument("last", type=int, nargs="?", default=23)
    args = parser.parse_args()
    run(args.first, args.last)
