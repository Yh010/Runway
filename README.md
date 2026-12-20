# Runway · Halden Group

**Halden US first falls short on 15 January 2027 (week 2).** The equipment lease falls due before a customer receipt. Even selling every investment, drawing both available credit lines and transferring spare UK and India cash, the US closes at $379,179.62 against a $400,000 minimum. The [unavoidable gap](tests/test_planner.py) is **$20,820.38**, down from $1,738,508.38. No other Friday breaches remain.

## Run locally

Use Python 3.12, Node 22.12+ and a running Ollama service. From the repo root, run these five commands and open [the dashboard](http://127.0.0.1:8000). [Settings](.env.example) are optional.

```sh
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python models.py
python server.py
```

## Forecast and funding

**Friday cash** = opening cash + receipts − payments + settled sales net of haircuts + draws − repayments − interest + arrived transfers × dispatch FX × (1 − fee rate) − transfers sent.

Each subsidiary starts with its own currency balance and carries Friday cash forward. The [optimizer](ARCHITECTURE.md) minimizes summed Friday gaps in USD, then minimizes cost at that gap. The plan costs **$7,864.28**. It allows fractional sales, uses dispatch-date FX, counts business days and charges annual rate ÷ 52 on Friday debt. Senders must retain their buffers. Debt may remain after week 13.

**Data judgment.** Both UK payroll entries on 29 January are £128,987.32. Their labels differ, so I kept both pending confirmation.

**Stress.** Expected receipts arrive on schedule in the baseline. With every expected receipt two weeks late, fixed trades fail. Breaches rise from 1 to 19 company-weeks and summed gaps reach $1,938,865.58. The worst is UK week 8 (£189,910.14).

**Sensitivity.** Across 554 single-input ±10% trials, the US equipment lease moved cost most. A 10% reduction removes all breaches and saves $2,701.21. A 10% increase leaves cost unchanged but raises the gap to $219,020.38. Reproduce both analyses with `python analysis.py`.

## Verification

`python evaluate.py` compares both models. On [17 independent questions](evaluation.json), Qwen3 4B scored 17/17 for both values and exact calls (10.48 s mean). Qwen2.5 Coder 3B scored 13/17 (9.63 s), missing all four what-ifs. Both use Coder for parameter selection and cost $0 in local API fees.

[Selected AI interactions](ai-logs/selected-interactions.md) · [Full prompt history](ai-logs/full-prompt-history.md) · [Code guide](ARCHITECTURE.md) · [Explanation audit](reports/explanation-quality.md)

With another week, I’d reconcile payroll, enforce daily liquidity and test unseen questions.
