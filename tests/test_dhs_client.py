from dhs_agent.dhs_client import DHSClient


def test_pages_are_followed_and_cached(tmp_path, monkeypatch):
    client = DHSClient(tmp_path)
    pages = {1: {"Data": [{"a": 1}], "TotalPages": 2}, 2: {"Data": [{"a": 2}], "TotalPages": 2}}
    seen = []

    def fake_fetch(endpoint, params):
        seen.append(params["page"])
        return pages[params["page"]]

    monkeypatch.setattr(client, "_fetch", fake_fetch)
    assert client.get("data", {"countryIds": "KE"}) == [{"a": 1}, {"a": 2}]
    assert client.get("data", {"countryIds": "KE"}) == [{"a": 1}, {"a": 2}]
    assert seen == [1, 2]  # second call served from disk


def test_cache_key_ignores_parameter_order(tmp_path):
    client = DHSClient(tmp_path)
    assert client._cache_path("data", {"a": "1", "b": "2"}) == client._cache_path(
        "data", {"b": "2", "a": "1"}
    )
