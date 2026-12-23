"""Run all screens against a real loopback API without requiring browser automation."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

app = AppTest.from_file(
    str(Path(__file__).resolve().parents[1] / "dashboard/app.py"), default_timeout=60
).run()
for view in [
    "Executive Overview",
    "Demand Analysis",
    "Demand Forecasting",
    "Inventory Optimization",
    "Financial Analysis",
    "What-if Simulator",
    "Model Monitoring",
]:
    app.segmented_control(key="navigation").set_value(view).run()
    assert not app.exception and not app.warning and app.metric, (view, app.exception, app.warning)
    print(view, app.metric[0].label, app.metric[0].value)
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
    if view == "Financial Analysis":
        previous = app.metric[0].value
        app.number_input(key="fininvestment").set_value(250.0).run()
        assert not app.exception and app.metric[0].value == previous
