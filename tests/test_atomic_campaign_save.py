import pytest

from database import Database
from game_engine import default_inventory, starting_character


def test_campaign_save_rolls_back_every_table_when_encounter_serialization_fails(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    first = db.create_campaign("First", character, default_inventory("Warrior"), [], [])
    second = db.create_campaign("Second", character, default_inventory("Warrior"), [], [])

    original_first = db.load(first)
    original_second = db.load(second)
    changed_character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    changed_character.hp -= 4
    changed_inventory = default_inventory("Warrior")
    changed_inventory[0].quantity = 0

    # This fails late in save(), after earlier tables have been updated.
    # SQLite must roll the entire campaign transaction back.
    with pytest.raises(TypeError):
        db.save(
            first,
            changed_character,
            changed_inventory,
            [],
            [],
            "The Wayside Shrine",
            event="This event must not be committed",
            encounter={"enemy": object()},
        )

    restored_first = db.load(first)
    restored_second = db.load(second)
    assert restored_first["campaign"]["location"] == original_first["campaign"]["location"]
    assert restored_first["character"] == original_first["character"]
    assert restored_first["inventory"] == original_first["inventory"]
    assert restored_first["events"] == original_first["events"]
    assert restored_first["encounter"] == original_first["encounter"]
    assert restored_second == original_second


def test_campaign_save_commits_location_mechanics_event_and_encounter_together(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    campaign_id = db.create_campaign("Asha", character, default_inventory("Warrior"), [], [])
    character.hp -= 3
    encounter = {
        "status": "active",
        "turn": 2,
        "enemy": {"name": "Ash Wraith", "hp": 11, "max_hp": 18},
    }

    db.save(
        campaign_id,
        character,
        default_inventory("Warrior"),
        [],
        [],
        "The Wayside Shrine",
        event="The Ash Wraith strikes back.",
        encounter=encounter,
    )

    restored = db.load(campaign_id)
    assert restored["campaign"]["location"] == "The Wayside Shrine"
    assert restored["character"]["hp"] == character.hp
    assert restored["encounter"] == encounter
    assert restored["events"][-1]["text"] == "The Ash Wraith strikes back."


def test_campaign_save_can_atomically_clear_a_resolved_encounter(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    campaign_id = db.create_campaign("Asha", character, default_inventory("Warrior"), [], [])
    active = {
        "status": "active",
        "turn": 3,
        "enemy": {"name": "Ash Wraith", "hp": 4, "max_hp": 18},
    }
    db.save(campaign_id, character, default_inventory("Warrior"), [], [],
            "The Wayside Shrine", encounter=active)

    character.hp -= 2
    db.save(campaign_id, character, default_inventory("Warrior"), [], [],
            "The Wayside Shrine", event="The shrine falls silent.", encounter=None)

    restored = db.load(campaign_id)
    assert restored["encounter"] is None
    assert restored["character"]["hp"] == character.hp
    assert restored["events"][-1]["text"] == "The shrine falls silent."
