"""Business logic behind the API and the dashboard. Both call the same functions."""

import json

import joblib
import numpy as np
import pandas as pd

from ..common.settings import CONFIG, HORIZON, REVIEW, ROOT, SERIES
from ..part5b_replenishment.safety_stock import order_quantity

BUNDLE = ROOT / "bundle"
STATUSES = ["Shelf empty", "Empty before delivery", "Lasts until delivery", "Lasts over a week"]


def stock_status(stock, days_covered, lead_time) -> str:
    """How urgent a series is, from most to least urgent."""
    if stock == 0:
        return STATUSES[0]
    if days_covered < lead_time:
        return STATUSES[1]
    return STATUSES[2] if days_covered <= REVIEW else STATUSES[3]


class PlanningService:
    def __init__(self, folder=BUNDLE):
        if not (folder / "champion.joblib").exists():
            raise FileNotFoundError("No release found. Run: python run_pipeline.py")
        self.model = joblib.load(folder / "champion.joblib")
        self.card = json.loads((folder / "model_card.json").read_text())
        self.inputs = pd.read_parquet(folder / "inputs.parquet")
        self.history = pd.read_parquet(folder / "history.parquet")
        self.info = pd.read_csv(folder / "series_info.csv").set_index(SERIES)
        self.intervals = pd.read_csv(folder / "intervals.csv", parse_dates=["origin"])
        self.safety = pd.read_csv(folder / "safety_factors.csv", parse_dates=["origin"])
        self.origins = sorted(self.inputs.origin.unique())

    def _origin(self, origin):
        chosen = pd.Timestamp(origin) if origin else self.origins[-1]
        if chosen not in self.origins:
            days = ", ".join(str(pd.Timestamp(d).date()) for d in self.origins)
            raise ValueError(f"Forecasts can be issued on: {days}")
        return chosen

    def forecast(self, store, category, days=HORIZON, origin=None) -> pd.DataFrame:
        """Daily forecast with a 90% interval, computed on request."""
        origin = self._origin(origin)
        rows = self.inputs
        block = rows[(rows.origin == origin) & (rows.store == store) & (rows.category == category)]
        if block.empty:
            raise KeyError(f"Unknown series: store {store}, {category}")
        block = block.sort_values("horizon").reset_index(drop=True)
        units = np.maximum(self.model.predict_block(block), 0) * block.open
        bands = self.intervals[(self.intervals.origin == origin) & (self.intervals.category == category)]
        bands = bands.set_index("horizon_week")
        week = np.where(block.horizon <= 7, 1, 2)
        result = block[["date", "open", "promo"]].assign(
            forecast=units,
            lower=units * (1 + bands.q_low.loc[week].to_numpy()).clip(min=0),
            upper=units * (1 + bands.q_high.loc[week].to_numpy()),
        )
        return result.head(days)

    def reorder(self, store, category, on_hand, on_order=0, quantile=None, origin=None) -> dict:
        """Suggested order for one series, with every step of the calculation."""
        origin = self._origin(origin)
        path = self.forecast(store, category, origin=origin).forecast.tolist()
        item = self.info.loc[(store, category)]
        lead = int(item.lead_time_days)
        quantile = self.card["policy"]["buffers"][category] if quantile is None else quantile
        factor = 0.0
        if quantile:
            table = self.safety
            match = table[(table.origin == origin) & (table.category == category)
                          & (table.protection == REVIEW + lead) & np.isclose(table["quantile"], quantile)]
            if match.empty:
                raise ValueError(f"Choose a buffer from 0 or {CONFIG['safety_quantiles']}")
            factor = match.safety_factor.item()
        order = order_quantity(path, lead, int(item.shelf_life_days), factor, on_hand, on_order)
        return {"store": store, "category": category, "order_date": str(origin.date()),
                "lead_time_days": lead, "buffer_quantile": quantile, "safety_factor": round(factor, 4),
                **{k: round(v, 1) if isinstance(v, float) else v for k, v in order.items()}}

    def weekly_plan(self, origin=None) -> pd.DataFrame:
        """Suggested orders for every series, using the stock reported at the order date."""
        origin = self._origin(origin)
        columns = ["closing_stock", "on_order"]
        stock = self.history[self.history.date == origin].set_index(SERIES)[columns].fillna(0).astype(int)
        orders = []
        for store, category in self.info.index:
            on_hand, on_order = stock.loc[(store, category)]
            orders.append({"on_hand": on_hand, "on_order": on_order,
                           **self.reorder(store, category, on_hand, on_order, origin=origin)})
        return pd.DataFrame(orders)

    def stock_outlook(self, origin=None) -> pd.DataFrame:
        """The weekly plan plus the answer to: does today's stock last until the delivery?

        An order placed on Friday can be sold from day lead_time + 1. Units already on order arrive
        the next morning, because every lead time is at most one week. Expiry is ignored.
        """
        origin = self._origin(origin)
        plan = self.weekly_plan(origin)
        rows = []
        for item in plan.itertuples():
            demand = self.forecast(item.store, item.category, origin=origin).forecast.cumsum().to_numpy()
            stock = item.on_hand + item.on_order
            days_covered = int((demand <= stock).sum())
            before_delivery = demand[item.lead_time_days - 1]
            rows.append({"days_covered": days_covered, "expected_demand_14": demand[-1],
                         "units_at_risk": max(0.0, before_delivery - stock),
                         "status": stock_status(stock, days_covered, item.lead_time_days)})
        return pd.concat([plan, pd.DataFrame(rows)], axis=1)
