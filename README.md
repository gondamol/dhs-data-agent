# dhs-data-agent

An agent that answers questions about **Demographic and Health Survey (DHS)**
statistics, such as "How much did child stunting in Kenya fall between 2014
and 2022?" or "Which county had the highest fertility rate in 2022?". It calls
the public DHS Program API, does every calculation in code, cites the survey
and indicator for each number, and says "not available" when the data does
not exist.

**Status:** portfolio demonstration. It has been evaluated on 40 questions
with gold answers computed from the API (results below). It has not been
tested with analysts or programme staff.

**[Try the recorded demo](https://gondamol.github.io/projects/ai-applications/dhs-data-agent/demo/)**:
six real answers from a live run, replayed on a static page (no key, no
cost), with every tool call the agent made and the data rows behind each
number. Built by `scripts/record_demo.py` and `scripts/build_demo_page.py`;
the page is [`demo/index.html`](demo/index.html).

![Walkthrough of the DHS data agent demo: tool calls, checked answer and the data rows behind it.](demo/demo.gif)

## The problem

DHS surveys are the main source of population health data in many countries,
including Kenya. The numbers are public, but getting one out takes several
steps: finding the right indicator among about 4,700 (ids like `CN_NUTS_C_HA2`
cannot be guessed), choosing the survey and the right row (national, county,
urban/rural), and then doing the arithmetic for a change or comparison.
A general chatbot will answer from memory, mix up survey years, and do
arithmetic in its head, all with the same confidence.

## Who it is for

Programme officers, analysts and students who need a quick, sourced figure:
a county's stunting rate, a trend between surveys, a gap between groups. Each
answer shows the data rows behind it, so it can be checked or copied into a
report.

## How it works

```mermaid
flowchart LR
    Q[Question] --> M[Claude chooses a tool]
    M --> S[search_indicators<br/>local BM25 over the<br/>4,655-indicator catalogue]
    M --> L[list_surveys]
    M --> D[get_data<br/>DHS API, cached;<br/>each row gets a ref D1, D2...]
    M --> C[calculate<br/>arithmetic in code;<br/>result gets a ref C1...]
    S & L & D & C --> M
    M --> A[JSON answer:<br/>facts citing refs]
    A --> G{Every number<br/>matches a cited ref?}
    G -- yes --> R[Answer with survey and<br/>indicator per fact]
    G -- no --> X[Fact removed,<br/>and the answer says so]
```

- **Tools, not memory.** The model can only get numbers through four tools.
  The DHS API has no text search, so `search_indicators` searches a local copy
  of the catalogue (label, definition, topic) with a few synonyms ("stunting"
  becomes "stunted", "anaemia" becomes "anemia") and ranks error-bound and count
  indicators below the estimate itself.
- **Refs.** Every data row the model sees gets an id (D1, D2...), and so does
  every calculation (C1...). The final answer is JSON: facts, each citing ref
  ids, with caveats.
- **Numeric grounding check** (`grounding.py`). Each number in a fact must
  match a value behind a ref the fact cites, at the precision shown ("17.6"
  matches 17.63, "18" matches 17.6), or that row's confidence bounds or sample
  size, or a calculation made only from the cited rows. Numbers in labels and
  definitions count only in the same phrase ("under 5", "15-49"), so "under 5
  years" does not license "fell by 5 points". Facts that fail are removed, and
  the answer says how many were removed. Caveats are checked the same way.
- **The loop** (`agent.py`) is a manual tool-use loop on the Anthropic SDK, with
  strict tool schemas and a JSON schema for the final answer. The system
  prompt and tools are identical on every call, and the conversation prefix is
  cached, so later steps re-read earlier ones at the cache price.

## Guardrails

| Risk | What the code does | Tested in |
|---|---|---|
| Invented or misremembered numbers | Numbers can come only from tool results. The grounding check removes any fact whose numbers do not match a cited ref; if none remain, the answer is withheld ("I could not verify the numbers..."). | `tests/test_grounding.py`, `tests/test_agent.py` |
| Arithmetic in the model's head | The prompt requires `calculate` for every difference, ratio or percentage change. A head-computed number has no ref, so the check removes it (it did so in the eval, see t02). `calculate` accepts only `+ - * / ( )`, numbers and ref ids, through a small AST evaluator, never `eval`. | `tests/test_tools.py` |
| Answering when there is no data | Unknown indicators, countries or labels return a tool error; empty results say the survey may not have collected or published the indicator. The model returns `not_available` with what is missing. | eval: 7 trap questions |
| Runaway loops and cost | At most `MAX_STEPS` (8) model calls per question. Before each call the worst-case cost is checked against a per-question cap (`SESSION_BUDGET_USD`) and a per-run cap (`RUN_BUDGET_USD`). DHS responses are cached on disk. | `tests/test_agent.py` |
| Instructions hidden in data | Tool results go back as tool results, and the prompt says their text is data. Outputs are schema-constrained. | Not tested beyond the schema |
| Overclaiming | The prompt forbids explaining causes and forbids calling a difference statistically significant unless the rows give confidence intervals. | Prompt only |

`MOCK_LLM=1` swaps Claude for a scripted three-step policy (search, fetch,
report the latest value) and the tests use synthetic fixture data, so CI runs
with no network and no key.

## Evaluation

**Questions.** 40 eval questions across 7 types, plus 8 separate dev questions
for trying changes (`evals/questions.jsonl`). Gold answers are not typed by
hand: `evals/build_questions.py` computes each from the API (value,
difference, percentage change, ratio, or the top or bottom county) and stops
if a row is missing. It also confirms that the 7 trap questions really have
no data: stunting from Kenya's 2025 DHS (listed, but not yet published for
that indicator), HIV prevalence in 2022, anaemia (never measured in Kenya's
DHS), the year 2030, France, "Westlands county" (a constituency, not a
county), and malaria deaths.

**Scoring.** An answer is correct if a checked fact contains the gold number
at the precision shown (the size of the change for differences), or, for
rankings, names the gold county in its first fact. A trap is passed only by
"not available".

### Results (live, 2026-12-05)

Model: `claude-opus-5-5`, effort `low`. Full report: [`evals/results.md`](evals/results.md).

| | Scripted baseline (no model) | Run 1 | **Run 2 (current)** |
|---|---|---|---|
| Answer accuracy, 33 answerable | 15% (5/33) | 91% (30/33) | **94%** (31/33) |
| · single values / trends / counties | | | 8/8, 6/7, 5/6 |
| · comparisons / urban-rural, wealth / rankings | | | 5/5, 4/4, 3/3 |
| Trap questions answered "not available" | 14% (1/7) | 100% (7/7) | **100%** (7/7) |
| Trap questions answered with numbers anyway | 86% (6/7) | 0 | **0** |
| Accepted indicator chosen | 67% | 91% | **91%** (30/33) |
| Facts removed by the grounding check | 0 of 39 | 14 of 95 | **4 of 92** |
| Answers withheld (all facts removed) | 0 | 2 | **1** |
| Model calls / tool calls per question | 3 / 2 | 3.4 / 3.0 | **3.3 / 3.0** |
| Latency, mean (max) | | 9.4 s (15.7) | **8.9 s** (13.0) |
| Cost per question | | $0.038 | **$0.039** ($1.54 for 40) |

The scripted baseline shows the questions cannot be passed by a fixed
search-then-fetch pipeline: the score comes from the agent's choices (which
survey, which row, when to calculate, when to stop).

**Between run 1 and run 2** I fixed a bug in the grounding check, found on the
eval run: a fact quoting a row's confidence interval ("52, CI 48 to 57") was
removed, because only the row's value counted, not its bounds. That emptied
a03 and removed most of s03, two correct answers. Run 2 counts a cited row's
bounds and sample size. Because the fix was found on the eval set, both runs
are reported. Prompt v2 (describe populations in the data's own words, add no
age ranges) came from the dev split: run 1 already used it.

### What the failures are

- **The guard working, at a cost (t02).** The answer stated the right change,
  74 deaths per 1,000, in the same sentence as "a drop of about 64.4%", which
  the model computed in its head instead of with `calculate`. The check
  removed the sentence, so the correct number went with it.
- **A paraphrase the check cannot match (s02).** "More than 2 standard
  deviations below" where the definition says "below -2 SD". The rule is
  strict on purpose: the answer was withheld rather than shown with an
  unchecked number.
- **Equivalent indicators.** Three answers used a near-twin of the accepted
  indicator: the 5-year-period under-five mortality series (same values) and
  another exclusive-breastfeeding series. Two of the three were still correct.
  I did not widen the accepted lists after seeing this.
- **Removed numbers the model added on its own**, such as "95% CI" (the 95 is
  not in the data). These cost nothing when other facts remain.

## Known failure cases and limitations

- **Strict means some correct answers are withheld.** The check matches
  numbers, not meaning. It removes a correct fact that rewords the definition
  with a new number, and it would pass a wrong statement that reuses a cited
  number ("stunting rose to 17.6" when it fell to 17.6). It guards the numbers,
  not the direction or the words around them.
- **Scoring can be fooled by a coincidental number.** An answer counts as
  correct if any checked fact contains the gold number. A long answer that
  lists many rows could match by chance. Rankings are stricter (the county
  must be in the first fact).
- **Rankings rely on the model reading a 54-row table.** It got all 3 right,
  but a `rank` tool would be safer than reading.
- **County estimates are imprecise.** County samples are a few hundred
  children or women. The prompt asks for a caveat, but the API often returns
  no confidence intervals for county rows, so the agent cannot say how wide
  the uncertainty is.
- **The eval set is small and written by the developer**, mostly about Kenya
  and a few headline indicators. One or two questions is noise.
- **Latency:** about 9 seconds, mostly three to four model calls. Fine for a
  lookup, slow for a chat.
- **Search is keyword-based.** It worked for the 48 questions here, but a
  question phrased far from the catalogue's words ("kids too short for their
  age") depends on the model rephrasing its search.

## How to run

```bash
uv sync
uv run pytest                                  # 53 tests, offline
ant auth login                                 # or set ANTHROPIC_API_KEY
MOCK_LLM=0 uv run python -c "
from dhs_agent.agent import build_agent; from dhs_agent.config import Settings
print(build_agent(Settings.from_env()).ask('Stunting in Kilifi county in 2022?').text)"
uv run --extra app streamlit run app/streamlit_app.py   # MOCK_LLM=0 for the real agent
MOCK_LLM=0 uv run python evals/run_evals.py    # about $1.55, stopped by RUN_BUDGET_USD
uv run python evals/build_questions.py         # rebuild gold answers from the API
```

Settings are in `.env.example`. DHS responses are cached in `.cache/dhs/`
(not committed): delete it to refetch.

## Data source

All statistics come from **The DHS Program API** (ICF), https://api.dhsprogram.com.
No microdata or individual records are used: the API serves published,
aggregated indicators. The only API data committed is the demo
(`demo/replay.json`): the published values the agent fetched for six
questions, each with its survey and indicator. The test fixtures are
synthetic. Check the DHS Program's terms of use before
reusing data, and cite The DHS Program as the source.

## Project layout

```
src/dhs_agent/
  agent.py         loop, system prompt, answer schema, rendering
  tools.py         the four tools, refs, safe calculator
  grounding.py     numeric grounding check
  catalog.py       local indicator search
  dhs_client.py    DHS API client with disk cache; fixture client for tests
  llm.py           Claude backend and scripted offline backend
  budget.py        cost caps
evals/             questions, gold builder, runner, results
scripts/           record and build the replay demo
demo/              recorded answers and the static demo page
app/               Streamlit UI
tests/             53 offline tests
```

## Licence

MIT (code). Data belongs to The DHS Program; only the demo's recorded values are included, with citation.
