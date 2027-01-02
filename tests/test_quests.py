from database import Database
from game_engine import default_inventory, starting_character
from models import Quest
from quests import CLUES, resolve_missing_children_action


def make_quest():
    return [Quest("The Missing Children", "Find the children who vanished.", "Active").__dict__]


def advance_to_final_choice(quests):
    assert resolve_missing_children_action("investigate missing children", "Blackthorn Village", quests)
    assert resolve_missing_children_action("ask Mira about the ribbon", "The Lantern Inn", quests)
    assert resolve_missing_children_action("inspect the chalk marks", "The Chapel", quests)
    assert quests[0]["objectives"] == list(CLUES)


def test_missing_children_quest_requires_ordered_location_gated_clues():
    quests = make_quest()
    assert resolve_missing_children_action("ask Mira about the ribbon", "The Lantern Inn", quests) is None
    assert quests[0]["objectives"] == []
    assert "Blackthorn Village" in resolve_missing_children_action(
        "investigate missing children", "The Wayside Shrine", quests
    )
    assert quests[0]["objectives"] == []
    assert resolve_missing_children_action("investigate missing children", "Blackthorn Village", quests)
    assert "Lantern Inn" in resolve_missing_children_action("ask Mira about the ribbon", "Blackthorn Village", quests)
    assert quests[0]["objectives"] == [CLUES[0]]


def test_shrine_resolution_completes_and_persists_quest_progress(tmp_path):
    quests = make_quest()
    advance_to_final_choice(quests)
    result = resolve_missing_children_action("follow the footprints", "The Wayside Shrine", quests)
    assert "quest is complete" in result
    assert quests[0]["status"] == "Completed"
    db = Database(tmp_path / "campaign.db")
    hero = starting_character("Asha", "Human", "Warrior", "Adventurer")
    campaign_id = db.create_campaign("Test", hero, default_inventory("Warrior"), [], [Quest(**quests[0])])
    restored = db.load(campaign_id)
    assert restored["quests"][0]["status"] == "Completed"
    assert restored["quests"][0]["objectives"][-1].startswith("Resolution:")


def test_village_search_is_an_alternate_valid_resolution():
    quests = make_quest()
    advance_to_final_choice(quests)
    result = resolve_missing_children_action("organize a village search", "Blackthorn Village", quests)
    assert "Orin gathers the villagers" in result
    assert quests[0]["status"] == "Completed"
    assert "boundary stones" in quests[0]["objectives"][-1]


def test_wrong_final_location_does_not_complete_quest():
    quests = make_quest()
    advance_to_final_choice(quests)
    message = resolve_missing_children_action("follow the footprints", "The Chapel", quests)
    assert "Wayside Shrine" in message
    assert quests[0]["status"] == "Active"
    assert quests[0]["objectives"] == list(CLUES)


def test_completed_quest_cannot_be_replayed_or_overwritten():
    quests = make_quest()
    advance_to_final_choice(quests)
    resolve_missing_children_action("follow the footprints", "The Wayside Shrine", quests)
    snapshot = [dict(quests[0], objectives=list(quests[0]["objectives"]))]
    assert resolve_missing_children_action("organize a village search", "Blackthorn Village", quests) is None
    assert quests == snapshot


def test_negated_final_choice_does_not_complete_or_mutate_quest():
    quests = make_quest()
    advance_to_final_choice(quests)
    before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]

    assert resolve_missing_children_action("don't follow the footprints", "The Wayside Shrine", quests) is None
    assert resolve_missing_children_action("do not organize a village search", "Blackthorn Village", quests) is None
    assert quests == before


def test_negated_early_action_does_not_advance_quest():
    quests = make_quest()
    assert resolve_missing_children_action("do not investigate missing children", "Blackthorn Village", quests) is None
    assert quests[0]["objectives"] == []


def test_out_of_order_saved_clue_cannot_unlock_later_quest_steps():
    quests = make_quest()
    quests[0]["objectives"] = [CLUES[2]]
    before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]

    result = resolve_missing_children_action("investigate missing children", "Blackthorn Village", quests)

    assert "out of order" in result
    assert quests == before


def test_out_of_order_saved_clues_cannot_complete_quest_from_final_choice():
    quests = make_quest()
    quests[0]["objectives"] = [CLUES[0], CLUES[2]]
    before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]

    result = resolve_missing_children_action("follow the footprints", "The Wayside Shrine", quests)

    assert "out of order" in result
    assert quests == before


def test_unknown_saved_objectives_do_not_count_as_authored_clues():
    quests = make_quest()
    quests[0]["objectives"] = ["An unrelated journal note."]
    result = resolve_missing_children_action("investigate missing children", "Blackthorn Village", quests)

    assert "Mira at the Lantern Inn" in result
    assert quests[0]["objectives"] == ["An unrelated journal note.", CLUES[0]]


def test_malformed_legacy_quest_entries_do_not_block_valid_quest_progress():
    valid_quest = make_quest()[0]
    quests = [None, "legacy quest entry", 17, valid_quest]

    result = resolve_missing_children_action(
        "investigate missing children", "Blackthorn Village", quests
    )

    assert "Mira at the Lantern Inn" in result
    assert valid_quest["objectives"] == [CLUES[0]]
    assert quests[:3] == [None, "legacy quest entry", 17]


def test_malformed_legacy_quest_entries_without_target_quest_are_ignored():
    quests = [None, "legacy quest entry", 17]

    assert resolve_missing_children_action(
        "investigate missing children", "Blackthorn Village", quests
    ) is None
    assert quests == [None, "legacy quest entry", 17]


def test_non_list_saved_objectives_are_recovered_before_quest_progress():
    quest = make_quest()[0]
    quest["objectives"] = {"legacy": "malformed objective payload"}
    quests = [quest]

    result = resolve_missing_children_action(
        "investigate missing children", "Blackthorn Village", quests
    )

    assert "Mira at the Lantern Inn" in result
    assert quest["objectives"] == [CLUES[0]]


def test_malformed_action_or_quest_container_is_ignored_without_mutation():
    for action in (None, 17, {"action": "investigate missing children"}, ["investigate missing children"]):
        quests = make_quest()
        before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]

        assert resolve_missing_children_action(action, "Blackthorn Village", quests) is None
        assert quests == before

    for quests in (None, {"name": "The Missing Children"}, "malformed quest collection"):
        assert resolve_missing_children_action(
            "investigate missing children", "Blackthorn Village", quests
        ) is None


def test_explicit_refusal_language_never_advances_or_completes_quest():
    early_refusals = (
        "I refuse to investigate missing children",
        "I decline to investigate missing children",
        "I choose not to investigate missing children",
        "I am not willing to investigate missing children",
        "I'm not going to investigate missing children",
        "I'm unwilling to investigate missing children",
        "I prefer not to investigate missing children",
        "I do not intend to investigate missing children",
        "I don't plan to investigate missing children",
        "I have no intention of investigating missing children",
        "I ain't going to investigate missing children",
    )
    for action in early_refusals:
        quests = make_quest()
        before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]
        assert resolve_missing_children_action(action, "Blackthorn Village", quests) is None
        assert quests == before

    final_refusals = (
        "I refuse to follow the footprints",
        "I decline to organize a village search",
        "I choose not to follow the tracks",
        "I would rather not search for the children",
        "I'm not going to follow the footprints",
        "I'm unwilling to organize a village search",
        "I prefer not to search for the children",
        "I do not intend to follow the tracks",
        "I don't plan to organize a village search",
    )
    for action in final_refusals:
        quests = make_quest()
        advance_to_final_choice(quests)
        before = [dict(quests[0], objectives=list(quests[0]["objectives"]))]
        assert resolve_missing_children_action(action, "The Wayside Shrine", quests) is None
        assert quests == before
