"""How much extra stock protects against forecast error?

An order must last for the protection period: review (7 days) + lead time.
What matters is therefore the error of the TOTAL demand over that period.

    relative error = (actual total - forecast total) / forecast total
    safety factor  = q-quantile of recent relative errors, never below 0
    order-up-to    = forecast total * (1 + safety factor)

Example: q = 0.95 and a factor of 0.12 mean that in 95 of 100 recent cases demand
exceeded the forecast by at most 12%.
"""

import pandas as pd

from ..common.settings import CONFIG, HORIZON, REVIEW, SERIES


def cumulative_errors(forecasts: pd.DataFrame) -> pd.DataFrame:
    """Forecast and actual totals of ONE model for protection periods of 8 to 14 days."""
    rows = forecasts.sort_values(["origin", *SERIES, "horizon"])
    keys = ["origin", *SERIES]
    totals = rows[[*keys, "horizon"]].copy()
    totals["forecast_total"] = rows.groupby(keys).forecast.cumsum()
    totals["actual_total"] = rows.groupby(keys).demand.cumsum()
    totals = totals[totals.horizon > REVIEW].rename(columns={"horizon": "protection"})
    totals["relative_error"] = totals.actual_total / totals.forecast_total - 1
    return totals


def safety_factors(totals: pd.DataFrame, origins, weeks=CONFIG["calibration_weeks"]) -> pd.DataFrame:
    """One factor per origin, category, protection period and service quantile."""
    parts = []
    for origin in origins:
        finished = totals.origin + pd.to_timedelta(totals.protection, unit="D") <= origin
        recent = totals.origin >= origin - pd.Timedelta(weeks=weeks)
        factor = (
            totals[finished & recent].groupby(["category", "protection"]).relative_error
            .quantile(CONFIG["safety_quantiles"]).clip(lower=0)
        )
        parts.append(factor.rename("safety_factor").rename_axis(
            ["category", "protection", "quantile"]).reset_index().assign(origin=origin))
    return pd.concat(parts, ignore_index=True)


def order_quantity(daily_forecast, lead_time, shelf_life, safety_factor, on_hand, on_order) -> dict:
    """Order-up-to rule used by the policy simulation, the API and the dashboard."""
    protection = REVIEW + lead_time
    if len(daily_forecast) != HORIZON:
        raise ValueError(f"Expected a {HORIZON}-day forecast")
    expected = float(sum(daily_forecast[:protection]))
    safety_stock = expected * safety_factor
    needed = expected + safety_stock - on_hand - on_order
    # Never order more than can be sold between arrival and expiry.
    sellable = float(sum(daily_forecast[lead_time:lead_time + shelf_life]))
    quantity = max(0, round(needed))
    if shelf_life <= HORIZON:
        quantity = min(quantity, round(sellable))
    return {"protection_days": protection, "expected_demand": expected, "safety_stock": safety_stock,
            "order_up_to": expected + safety_stock, "order_quantity": quantity}
