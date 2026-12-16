"""List one workstream and run its local checks without retraining models."""

import argparse
import os
import subprocess
import sys

import yaml

from fmcg.paths import ROOT


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    roles = yaml.safe_load((ROOT / "config/roles.yaml").read_text(encoding="utf-8"))
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("member", type=str.upper, choices=list(roles))
    cli.add_argument("--list", action="store_true", help="Show assignments without running tests")
    args = cli.parse_args()
    owner = roles[args.member]
    print(args.member, owner["role"], flush=True)
    print(owner["work"])
    print("Working branch", owner["branch"])
    print("Lead branches", ", ".join("codex/" + b for b in owner["lead"]))
    print("Cross-review by", owner["review"])
    print("Report", owner["report"])
    print("Presentation", ", ".join(map(str, owner["slides"])))
    for idx in owner["notebooks"]:
        [path] = (ROOT / "notebooks").glob(f"{idx:02}_*.ipynb")
        print(path.relative_to(ROOT))
    sys.stdout.flush()
    if not args.list:
        (ROOT / ".cache").mkdir(exist_ok=True)
        os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", str(ROOT / ".cache"))
        checks = ["tests/test_" + name + ".py" for name in owner["tests"]]
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", *checks, "tests/test_responsibilities.py"],
            cwd=ROOT,
            check=True,
        )


if __name__ == "__main__":
    main()
