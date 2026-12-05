"""Record live answers for the replay demo (demo/replay.json).

    MOCK_LLM=0 uv run python scripts/record_demo.py      # about $0.25

The replay page (scripts/build_demo_page.py) shows these recorded answers, so it
can be hosted as a static page: no API key, no cost per visitor. Every answer
is a real run of the agent; the page says when it was recorded.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

from dhs_agent.agent import PROMPT_VERSION, build_agent
from dhs_agent.config import PROJECT_ROOT, Settings

QUESTIONS = [
    "How much did child stunting in Kenya fall between 2014 and 2022?",
    "Which Kenyan county had the highest total fertility rate in 2022?",
    "How did modern contraceptive use differ between urban and rural married women in Kenya in 2022?",
    "Using each country's most recent DHS, is child stunting higher in Kenya or Uganda?",
    "What was the stunting rate in Kilifi county in 2022?",
    "What percentage of children were stunted in Kenya in the 2025 DHS?",
]
MAX_OUTPUT = 1500  # characters of each tool result kept for display


def main() -> int:
    settings = Settings.from_env()
    if settings.mock_llm:
        raise SystemExit("Record with the real model: MOCK_LLM=0")
    records = []
    for q in QUESTIONS:
        agent = build_agent(settings)
        r = agent.ask(q)
        refs = agent.toolbox.refs
        records.append(
            {
                "question": q,
                "status": r.status,
                "text": r.text,
                "facts": [
                    {"statement": f.statement, "citations": [refs[x].citation() for x in f.refs]}
                    for f in r.facts
                ],
                "dropped": [{"statement": d.statement, "problem": d.problem} for d in r.dropped],
                "caveats": r.caveats,
                "explanation": r.explanation,
                "data": [
                    {
                        k: v.get(k)
                        for k in (
                            "ref",
                            "survey_id",
                            "indicator_id",
                            "label",
                            "value",
                            "expression",
                        )
                    }  # fmt: skip
                    for v in r.cited_values
                ],
                "steps": [
                    {
                        "tool": s.tool,
                        "input": s.input,
                        "output": s.output[:MAX_OUTPUT],
                        "truncated": len(s.output) > MAX_OUTPUT,
                        "error": s.is_error,
                    }
                    for s in r.steps
                ],  # fmt: skip
                "model_calls": r.model_calls,
                "cost_usd": round(r.cost_usd, 4),
                "latency_s": round(r.latency_s, 1),
            }
        )
        print(f"{r.status:14} ${r.cost_usd:.3f} {r.latency_s:4.1f}s  {q}")
    out = {
        "recorded_at": datetime.now(UTC).strftime("%Y-%m-%d"),
        "model": settings.model,
        "prompt_version": PROMPT_VERSION,
        "answers": records,
    }
    path = PROJECT_ROOT / "demo" / "replay.json"
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
