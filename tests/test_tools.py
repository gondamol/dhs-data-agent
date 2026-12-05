import json

import pytest

from dhs_agent.tools import ToolError


def data(toolbox, **kw):
    args = {"indicator_id": "CN_NUTS_C_HA2", "country": "Kenya", "breakdown": "national",
            "survey_ids": [], "label_contains": ""} | kw  # fmt: skip
    return json.loads(toolbox.run("get_data", args))


def test_get_data_gives_each_row_a_ref(toolbox):
    out = data(toolbox)
    assert [r["ref"] for r in out["rows"]] == ["D1", "D2", "D3"]
    assert [r["value"] for r in out["rows"]] == [30.0, 25.0, 20.0]
    assert toolbox.refs["D3"].record["survey_id"] == "KE2022DHS"


def test_country_code_and_name_both_work(toolbox):
    by_code = [r["value"] for r in data(toolbox, country="KE")["rows"]]
    by_name = [r["value"] for r in data(toolbox, country="kenya")["rows"]]
    assert by_code == by_name == [30.0, 25.0, 20.0]


def test_label_filter_and_subnational(toolbox):
    out = data(toolbox, breakdown="subnational", label_contains="kilifi")
    assert [(r["label"], r["value"]) for r in out["rows"]] == [("..Kilifi", 40.0)]


def test_no_rows_says_why(toolbox):
    out = data(toolbox, survey_ids=["KE2025DHS"])
    assert out["rows"] == [] and "not be published" in out["note"]


def test_unknown_indicator_is_an_error(toolbox):
    with pytest.raises(ToolError, match="search_indicators"):
        data(toolbox, indicator_id="MADE_UP_ID")


def test_unknown_country_is_an_error(toolbox):
    with pytest.raises(ToolError, match="not a DHS country"):
        data(toolbox, country="Atlantis")


def test_bad_arguments_are_a_tool_error(toolbox):
    with pytest.raises(ToolError, match="bad arguments"):
        toolbox.run("get_data", {"indicator": "x"})


def test_calculate_uses_refs(toolbox):
    data(toolbox)
    out = json.loads(toolbox.run("calculate", {"expression": "(D3 - D1) / D1 * 100"}))
    assert out["ref"] == "C1" and out["value"] == pytest.approx(-33.33, abs=0.01)
    assert toolbox.refs["C1"].record["uses"] == ["D3", "D1"]


@pytest.mark.parametrize(
    "expression",
    ["__import__('os')", "D1 ** 2", "abs(D1)", "D1 if D1 else D2", "open('x')"],
)
def test_calculate_rejects_anything_but_arithmetic(toolbox, expression):
    data(toolbox)
    with pytest.raises(ToolError):
        toolbox.run("calculate", {"expression": expression})


def test_calculate_unknown_ref_and_zero_division(toolbox):
    with pytest.raises(ToolError, match="unknown ref"):
        toolbox.run("calculate", {"expression": "D9 - 1"})
    data(toolbox)
    with pytest.raises(ToolError, match="division by zero"):
        toolbox.run("calculate", {"expression": "D1 / (D2 - 25)"})


def test_unknown_tool(toolbox):
    with pytest.raises(ToolError, match="unknown tool"):
        toolbox.run("delete_everything", {})


def test_list_surveys_sorted(toolbox):
    out = json.loads(toolbox.run("list_surveys", {"country": "Kenya"}))
    assert [s["year"] for s in out["surveys"]] == [2014, 2022, 2025]
