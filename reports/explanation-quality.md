# Runway explanation quality

This is the regression study from development. The [submission evaluation](../evaluation.json) is a separate clean run using the final code. It is the source for the two-model comparison in the [README](../README.md).

The default agent passed the complete 30-question HTTP challenge in a single run. The final explanation checks accepted **24 of 26 financial summaries**. The previous [writer replay](agent-final-review.json) accepted 4 of the 25 financial responses available then. The old run had one fewer financial response because the UK follow-up failed.

## What was tested

| Suite | Financial or routing checks | Summaries accepted | Results |
| --- | ---: | ---: | --- |
| HTTP challenge with conversation context | 30/30 | 24/26 | [Live](checked-challenge.json) · [Final wording](checked-challenge-review-audit.json) |
| Default reference suite | 17/17 values and exact calls | 15/17 | [Live](checked-reference.json) · [Final wording](checked-reference-review-audit.json) |
| Additional cases | 12/12 | 5/6 | [Live](checked-edges.json) · [Final wording](checked-edges-review-audit.json) |
| Alternative phrasing | 3/3 | 2/3 | [Live](checked-variants.json) · [Final wording](checked-variants-review-audit.json) |
| Funding phase in isolation | 19/19 | — | [Parameter checks](checked-phase.json) |
| Qwen2.5 Coder as lead planner | 12/17 values and exact calls | — | [Comparison](checked-coder.json) |

The default lead planner and writer were Qwen3 4B. Qwen2.5 Coder 3B resolved narrow parameter choices. The smaller model as lead failed all four scenario cases and rejected the valid India week 8 balance request. The scenario failures were three ordinary balance lookups and one rejection.

The live benchmark reran the agent from questions through planning, Python execution and explanation. The final wording changes were tested by regenerating explanations from those saved results, applying the final Python checks and retrying rejected first drafts once. The audit files preserve the original calls, figures and latency. The final wording pass did not rerun planning. The 30-question HTTP run averaged 20.25 seconds while other local evaluations were running.

The suites overlap. The challenge consists of 25 quoted questions and five replacement controls. It includes three expected rejections and a help response. Six edge questions also require clarification or refusal. These have no financial summary. The 19 phase checks test the phase decision with a known metric. The Python tests include 234 dashboard comparisons across all companies, weeks, opening and closing balances, shortfalls and funding phases.

## Where the writer still falls back

The default suites returned Python evidence alone in six of 52 financial responses. The guard for unsupported terms rejected the planner overview, the list of India breach weeks and the US week 5 comparison before and after funding. The causal language check blocked the India week 13 shortfall and the India-to-US receipt summary. The US week 1 closing balance draft did not preserve the buffer comparison. These flags are conservative and can reject useful wording.

Accepted summaries vary in quality. A positive credit limit or interest amount is a weak takeaway on its own. The exact amount is always shown. An ambiguous payroll shift elicited a question about the reporting week, although the size of the shift was also missing. Automated checks cannot prove that a paraphrase is accurate or useful.

## How it works

The Python tools compute cash signs, comparisons against each account's minimum, funding sources, changes from baseline, and other relevant facts. The model writes a sentence from those facts. Python checks the figures, names and financial directions. A separate call to the same model reviews the paraphrase. A final Python screen rejects risky causal wording and clusters of unfamiliar content words. The writer can try once more. The result always retains the original evidence.

Run `python -m unittest` and `node --test web/tests/forecast.test.js` for local tests. With the server running, use `python challenge.py --url http://127.0.0.1:8001 --output reports/retest.json` for another end-to-end HTTP run. The writer can also be run independently with `python -m runway.evaluation.review reports/retest.json`.
