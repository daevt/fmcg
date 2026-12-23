# Using the eight planning views

Visit the [public synthetic demo](https://fmcg-planning-demo.onrender.com/) or launch a local instance.

Run `uv run python tools/demo.py --bundle` from the checkout root for the local research archive or `uv run python tools/demo.py --demo` for the independent synthetic archive. See [packaging](deployment.md) first. Open [Streamlit](http://127.0.0.1:8501) and verify the banner against [API health](http://127.0.0.1:8000/api/health).

| Banner | Source | Use |
|---|---|---|
| Historical simulation | The research scenario derives simulated product volumes from store turnover. | Reproduce the report with the local archive. |
| Synthetic Demo Data | An independent generator creates stores 9001–9020 and their operating histories. | Demonstrate the workflow using the isolated export. |

## From a shortage to a decision

Store and group selections carry across compatible views in this session. Forecasting and order simulation share a planning date. Performance and monitoring share a horizon. When a view needs a single series, check which store and group it displays after using an all-store filter.

1. **Executive Overview** — Read the store policy’s cycle service against 95%. This measures weekly cycles without a shortage. Demand filled weights every unit. Compare the 1× reference, product group and store policies on the same eight weeks. Headline costs cover holding, shortages and expiry. With all groups selected, check the setup break-even per changed store and the pilot shortlist from the first 16 weeks. Pick a store and group from Shortage hotspots.
2. **Demand Analysis** — Select that store and product group. Compare weekly demand and sales limited by stock. The stockout rate uses open days. Imputed labels are excluded. Promotion comparisons describe observed patterns and do not establish causality.
   Open **Seasonality & quality** for weekly STL components and autocorrelation on the longest complete development segment. The cleaning audit always covers the full release. In **Shortage analysis**, separate losses before the earliest receipt from later losses. Compare regular and earlier delivery at the same stores, forecast model and reserve multipliers. Order sizes adjust to each lead time.
3. **Model Performance** — Filter by store, product group and horizon. The scorecard, horizon plot and histogram count individual forecast issues. The timeline averages repeated predictions per series and date before adding series. The permutation chart describes the full LightGBM sample.
4. **Demand Forecasting** — Select a planning date. Expand Stock and ordering constraints and change case size, stock or capacity. Blank stock and inbound use the historical simulation. Zero explicitly clears a balance. Compare Standard (1×) and Optimized (locked store rule) side by side. Custom changes the reserve and new shipment delay. Budget plan appears after solving a plan in this session. Switch Days shown between 1 and 14. The order still protects lead time plus seven days. Daily prediction bounds and the cumulative safety buffer serve different purposes.
   Expand **Weekly order list** and click **Prepare weekly orders**. Review the 40 rows, then download the CSV. Manual inventory, case size and capacity apply only to the selected series. Custom uses Standard elsewhere. Optimized and Budget plan apply their rules across the network. Prepare again after changing the inputs. No order is sent.
5. **Inventory Optimization** — Open Budget planner to specify setup budget, setup fee, early delivery charge, store count, network service and expiry limits. Optimize plan uses the first 16 weeks to estimate eight-week net savings and displays outcomes on the next eight. A warning identifies an unattainable service target or infeasible hard limits. In Policy comparison, read the store-specific policy table for the base test. Under Common group rule compare Standard, Slower delivery and Costlier shortages. Period and Scenario change the group charts. Both store tables stay on the standard eight-week test. The rules were chosen in the earlier 16 weeks.
6. **Financial Analysis** — Compare By store and By product group. Adjust the shortage, holding, write-off, express and setup charges. Setup is charged once per changed store. Gross savings include recurring fees. Net savings deduct setup. ROI is unavailable when setup spending is zero. Download comparison exports the filtered store table. The original pilot shortlist remains fixed when fees change.
7. **What-if Simulator** — Policy simulation reprices an eight-week replay for one store and group. Try delivery one day earlier for short-life goods or one day later for either group. Order simulation uses one planning date and the frozen model. Change the safety stock multiplier and new shipment lead time while keeping current inventory and existing deliveries fixed. The trial order changes without submitting a purchase.
8. **Model Monitoring** — Use Upload CSV to compare a session’s sales with the issued ledger or choose Historical replay. Choose the forecast horizon and compare Recorded, Late labels and Demand shock at the same cutoff. Each selection opens on the final date. Reset returns to the first eligible target. Play advances one calendar day every two seconds. Pause, Next day or Actuals available through lets you inspect a specific release. Review unmatched labels, rolling errors, alert episodes and category-level drift. The challenger comparison becomes available after its evaluation window closes. A review requires a human decision.

## Running checks

Use `uv run python tools/demo.py --check --bundle` for research or `uv run python tools/demo.py --check --demo` for the synthetic package. Stop the previous server first or supply different ports, for example `--api 18049 --ui 18549`. These checks exercise HTTP and all eight views using Streamlit AppTest. An external deployment also needs a browser check through its own URL.

To start only the UI, run `uv run python -m streamlit run dashboard/app.py` after starting [FastAPI](api.md). Set `FMCG_API_URL` in the Streamlit process to override `http://127.0.0.1:8000/api`. The browser communicates with Streamlit and the Streamlit server calls the API.

See the [five-minute script](DEMO.md) and [monitoring response guide](monitoring.md).
