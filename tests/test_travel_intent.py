from game_engine import resolve_travel


def test_negated_travel_phrases_do_not_move_the_character():
    for action in (
        "Don't go to the chapel",
        "I do not want to travel to the inn",
        "Never enter the old gate",
    ):
        assert resolve_travel(action, "Blackthorn Village") is None


def test_positive_travel_intent_still_resolves():
    result = resolve_travel("Go to the chapel", "Blackthorn Village")
    assert result is not None
    assert result["moved"] is True
    assert result["location"] == "The Chapel"


def test_explicit_destination_alternatives_require_clarification():
    result = resolve_travel("Go to the inn or chapel", "Blackthorn Village")
    assert result["moved"] is False
    assert result["location"] == "Blackthorn Village"
    assert "Choose one destination" in result["event"]


def test_travel_questions_do_not_move_the_character():
    for action in ("Can I go to the inn?", "Should we enter the chapel?", "How do I travel to the gate?"):
        assert resolve_travel(action, "Blackthorn Village") is None


def test_hypothetical_and_typographic_negation_do_not_move():
    for action in ("What if I go to the inn?", "If I enter the chapel, what happens?", "Suppose I walk to the gate", "Don’t go to the inn"):
        assert resolve_travel(action, "Blackthorn Village") is None
