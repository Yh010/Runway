# Runway · Halden Group

**The US first breaches on January 15, 2027.** Its $1,738,508.38 gap falls to $20,820.38 after funding. Selling all investments, drawing both credit lines and moving both donors' spare cash still leaves this gap. The 13-week plan costs $7,864.28. See the independent liquidity bound in [test_planner.py](test_planner.py).

## Run locally

Use Python 3.12, Node 22.12+ and running Ollama. Run these commands from the project root, then open [Runway](http://127.0.0.1:8000). Optional settings are in [.env.example](.env.example). Set RUNWAY_MODEL=offline in .env for keyword routing without Ollama.

```sh
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python models.py
python server.py
```

## How the forecast works

For one company in local currency, **Friday cash = prior close + signed operating flows + settled sale proceeds after haircuts + draws − repayments − interest + arrived transfers net of fees and FX − transfers sent**. Week 1 starts at opening cash. Expected receipts arrive on schedule. Both matching UK payroll rows on Jan 29 remain pending confirmation. “Closest” means smallest absolute percentage distance from the buffer.

The planner minimizes summed Friday USD gaps first, then USD costs. It allows fractional sales from day one, locks FX at dispatch, counts weekdays for delays and charges annual rate / 52 on Friday debt. Senders must meet that Friday’s buffer. Debt may carry beyond week 13. Display rounds to cents. Intraday solvency is outside this model.

## Stress and sensitivity

Run `python analysis.py`. With all expected receipts 14 days late and trades fixed, breaches rise from 1 to 19 company-weeks. Summed gaps reach $1,938,865.58, counting persistent shortages each Friday. The worst is UK week 8 (£189,910.14).

Across 294 single-cell ±10% trials on flows, balances, buffers, credit, investment values, haircuts and transfer fees, the Jan 14 US equipment lease moves cost most. Reducing it 10% removes all gaps and cuts cost $2,701.21 to $5,163.07. Increasing it 10% leaves cost unchanged and raises the gap to $219,020.38.

## Verification

Run `python -m unittest` and `python evaluate.py`. Python computes answers. Ollama selects tools. On [17 cases](evaluation.json) including four what-ifs, Qwen2.5 Coder 3B scored 17/17 for both values and calls (2.97 s mean). Qwen3 4B scored 14/17 (4.30 s), returning balances for three shortfalls. Both incurred $0 API fees. [AI history](ai-logs/prompts.md).

With another week I’d verify payroll with finance, enforce daily liquidity and test more varied prompts on held-out cases.
