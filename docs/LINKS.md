# Weekly replenishment for fast-moving consumer goods

[Research repository](https://github.com/daevt/fmcg/tree/role/ba-main) · [Live dashboard](https://fmcg-planning-demo.onrender.com/) · [Interactive API](https://fmcg-planning-demo.onrender.com/api/docs) · [Readiness](https://fmcg-planning-demo.onrender.com/api/health)

## Where to start

Open FMCG.pdf for the analysis and FMCG.pptx for the presentation. FMCG_Beamer.pdf includes eight extra pages for questions. The private research branch requires GitHub access. The public dashboard and API use an independently trained synthetic example. A sleeping instance may take a minute to start.

| Evidence | What to check |
|---|---|
| data-dictionary.md | Sales, supply, inventory, feature definitions and order fields |
| Monitoring.ipynb | Executed notebook 23 after interval calibration. Compare normal, late and shock scenarios and the decision to retain the current model. |
| Research branch | Run notebooks 00–23 with Python 3.12, the locked dependencies and authorized Rossmann files. Notebook 17 illustrates the earlier monitoring setup. |
| Public dashboard | In Demand Forecasting, select store 9001, long shelf life, 29 May 2015, Standard, inbound 1,880 and case size 12. Change stock from 1,167 to 1,287. |

## Why the figures differ

| Example | Research | Public demo |
|---|---|---|
| Model | 2f6e339e27e59af4 | c4bc9439ddc4df10 |
| Source | Rossmann turnover with simulated categories and inventory | Simulated store turnover and supply |
| Example store | 93 | 9001 |
| Order in units after the stock change | 3,192 → 3,072 | 1,452 → 1,332 |
| Fully served store-policy cycles | 296 of 320 | 290 of 320 |

For monitoring, use the same long-life series, a seven-day horizon and 20 June 2015. Recorded demand should be stable. Delayed reporting leaves two labels pending. A shock triggers review. The app replays historical data. It does not send orders or replace the model automatically.

The research materials include an AI-assisted reference implementation. Team members should document their own work in accordance with the course requirements.
