Take-home B - data notes

Forecast window: 13 weeks, Monday 2027-01-04 to Friday 2027-04-02. Week 1 starts 2027-01-04.
Business days only (no holidays). "End of week" = Friday close.

cash_balances.csv  opening_balance is cash at the start of 2027-01-04; amounts in the
                   subsidiary's own currency.
cash_flows.csv     amount: positive = money in, negative = money out, in `currency`.
                   status: confirmed, or expected (may be late or not arrive).
investments.csv    value in the subsidiary's currency. settlement_days = business days
                   from the sale until the cash arrives. haircut_pct is in percent
                   (1.5 = 1.5% of the amount sold is lost).
credit_lines.csv   limit in the subsidiary's currency. annual_rate in percent.
transfer_rules.csv transit_days = business days until the money arrives; fee_pct in percent
                   of the amount sent.
fx_rates.csv       forecast rates. rate_to_usd = USD value of one unit of the currency.

If anything in the data looks inconsistent, note it in your README with the
assumption you made.
