"""Model backends for the agent loop: Claude, and a scripted offline stand-in.

Both return a Turn: the content blocks to append to the conversation, the
tool calls requested, the final text, a stop reason and token usage.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class ToolCall:
    id: str
    name: str
    input: dict


@dataclass
class Turn:
    content: Any  # appended to messages as the assistant turn, unchanged
    tool_calls: list[ToolCall]
    text: str
    stop_reason: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    model: str = ""


class Backend(Protocol):
    model: str
    is_mock: bool

    def create(
        self, system: str, messages: list, tools: list[dict], schema: dict, max_tokens: int
    ) -> Turn: ...


class AnthropicBackend:
    """Claude with client-side tools and a JSON schema for the final answer.

    The system prompt and tool definitions are identical on every call, and
    top-level cache_control caches the growing conversation prefix, so each
    step of the loop re-reads earlier steps at the cache-read price.
    """

    is_mock = False

    def __init__(self, model: str, effort: str = "low"):
        import anthropic

        self.client = anthropic.Anthropic()  # ANTHROPIC_API_KEY or `ant auth login`
        self.model = model
        self.effort = effort

    def create(
        self, system: str, messages: list, tools: list[dict], schema: dict, max_tokens: int
    ) -> Turn:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=max_tokens,
            system=system,
            tools=[{**t, "strict": True} for t in tools],
            messages=messages,
            output_config={
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": schema},
            },
            cache_control={"type": "ephemeral"},
        )
        usage = response.usage
        return Turn(
            content=response.content,
            tool_calls=[
                ToolCall(b.id, b.name, dict(b.input))
                for b in response.content
                if b.type == "tool_use"
            ],
            text="".join(b.text for b in response.content if b.type == "text"),
            stop_reason=response.stop_reason or "",
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
            cache_write_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0,
            model=response.model,
        )


COUNTRY_WORDS = {
    "kenya": "Kenya",
    "uganda": "Uganda",
    "tanzania": "Tanzania",
    "rwanda": "Rwanda",
    "ethiopia": "Ethiopia",
    "nigeria": "Nigeria",
}


@dataclass
class ScriptedBackend:
    """Offline, free and deterministic. Not a model: a fixed three-step policy.

    1. search the catalogue with the question;
    2. get national data for the top indicator in the country named (default Kenya);
    3. report the latest preferred value, or not_available if there is none.
    It exercises the real tools, loop, budget and grounding check in tests and CI.
    """

    model: str = "scripted"
    is_mock: bool = True
    calls: int = 0
    seen: list = field(default_factory=list)

    def create(
        self, system: str, messages: list, tools: list[dict], schema: dict, max_tokens: int
    ) -> Turn:
        self.calls += 1
        question = messages[0]["content"]
        results = [
            json.loads(block["content"])
            for m in messages
            if m["role"] == "user" and isinstance(m["content"], list)
            for block in m["content"]
            if block.get("type") == "tool_result" and not block.get("is_error")
        ]
        step = len(results)
        if step == 0:
            words = re.sub(r"[^a-z0-9 ]", " ", question.lower())
            return self._tool("search_indicators", {"query": words})
        if step == 1:
            hits = results[0].get("results", [])
            if not hits:
                return self._final({"status": "not_available", "facts": [], "caveats": []})
            country = next((v for k, v in COUNTRY_WORDS.items() if k in question.lower()), "Kenya")
            return self._tool(
                "get_data",
                {
                    "indicator_id": hits[0]["indicator_id"],
                    "country": country,
                    "breakdown": "national",
                    "survey_ids": [],
                    "label_contains": "",
                },
            )
        rows = [r for r in results[-1].get("rows", []) if r.get("preferred", True)]
        if not rows:
            return self._final({"status": "not_available", "facts": [], "caveats": []})
        row = rows[-1]
        fact = {
            "statement": f"{row['indicator']}: {row['value']} in {row['year']} ({row['label']}).",
            "refs": [row["ref"]],
        }
        return self._final({"status": "answered", "facts": [fact], "caveats": []})

    def _tool(self, name: str, args: dict) -> Turn:
        call = ToolCall(f"toolu_{self.calls}", name, args)
        content = [{"type": "tool_use", "id": call.id, "name": name, "input": args}]
        return Turn(content, [call], "", "tool_use", 50, 20, model=self.model)

    def _final(self, payload: dict) -> Turn:
        text = json.dumps(payload)
        return Turn(
            [{"type": "text", "text": text}], [], text, "end_turn", 50, 40, model=self.model
        )
