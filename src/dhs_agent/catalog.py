"""Search the DHS indicator catalogue (about 4,700 indicators) locally.

The API has no text search, and indicator ids such as CN_NUTS_C_HA2 cannot be
guessed from a name. The agent finds them here: BM25 over each indicator's
label, definition and topic levels, with a few plain-language synonyms
("stunting" -> "stunted") so a question's words reach the catalogue's.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from .dhs_client import Source

_TOKEN = re.compile(r"[a-z0-9]+")
_STOP = frozenset(
    "a an and are as at be by for from has have how in is it of on or the to was what when "
    "which who with percentage percent number among".split()
)
# Words people use -> words the catalogue uses. Applied to queries only.
SYNONYMS = {
    "stunting": "stunted",
    "wasting": "wasted",
    "underweight": "underweight",
    "anaemia": "anemia",
    "anaemic": "anemia",
    "anemic": "anemia",
    "contraception": "contraceptive",
    "family": "contraceptive",
    "immunization": "vaccinated",
    "immunisation": "vaccinated",
    "vaccination": "vaccinated",
    "breastfeeding": "breastfed",
    "births": "birth",
    "deliveries": "delivery",
    "hiv": "hiv",
    "insurance": "insurance",
    "mortality": "mortality",
    "tfr": "fertility",
    "use": "using",
    "current": "currently",
}
LEVEL_WEIGHT = 1  # topic levels are repeated this many extra times in the document
# Companion indicators (error bounds, counts) rank below the estimate itself.
AUXILIARY = re.compile(
    r"CI lower bound|CI upper bound|standard error|relative error|\(unweighted\)|^Number of",
    re.IGNORECASE,
)


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOP]


def expand(tokens: list[str]) -> list[str]:
    return tokens + [SYNONYMS[t] for t in tokens if t in SYNONYMS and SYNONYMS[t] != t]


@dataclass(frozen=True)
class Indicator:
    id: str
    label: str
    definition: str
    topic: str
    measurement: str
    is_quickstat: bool

    def brief(self) -> dict:
        return {
            "indicator_id": self.id,
            "label": self.label,
            "definition": self.definition,
            "topic": self.topic,
            "measurement": self.measurement,
        }


class Catalog:
    def __init__(self, indicators: list[Indicator], k1: float = 1.2, b: float = 0.75):
        self.indicators = indicators
        self.by_id = {i.id: i for i in indicators}
        docs = [self._doc(i) for i in indicators]
        self.tfs = [Counter(d) for d in docs]
        self.lengths = [len(d) for d in docs]
        self.avg = sum(self.lengths) / len(docs) if docs else 0.0
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.k1, self.b = k1, b

    @staticmethod
    def _doc(i: Indicator) -> list[str]:
        return tokenize(f"{i.label} {i.label} {i.definition} " + f"{i.topic} " * LEVEL_WEIGHT)

    @classmethod
    def load(cls, source: Source) -> Catalog:
        rows = source.get(
            "indicators",
            {
                "returnFields": "IndicatorId,Label,Definition,Level1,Level2,Level3,"
                "MeasurementType,IsQuickStat"
            },
        )
        return cls(
            [
                Indicator(
                    id=r["IndicatorId"],
                    label=r.get("Label") or "",
                    definition=r.get("Definition") or "",
                    topic=" / ".join(x for x in (r.get("Level1"), r.get("Level2")) if x),
                    measurement=r.get("MeasurementType") or "",
                    is_quickstat=str(r.get("IsQuickStat")) == "1",
                )
                for r in rows
            ]
        )

    def search(self, query: str, k: int = 8) -> list[Indicator]:
        terms = set(expand(tokenize(query)))
        scored = []
        for idx, tf in enumerate(self.tfs):
            score = 0.0
            for t in terms:
                f = tf.get(t)
                if f:
                    norm = self.k1 * (1 - self.b + self.b * self.lengths[idx] / self.avg)
                    score += self.idf[t] * f * (self.k1 + 1) / (f + norm)
            if score > 0:
                ind = self.indicators[idx]
                if AUXILIARY.search(ind.label):
                    score *= 0.5
                if ind.is_quickstat:  # small tie-break toward headline indicators
                    score *= 1.05
                scored.append((score, idx))
        scored.sort(key=lambda s: -s[0])
        return [self.indicators[i] for _, i in scored[:k]]
