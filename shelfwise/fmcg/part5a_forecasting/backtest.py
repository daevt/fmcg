"""Walk-forward backtest (rolling origin).

Every Friday each model issues a 14-day forecast with the data available that evening.
Parameters are re-estimated every 4 weeks. All later steps (model choice, safety stock,
final test, monitoring) read the single table produced here.
"""

import numpy as np
import pandas as pd

REFIT_EVERY = 4  # weeks
COLUMNS = ["origin", "store", "category", "horizon", "date", "open", "promo", "demand", "demand_source"]


def issue_forecast(model, data, origin) -> pd.DataFrame:
    """One forecast block. Closed days are planned, so their forecast is zero."""
    block = data.block(origin)
    values = np.maximum(model.predict(data, origin), 0)
    return block[COLUMNS].assign(model=model.name, forecast=np.where(block.open == 1, values, 0.0))


def walk_forward(model, data, origins) -> pd.DataFrame:
    """Refit on schedule, forecast every week, never look past the origin."""
    issued = []
    for step, origin in enumerate(origins):
        if step % REFIT_EVERY == 0:
            model.fit(data, origin)
        issued.append(issue_forecast(model, data, origin))
    return pd.concat(issued, ignore_index=True)
