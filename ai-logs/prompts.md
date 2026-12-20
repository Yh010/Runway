# Codex prompt history

User prompts for the first forecast implementation, with attachment references abbreviated.

1. help me understand the assignment in the pdf and what is in the data
2. [i-have-adhd and excalidraw skills]
3. let's start with step 1, explain cash flow visually using the actual US data for the first 3 weeks
4. [Selected “Python forecast engine”] how do we start with this
5. initialize git and commit on my github

Codex analyzed the supplied files, made the diagrams, wrote the Python forecast and tests, ran the tests and prepared the repository.

## Working version

6. initialize git and commit on my github
7. create sub agents for each part of the assignment and finish a basic working version of the assignment. we will improvise on top of it

Codex assigned separate subagents to forecast validation, funding optimization, agent tools, model evaluation and React. The main agent integrated the server, wrote the stress and sensitivity analysis, tested the application, and prepared the README. The evaluation report includes the user questions and tool calls. The Ollama system prompt is in runway/agent/routing.py.

## Modular refactor

8. can you organise the whole code in proper modular scalable fashion so that its extensible and easy to read. use subagents

Codex split funding, agent tools and React across subagents. The main agent reorganized shared data, scenarios, evaluation, API, setup and tests. The model setup retry addresses the reported Ollama upgrade error.

## Agent improvements

9. use subagents to fix all these issues in the AI agent and rerun the 30 questions to see how much it improves. keep the code modular and dont commit
10. i need this agentic architecture (intent, plan, validation, query/simulate/optimize, calculated results, LLM explanation, verification)

Codex divided financial lookups, scenario handling, evaluation and answer verification across subagents. The main agent implemented the planner, integration and conversation UI. The original report quoted 25 prompts. The user approved proceeding with labeled replacements. Live prompts and answers are in reports/. The two model instructions are in runway/agent/routing.py and runway/agent/grounding.py.

## LLM tool selection and answer evaluation

The user requested removal of predefined question patterns, model-driven planning and explanations, and Python-only arithmetic and validation. The user also asked to evaluate the answers, fix failures and report remaining issues. The runtime prompts live in `runway/agent/routing.py`, `whatif.py` and `grounding.py`. The evaluation fixtures are separate from the runtime.

## Explanation quality and full benchmark rerun

The user requested better explanations without hardcoding answers and a rerun of the benchmark. Python derives relationships from the ledger, computed funding actions and changed cash flows. The writer and reviewer prompts are in `runway/agent/grounding.py`. Neither prompt contains the benchmark questions, expected values or sample answers.

## Submission review

- "make the repo submission ready. verify from the initial assignment submission requirements"
- "not zip. we will give github link"

Codex checked the three-page brief, reviewed the private GitHub repository and prepared the working tree for submission. It tested setup in a separate copy, updated documentation, extended the sensitivity sweep to non-USD daily FX rates and checked the evaluation and funding outputs. The repository contains a prompt history rather than full chats.

The user then specified GitHub delivery and authorized committing and pushing verified changes to main. Codex added a command-line funding plan export, tested browser interactions and checked the README layout.
