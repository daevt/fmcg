"""Day-by-day stock simulation for one product category in one store.

Order of events every day
    1. morning   deliveries arrive, expired lots are thrown away
    2. day       customers buy, oldest lot first (FEFO); unmet demand is lost
    3. evening   on a review day (Friday) the ordering rule places an order

An order placed at the close of day t can be sold from day t + lead_time + 1.
The next chance to order is one week later, so every order must cover the
"protection period" of review_days + lead_time days.
"""

from collections import deque

import pandas as pd

from .settings import REVIEW

REVIEW_WEEKDAY = 4  # Friday


def protection_days(lead_time: int) -> int:
    return REVIEW + lead_time


def simulate_stock(dates, demand, opening_stock, lead_time, shelf_life, order_rule):
    """Replay demand against stock.

    order_rule(day_index, on_hand, on_order, sold_history) returns the units to order.
    It sees units SOLD, never the lost demand, exactly like a real store system.
    """
    lots = deque([[shelf_life, opening_stock]])  # [day it expires, units left]
    pipeline = {}                                # arrival day -> units
    sold_history = []
    records = []
    for day, (date, wanted) in enumerate(zip(dates, demand)):
        # 1. morning
        received = pipeline.pop(day, 0)
        if received:
            lots.append([day + shelf_life, received])
        expired = 0
        while lots and lots[0][0] <= day:
            expired += lots.popleft()[1]
        available = sum(units for _, units in lots)

        # 2. day
        sold = min(int(wanted), available)
        to_take = sold
        while to_take:
            taken = min(lots[0][1], to_take)
            lots[0][1] -= taken
            to_take -= taken
            if lots[0][1] == 0:
                lots.popleft()
        closing = available - sold
        sold_history.append(sold)

        # 3. evening
        ordered, on_order = 0, sum(pipeline.values())
        if date.dayofweek == REVIEW_WEEKDAY:
            ordered = int(order_rule(day, closing, on_order, sold_history))
            if ordered:
                pipeline[day + lead_time + 1] = ordered

        records.append((date, received, expired, available, sold, int(wanted) - sold, closing,
                        on_order, ordered))
    columns = ["date", "received", "expired", "stock_available", "units_sold", "units_lost",
               "closing_stock", "on_order", "ordered"]
    return pd.DataFrame(records, columns=columns)
