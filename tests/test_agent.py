import json

from dhs_agent.agent import Agent, render
from dhs_agent.budget import Budget, BudgetGuard
from dhs_agent.llm import ScriptedBackend, ToolCall, Turn

from .conftest import guard


def agent(toolbox, prices, backend=None, limit=1.0, max_steps=8):
    return Agent(backend or ScriptedBackend(), toolbox, prices, guard=guard(limit),
                 max_steps=max_steps)  # fmt: skip


class Script:
    """A backend that replays fixed turns, for loop edge cases."""

    is_mock = True
    model = "script"

    def __init__(self, turns):
        self.turns = list(turns)
        self.messages = None

    def create(self, system, messages, tools, schema, max_tokens):
        self.messages = messages
        return self.turns.pop(0)


def tool(name, args, i=1):
    call = ToolCall(f"t{i}", name, args)
    return Turn([{"type": "tool_use", "id": call.id, "name": name, "input": args}], [call], "",
                "tool_use", 100, 20)  # fmt: skip


def final(payload, stop="end_turn"):
    text = json.dumps(payload)
    return Turn([{"type": "text", "text": text}], [], text, stop, 100, 50)


GET = {"indicator_id": "CN_NUTS_C_HA2", "country": "KE", "breakdown": "national",
       "survey_ids": [], "label_contains": ""}  # fmt: skip


def test_scripted_agent_answers_with_citation(toolbox, prices):
    result = agent(toolbox, prices).ask("What share of children are stunted in Kenya?")
    assert result.status == "answered"
    assert "20.0 in 2022" in result.text and "KE2022DHS, CN_NUTS_C_HA2" in result.text
    assert [s.tool for s in result.steps] == ["search_indicators", "get_data"]
    assert result.indicators_fetched == ["CN_NUTS_C_HA2"]


def test_scripted_agent_uses_country_in_question(toolbox, prices):
    result = agent(toolbox, prices).ask("Children stunted in Uganda")
    assert "UG2016DHS" in result.text


def test_ungrounded_number_is_dropped(toolbox, prices):
    backend = Script([
        tool("get_data", GET),
        final({"status": "answered", "caveats": [], "explanation": "", "facts": [
            {"statement": "Stunting was 20 in 2022.", "refs": ["D3"]},
            {"statement": "Stunting halved to 15.", "refs": ["D3"]},
        ]}),
    ])  # fmt: skip
    result = agent(toolbox, prices, backend).ask("stunting?")
    assert result.status == "answered"
    assert [f.statement for f in result.facts] == ["Stunting was 20 in 2022."]
    assert "15" in result.dropped[0].problem and "halved" not in result.text
    assert "1 statement was removed" in result.text


def test_all_facts_ungrounded_means_unverified(toolbox, prices):
    backend = Script([
        tool("get_data", GET),
        final({"status": "answered", "caveats": [], "explanation": "",
               "facts": [{"statement": "It was 99.", "refs": ["D3"]}]}),
    ])  # fmt: skip
    result = agent(toolbox, prices, backend).ask("stunting?")
    assert result.status == "unverified" and "99" not in result.text


def test_not_available_is_passed_through(toolbox, prices):
    backend = Script([final({"status": "not_available", "facts": [], "caveats": [],
                             "explanation": "The 2025 survey has no data yet."})])  # fmt: skip
    result = agent(toolbox, prices, backend).ask("stunting 2025?")
    assert result.status == "not_available" and "2025 survey has no data" in result.text


def test_tool_error_goes_back_to_the_model(toolbox, prices):
    backend = Script([
        tool("get_data", {**GET, "indicator_id": "NOPE"}),
        final({"status": "not_available", "facts": [], "caveats": [], "explanation": "x"}),
    ])  # fmt: skip
    result = agent(toolbox, prices, backend).ask("q")
    assert result.steps[0].is_error and "search_indicators" in result.steps[0].output
    sent = backend.messages[-2]["content"][0]
    assert sent["is_error"] is True and sent["tool_use_id"] == "t1"


def test_step_limit(toolbox, prices):
    backend = Script([tool("search_indicators", {"query": "x"}, i) for i in range(3)])
    result = agent(toolbox, prices, backend, max_steps=3).ask("q")
    assert result.status == "step_limit" and result.model_calls == 3


def test_budget_stops_before_the_call(toolbox, prices):
    backend = Script([final({"status": "answered", "facts": [], "caveats": [], "explanation": ""})])
    result = agent(toolbox, prices, backend, limit=0.0001).ask("q")
    assert result.status == "budget_exceeded" and result.model_calls == 0


def test_run_budget_is_shared_across_questions(toolbox, prices):
    shared = BudgetGuard(Budget("session", 1.0), Budget("run", 0.12))
    for _ in range(5):
        Agent(ScriptedBackend(), toolbox, prices, guard=shared).ask("children stunted")
    assert shared.run.spent_usd <= 0.12


def test_early_stop_and_bad_json_are_errors(toolbox, prices):
    cut = Turn([], [], '{"status": "ans', "max_tokens", 10, 10)
    assert agent(toolbox, prices, Script([cut])).ask("q").status == "error"
    garbled = Turn([], [], "not json", "end_turn", 10, 10)
    assert agent(toolbox, prices, Script([garbled])).ask("q").status == "error"


def test_ungrounded_caveat_is_dropped(toolbox, prices):
    backend = Script([
        tool("get_data", GET),
        final({"status": "answered", "explanation": "",
               "facts": [{"statement": "Stunting was 20 in 2022.", "refs": ["D3"]}],
               "caveats": ["Sample was 5000 children.", "Significant at 95%."]}),
    ])  # fmt: skip
    result = agent(toolbox, prices, backend).ask("stunting?")
    assert result.caveats == ["Sample was 5000 children."]
    assert result.dropped_caveats == ["Significant at 95%."]


def test_cost_counts_cache_tokens(toolbox, prices):
    turn = final({"status": "not_available", "facts": [], "caveats": [], "explanation": ""})
    turn.cache_read_tokens, turn.cache_write_tokens = 10_000, 1_000
    result = agent(toolbox, prices, Script([turn])).ask("q")
    expected = (100 * 4 + 50 * 20 + 10_000 * 0.2 + 1_000 * 5) / 1e6
    assert abs(result.cost_usd - expected) < 1e-12


def test_render_shows_source_note(toolbox, prices):
    result = agent(toolbox, prices).ask("children stunted")
    assert render(result, toolbox.refs).endswith("https://api.dhsprogram.com")
