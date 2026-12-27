from database import Database
from game_engine import default_inventory, starting_character


def test_encounters_remain_isolated_when_campaigns_are_saved_and_deleted(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    first_character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    second_character = starting_character("Bram", "Dwarf", "Ranger", "Outcast")
    first_id = db.create_campaign("First campaign", first_character, default_inventory("Warrior"), [], [])
    second_id = db.create_campaign("Second campaign", second_character, default_inventory("Ranger"), [], [])

    first_encounter = {
        "enemy": {"name": "Ash Wraith", "hp": 12, "max_hp": 18},
        "turn": 2,
        "status": "active",
    }
    second_encounter = {
        "enemy": {"name": "Road Thief", "hp": 4, "max_hp": 9},
        "turn": 5,
        "status": "downed",
    }

    db.save(first_id, first_character, default_inventory("Warrior"), [], [],
            "The Wayside Shrine", "First campaign encounter", encounter=first_encounter)
    db.save(second_id, second_character, default_inventory("Ranger"), [], [],
            "The Ashen Road", "Second campaign encounter", encounter=second_encounter)

    first = db.load(first_id)
    second = db.load(second_id)
    assert first["encounter"] == first_encounter
    assert second["encounter"] == second_encounter
    assert first["campaign"]["location"] == "The Wayside Shrine"
    assert second["campaign"]["location"] == "The Ashen Road"
    assert first["events"][-1]["text"] == "First campaign encounter"
    assert second["events"][-1]["text"] == "Second campaign encounter"

    db.delete(second_id)

    assert db.load(second_id) is None
    surviving = db.load(first_id)
    assert surviving["encounter"] == first_encounter
    assert surviving["campaign"]["location"] == "The Wayside Shrine"
    assert surviving["events"][-1]["text"] == "First campaign encounter"
