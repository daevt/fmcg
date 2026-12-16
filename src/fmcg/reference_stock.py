"""Reference ledger for studying the difference between sales and latent demand."""

from collections import deque

import numpy as np
import pandas as pd

KEY = ["store", "category", "date"]
SERIES = KEY[:2]
STOCK_FIELDS = [
    "stock_on_hand",
    "received_units",
    "expired_units",
    "order_units",
    "sales_units",
    "lost_units",
    "closing_stock",
    "stock_status",
]


def _ledger(group, review, coverage):
    initial = int(group.initial_stock_units.iloc[0])
    shelf = int(group.shelf_life_days.iloc[0])
    lead = int(group.lead_time_days.iloc[0])
    if min(shelf, lead, review) <= 0:
        raise ValueError("Shelf life, lead time and review interval must be positive")
    # All lots of a series have the same shelf life. Arrival order equals expiry order.
    lots = deque([(shelf, initial)]) if initial else deque()
    deliveries = deque()
    recent = deque(maxlen=14)
    day_zero = group.date.iloc[0]
    on_hand = initial
    rows = []
    for date, opened, demand in zip(group.date, group.open, group.demand_units):
        day = (date - day_zero).days
        arrived = expired = order = 0
        while deliveries and deliveries[0][0] <= day:
            due, qty = deliveries.popleft()
            lots.append((due + shelf, qty))
            arrived += qty
        while lots and lots[0][0] <= day:
            expired += lots.popleft()[1]
        on_hand += arrived - expired
        available = on_hand
        requested = int(demand) if opened else 0
        sold = min(available, requested)
        unfilled = requested - sold
        remaining = sold
        while remaining:
            expiry, qty = lots.popleft()
            used = min(qty, remaining)
            remaining -= used
            if qty > used:
                lots.appendleft((expiry, qty - used))
        on_hand -= sold
        recent.append(requested)
        if day % review == 0:
            # Review after close. Count only pending receipts arriving within protection.
            target = round(coverage * sum(recent) / len(recent) * (review + lead))
            pending = sum(q for arrival, q in deliveries if arrival <= day + review + lead)
            order = max(0, target - on_hand - pending)
            if order:
                deliveries.append((day + lead, order))
        status = "closed" if not opened else "stockout" if unfilled else "open_available"
        rows.append((available, arrived, expired, order, sold, unfilled, on_hand, status))
    return pd.DataFrame(rows, columns=STOCK_FIELDS, index=group.index)


def check_balance(panel):
    previous = panel.groupby(SERIES, sort=False).closing_stock.shift().fillna(panel.initial_stock_units)
    expected = previous + panel.received_units - panel.expired_units
    if not np.array_equal(panel.stock_on_hand, expected):
        raise ValueError("Opening inventory does not balance")
    if not panel.closing_stock.eq(panel.stock_on_hand - panel.sales_units).all():
        raise ValueError("Closing inventory does not balance")
    if not (panel.sales_units + panel.lost_units).eq(panel.demand_units).all():
        raise ValueError("Demand must equal fulfilled units plus unmet units")
    if panel[STOCK_FIELDS[:-1]].lt(0).any().any():
        raise ValueError("Negative inventory flow")


def attach_stock(panel, settings):
    """Replay a fixed reference policy from scratch on each ordered series."""
    result = panel.drop(columns=STOCK_FIELDS, errors="ignore").sort_values(KEY).reset_index(drop=True)
    ledgers = [
        _ledger(group, settings["review_days"], settings["reference_coverage"])
        for _, group in result.groupby(SERIES, sort=False)
    ]
    result = result.join(pd.concat(ledgers))
    check_balance(result)
    return result
