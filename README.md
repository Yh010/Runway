# Runway · Halden Group

**Week 2, 15 January 2027.** The $7,864.28 plan cuts the US shortfall from $1,738,508.38 to [an unavoidable $20,820.38](tests/test_planner.py). All other Friday balances meet their buffers.

## Run locally

With Python 3.12, Node 22.12+ and Ollama running, run these commands from the repo root. Open [the dashboard](http://127.0.0.1:8000). [Settings](.env.example) are optional.

```sh
python -m pip install -r requirements.txt
npm --prefix web ci
npm --prefix web run build
python models.py
python server.py
```

## 1. How is weekly cash calculated?

Each subsidiary carries Friday cash forward in local currency. Week 1 uses the supplied opening balance.

**Friday cash** = opening cash + receipts − payments + settled sales net of haircuts + credit draws − repayments − interest + transfers received after FX and fees − transfers sent.

**Shortfall** = max(0, buffer − Friday cash). The [optimizer](ARCHITECTURE.md) minimizes total Friday shortfalls in USD, then cost.

## 2. Would the plan survive a two-week delay?

**No.** With all 36 expected receipts on time, one US breach remains. Delaying them 14 days with trades fixed raises breaches to **19 company-weeks** and summed gaps from **$20,820.38 to $1,938,865.58**. The worst is UK week 8 (£189,910.14).

## 3. Which input changes funding cost most?

The **US equipment lease** had the largest effect across 554 trials, each reoptimized after one ±10% change.

| Lease payment | Funding cost | Remaining shortfall |
|---|---:|---:|
| $1,783,800 (−10%) | $5,163.07 | $0.00 |
| $1,982,000 (baseline) | $7,864.28 | $20,820.38 |
| $2,180,200 (+10%) | $7,864.28 | $219,020.38 |

A 10% cut saves **$2,701.21**. An increase widens the gap because week 2 funding is exhausted.

## 4. What was ambiguous, and what did I assume?

- **UK payroll.** Two 29 January entries of £128,987.32 may be duplicates. I kept both pending confirmation.
- **Funding.** I assumed partial sales, business-day delays, dispatch-date FX and Friday-only buffer checks. Interest = Friday debt × annual rate ÷ 52. Debt can carry past week 13.

## Verification

`python analysis.py` reproduces both analyses. `python evaluate.py` compares [17 cases](evaluation.json). Qwen3 4B scored 17/17 (10.48 s mean) and Qwen2.5 Coder 3B scored 13/17 (9.63 s). Both used Coder for parameters at $0 API cost.

[Selected AI interactions](ai-logs/selected-interactions.md) · [Full prompt history](ai-logs/full-prompt-history.md) · [Code guide](ARCHITECTURE.md) · [Explanation audit](reports/explanation-quality.md)

With another week, I’d reconcile payroll, enforce daily liquidity and test unseen questions.
