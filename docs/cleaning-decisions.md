# Calendar quality and sales censoring

| Input issue | Treatment | Evidence and implications |
|---|---|---|
| Unstable key labels | Normalize positive integer store IDs, category whitespace, hyphens and case. Normalize store type and assortment to their allowed codes. Flag unsupported types as unknown and stop for unsupported categories. | Log normalization counts. Category mapping occurs before duplicate checks. |
| Duplicate date per series | Remove identical rows after normalization. Stop when values conflict. | The source manifest records identical store rows. The cleaning log records category rows. |
| Short gap of one to seven days | Assume Monday through Saturday trading, no campaign or holiday, list price and neutral weather. Estimate demand from the last eight observed open days of the same weekday. Fall back to the last 28 observed open days, then zero only with no prior history. | Keep revenue and mix unavailable. Mark all inserted targets unobserved and skip issuance on a missing day. Use a historical estimate only to keep the ledger and short lags continuous. |
| Longer gap | Mark every date in the run. Block issuance until 28 usable days have accumulated since the final missing date. | No imputed target enters the metrics. A 184-day fixture checks that the available history survives a prolonged gap and affected windows stay excluded. |
| Positive demand on a closed date | Log the inconsistency, set units to zero and exclude the disputed target. | Keep source turnover for audit. Use the operating calendar when scoring. |
| Sales constrained by stock | Preserve both requested and sold quantities. Recompute receipts, expiry, sales, unmet volume and closing stock after calendar changes. | A sale of zero on an open day may hide positive demand. The source-backed scenario target is the forecasting label. |
| Negative, fractional or missing target | Estimate units using past open days and mark the target unobserved. | Exclude it from the forecast error denominator. |

Run the cleaning stage to regenerate `cleaning.json` and `cleaning_examples.csv` alongside the cleaned panel. The examples show original and final volumes for censored or excluded cases. Zero issue counts describe the selected cohort. The synthetic fixtures exercise branches that may never occur in the selected stores.
