import json

from memory import (
    DEFAULT_RECENT_MESSAGE_LIMIT,
    MAX_RECENT_MESSAGE_LIMIT,
    build_ai_context,
    get_recent_messages,
)


def make_messages(count):
    return [{"role": "user", "content": f"message-{index}"} for index in range(count)]


def test_recent_message_window_keeps_only_newest_requested_messages():
    messages = make_messages(8)

    assert get_recent_messages(messages, 3) == messages[-3:]


def test_recent_message_window_caps_large_explicit_limits():
    messages = make_messages(MAX_RECENT_MESSAGE_LIMIT + 15)

    result = get_recent_messages(messages, len(messages))

    assert len(result) == MAX_RECENT_MESSAGE_LIMIT
    assert result == messages[-MAX_RECENT_MESSAGE_LIMIT:]


def test_zero_and_negative_limits_do_not_expand_the_context():
    messages = make_messages(8)

    assert get_recent_messages(messages, 0) == []
    assert get_recent_messages(messages, -2) == []


def test_invalid_environment_limit_uses_bounded_default(monkeypatch):
    messages = make_messages(DEFAULT_RECENT_MESSAGE_LIMIT + 5)
    monkeypatch.setenv("MAX_RECENT_MESSAGES", "not-a-number")

    assert get_recent_messages(messages) == messages[-DEFAULT_RECENT_MESSAGE_LIMIT:]


def test_environment_limit_is_capped_before_building_provider_context(monkeypatch):
    messages = make_messages(MAX_RECENT_MESSAGE_LIMIT + 10)
    monkeypatch.setenv("MAX_RECENT_MESSAGES", "1000000")

    context = json.loads(build_ai_context({"messages": messages}, "look around"))

    assert len(context["recent_conversation"]) == MAX_RECENT_MESSAGE_LIMIT
    assert context["recent_conversation"] == messages[-MAX_RECENT_MESSAGE_LIMIT:]
