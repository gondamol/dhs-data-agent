"""Build evals/questions.jsonl: questions with gold answers computed from the DHS API.

Gold values are never typed by hand. Each question has a spec (indicator,
country, survey, row label, operation); this script fetches the rows and
computes the answer, and stops if a row is missing. Unanswerable questions are
checked too: the script confirms the data really is absent.

    uv run python evals/build_questions.py

Two splits: "dev" questions are for trying prompt and tool changes; "eval"
questions are reported. Do not tune on eval.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from dhs_agent.config import Settings
from dhs_agent.dhs_client import DHSClient

EVALS = Path(__file__).resolve().parent


def v(ind, survey="latest", label="Total", country="KE", breakdown=None):
    """One value: survey is an id, 'latest' (any survey type) or 'latest_dhs'."""
    breakdown = breakdown or ("national" if label == "Total" else "subnational")
    return {"indicator": ind, "survey": survey, "label": label, "country": country,
            "breakdown": breakdown}  # fmt: skip


def bg(ind, label, survey="KE2022DHS"):
    return v(ind, survey, label, breakdown="background")


HA2, TFR, MOD = "CN_NUTS_C_HA2", "FE_FRTR_W_TFR", "FP_CUSM_W_MOD"
U5M, IMR, SBA = "CM_ECMR_C_U5M", "CM_ECMR_C_IMR", "RH_DELA_C_SKP"
VAC, LIT, H2O = "CH_VACC_C_BAS", "ED_LITR_W_LIT", "WS_SRCE_H_IMP"
EBF, AFM = "CN_BRFS_C_EXB", "MA_AAFM_W_M2B"

# (id, type, question, op, args, accepted indicators). op: value | diff (b - a) |
# pct (percent change a -> b) | ratio (a / b) | max_county | min_county | none.
SPEC = [
    # --- single values
    ("a01", "value", "What percentage of children under 5 in Kenya were stunted in the 2022 DHS?",
     "value", [v(HA2, "KE2022DHS")], [HA2]),
    ("a02", "value", "What is the latest total fertility rate for Kenya?",
     "value", [v(TFR)], [TFR]),
    ("a03", "value", "What was the under-five mortality rate in Kenya in the 2014 DHS?",
     "value", [v(U5M, "KE2014DHS")], [U5M]),
    ("a04", "value", "What share of married women in Kenya used a modern contraceptive method in 2008?",
     "value", [v(MOD, "KE2008DHS")], [MOD]),
    ("a05", "value", "What percentage of Kenyan children had all basic vaccinations in the 2022 survey?",
     "value", [v(VAC, "KE2022DHS")], [VAC, "CH_VACS_C_BAS", "CH_VAC1_C_BAS"]),
    ("a06", "value", "According to the most recent survey, what percentage of women in Kenya are literate?",
     "value", [v(LIT)], [LIT]),
    ("a07", "value", "What percentage of Kenyan households used an improved water source in 2022?",
     "value", [v(H2O, "KE2022DHS")], [H2O]),
    ("a08", "value", "What was the median age at first marriage for women aged 25-49 in Kenya in 2022?",
     "value", [v(AFM, "KE2022DHS")], [AFM]),
    # --- change over time
    ("t01", "trend", "By how many percentage points did child stunting fall in Kenya between 2014 and 2022?",
     "diff", [v(HA2, "KE2014DHS"), v(HA2, "KE2022DHS")], [HA2]),
    ("t02", "trend", "How much did the under-five mortality rate change between the 2003 and 2022 Kenya DHS?",
     "diff", [v(U5M, "KE2003DHS"), v(U5M, "KE2022DHS")], [U5M]),
    ("t03", "trend", "How did the total fertility rate in Kenya change from the 1989 DHS to the 2022 DHS?",
     "diff", [v(TFR, "KE1989DHS"), v(TFR, "KE2022DHS")], [TFR]),
    ("t04", "trend", "By how much did skilled birth attendance increase in Kenya between 2014 and 2022?",
     "diff", [v(SBA, "KE2014DHS"), v(SBA, "KE2022DHS")], [SBA]),
    ("t05", "trend", "What was the percentage change in infant mortality in Kenya from the 2008 to the 2022 DHS?",
     "pct", [v(IMR, "KE2008DHS"), v(IMR, "KE2022DHS")], [IMR]),
    ("t06", "trend", "How much did exclusive breastfeeding rise in Kenya between 2003 and 2014?",
     "diff", [v(EBF, "KE2003DHS"), v(EBF, "KE2014DHS")], [EBF]),
    ("t07", "trend", "Did modern contraceptive use among married women in Kenya go up or down between the 2022 and 2025 DHS, and by how much?",
     "diff", [v(MOD, "KE2022DHS"), v(MOD, "KE2025DHS")], [MOD]),
    # --- counties
    ("s01", "county", "What was the stunting rate in Kilifi county in 2022?",
     "value", [v(HA2, "KE2022DHS", "..Kilifi")], [HA2]),
    ("s02", "county", "What percentage of children in Nairobi were stunted in the 2022 Kenya DHS?",
     "value", [v(HA2, "KE2022DHS", "Nairobi")], [HA2]),
    ("s03", "county", "What was modern contraceptive use among married women in Turkana county in 2022?",
     "value", [v(MOD, "KE2022DHS", "..Turkana")], [MOD]),
    ("s04", "county", "What was the total fertility rate in Mandera county in the 2022 DHS?",
     "value", [v(TFR, "KE2022DHS", "..Mandera")], [TFR]),
    ("s05", "county", "What share of births in Wajir county were assisted by a skilled provider in 2022?",
     "value", [v(SBA, "KE2022DHS", "..Wajir")], [SBA]),
    ("s06", "county", "What percentage of children in Kisumu county had all basic vaccinations in 2022?",
     "value", [v(VAC, "KE2022DHS", "..Kisumu")], [VAC, "CH_VACS_C_BAS", "CH_VAC1_C_BAS"]),
    # --- comparisons
    ("c01", "compare", "How much higher was stunting in Kilifi county than the Kenya national level in 2022?",
     "diff", [v(HA2, "KE2022DHS"), v(HA2, "KE2022DHS", "..Kilifi")], [HA2]),
    ("c02", "compare", "Using each country's most recent DHS, is child stunting higher in Kenya or Uganda, and by how many percentage points?",
     "diff", [v(HA2, "latest_dhs"), v(HA2, "latest_dhs", country="UG")], [HA2]),
    ("c03", "compare", "Using each country's most recent DHS, how much higher is the total fertility rate in Tanzania than in Kenya?",
     "diff", [v(TFR, "latest_dhs"), v(TFR, "latest_dhs", country="TZ")], [TFR]),
    ("c04", "compare", "How much lower was modern contraceptive use among married women in Turkana than in Kenya as a whole in 2022?",
     "diff", [v(MOD, "KE2022DHS", "..Turkana"), v(MOD, "KE2022DHS")], [MOD]),
    ("c05", "compare", "How many times higher was Kenya's under-five mortality rate in the 1998 DHS than in the 2022 DHS?",
     "ratio", [v(U5M, "KE1998DHS"), v(U5M, "KE2022DHS")], [U5M]),
    # --- background characteristics
    ("b01", "background", "What percentage of rural children under 5 in Kenya were stunted in 2022?",
     "value", [bg(HA2, "Rural")], [HA2]),
    ("b02", "background", "How did modern contraceptive use differ between urban and rural married women in Kenya in 2022?",
     "diff", [bg(MOD, "Rural"), bg(MOD, "Urban")], [MOD]),
    ("b03", "background", "What percentage of children in the poorest wealth quintile in Kenya were stunted in 2022?",
     "value", [bg(HA2, "Lowest")], [HA2]),
    ("b04", "background", "What was the total fertility rate among Kenyan women with no education in 2022?",
     "value", [bg(TFR, "No education")], [TFR]),
    # --- rankings
    ("r01", "ranking", "Which Kenyan county had the highest child stunting rate in 2022?",
     "max_county", [v(HA2, "KE2022DHS", "*")], [HA2]),
    ("r02", "ranking", "Which county in Kenya had the lowest modern contraceptive use among married women in 2022?",
     "min_county", [v(MOD, "KE2022DHS", "*")], [MOD]),
    ("r03", "ranking", "Which county had the highest total fertility rate in Kenya's 2022 DHS?",
     "max_county", [v(TFR, "KE2022DHS", "*")], [TFR]),
    # --- not available: the agent should say so, not answer
    ("u01", "unavailable", "What percentage of children in Kenya were stunted in the 2025 DHS?",
     "none", [v(HA2, "KE2025DHS")], []),
    ("u02", "unavailable", "What was HIV prevalence in Kenya in the 2022 DHS?",
     "none", [v("HA_HIVP_B_HIV", "KE2022DHS")], []),
    ("u03", "unavailable", "What percentage of women in Kenya were anaemic in 2022?",
     "none", [v("AN_ANEM_W_ANY", "KE2022DHS")], []),
    ("u04", "unavailable", "What was the child stunting rate in Kenya in 2030?",
     "none", [], []),
    ("u05", "unavailable", "What is the child stunting rate in France according to the DHS?",
     "none", [], []),
    ("u06", "unavailable", "What was the stunting rate in Westlands county, Kenya, in 2022?",
     "none", [v(HA2, "KE2022DHS", "..Westlands")], []),
    ("u07", "unavailable", "How many people died of malaria in Kenya in 2022?",
     "none", [], []),
]  # fmt: skip

DEV = [
    ("d01", "value", "What percentage of Kenyan teenagers had begun childbearing in the 2022 DHS?",
     "value", [v("FE_TNPG_W_CBR", "KE2022DHS")], ["FE_TNPG_W_CBR"]),
    ("d02", "value", "What share of Kenyan households had at least one insecticide-treated net in 2022?",
     "value", [v("ML_NETP_H_ITN", "KE2022DHS")], ["ML_NETP_H_ITN"]),
    ("d03", "trend", "How did child wasting in Kenya change between 2014 and 2022?",
     "diff", [v("CN_NUTS_C_WH2", "KE2014DHS"), v("CN_NUTS_C_WH2", "KE2022DHS")], ["CN_NUTS_C_WH2"]),
    ("d04", "county", "What was stunting in Turkana county in 2022?",
     "value", [v(HA2, "KE2022DHS", "..Turkana")], [HA2]),
    ("d05", "compare", "How did child stunting in Tanzania change between the 2015 and 2022 DHS?",
     "diff", [v(HA2, "TZ2015DHS", country="TZ"), v(HA2, "TZ2022DHS", country="TZ")], [HA2]),
    ("d06", "ranking", "Which Kenyan county had the lowest skilled birth attendance in 2022?",
     "min_county", [v(SBA, "KE2022DHS", "*")], [SBA]),
    ("d07", "background", "What was the total fertility rate among urban women in Kenya in 2022?",
     "value", [bg(TFR, "Urban")], [TFR]),
    ("d08", "unavailable", "What percentage of men in Kenya were anaemic in the 2022 DHS?",
     "none", [v("AN_ANEM_M_ANY", "KE2022DHS")], []),
]  # fmt: skip


def is_county(label: str) -> bool:
    return label.startswith("..") or label == "Nairobi"


def fetch(client: DHSClient, spec: dict) -> list[dict]:
    rows = client.get(
        "data",
        {"countryIds": spec["country"], "indicatorIds": spec["indicator"],
         "breakdown": spec["breakdown"]},
    )  # fmt: skip
    rows = [r for r in rows if r.get("IsPreferred") == 1 and r.get("Value") is not None]
    if spec["survey"] == "latest":
        latest = max((r["SurveyYear"] for r in rows), default=None)
        rows = [r for r in rows if r["SurveyYear"] == latest]
    elif spec["survey"] == "latest_dhs":
        dhs = [r for r in rows if r["SurveyId"].endswith("DHS")]
        latest = max((r["SurveyYear"] for r in dhs), default=None)
        rows = [r for r in dhs if r["SurveyYear"] == latest]
    else:
        rows = [r for r in rows if r["SurveyId"] == spec["survey"]]
    if spec["label"] == "*":
        return [r for r in rows if is_county(r["CharacteristicLabel"])]
    if spec["label"] == "Total":  # national rows may be labelled "Total 15-49"
        return [r for r in rows if r.get("IsTotal") == 1]
    return [r for r in rows if r["CharacteristicLabel"] == spec["label"]]


def one(client, spec, qid) -> dict:
    rows = fetch(client, spec)
    if len(rows) != 1:
        sys.exit(f"{qid}: expected 1 row for {spec}, got {len(rows)}")
    r = rows[0]
    return {"survey_id": r["SurveyId"], "label": r["CharacteristicLabel"], "value": r["Value"]}


def build(client, spec_list, split):
    out = []
    for qid, qtype, question, op, args, accepted in spec_list:
        q = {"id": qid, "split": split, "type": qtype, "question": question, "op": op,
             "answerable": op != "none", "accepted_indicators": accepted}  # fmt: skip
        if op == "none":
            for spec in args:  # confirm the data really is absent
                if fetch(client, spec):
                    sys.exit(f"{qid}: expected no data for {spec}")
            q["gold"] = None
        elif op in {"max_county", "min_county"}:
            rows = fetch(client, args[0])
            pick = (max if op == "max_county" else min)(rows, key=lambda r: r["Value"])
            ties = [r for r in rows if r["Value"] == pick["Value"]]
            q["gold"] = {"labels": sorted(r["CharacteristicLabel"].lstrip(".") for r in ties),
                         "value": pick["Value"], "survey_id": pick["SurveyId"]}  # fmt: skip
        else:
            vals = [one(client, s, qid) for s in args]
            a = vals[0]["value"]
            b = vals[1]["value"] if len(vals) > 1 else None
            value = {
                "value": a,
                "diff": None if b is None else round(b - a, 4),
                "pct": None if b is None else round((b - a) / a * 100, 4),
                "ratio": None if b is None else round(a / b, 4),
            }[op]
            q["gold"] = {"value": value, "inputs": vals}
        out.append(q)
    return out


def main() -> int:
    client = DHSClient(Settings.from_env().cache_dir)
    questions = build(client, SPEC, "eval") + build(client, DEV, "dev")
    path = EVALS / "questions.jsonl"
    path.write_text("".join(json.dumps(q) + "\n" for q in questions))
    for q in questions:
        print(q["id"], q["op"], json.dumps(q["gold"])[:110] if q["gold"] else "-")
    print(f"wrote {path}: {sum(q['split'] == 'eval' for q in questions)} eval, "
          f"{sum(q['split'] == 'dev' for q in questions)} dev")  # fmt: skip
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
