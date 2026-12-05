"""Streamlit UI: ask a DHS question, see the checked answer, the data behind it and the steps.

uv run --extra app streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from dhs_agent.agent import build_agent
from dhs_agent.budget import Budget, BudgetGuard
from dhs_agent.config import Settings

st.set_page_config(page_title="DHS data agent", page_icon="📊", layout="centered")
settings = Settings.from_env()

if "session_budget" not in st.session_state:
    st.session_state.session_budget = Budget("session", settings.session_budget_usd)
    st.session_state.run_budget = Budget("run", settings.run_budget_usd)

st.title("DHS data agent")
st.caption(
    "Answers questions about Demographic and Health Survey statistics from the public DHS "
    "API. Every number is checked against the data it cites. "
    + ("**Offline demo mode** (scripted, not a model)." if settings.mock_llm else "")
)

examples = [
    "How much did child stunting in Kenya fall between 2014 and 2022?",
    "Which Kenyan county had the highest total fertility rate in 2022?",
    "How did modern contraceptive use differ between urban and rural married women in Kenya?",
    "What percentage of children were stunted in Kenya in the 2025 DHS?",
]
choice = st.selectbox("Try an example, or type your own below", [""] + examples)
question = st.text_input("Question", value=choice, max_chars=300)

if st.button("Ask", type="primary", disabled=not question.strip()):
    guard = BudgetGuard(st.session_state.session_budget, st.session_state.run_budget)
    with st.spinner("Searching indicators and fetching data..."):
        result = build_agent(settings, guard=guard).ask(question.strip())

    st.markdown(result.text.replace("\n", "  \n"))
    if result.cited_values:
        st.subheader("Data behind the answer")
        st.dataframe(
            pd.DataFrame(result.cited_values)[
                ["ref", "survey_id", "indicator_id", "label", "value", "ci_low", "ci_high"]
            ],
            hide_index=True,
        )
    if result.dropped:
        with st.expander(f"{len(result.dropped)} statement(s) removed by the number check"):
            for d in result.dropped:
                st.write(f"- {d.statement}  \n  *{d.problem}*")
    with st.expander(f"Steps: {len(result.steps)} tool calls, {result.model_calls} model calls"):
        for i, step in enumerate(result.steps, 1):
            st.markdown(
                f"**{i}. {step.tool}** `{step.input}`" + (" (error)" if step.is_error else "")
            )
            st.code(step.output[:1500], language="json")
    st.caption(
        f"{result.latency_s:.1f}s · ${result.cost_usd:.3f} this question · "
        f"${st.session_state.session_budget.spent_usd:.3f} of "
        f"${settings.session_budget_usd:.2f} session budget"
    )
