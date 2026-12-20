# Where to start

Follow a single US week 2 calculation through the project. Run commands from the repository root.

1. **Forecast** — [data.py](runway/data.py) reads CSV rows. In [forecast.py](runway/forecast.py), `forecast()` groups signed amounts by company and week, rolls Friday cash forward, and calculates `max(0, buffer - closing)`. The US week 2 gap is $1,738,508.38.
2. **Funding** — [plan()](runway/funding/__init__.py) connects three stages. [model.py](runway/funding/model.py) converts trades into changes in Friday balances. [solver.py](runway/funding/solver.py) minimizes gaps first and costs second. [report.py](runway/funding/report.py) builds actions and funded rows. The remaining US gap is $20,820.38.
3. **Dashboard** — [api.py](runway/api.py) builds the snapshot once at startup. [api.js](web/src/api.js) fetches it. [Dashboard.jsx](web/src/Dashboard.jsx) switches between the two series using company and week as the join key. Restart the server after changing CSVs.
4. **Questions** — POST /api/ask passes a question to [ask()](runway/agent/__init__.py). The agent validates all steps before running any financial tool. See the pipeline below. Funding questions reuse the dashboard plan.
5. **Checks** — [cases.py](runway/evaluation/cases.py) computes independent answers from the raw CSVs. [runner.py](runway/evaluation/runner.py) scores values and tool calls separately. The unit tests exercise the calculations without needing a model.

## Reproduce the numbers

Run `python forecast.py` for the 39 subsidiary Fridays and first breach. Run `python planner.py` for the complete JSON plan, including each action’s date, currency, amount, arrival and USD cost. The React table and `/api/data` expose the same plan. These calculations do not require Ollama.

**Why a gap remains.** Week 2 US operating cash is $546,531.35 + $262,521.29 − $2,147,561.02 = −$1,338,508.38. The $400,000 minimum puts the gap at $1,738,508.38. By Friday the US can realize $722,111 from investments and draw $350,000 less $537.12 interest. The UK and India can deliver at most $534,759.88 and $111,354.23 after fees while retaining their own buffers. Together these add $1,717,688.00. The [independent bound](tests/test_planner.py) and the solver agree to the cent.

**Trade-offs.** The solver first minimizes the sum of company-week shortfalls converted to USD at Friday rates. This counts a persistent gap each Friday. It then fixes that minimum and minimizes haircuts, transfer fees and weekly interest. If an LP solution lets a sender breach, the solver explores both permitted branches for that sender-week, forbidding outgoing transfers or requiring a zero gap. The optimum assumes divisible trades, settlement on business days, and checks at Friday close only. Intraday deficits, debt beyond the horizon and missed receipts remain risks.

**Sensitivity.** `python analysis.py` holds actions fixed for the stress test. For sensitivity it reoptimizes each nonzero amount, initial balance, buffer, credit limit, annual rate, investment value, haircut, fee and non-USD daily FX quote separately at 90% and 110%. USD stays at parity. Dates, integer delays and categorical fields stay fixed.

## Making a change

| Change | Start here | Check |
| --- | --- | --- |
| Add a funding source | Add decisions in `runway/funding/model.py` and describe their cash movements in `report.py` | `python -m unittest tests.test_planner` |
| Add a date shift | Define the transaction selector in `runway/scenarios.py` and the scenario schema and quantity validation in `runway/agent/whatif.py` | `python -m unittest tests.test_agent` |
| Add a question type | Implement a handler, register its arguments in `runway/agent/registry.py`, describe the operation in the model catalog and add a reference case | `python -m unittest tests.test_evaluation` |
| Change a chart or table | Edit the corresponding file in `web/src/components/`. Keep data transforms in `web/src/forecast.js` | `node --test web/tests/forecast.test.js` and `npm --prefix web run build` |

The root scripts preserve the original commands. Import from `runway` for new Python code. Settings live in `runway/settings.py`. Use `python analysis.py` for the fixed-plan stress and sensitivity sweep. Run `python -m unittest` for the Python suite. Running `python evaluate.py` replaces the saved model comparison in `evaluation.json`.


## How to read the evaluation

`python evaluate.py` runs the same 17 questions on each local lead model. Qwen3 4B is distributed under Apache 2.0. Both configurations use Qwen2.5 Coder 3B for narrow parameter decisions, so the comparison tests two agent configurations. The model selects operations and explains results. Python alone calculates the financial values.

The reference harness sums the raw CSVs through an independent Friday cutoff and moves that cutoff for payroll or receipt timing. It hand-checks the unavoidable gap separately. Accuracy measures the structured result. Exact calls require both tool name and arguments to match. The JSON records the question, expected value, actual answer, call trace, wall time and local API cost. Interpret the timing as machine-specific. Generated explanations can vary. See the [prose audit](reports/explanation-quality.md) for examples of errors the numeric score misses.

## Agent pipeline

```mermaid
flowchart TD
    A[Question and optional context] --> B[Read current request]
    B --> C[Ollama selects operations and requests context if needed]
    C --> D[Validate every operation and bind arguments]
    D -->|Missing or unsupported| E[Ask for clarification]
    D --> F[Query cash or actions]
    D --> G[Simulate changed flows]
    G --> H[Replay original trades or optimize again]
    G --> I[Python evidence]
    H --> I
    F --> I
    I --> J[Ollama composes explanation from Python evidence]
    J --> K[Check summary and keep original figures]
    K -->|Pass| L[Display summary with evidence]
    K -->|Invalid draft| M[Display original Python evidence]
```

1. [routing.py](runway/agent/routing.py) gives Ollama the available operations and the current question. The model chooses a primary operation and an optional second one. [details.py](runway/agent/details.py) sends narrower decisions such as funding phase and interest amount versus rate to the configured detail model. A follow-up can use the previous turn supplied by the client.
2. [planning.py](runway/agent/planning.py) validates every step before execution. [scope.py](runway/agent/scope.py) binds literal account names, week numbers and Friday dates. [weekly.py](runway/agent/weekly.py) expands comparisons and translates the selected funding phase into tool arguments. No keyword router replaces an operation.
3. [whatif.py](runway/agent/whatif.py) asks the model to select the cash flow category, direction, original payment scope and funding method. Python binds literal quantities, checks the change, simulates the ledger and either replays existing trades or optimizes again when requested.
4. [execution.py](runway/agent/execution.py) runs the validated calls. Python supplies the original figures and [insights.py](runway/agent/insights.py) derives relationships such as cash relative to the minimum. Funding and scenario tools expose the applicable drivers and changes directly from the calculations.
5. [grounding.py](runway/agent/grounding.py) asks Ollama to explain those facts. Python screens for numeric claims, unexpected account names, repetition and malformed responses. For paraphrases the model receives a separate request to assess whether the facts support the statement. This review can miss an error. Every answer keeps the Python evidence. A rejected summary gets one retry. If it still fails, Python returns evidence alone and a reason in `verification`.
6. Inspect **How this was answered** for the selected tools and arguments. For local testing run `python -m unittest`. Those tests isolate finance and validation with scripted model outputs. Use `python evaluate.py` and `python -m runway.evaluation.edges` to exercise real models.

### Reproduce the challenge

With the server running, use `python challenge.py --url http://127.0.0.1:8000 --output reports/retest.json`. [Questions](runway/evaluation/challenge_cases.py) 1–25 come from the failure report. Questions 26–30 replace five unavailable prompts. [The rubric](runway/evaluation/challenge_rubric.py) checks the returned text and HTTP status, including appropriate refusals. It is a regression set, not an estimate of performance on unseen questions. See the [full regression results](reports/explanation-quality.md) for details.
