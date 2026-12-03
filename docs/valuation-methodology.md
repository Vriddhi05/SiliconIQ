# Valuation and lifecycle methodology

## Residual value

The engine applies exponential annual depreciation to an illustrative reference price, then applies a condition multiplier, performance retention, repair allowance, and resale expense. Market uncertainty expands the base estimate into low and high scenarios. The default amounts are explicitly illustrative and are not live listings or completed resale transactions. Inputs have API bounds and can be changed through the valuation form.

## Lifecycle ranking

The current five alternatives are retain, service, redeploy, resell, and retire/recycle. A heuristic health/age score sets a bounded risk factor. The server estimates annual energy expenditure from rated device draw, operating hours, and energy price. Each action adjusts compute value or applies scenario repair/disposition costs; the choices sort by a transparent USD-equivalent score. Sensitivity output recomputes retain value at lower and higher energy prices. Human review is requested at a high estimated risk or low health.

This is a scenario comparison rather than a finance-grade net-present-value model. It omits workload revenue, tax, replacement procurement lead time, time value of money, and facility PUE. Inspect the response's assumptions and trade-offs before interpreting a rank.
