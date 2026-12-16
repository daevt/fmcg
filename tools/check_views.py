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
    if view == "What-if Simulator":
        app.radio[0].set_value("Order simulation").run()
        assert not app.exception and not app.warning and app.metric[0].value == app.metric[1].value
        print("Single order, unchanged assumptions", app.metric[1].value)
    if view == "Financial Analysis":
        previous = app.metric[0].value
        app.number_input(key="fininvestment").set_value(250.0).run()
        assert not app.exception and app.metric[0].value == previous
