"""Integration coverage for resuming the Missing Children quest from SQLite saves."""

from database import Database
from game_engine import default_inventory, resolve_travel, starting_character
from models import Character, Item, NPC, Quest
from quests import CLUES, resolve_missing_children_action


def make_campaign(db, name):
    character = starting_character(name, "Human", "Ranger", "Adventurer")
    quest = Quest(
        "The Missing Children",
        "Find the children who vanished from Blackthorn Village.",
        "Active",
    )
    campaign_id = db.create_campaign(
        name,
        character,
        default_inventory(character.character_class),
        [],
        [quest],
    )
    return campaign_id


def save_loaded_campaign(db, campaign_id, state, event):
    db.save(
        campaign_id,
        Character.from_dict(state["character"]),
        [Item(**item) for item in state["inventory"]],
        [NPC(**npc) for npc in state["npcs"]],
        [Quest(**quest) for quest in state["quests"]],
        state["campaign"]["location"],
        event=event,
    )
    return db.load(campaign_id)


def travel_and_reload(db, campaign_id, state, destination):
    result = resolve_travel(f"go to {destination}", state["campaign"]["location"])
    assert result is not None and result["moved"] is True
    state["campaign"]["location"] = result["location"]
    return save_loaded_campaign(db, campaign_id, state, result["event"])


def test_missing_children_clues_resume_after_each_save_and_reload(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    campaign_id = make_campaign(db, "Asha")
    state = db.load(campaign_id)

    first = resolve_missing_children_action(
        "investigate missing children", state["campaign"]["location"], state["quests"]
    )
    assert "blue ribbon" in first
    state = save_loaded_campaign(db, campaign_id, state, first)
    assert state["quests"][0]["objectives"] == [CLUES[0]]

    # The next clue is not granted until the player reaches Mira's actual location.
    blocked = resolve_missing_children_action(
        "ask Mira about the ribbon", state["campaign"]["location"], state["quests"]
    )
    assert "Lantern Inn" in blocked
    assert state["quests"][0]["objectives"] == [CLUES[0]]

    state = travel_and_reload(db, campaign_id, state, "inn")
    second = resolve_missing_children_action(
        "ask Mira about the ribbon", state["campaign"]["location"], state["quests"]
    )
    assert "bell toward the chapel" in second
    state = save_loaded_campaign(db, campaign_id, state, second)
    assert state["quests"][0]["objectives"] == list(CLUES[:2])

    state = travel_and_reload(db, campaign_id, state, "village")
    state = travel_and_reload(db, campaign_id, state, "chapel")
    third = resolve_missing_children_action(
        "inspect the chalk marks", state["campaign"]["location"], state["quests"]
    )
    assert "Wayside Shrine" in third
    state = save_loaded_campaign(db, campaign_id, state, third)
    assert state["quests"][0]["objectives"] == list(CLUES)

    # Reloading at the chapel does not let the final choice complete at the wrong site.
    blocked = resolve_missing_children_action(
        "follow the footprints", state["campaign"]["location"], state["quests"]
    )
    assert "Wayside Shrine" in blocked
    assert state["quests"][0]["status"] == "Active"
    assert state["quests"][0]["objectives"] == list(CLUES)

    state = travel_and_reload(db, campaign_id, state, "village")
    state = travel_and_reload(db, campaign_id, state, "gate")
    state = travel_and_reload(db, campaign_id, state, "road")
    state = travel_and_reload(db, campaign_id, state, "shrine")
    completed = resolve_missing_children_action(
        "follow the footprints", state["campaign"]["location"], state["quests"]
    )
    assert "quest is complete" in completed
    state = save_loaded_campaign(db, campaign_id, state, completed)

    assert state["campaign"]["location"] == "The Wayside Shrine"
    assert state["quests"][0]["status"] == "Completed"
    assert state["quests"][0]["objectives"][:-1] == list(CLUES)
    assert state["quests"][0]["objectives"][-1].startswith("Resolution:")


def test_missing_children_progress_is_isolated_between_campaigns(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    first_id = make_campaign(db, "Asha")
    second_id = make_campaign(db, "Bram")

    first = db.load(first_id)
    second = db.load(second_id)
    event = resolve_missing_children_action(
        "investigate missing children", first["campaign"]["location"], first["quests"]
    )
    first = save_loaded_campaign(db, first_id, first, event)

    restored_first = db.load(first_id)
    restored_second = db.load(second_id)
    assert restored_first["quests"][0]["objectives"] == [CLUES[0]]
    assert restored_second["quests"][0]["objectives"] == []
    assert restored_first["campaign"]["location"] == "Blackthorn Village"
    assert restored_second["campaign"]["location"] == "Blackthorn Village"
