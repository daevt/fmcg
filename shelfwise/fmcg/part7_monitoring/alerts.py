"""Turn metrics into one status and one action per day.

    Input alert         PSI of the planning feed >= 0.25
    Performance alert   WAPE ratio > 1.25, or |bias| > 10%, or coverage < 80%,
                        on 3 consecutive days

The order matters: a broken input also damages accuracy, and retraining on broken data
would make things worse. So the data feed is always checked first.
"""

import numpy as np
import pandas as pd

from ..common.settings import CONFIG

LIMITS = CONFIG["monitoring"]
ACTIONS = {
    "data": "Fix the data feed, then reissue forecasts",
    "model": "Train a challenger and compare",
    "watch": "Watch: distribution is moving, accuracy is fine",
    "ok": "No action",
}


def add_alerts(signals: pd.DataFrame) -> pd.DataFrame:
    signals = signals.sort_values("date").reset_index(drop=True)
    breach = (
        (signals.wape_ratio > LIMITS["wape_ratio_limit"])
        | (signals.bias.abs() > LIMITS["bias_limit"])
        | (signals.coverage < LIMITS["coverage_floor"])
    )
    days = LIMITS["consecutive_days"]
    performance = breach.rolling(days, min_periods=days).sum().eq(days)
    broken_input = signals.psi_input >= LIMITS["psi_alert"]
    moving = signals[["psi_input", "psi_forecast", "psi_demand"]].max(axis=1) >= LIMITS["psi_alert"]
    signals["status"] = np.select([broken_input, performance, moving], ["data", "model", "watch"], "ok")
    signals["action"] = signals.status.map(ACTIONS)
    return signals
