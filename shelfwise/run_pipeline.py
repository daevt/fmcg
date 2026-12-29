"""Run the project from raw data to monitoring.

    python run_pipeline.py              all parts, about 5 minutes
    python run_pipeline.py --from 5a    restart from one part
    python run_pipeline.py --only 2     run a single part

Execution order follows data dependencies: cleaning runs before EDA because the EDA needs
recovered demand. Results land in outputs/tables, outputs/figures and outputs/models.
"""

import argparse
import importlib
import time

STEPS = [
    ("1", "part1_data", "Load Rossmann, simulate the supply chain"),
    ("3", "part3_cleaning", "Clean the export, recover demand"),
    ("2", "part2_eda", "Explore demand patterns"),
    ("4", "part4_features", "Build features and splits"),
    ("5a", "part5a_forecasting", "Backtest and select the forecasting model"),
    ("5b", "part5b_replenishment", "Choose and test the ordering policy"),
    ("6", "part6_deployment", "Package the release for the API and dashboard"),
    ("7", "part7_monitoring", "Replay monitoring scenarios"),
]


def main():
    names = [step[0] for step in STEPS]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--from", dest="start", choices=names, default=names[0])
    parser.add_argument("--only", choices=names)
    args = parser.parse_args()

    selected = [s for s in STEPS if s[0] == args.only] if args.only else STEPS[names.index(args.start):]
    for number, package, title in selected:
        print(f"\nPart {number}: {title}", flush=True)
        started = time.perf_counter()
        importlib.import_module(f"fmcg.{package}.run").run()
        print(f"  done in {time.perf_counter() - started:.0f} s", flush=True)


if __name__ == "__main__":
    main()
