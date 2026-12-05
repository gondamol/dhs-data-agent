"""A small client for the public DHS Program API (https://api.dhsprogram.com).

Every response is cached on disk, keyed by endpoint and sorted parameters, so
repeated questions and eval reruns make no new requests and give the same
numbers. Tests use FixtureClient, which serves canned JSON and never touches
the network.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Protocol

BASE_URL = "https://api.dhsprogram.com/rest/dhs/"
PAGE_SIZE = 1000
USER_AGENT = "dhs-data-agent/0.1 (portfolio project)"


class DHSError(RuntimeError):
    pass


class Source(Protocol):
    def get(self, endpoint: str, params: dict) -> list[dict]: ...


class DHSClient:
    def __init__(self, cache_dir: Path, timeout: float = 30.0, retries: int = 2):
        self.cache_dir = cache_dir
        self.timeout = timeout
        self.retries = retries
        self.requests_made = 0

    def _cache_path(self, endpoint: str, params: dict) -> Path:
        key = json.dumps([endpoint, sorted(params.items())])
        return self.cache_dir / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"

    def get(self, endpoint: str, params: dict) -> list[dict]:
        """All records for a query, following pages. Cached."""
        params = {k: str(v) for k, v in params.items() if v not in (None, "")}
        path = self._cache_path(endpoint, params)
        if path.exists():
            return json.loads(path.read_text())
        records: list[dict] = []
        page = 1
        while True:
            payload = self._fetch(
                endpoint, {**params, "f": "json", "perpage": PAGE_SIZE, "page": page}
            )
            records += payload.get("Data", [])
            if page >= int(payload.get("TotalPages") or 0):
                break
            page += 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(records))
        return records

    def _fetch(self, endpoint: str, params: dict) -> dict:
        url = BASE_URL + endpoint + "?" + urllib.parse.urlencode(params)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        for attempt in range(self.retries + 1):
            try:
                self.requests_made += 1
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    return json.loads(response.read())
            except (OSError, json.JSONDecodeError) as exc:
                if attempt == self.retries:
                    raise DHSError(f"DHS API request failed: {endpoint} ({exc})") from exc
                time.sleep(1.5 * (attempt + 1))
        raise AssertionError("unreachable")


class FixtureClient:
    """Serves records from a dict {endpoint: [records]}, filtering like the API does."""

    def __init__(self, fixtures: dict[str, list[dict]]):
        self.fixtures = fixtures
        self.calls: list[tuple[str, dict]] = []

    def get(self, endpoint: str, params: dict) -> list[dict]:
        self.calls.append((endpoint, params))
        rows = self.fixtures.get(endpoint, [])
        filters = {
            "countryIds": "DHS_CountryCode",
            "indicatorIds": "IndicatorId",
            "surveyIds": "SurveyId",
        }
        for param, field in filters.items():
            if params.get(param):
                wanted = set(str(params[param]).split(","))
                rows = [r for r in rows if field not in r or str(r[field]) in wanted]
        if endpoint == "data":
            breakdown = params.get("breakdown", "national")
            rows = [r for r in rows if r.get("_breakdown", "national") == breakdown]
        return rows
