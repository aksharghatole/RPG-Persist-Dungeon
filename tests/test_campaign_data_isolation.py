from database import Database
from models import Item, NPC, Quest
from game_engine import starting_character


def test_saving_and_deleting_one_campaign_never_changes_another(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    first_character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    second_character = starting_character("Bryn", "Dwarf", "Cleric", "Scholar")
    first_id = db.create_campaign(
        "First campaign",
        first_character,
        [Item("Iron Sword", "A plain sword")],
        [NPC("Mira", "Innkeeper", "Cautious", "The Lantern Inn")],
        [Quest("Missing Children", "Find the children", "Active")],
    )
    second_id = db.create_campaign(
        "Second campaign",
        second_character,
        [Item("Oak Staff", "A carved staff")],
        [NPC("Tomas", "Ferryman", "Superstitious", "The Ashen Road")],
        [Quest("Drowned Bell", "Find the bell", "Mystery")],
    )

    db.save(
        first_id,
        first_character,
        [Item("Iron Sword", "A plain sword"), Item("Health Potion", "Restores health", 1)],
        [NPC("Mira", "Innkeeper", "Trusting", "The Lantern Inn", relationship=2)],
        [Quest("Missing Children", "Find the children", "Completed")],
        "The Lantern Inn",
        event="Found a clue beneath the hearth.",
    )
    db.add_message(first_id, "system", "Mira shared a clue.")

    first = db.load(first_id)
    second = db.load(second_id)
    assert first["campaign"]["location"] == "The Lantern Inn"
    assert first["character"]["name"] == "Asha"
    assert first["inventory"][-1]["name"] == "Health Potion"
    assert first["npcs"][0]["relationship"] == 2
    assert first["quests"][0]["status"] == "Completed"
    assert first["events"] == [{"text": "Found a clue beneath the hearth."}]
    assert first["messages"] == [{"role": "system", "content": "Mira shared a clue."}]

    assert second["campaign"]["location"] == "Blackthorn Village"
    assert second["character"]["name"] == "Bryn"
    assert [item["name"] for item in second["inventory"]] == ["Oak Staff"]
    assert second["npcs"][0]["name"] == "Tomas"
    assert second["quests"][0]["status"] == "Mystery"
    assert second["events"] == []
    assert second["messages"] == []
    assert second["encounter"] is None

    db.delete(first_id)
    assert db.load(first_id) is None
    surviving = db.load(second_id)
    assert surviving["character"]["name"] == "Bryn"
    assert surviving["inventory"][0]["name"] == "Oak Staff"
    assert surviving["npcs"][0]["name"] == "Tomas"
    assert surviving["quests"][0]["status"] == "Mystery"
