import sys
from types import SimpleNamespace

from ai_dm import narrate


def test_empty_provider_narration_falls_back_to_current_campaign_location(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    payloads = iter(['{}', '{"narration": ""}', '{"narration": "   "}'])

    def create_completion(**_kwargs):
        message = SimpleNamespace(content=next(payloads))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_openai = SimpleNamespace(
        OpenAI=lambda **_kwargs: SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )
    )
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    state = {"campaign": {"location": "The Ashen Road"}}

    for _ in range(3):
        narration = narrate(state, "look for tracks", ["Tracks lead east."])
        assert narration.startswith("At The Ashen Road,")
        assert "Tracks lead east." in narration

import copy
import json


def test_provider_payload_cannot_mutate_authoritative_campaign_state(monkeypatch):
    state = {
        "character": {"name": "Asha", "hp": 17, "gold": 20},
        "campaign": {"location": "The Wayside Shrine"},
        "inventory": [{"name": "Health Potion", "quantity": 2}],
        "quests": [{"name": "The Missing Children", "status": "Active"}],
        "events": [{"text": "The wraith emerged."}],
        "messages": [],
    }
    before = copy.deepcopy(state)
    payload = {
        "narration": "The wraith's shadow recoils.",
        "character": {"hp": 0, "gold": 9999},
        "inventory": [],
        "quests": [{"name": "The Missing Children", "status": "Completed"}],
        "events": [{"text": "Invented victory"}],
    }

    def create_completion(**_kwargs):
        message = SimpleNamespace(content=json.dumps(payload))
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    fake_openai = SimpleNamespace(
        OpenAI=lambda **_kwargs: SimpleNamespace(
            chat=SimpleNamespace(
                completions=SimpleNamespace(create=create_completion)
            )
        )
    )
    monkeypatch.setitem(sys.modules, "openai", fake_openai)
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")

    narration = narrate(state, "persuade the wraith", ["Persuasion check: SUCCESS"])

    assert narration == payload["narration"]
    assert state == before
