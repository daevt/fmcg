"""Standalone public demonstration inputs. Never read research files here."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261216


def frames():
    rng = np.random.default_rng(SEED)
    dates = pd.date_range("2013-01-01", "2015-07-31")
    t = np.arange(len(dates))
    weekday = dates.dayofweek.to_numpy()
    holiday = np.select(
        [
            (dates.month == 1) & (dates.day == 1),
            (dates.month == 12) & (dates.day == 25),
            (dates.month == 5) & (dates.day == 1),
        ],
        ["a", "b", "c"],
        default="0",
    )
    meta = []
    rows = []
    for i in range(20):
        store = 9001 + i
        kind = "abcd"[i // 5]
        meta.append([store, kind, "abc"[i % 3], int(rng.integers(20, 4200))])
        promo = ((t // 7 + i) % 4 == 1) & (weekday < 5)
        opened = ((weekday != 6) | (kind == "b")) & (holiday == "0")
        seasonal = 1 + 0.08 * np.sin(2 * np.pi * (t + i) / 365.25) + 0.00014 * t
        weekly = np.take([1.17, 1, 0.92, 1.02, 1.08, 1.22, 0.78], weekday)
        amount = (
            (3400 + 300 * i) * seasonal * weekly * (1 + 0.32 * promo) * rng.lognormal(0, 0.095, len(t))
        )
        rows.append(
            pd.DataFrame(
                {
                    "Store": store,
                    "Date": dates.strftime("%Y-%m-%d"),
                    "Sales": np.rint(opened * amount).astype(int),
                    "Open": opened.astype(int),
                    "Promo": (opened & promo).astype(int),
                    "SchoolHoliday": dates.month.isin([7, 8]).astype(int),
                    "StateHoliday": holiday,
                }
            )
        )
    return {
        "train.csv": pd.concat(rows, ignore_index=True),
        "store.csv": pd.DataFrame(
            meta, columns=["Store", "StoreType", "Assortment", "CompetitionDistance"]
        ),
    }


def fixture():
    return {name: df.to_csv(index=False, lineterminator="\n").encode() for name, df in frames().items()}


def hashes():
    return {k: hashlib.sha256(b).hexdigest() for k, b in fixture().items()}


def generate(folder):
    folder = Path(folder)
    folder.mkdir(exist_ok=True, parents=True)
    for name, content in fixture().items():
        dest = folder / name
        if dest.exists() and dest.read_bytes() != content:
            raise ValueError("Refusing to replace non-demo input")
        dest.write_bytes(content)
    (folder / "synthetic.json").write_text(json.dumps({"seed": SEED, "sha256": hashes()}))


if __name__ == "__main__":
    from .paths import ROOT

    generate(ROOT / ".cache/demo-source")
