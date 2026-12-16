# Planner walkthrough

Open the API first. From the repository root run `uv run python -m streamlit run dashboard/app.py`. Set `FMCG_API_URL` to change the default backend at `http://127.0.0.1:8000/api`. Only the Streamlit process makes API calls.

1. **Executive Overview.** Check the selected policy against 95% cycle service. Identify the store and product group with the largest shortage. Read the cost breakdown before discussing savings.
2. **Demand Analysis.** Filter to the selected store and product group. Compare demand with realized sales, flag open-day stockouts and examine the weekday profile on promotion days.
3. **Demand Forecasting.** Choose a planning date, open the stock constraints and compare the 14-day recommendation with the one-day view. Raise on-hand units, change the case size and compare with the same POST body in the API documentation.
4. **Inventory Optimization.** Check cost and service at the chosen multiplier. Try longer delivery and higher shortage costs. Selections stay fixed. The store action table always describes the base test.
5. **Model Monitoring.** Compare normal and stress replays for the same series and horizon. Move the cutoff to see when there is enough evidence to trigger a review. This view requires the monitoring stage.

The operational chart uses historical dates. Every purchase recommendation is a simulation. No order is submitted.
