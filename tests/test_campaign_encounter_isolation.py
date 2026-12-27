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


def test_deleting_campaign_preserves_other_campaign_collections_and_history(tmp_path):
    from models import NPC, Quest

    db = Database(tmp_path / "campaigns.db")
    hero = starting_character("Asha", "Human", "Warrior", "Adventurer")
    other_hero = starting_character("Bram", "Dwarf", "Ranger", "Outcast")
    first_id = db.create_campaign(
        "Keep this campaign", hero, default_inventory("Warrior"),
        [NPC("Mira", "Innkeeper", "Cautious", "The Lantern Inn")],
        [Quest("The Missing Children", "Find the children.", "Active")],
    )
    second_id = db.create_campaign(
        "Delete this campaign", other_hero, default_inventory("Ranger"), [], [],
    )
    encounter = {
        "enemy": {"name": "Ash Wraith", "hp": 8, "max_hp": 18},
        "turn": 3,
        "status": "active",
    }
    db.save(first_id, hero, default_inventory("Warrior"),
            [NPC("Mira", "Innkeeper", "Cautious", "The Lantern Inn")],
            [Quest("The Missing Children", "Find the children.", "Active")],
            "The Lantern Inn", "Mira shared a warning", encounter=encounter)
    db.add_message(first_id, "assistant", "The inn is warm despite the storm.")
    db.save(second_id, other_hero, default_inventory("Ranger"), [], [],
            "The Ashen Road", "A separate journey",
            encounter={"enemy": {"name": "Road Thief", "hp": 2}, "turn": 1, "status": "active"})
    db.add_message(second_id, "assistant", "A different campaign message.")

    db.delete(second_id)

    surviving = db.load(first_id)
    assert surviving["character"]["name"] == "Asha"
    assert surviving["campaign"]["location"] == "The Lantern Inn"
    assert surviving["inventory"] == [item.__dict__ for item in default_inventory("Warrior")]
    assert surviving["npcs"] == [{"name": "Mira", "role": "Innkeeper",
                                  "personality": "Cautious", "location": "The Lantern Inn"}]
    assert surviving["quests"] == [{"name": "The Missing Children",
                                    "description": "Find the children.", "status": "Active",
                                    "objectives": []}]
    assert surviving["messages"] == [{"role": "assistant",
                                      "content": "The inn is warm despite the storm."}]
    assert surviving["events"] == [{"text": "Mira shared a warning"}]
    assert surviving["encounter"] == encounter
