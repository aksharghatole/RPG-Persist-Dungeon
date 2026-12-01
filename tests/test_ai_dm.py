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
