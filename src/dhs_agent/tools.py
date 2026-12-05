"""The agent's tools. Each returns JSON text for the model and records what it saw.

Every data row the model sees gets a reference id (D1, D2, ...), and every
calculation result gets one (C1, C2, ...). The final answer must cite these ids,
and the grounding check compares each number in the answer with the values
behind the ids it cites. The model never does arithmetic itself: `calculate`
does it in code.
"""

from __future__ import annotations

import ast
import json
import operator
import re
from dataclasses import dataclass, field

from .catalog import Catalog
from .dhs_client import DHSError, Source

MAX_ROWS = 80  # rows returned per get_data call; the rest are summarised

TOOLS = [
    {
        "name": "search_indicators",
        "description": (
            "Search the DHS indicator catalogue by plain words. Returns indicator ids with "
            "labels and definitions. Indicator ids cannot be guessed: always search first, "
            "and read the definition to check the population (women, men, children, households)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "for example: children stunted"},
            },
            "required": ["query"],
            "additionalProperties": False,
        },
    },
    {
        "name": "list_surveys",
        "description": (
            "List the DHS surveys run in a country, with survey ids and years. A listed survey "
            "may not have published indicator data yet."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "country": {"type": "string", "description": "country name or DHS code, e.g. KE"},
            },
            "required": ["country"],
            "additionalProperties": False,
        },
    },
    {
        "name": "get_data",
        "description": (
            "Get values of one indicator for one country. breakdown: 'national' (totals), "
            "'subnational' (regions and counties; county labels start with '..'), or "
            "'background' (residence, wealth quintile, education, age). Leave survey_ids empty "
            "for all surveys. Each row has a ref id (D1, D2, ...) to cite in the answer."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "indicator_id": {"type": "string"},
                "country": {"type": "string"},
                "breakdown": {"type": "string", "enum": ["national", "subnational", "background"]},
                "survey_ids": {"type": "array", "items": {"type": "string"}},
                "label_contains": {
                    "type": "string",
                    "description": "optional filter on the row label, e.g. 'Kisumu' or 'Urban'",
                },
            },
            "required": ["indicator_id", "country", "breakdown", "survey_ids", "label_contains"],
            "additionalProperties": False,
        },
    },
    {
        "name": "calculate",
        "description": (
            "Do arithmetic on ref ids and numbers, e.g. 'D3 - D1', '(D2 - D1) / D1 * 100', "
            "'D4 / D5'. Use this for every difference, ratio or percentage change; do not "
            "compute in your head. Returns a ref id (C1, C2, ...) to cite."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"expression": {"type": "string"}},
            "required": ["expression"],
            "additionalProperties": False,
        },
    },
]


@dataclass
class Ref:
    id: str
    value: float
    kind: str  # "data" or "calc"
    record: dict = field(default_factory=dict)  # data: survey, indicator, label...; calc: expr

    def citation(self) -> str:
        if self.kind == "calc":
            return f"calculated: {self.record['expression']}"
        r = self.record
        return f"{r['survey_id']}, {r['indicator_id']}, {r['label']}"


class ToolError(ValueError):
    pass


_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_REF = re.compile(r"\b([DC]\d+)\b")


class Toolbox:
    def __init__(self, source: Source, catalog: Catalog):
        self.source = source
        self.catalog = catalog
        self.refs: dict[str, Ref] = {}
        self._n = {"D": 0, "C": 0}
        self._countries: dict[str, str] | None = None
        self.indicators_fetched: list[str] = []
        self.survey_years: set[str] = set()  # from list_surveys, for checking caveats

    # --- helpers -------------------------------------------------------------
    def _new_ref(self, prefix: str, value: float, kind: str, record: dict) -> Ref:
        self._n[prefix] += 1
        ref = Ref(f"{prefix}{self._n[prefix]}", value, kind, record)
        self.refs[ref.id] = ref
        return ref

    def country_code(self, country: str) -> str:
        if self._countries is None:
            rows = self.source.get("countries", {"returnFields": "DHS_CountryCode,CountryName"})
            self._countries = {r["CountryName"].lower(): r["DHS_CountryCode"] for r in rows}
            self._countries.update(
                {r["DHS_CountryCode"].lower(): r["DHS_CountryCode"] for r in rows}
            )
        code = self._countries.get(country.strip().lower())
        if not code:
            raise ToolError(
                f"'{country}' is not a DHS country (or the name is spelled differently)"
            )
        return code

    # --- tools ---------------------------------------------------------------
    def run(self, name: str, args: dict) -> str:
        """Run a tool and return JSON text. Raises ToolError for bad input."""
        handler = {
            "search_indicators": self.search_indicators,
            "list_surveys": self.list_surveys,
            "get_data": self.get_data,
            "calculate": self.calculate,
        }.get(name)
        if handler is None:
            raise ToolError(f"unknown tool {name}")
        try:
            return json.dumps(handler(**args), ensure_ascii=False)
        except TypeError as exc:
            raise ToolError(f"bad arguments for {name}: {exc}") from exc
        except DHSError as exc:
            raise ToolError(str(exc)) from exc

    def search_indicators(self, query: str) -> dict:
        hits = self.catalog.search(query, k=10)
        return (
            {"results": [h.brief() for h in hits]} if hits else {"results": [], "note": "no match"}
        )

    def list_surveys(self, country: str) -> dict:
        code = self.country_code(country)
        rows = self.source.get("surveys", {"countryIds": code})
        self.survey_years |= {str(r["SurveyYear"]) for r in rows}
        return {
            "country": code,
            "surveys": [
                {"survey_id": r["SurveyId"], "year": r["SurveyYear"], "type": r["SurveyType"]}
                for r in sorted(rows, key=lambda r: r["SurveyYear"])
            ],
        }

    def get_data(
        self,
        indicator_id: str,
        country: str,
        breakdown: str = "national",
        survey_ids: list[str] | None = None,
        label_contains: str = "",
    ) -> dict:
        if indicator_id not in self.catalog.by_id:
            raise ToolError(f"unknown indicator id {indicator_id}; use search_indicators")
        if breakdown not in {"national", "subnational", "background"}:
            raise ToolError("breakdown must be national, subnational or background")
        code = self.country_code(country)
        params = {"countryIds": code, "indicatorIds": indicator_id, "breakdown": breakdown}
        if survey_ids:
            params["surveyIds"] = ",".join(survey_ids)
        rows = self.source.get("data", params)
        self.indicators_fetched.append(indicator_id)
        if label_contains:
            rows = [r for r in rows if label_contains.lower() in r["CharacteristicLabel"].lower()]
        rows = [r for r in rows if r.get("Value") is not None]
        if not rows:
            return {
                "indicator_id": indicator_id,
                "rows": [],
                "note": "No data for this indicator, country and filter. The survey may not "
                "have collected it, or its data may not be published yet.",
            }
        rows.sort(key=lambda r: (r["SurveyYear"], r.get("CharacteristicOrder", 0)))
        out = []
        for r in rows[:MAX_ROWS]:
            record = {
                "survey_id": r["SurveyId"],
                "year": r["SurveyYear"],
                "indicator_id": r["IndicatorId"],
                "indicator": r["Indicator"],
                "category": r["CharacteristicCategory"],
                "label": r["CharacteristicLabel"],
                "value": r["Value"],
                "ci_low": r.get("CILow") or None,
                "ci_high": r.get("CIHigh") or None,
                "sample_unweighted": r.get("DenominatorUnweighted") or None,
                "preferred": r.get("IsPreferred") == 1,
            }
            ref = self._new_ref("D", float(r["Value"]), "data", record)
            out.append({"ref": ref.id, **{k: v for k, v in record.items() if v is not None}})
            # Kept for the grounding check ("children under 5"), not sent to the model again.
            ref.record["definition"] = self.catalog.by_id[indicator_id].definition
        result = {"indicator_id": indicator_id, "rows": out}
        if len(rows) > MAX_ROWS:
            result["note"] = (
                f"{len(rows) - MAX_ROWS} more rows not shown; filter by survey or label"
            )
        return result

    def calculate(self, expression: str) -> dict:
        used = list(dict.fromkeys(_REF.findall(expression)))
        missing = [r for r in used if r not in self.refs]
        if missing:
            raise ToolError(f"unknown ref ids: {', '.join(missing)}")
        value = round(self._eval(ast.parse(expression, mode="eval").body), 4)
        ref = self._new_ref("C", value, "calc", {"expression": expression, "uses": used})
        return {"ref": ref.id, "expression": expression, "value": round(value, 2)}

    def _eval(self, node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return float(node.value)
        if isinstance(node, ast.Name) and node.id in self.refs:
            return self.refs[node.id].value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            left, right = self._eval(node.left), self._eval(node.right)
            if isinstance(node.op, ast.Div) and right == 0:
                raise ToolError("division by zero")
            return _OPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -self._eval(node.operand)
        raise ToolError("only + - * / ( ), numbers and ref ids are allowed")
