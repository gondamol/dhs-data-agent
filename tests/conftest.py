"""Synthetic fixtures shaped like DHS API responses. Values are made up."""

import pytest

from dhs_agent.budget import Budget, BudgetGuard, Prices
from dhs_agent.catalog import Catalog
from dhs_agent.dhs_client import FixtureClient
from dhs_agent.tools import Toolbox

INDICATORS = [
    {
        "IndicatorId": "CN_NUTS_C_HA2",
        "Label": "Children stunted",
        "Definition": "Percentage of children under 5 years stunted (below -2 SD height for age)",
        "Level1": "Nutrition",
        "Level2": "Nutritional status",
        "MeasurementType": "Percent",
        "IsQuickStat": 1,
    },
    {
        "IndicatorId": "CN_NUTS_C_HA3",
        "Label": "Children severely stunted",
        "Definition": "Percentage of children under 5 years severely stunted",
        "Level1": "Nutrition",
        "Level2": "Nutritional status",
        "MeasurementType": "Percent",
        "IsQuickStat": 0,
    },
    {
        "IndicatorId": "CM_ECMR_C_U5L",
        "Label": "Under-five mortality rate - CI lower bound (-2SE)",
        "Definition": "Lower bound of the under-five mortality rate",
        "Level1": "Child mortality",
        "MeasurementType": "Rate",
        "IsQuickStat": 0,
    },
    {
        "IndicatorId": "CM_ECMR_C_U5M",
        "Label": "Under-five mortality rate",
        "Definition": "Probability of dying before the fifth birthday, per 1,000 live births",
        "Level1": "Child mortality",
        "MeasurementType": "Rate",
        "IsQuickStat": 1,
    },
    {
        "IndicatorId": "AN_ANEM_W_ANY",
        "Label": "Women with any anemia",
        "Definition": "Percentage of women age 15-49 with any anemia",
        "Level1": "Anemia",
        "MeasurementType": "Percent",
        "IsQuickStat": 0,
    },
    {
        "IndicatorId": "ED_LITR_W_LIT",
        "Label": "Women who are literate",
        "Definition": "Percentage of women who are literate",
        "Level1": "Education",
        "MeasurementType": "Percent",
        "IsQuickStat": 1,
    },
]


def row(survey, year, value, label="Total", breakdown="national", indicator="CN_NUTS_C_HA2",
        country="KE", preferred=1):  # fmt: skip
    return {
        "SurveyId": survey,
        "SurveyYear": year,
        "IndicatorId": indicator,
        "Indicator": "Children stunted",
        "DHS_CountryCode": country,
        "CharacteristicCategory": "Total" if label == "Total" else "Region",
        "CharacteristicLabel": label,
        "CharacteristicOrder": 0,
        "Value": value,
        "CILow": value - 2 if breakdown == "subnational" else "",
        "CIHigh": value + 2 if breakdown == "subnational" else "",
        "DenominatorUnweighted": 5000,
        "IsPreferred": preferred,
        "_breakdown": breakdown,
    }


DATA = [
    row("KE2008DHS", 2008, 30.0),
    row("KE2014DHS", 2014, 25.0),
    row("KE2022DHS", 2022, 20.0),
    row("KE2022DHS", 2022, 40.0, label="..Kilifi", breakdown="subnational"),
    row("KE2022DHS", 2022, 12.5, label="..Nairobi", breakdown="subnational"),
    row("UG2016DHS", 2016, 29.0, country="UG"),
]

FIXTURES = {
    "indicators": INDICATORS,
    "countries": [
        {"DHS_CountryCode": "KE", "CountryName": "Kenya"},
        {"DHS_CountryCode": "UG", "CountryName": "Uganda"},
    ],
    "surveys": [
        {"SurveyId": "KE2014DHS", "SurveyYear": 2014, "SurveyType": "DHS", "DHS_CountryCode": "KE"},
        {"SurveyId": "KE2022DHS", "SurveyYear": 2022, "SurveyType": "DHS", "DHS_CountryCode": "KE"},
        {"SurveyId": "KE2025DHS", "SurveyYear": 2025, "SurveyType": "DHS", "DHS_CountryCode": "KE"},
    ],
    "data": DATA,
}


@pytest.fixture
def source():
    return FixtureClient(FIXTURES)


@pytest.fixture
def catalog(source):
    return Catalog.load(source)


@pytest.fixture
def toolbox(source, catalog):
    return Toolbox(source, catalog)


@pytest.fixture
def prices():
    return Prices(4.0, 20.0, 0.2, 5.0)


def guard(limit=1.0):
    return BudgetGuard(Budget("session", limit), Budget("run", limit))
