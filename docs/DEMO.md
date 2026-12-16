# Five-minute demonstration

Start the local application with `uv run python tools/demo.py`. Open [Streamlit](http://127.0.0.1:8501) and [Swagger](http://127.0.0.1:8000/api/docs). The selected store and service rates below refer to the accompanying release.

| Time | Presenter | What to show |
|---|---|---|
| 0:00–0:40 | TV2 · Data Analyst | Read the overview. The policy serves 306/320 cycles. Separate the 94.4% long-life result from 96.9% short-life service. |
| 0:40–1:10 | TV1 · Data Engineer | Open Demand Analysis. Show modeled demand and sales. Explain why an empty shelf can hide demand and why the two modeled groups share one source turnover. |
| 1:10–2:10 | TV3 · Modeling | Choose store 93, long-life goods and 29 May 2015. Set packs to 12. With 1,167 in stock and 1,880 inbound, show 3,192 units. Change 14 days to one day. The order remains the same. Raise on-hand units to 1,287 and show 3,072 units. |
| 2:10–3:05 | TV4 · Evaluation | Explain the daily 90% prediction band and the separate cumulative 95th-percentile reserve. In Inventory Optimization, compare 1× and 2× for short-life goods. Additional stock raised simulated cost by 9,951 while avoiding 5,934 missed units. |
| 3:05–4:30 | TV5 · MLOps Lead | Send the request below in Swagger. Check the model version and order against the planner. Select the 7-day horizon in Model Monitoring and compare normal and shock replays. Discuss the two-day threshold and how to roll back. |
| 4:30–5:00 | TV2 · Data Analyst | Recommend a limited trial at store 733. Shortages fell by 605 units and cost fell by 665, but service stayed at 7/8 weeks. Contrast with store 872, where 1,183 more units expired. |

```json
{"store":93,"category":"long_life","origin":"2015-05-29","days":14,"pack":12,"stock":1287,"inbound":1880}
```

For the report's second case, use store 93, short-life, 5 June 2015, 1,200 on hand, 300 inbound, capacity 6,000 and cases of 12. Expect 3,420 units. Increasing stock to 2,400 reduces the order to 2,220.

If the service is cold, allow time for startup. Use the local demonstration if external hosting is unavailable. The assignment still calls for a working live URL. Record the URL and run the smoke check before submission.
