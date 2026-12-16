import pandas as pd
import pytest

from fmcg.collection import collect
from fmcg.demo_source import generate, hashes
from fmcg.inventory import Book, replay
from fmcg.replay_data import available


def test_demo_provenance(tmp_path):
    raw = tmp_path / "independent"
    generate(raw)
    first = hashes()
    generate(raw)
    assert hashes() == first
    data = collect(raw, tmp_path / "demo")
    assert set(data.store) == set(range(9001, 9021))
    assert not data.duplicated(["store", "date"]).any()
    with (raw / "train.csv").open("a") as stream:
        stream.write("\n")
    with pytest.raises(ValueError, match="match generator"):
        collect(raw, tmp_path / "tampered")


def test_arrival_boundaries():
    day = pd.Timestamp("2015-06-15")
    t = pd.DataFrame(
        {
            "target_observed": [True, True, False],
            "date": [day] * 3,
            "available_at": [day, day + pd.Timedelta(days=1), day],
        }
    )
    assert len(available(t, day)) == 1
    assert available(t, day, 2).empty
    assert len(available(t, day + pd.Timedelta(days=2), 2)) == 1


def test_early_truck_keeps_original_receipts():
    days = pd.DataFrame(
        {
            "date": pd.date_range("2015-01-02", periods=7),
            "demand_units": 3,
            "open": 1,
            "target_observed": True,
            "unit_price": 2,
        }
    )
    state = Book(10, orders={3: 7})
    for lead in (1, 2):
        log = replay(
            state, list(days.itertuples()), lead, {pd.Timestamp("2015-01-01"): [5] * 14}, 1, 20, 2, 0.02
        )
        assert log[3][7] == 7 and log[lead][7] > 0 and state.orders == {3: 7}
        assert all(r[12] == r[6] + r[7] - r[8] - r[10] and r[10] + r[11] == r[13] for r in log)
