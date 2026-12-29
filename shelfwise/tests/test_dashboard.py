"""Opens the dashboard pages without a browser. Skipped before the first pipeline run."""

import pytest
from streamlit.testing.v1 import AppTest

from fmcg.common.settings import ROOT
from fmcg.part6_deployment.service import BUNDLE, STATUSES, PlanningService, stock_status

pytestmark = pytest.mark.skipif(not (BUNDLE / "history.parquet").exists(), reason="run the pipeline first")

PLANNING_PAGE = """
from fmcg.part6_deployment.service import PlanningService
from fmcg.part6_deployment.ui import planning
service = PlanningService()
origin = service.origins[-1]
planning.{page}(service, service.stock_outlook(origin), None, origin)
"""
QUALITY_PAGE = "from fmcg.part6_deployment.ui import quality; quality.{page}()"


def open_page(source, page):
    app = AppTest.from_string(source.format(page=page), default_timeout=60).run()
    assert not app.exception
    return app


def test_overview_works_on_every_order_date():
    app = AppTest.from_file(str(ROOT / "fmcg/part6_deployment/dashboard.py"), default_timeout=60).run()
    for position in range(len(PlanningService().origins)):
        app.selectbox(key="order_date").select_index(position).run()
        assert not app.exception


def test_order_follows_the_stock():
    app = open_page(PLANNING_PAGE, "forecast_and_order")
    before = app.markdown[-1].value
    app.number_input[0].set_value(5000).run()
    app.toggle[0].set_value(True).run()
    assert not app.exception
    assert app.markdown[-1].value != before


def test_other_pages_open():
    open_page(PLANNING_PAGE, "order_plan")
    open_page(QUALITY_PAGE, "performance")
    open_page(QUALITY_PAGE, "monitoring")


def test_stock_status_orders_by_urgency():
    assert stock_status(stock=0, days_covered=0, lead_time=2) == STATUSES[0]
    assert stock_status(stock=50, days_covered=1, lead_time=2) == STATUSES[1]
    assert stock_status(stock=50, days_covered=2, lead_time=2) == STATUSES[2]
    assert stock_status(stock=50, days_covered=9, lead_time=2) == STATUSES[3]


def test_only_urgent_series_have_units_at_risk():
    outlook = PlanningService().stock_outlook()
    urgent = outlook.status.isin(STATUSES[:2])
    assert (outlook.units_at_risk[urgent] > 0).all() and (outlook.units_at_risk[~urgent] == 0).all()
