# Shelfwise

Forecasts store demand for the next 14 days and suggests how much to order every Friday.
Group project for IT4063E, Introduction to Business Analysis.

**Data:** 20 stores from [Rossmann Store Sales](https://www.kaggle.com/c/rossmann-store-sales) (Kaggle), two product
categories. Units, prices, stock and costs are simulated.

## Results on the test period

| | Before | Shelfwise |
|---|---|---|
| Weeks without running out of stock | 69.4% | 95.3% |
| Total cost (simulated EUR) | 219,041 | 96,005 |

The best model is LightGBM, with a forecast error (WAPE) of 8.5%.

## Run

Needs Python 3.10 or newer. On macOS, also run `brew install libomp`.

1. Install: `pip install -r requirements.txt`
2. Download `train.csv` and `store.csv` from [Kaggle](https://www.kaggle.com/c/rossmann-store-sales/data) into `data/raw/`.
3. Run everything, about 6 minutes: `python run_pipeline.py`
4. Open the dashboard: `streamlit run fmcg/part6_deployment/dashboard.py`

Optional:

- API: `uvicorn fmcg.part6_deployment.api:app`
- Tests: `python -m pytest -q`
- Docker, after step 3: `docker build -t shelfwise .` then `docker run -p 8000:8000 shelfwise`

## Folders

| Folder | What is inside |
|---|---|
| `fmcg/part1_data` | Load the data, simulate the stock |
| `fmcg/part2_eda` | Explore demand |
| `fmcg/part3_cleaning` | Clean the data, estimate demand lost when stock ran out |
| `fmcg/part4_features` | Build model inputs |
| `fmcg/part5a_forecasting` | Train and compare six models |
| `fmcg/part5b_replenishment` | Decide how much to order |
| `fmcg/part6_deployment` | API and dashboard |
| `fmcg/part7_monitoring` | Check when the model gets worse |
| `notebooks` | Results of each part |
| `docs` | Data fields and metrics explained |
| `tests` | Automatic checks |

All settings are in `config.yaml`. Chart style is adapted from
[figures4papers](https://github.com/ChenLiu-1996/figures4papers) (CC BY-NC 4.0).
