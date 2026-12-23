"""Regression tests for encounter actions that do not resolve mechanically."""
from encounters import resolve_encounter_turn, start_encounter
from models import Character


def test_unresolved_action_does_not_advance_encounter_or_trigger_enemy():
    character = Character(
        name="Test Hero",
        race="Human",
        character_class="Warrior",
        background="Adventurer",
        hp=10,
        max_hp=10,
    )
    encounter = start_encounter("The Wayside Shrine")
    assert encounter is not None
    original_enemy = dict(encounter["enemy"])
    counterattack_rolls = []

    result = resolve_encounter_turn(
        "look around",
        character,
        [],
        encounter,
        roller=lambda: counterattack_rolls.append(True) or 20,
    )

    assert result["encounter"] is encounter
    assert result["encounter"]["status"] == "active"
    assert result["encounter"]["turn"] == 1
    assert result["encounter"]["enemy"] == original_enemy
    assert result["xp_awarded"] == 0
    assert character.hp == 10
    assert counterattack_rolls == []
    assert "does not resolve" in result["events"][0]
