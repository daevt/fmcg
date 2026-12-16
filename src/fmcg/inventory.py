"""Weekly order-up-to policy and first-expiry-first-out stock accounting."""

import hashlib
import itertools
import json
from collections import deque
from copy import deepcopy
from dataclasses import dataclass, field
from math import ceil, floor, isfinite

import pandas as pd
import yaml

from .paths import CFG, CONFIG, OUT

REVIEW = CONFIG["review"]
KEY = ["store", "category"]
BY = ["phase", "scenario", "model", "multiplier"]


def reorder(forecast, lead, stock, inbound, buffer, shelf_life, committed=0, pack=1, capacity=None):
    """Order at close, allowing lead full sales days before the new lot arrives."""
    period = lead + REVIEW
    if lead < 1 or shelf_life < 1 or pack < 1 or len(forecast) < period:
        raise ValueError("Invalid order terms or incomplete protection period")
    if min(stock, inbound, buffer, committed) < 0 or any(x < 0 or not isfinite(x) for x in forecast):
        raise ValueError("Expected nonnegative stock and forecasts")
    expected = sum(forecast[:period])
    position = stock + inbound - committed
    quantity = max(0, ceil((expected + buffer - position) / pack) * pack)
    proposed = quantity
    # Preserve the short-life constraint in the +1 day supplier stress.
    # A single uncovered day uses its weekday from the forecast week before.
    if shelf_life <= 14:
        last = lead + shelf_life
        usable_path = list(forecast)
        while len(usable_path) < last:
            usable_path.append(usable_path[-7])
        carry = max(0, position - sum(forecast[:lead]))
        usable = sum(usable_path[lead:last])
        quantity = min(quantity, max(0, floor((usable - carry) / pack) * pack))
    shelf_limit = quantity < proposed
    space_limit = False
    if capacity is not None:
        limit = max(0, floor((capacity - stock - inbound) / pack) * pack)
        space_limit = limit < quantity
        quantity = min(quantity, limit)
    return {
        "protection_days": period,
        "expected_demand": round(expected, 2),
        "inventory_position": position,
        "safety_stock": round(buffer, 2),
        "quantity": quantity,
        "limited_by_shelf": shelf_limit,
        "limited_by_capacity": space_limit,
    }


@dataclass
class Book:
    shelf: int
    lots: deque = field(default_factory=deque)
    orders: dict = field(default_factory=dict)

    @property
    def stock(self):
        return sum(q for _, q in self.lots)

    def receive(self, day):
        expired = 0
        while self.lots and self.lots[0][0] <= day:
            expired += self.lots.popleft()[1]
        received = self.orders.pop(day, 0)
        if received:
            self.lots.append((day + self.shelf, received))
        return received, expired

    def sell(self, demand):
        need = demand
        while need and self.lots:
            expiry, qty = self.lots.popleft()
            if qty > need:
                self.lots.appendleft((expiry, qty - need))
            need = max(0, need - qty)
        return demand - need, need


def warm_start(history, weeks):
    """Start all arms with identical outstanding orders and age of each lot."""
    span = weeks * REVIEW
    if len(history) < span + REVIEW:
        raise ValueError("Insufficient initialization history")
    history = history.iloc[-span - REVIEW :]
    lead = int(history.lead_time_days.iloc[0])
    book = Book(int(history.shelf_life_days.iloc[0]))
    book.lots.append((-span + book.shelf, int(history.initial_stock_units.iloc[0])))
    demand = history.demand_units.astype(int).tolist()
    for i in range(REVIEW, len(demand)):
        day = i - len(demand)
        book.receive(day)
        if day % REVIEW == 0:
            path = demand[i - REVIEW : i] * 2
            order = reorder(path, lead, book.stock, sum(book.orders.values()), 0, book.shelf)
            book.orders[day + lead] = order["quantity"]
        book.sell(demand[i])
    return book


def replay(state, days, lead, forecasts, multiplier, buffer, price, holding):
    """All dates are sales days on a contiguous calendar, including closures."""
    book = deepcopy(state)
    if len(days) % REVIEW or any((b.date - a.date).days != 1 for a, b in itertools.pairwise(days)):
        raise ValueError("A simulation needs complete calendar weeks")
    rows = []
    for t, row in enumerate(days):
        opening = book.stock
        receipt, waste = book.receive(t)
        order = 0
        if t % REVIEW == 0:
            origin = row.date - pd.Timedelta(days=1)
            path = forecasts[origin]
            pending = sum(q for due, q in book.orders.items() if due < t + lead + REVIEW)
            decision = reorder(path, lead, book.stock, pending, buffer * multiplier, book.shelf)
            order = decision["quantity"]
            if order:
                book.orders[t + lead] = book.orders.get(t + lead, 0) + order
        sold, lost = book.sell(int(row.demand_units))
        closing = book.stock
        if closing != opening + receipt - waste - sold or sold + lost != row.demand_units or closing < 0:
            raise ArithmeticError("Broken daily balance")
        rows.append(
            (
                row.date,
                origin,
                t // REVIEW,
                row.target_observed,
                row.open,
                lead,
                opening,
                receipt,
                waste,
                order,
                sold,
                lost,
                closing,
                row.demand_units,
                path[t % REVIEW],
                buffer * multiplier,
                holding * closing,
                waste * row.unit_price,
                price * lost,
            )
        )
    return rows


COLUMNS = [
    "date",
    "origin",
    "cycle",
    "observed",
    "open",
    "lead",
    "opening",
    "received",
    "expired",
    "ordered",
    "sold",
    "lost",
    "closing",
    "demand",
    "prediction",
    "buffer",
    "holding_cost",
    "expiry_cost",
    "shortage_cost",
]


def simulate():
    opts = yaml.safe_load((CFG / "inventory.yaml").read_text())
    info = json.loads((OUT / "model_manifest.json").read_text())
    models = (info["champion"], info["baseline"])
    if len(set(models)) != 2:
        raise ValueError("Two distinct comparison models required")
    data = pd.read_parquet(OUT / "cleaned_panel.parquet").sort_values(KEY + ["date"])
    weekly = pd.read_parquet(OUT / "weekly_forecasts.parquet").sort_values("horizon")
    buffers = (
        pd.read_csv(OUT / "safety_stock.csv")
        .set_index(["model", "category", "protection_days"])
        .buffer_units.to_dict()
    )
    paths = {
        k: g.groupby("origin").prediction.agg(list).to_dict() for k, g in weekly.groupby(["model", *KEY])
    }
    phases = {"selection": ("calibration_end", "policy_end"), "test": ("policy_end", "test_end")}
    blocks = []
    for phase, (begin, end) in phases.items():
        for (store, category), history in data.groupby(KEY):
            first = pd.Timestamp(CONFIG[begin])
            state = warm_start(history[history.date <= first], opts["warmup_weeks"])
            fingerprint = hashlib.sha256(repr(state).encode()).hexdigest()[:12]
            days = list(
                history[
                    (history.date > first) & (history.date <= pd.Timestamp(CONFIG[end]))
                ].itertuples()
            )
            if len(days) != (pd.Timestamp(CONFIG[end]) - first).days:
                raise ValueError("Missing policy dates")
            for model in models:
                for scenario, settings in opts["scenarios"].items():
                    if scenario == "express" and category != "short_life":
                        continue
                    lead = max(1, min(7, int(days[0].lead_time_days) + settings["delay"]))
                    for k in opts["multipliers"]:
                        output = replay(
                            state,
                            days,
                            lead,
                            paths[model, store, category],
                            k,
                            buffers[model, category, lead + REVIEW],
                            settings["penalty"],
                            opts["holding"],
                        )
                        block = pd.DataFrame(output, columns=COLUMNS)
                        block["eligible"] = block.groupby("cycle")["observed"].transform("all")
                        blocks.append(
                            block.assign(
                                store=store,
                                category=category,
                                model=model,
                                scenario=scenario,
                                multiplier=k,
                                phase=phase,
                                initial_state=fingerprint,
                            )
                        )
            # Swap only the forecast to isolate the effect of buffer calibration.
            lead = int(days[0].lead_time_days)
            output = replay(
                state,
                days,
                lead,
                paths[models[1], store, category],
                1,
                buffers[models[0], category, lead + REVIEW],
                opts["scenarios"]["base"]["penalty"],
                opts["holding"],
            )
            block = pd.DataFrame(output, columns=COLUMNS)
            block["eligible"] = block.groupby("cycle")["observed"].transform("all")
            blocks.append(
                block.assign(
                    store=store,
                    category=category,
                    model=models[1],
                    scenario="control",
                    multiplier=1,
                    phase=phase,
                    initial_state=fingerprint,
                )
            )
    all_rows = pd.concat(blocks, ignore_index=True)
    if all_rows.groupby(["phase", *KEY]).initial_state.nunique().max() != 1:
        raise AssertionError("Mismatched opening ledgers")
    all_rows.to_parquet(OUT / "inventory_ledger.parquet", index=False)
    return all_rows
