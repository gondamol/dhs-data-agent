"""Check that every number in the answer comes from a cited tool result.

A fact passes if each number in its statement matches one of:
  - the value behind a ref it cites (data row or calculation), at the
    precision the statement shows ("17.6" matches 17.63; "18" matches 17.6),
    or that row's confidence bounds or sample size;
  - a calculation done in code only from the data rows it cites ("2.1 times"
    from C2 = D1 / D2, when the fact cites D1 and D2);
  - the survey year of a cited data row, or a number in a cited row's label
    or indicator definition ("15-49", "under 5");
  - a number in the question itself.
Facts that cite unknown refs, or whose numbers cannot be traced, are removed.
This is the guard against the model rounding wrongly, mixing up rows, or
doing arithmetic in its head.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .tools import Ref

_NUMBER = re.compile(r"(?<![A-Za-z_])(\d+(?:\.\d+)?)(?![A-Za-z_]*\d)")


def numbers_in(text: str) -> list[str]:
    # Drop ids like KE2022DHS or CN_NUTS_C_HA2 before matching.
    text = re.sub(
        r"\b[A-Z]{2}\d{4}[A-Z]{2,4}\b|\b[A-Z0-9]+(?:_[A-Z0-9]+)+\b|\b[DC]\d+\b", " ", text
    )
    return [m.group(1) for m in _NUMBER.finditer(text.replace(",", ""))]


_WORD_NUM = re.compile(r"([A-Za-z]+)[\s-]+(\d+(?:\.\d+)?)")


_WORDS = "one two three four five six seven eight nine ten eleven twelve".split()
_NUMBER_WORDS = {word: n for n, word in enumerate(_WORDS, start=1)}
_SPELLED = re.compile(r"\b(" + "|".join(_NUMBER_WORDS) + r")\b", re.IGNORECASE)


_NUM_WORD = re.compile(r"(\d+(?:\.\d+)?)[\s-]+([A-Za-z]+)")
_RANGE = re.compile(r"(\d+)\s*-\s*(\d+)")


def phrases(text: str) -> set[tuple[str, str]]:
    """Numbers in context: ('under', '5'), ('8', 'basic'), and ranges ('15-49', '49').

    "five" counts as 5. A number is licensed only together with its context.
    """
    text = _SPELLED.sub(lambda m: str(_NUMBER_WORDS[m.group(1).lower()]), text.replace(",", ""))
    pairs = {(w.lower(), n) for w, n in _WORD_NUM.findall(text)}
    pairs |= {(w.lower(), n) for n, w in _NUM_WORD.findall(text)}
    for lo, hi in _RANGE.findall(text):
        pairs |= {(f"{lo}-{hi}", lo), (f"{lo}-{hi}", hi)}
    return pairs


def matches(shown: str, value: float) -> bool:
    decimals = len(shown.split(".")[1]) if "." in shown else 0
    number = float(shown)
    if round(value, decimals) == number or abs(number - value) < 1e-9:
        return True
    # Accept the magnitude of a signed result: "fell by 8.4" for C1 = -8.4.
    return round(abs(value), decimals) == number


@dataclass
class FactCheck:
    statement: str
    refs: list[str]
    passed: bool
    problem: str = ""


def check_fact(statement: str, cited: list[str], refs: dict[str, Ref], question: str) -> FactCheck:
    unknown = [r for r in cited if r not in refs]
    if not cited or unknown:
        problem = f"cites unknown refs {unknown}" if unknown else "cites no refs"
        return FactCheck(statement, cited, False, problem)
    values = [refs[r].value for r in cited]
    allowed_text = set(numbers_in(question))
    # Numbers in labels and definitions count only in the same phrase ("under 5"),
    # so "under 5 years" does not license "fell by 5 points".
    allowed_phrases: set[tuple[str, str]] = set()
    for r in cited:
        rec = refs[r].record
        if refs[r].kind == "data":
            allowed_text.add(str(rec["year"]))
            # Confidence bounds and sample size are in the same cited row.
            values += [float(rec[k]) for k in ("ci_low", "ci_high", "sample_unweighted")
                       if rec.get(k) not in (None, "")]  # fmt: skip
            for key in ("label", "indicator", "definition"):
                allowed_phrases |= phrases(rec.get(key, ""))
        else:  # a calculation's inputs may be quoted alongside its result
            values += [refs[u].value for u in rec.get("uses", []) if u in refs]
            for u in rec.get("uses", []):
                if u in refs and refs[u].kind == "data":
                    allowed_text.add(str(refs[u].record["year"]))
    cited_data = {r for r in cited if refs[r].kind == "data"}
    for ref in refs.values():
        uses = set(ref.record.get("uses", []))
        if ref.kind == "calc" and uses and uses <= cited_data:
            values.append(ref.value)
    in_phrase = {n for _, n in phrases(statement) & allowed_phrases}
    for shown in numbers_in(statement):
        if shown in allowed_text or shown in in_phrase or any(matches(shown, v) for v in values):
            continue
        return FactCheck(statement, cited, False, f"number {shown} not found in cited refs")
    return FactCheck(statement, cited, True)


def check_caveat(
    text: str, refs: dict[str, Ref], question: str, survey_years: set[str] | None = None
) -> bool:
    """A caveat cites nothing, so its numbers may match any value the tools returned."""
    allowed = set(numbers_in(question)) | (survey_years or set())
    allowed_phrases: set[tuple[str, str]] = set()
    values = []
    for ref in refs.values():
        values.append(ref.value)
        rec = ref.record
        if ref.kind == "data":
            allowed.add(str(rec["year"]))
            for key in ("label", "indicator", "definition"):
                allowed_phrases |= phrases(str(rec.get(key, "")))
            for key in ("ci_low", "ci_high", "sample_unweighted"):
                if rec.get(key) not in (None, ""):
                    values.append(float(rec[key]))
    allowed |= {n for _, n in phrases(text) & allowed_phrases}
    return all(
        shown in allowed or any(matches(shown, v) for v in values) for shown in numbers_in(text)
    )
