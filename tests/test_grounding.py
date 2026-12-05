import json

import pytest

from dhs_agent.grounding import check_caveat, check_fact, matches, numbers_in

Q = "How much did stunting fall in Kenya?"


@pytest.fixture
def refs(toolbox):
    args = {"indicator_id": "CN_NUTS_C_HA2", "country": "KE", "breakdown": "national"}
    toolbox.run("get_data", {**args, "survey_ids": [], "label_contains": ""})
    toolbox.run("calculate", {"expression": "D3 - D2"})  # C1 = -5
    toolbox.run("calculate", {"expression": "D2 / D3"})  # C2 = 1.25
    return toolbox.refs


def test_numbers_in_skips_ids_and_refs():
    text = "KE2022DHS CN_NUTS_C_HA2 D3 says 17.6% of 1,200 children"
    assert numbers_in(text) == ["17.6", "1200"]


@pytest.mark.parametrize(
    "shown,value,ok",
    [("17.6", 17.63, True), ("18", 17.6, True), ("17.7", 17.63, False), ("8.4", -8.4, True)],
)
def test_matches_at_shown_precision(shown, value, ok):
    assert matches(shown, value) is ok


def test_fact_with_cited_values_passes(refs):
    fact = check_fact("Stunting fell from 25 in 2014 to 20 in 2022.", ["D2", "D3"], refs, Q)
    assert fact.passed, fact.problem


def test_wrong_number_fails(refs):
    fact = check_fact("Stunting was 21 in 2022.", ["D3"], refs, Q)
    assert not fact.passed and "21" in fact.problem


def test_number_from_uncited_row_fails(refs):
    fact = check_fact("Stunting was 30 in 2008.", ["D3"], refs, Q)
    assert not fact.passed


def test_unknown_or_missing_refs_fail(refs):
    assert not check_fact("It was 20.", ["D99"], refs, Q).passed
    assert not check_fact("It was 20.", [], refs, Q).passed


def test_definition_numbers_are_allowed(refs):
    # "under 5" comes from the indicator definition, not a value.
    assert check_fact("20% of children under 5 were stunted.", ["D3"], refs, Q).passed


def test_calculation_from_cited_rows_is_allowed(refs):
    fact = check_fact("It fell by 5 points, and 2014 was 1.25 times 2022.", ["D2", "D3"], refs, Q)
    assert fact.passed, fact.problem


def test_calculation_from_other_rows_is_not(refs):
    # C1 uses D2 and D3; citing only D3 does not license C1's value.
    assert not check_fact("It fell by 5 points.", ["D3"], refs, Q).passed


def test_calc_ref_licenses_its_inputs(refs):
    assert check_fact("From 25 to 20, a fall of 5.", ["C1"], refs, Q).passed


def test_caveat_numbers_must_come_from_tools(refs):
    assert check_caveat("Based on 5000 children measured in 2022.", refs, Q)
    assert not check_caveat("This is significant at the 95% level.", refs, Q)
    assert check_caveat("Confidence intervals were not given.", refs, Q)
    assert check_caveat("Covers children under 5 only.", refs, Q)
    assert not check_caveat("Covers 7 regions only.", refs, Q)


def test_numbers_in_question_are_allowed(refs):
    q = "Did stunting fall between 2014 and 2022?"
    assert check_fact("Yes: from 25 in 2014 to 20 in 2022.", ["D2", "D3"], refs, q).passed
    assert json.dumps(numbers_in(q)) == '["2014", "2022"]'


def test_spelled_out_number_in_definition_allows_digit():
    from dhs_agent.grounding import phrases

    assert ("under", "5") in phrases("children under five years")
    assert ("age", "15") in phrases("women age 15-49")
    assert ("15-49", "49") in phrases("Total fertility rate 15-49")
    assert ("basic", "8") in phrases("Fully vaccinated (8 basic antigens)")
    assert ("15-49", "49") not in phrases("49 women")


def test_confidence_bounds_and_sample_of_cited_row_are_allowed(toolbox):
    args = {"indicator_id": "CN_NUTS_C_HA2", "country": "KE", "breakdown": "subnational"}
    toolbox.run("get_data", {**args, "survey_ids": [], "label_contains": "Kilifi"})
    refs = toolbox.refs
    fact = check_fact("Kilifi: 40 (CI 38 to 42), from 5000 children.", ["D1"], refs, Q)
    assert fact.passed, fact.problem
    assert not check_fact("Kilifi: 40 (CI 30 to 42).", ["D1"], refs, Q).passed
