"""Run all screens against a real loopback API without requiring browser automation."""

from pathlib import Path

import pandas as pd
from streamlit.testing.v1 import AppTest

from dashboard.display import get

app = AppTest.from_file(
    str(Path(__file__).resolve().parents[1] / "dashboard/app.py"), default_timeout=60
).run()
for view in [
    "Executive Overview",
    "Demand Analysis",
    "Model Performance",
    "Demand Forecasting",
    "Inventory Optimization",
    "Financial Analysis",
    "What-if Simulator",
    "Model Monitoring",
]:
    app.segmented_control(key="navigation").set_value(view).run()
    assert not app.exception and not app.warning and app.metric, (view, app.exception, app.warning)
    print(view, app.metric[0].label, app.metric[0].value)
    if view == "Demand Analysis":
        app.radio(key="demand_view").set_value("Seasonality & quality").run()
        assert not app.exception and len(app.get("plotly_chart")) >= 2
    if view == "Model Performance":
        app.selectbox(key="accuracy_horizon").set_value(7).run()
        assert not app.exception and len(app.dataframe[0].value) == 3
    if view == "Demand Forecasting":
        for policy in ("Optimized", "Custom"):
            app.radio(key="order_policy").set_value(policy).run()
            assert not app.exception and not app.warning and app.metric
        app.number_input(key="order_lead").set_value(2).run()
        assert not app.exception and not app.warning
    if view == "Inventory Optimization":
        app.radio(key="inventory_view").set_value("Budget planner").run()
        next(button for button in app.button if button.label == "Optimize plan").click().run()
        assert not app.exception and len(app.session_state["budget_plan"]["rules"]) == 40
        app.segmented_control(key="navigation").set_value("Demand Forecasting").run()
        app.radio(key="order_policy").set_value("Budget plan").run()
        assert not app.exception and not app.warning and app.metric
        print("Budget plan applied", app.metric[0].value)
    if view == "What-if Simulator":
        app.radio[0].set_value("Order simulation").run()
        assert not app.exception and not app.warning and app.metric[0].value == app.metric[1].value
        print("Single order, unchanged assumptions", app.metric[1].value)
    if view == "Model Monitoring":
        app.radio(key="monitor_source").set_value("Upload CSV").run()
        first = get("catalog")[0]
        response = get("monitoring", store=first["store"], category=first["category"], horizon=1)
        sample = pd.DataFrame(response["daily"])[["store", "category", "date", "sales_units"]].head(14)
        sample["sales_units"] = 100000
        app.file_uploader[0].set_value(("sales.csv", sample.to_csv(index=False).encode(), "text/csv"))
        next(button for button in app.button if button.label == "Import sales").click().run()
        assert not app.exception and not app.error and app.session_state["sales_import"]["rows"] == 14
        assert app.metric[0].value != "—" and "Manual review required" in str(
            [c.value for c in app.caption]
        )
        print("Uploaded sales triggered review", app.metric[0].value)
    if view == "Financial Analysis":
        previous = app.metric[0].value
        app.number_input(key="fininvestment").set_value(250.0).run()
        assert not app.exception and app.metric[0].value == previous
