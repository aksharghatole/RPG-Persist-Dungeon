from database import Database
from game_engine import default_inventory, starting_character
from memory import campaign_recap
from models import Quest


def test_recap_excludes_unknown_quests_and_bounds_history():
    state = {
        "campaign": {"location": "The Lantern Inn"},
        "quests": [{"name": "Known job", "status": "Active"},
                   {"name": "Secret door", "status": "Unknown"}],
        "events": [{"text": f"Action {i}: " + "x" * 300} for i in range(10)],
    }
    recap = campaign_recap(state)
    assert "The Lantern Inn" in recap
    assert "Known job" in recap and "Secret door" not in recap
    assert "Action 4:" not in recap and "Action 5:" in recap and "Action 9:" in recap
    assert "Next action: Begin Known job" in recap
    assert len(recap) < 1300
    assert "Not recorded" in campaign_recap({})
    assert "No actions recorded yet" in campaign_recap({})


def test_recap_is_campaign_scoped_after_database_reload(tmp_path):
    path = tmp_path / "campaign.db"
    db = Database(path)
    hero = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    quests = [Quest("Find the lantern", "Look near the gate", "Active")]
    first = db.create_campaign("First", hero, inventory, [], quests)
    second = db.create_campaign("Second", hero, inventory, [], [])
    db.save(first, hero, inventory, [], quests, "The Old Gate", "Player travel: gate")
    db.save(second, hero, inventory, [], [], "The Lantern Inn", "Private second action")
    recap = campaign_recap(Database(path).load(first))
    assert "The Old Gate" in recap and "Player travel: gate" in recap
    assert "Find the lantern" in recap
    assert "Private second action" not in recap and "The Lantern Inn" not in recap


def test_recap_lists_only_bounded_persisted_npc_facts():
    state = {
        "campaign": {"location": "The Lantern Inn"},
        "npcs": [
            {"name": f"Known {i}", "role": "Villager", "location": "Blackthorn Village",
             "personality": "secret private thoughts"}
            for i in range(7)
        ],
    }
    recap = campaign_recap(state)
    assert "Known 0 — Villager (last known: Blackthorn Village)" in recap
    assert "Known 3" in recap
    assert "Known 4" not in recap
    assert "secret private thoughts" not in recap
    assert len(recap) < 1300


def test_recap_handles_missing_or_malformed_npc_records():
    recap = campaign_recap({"npcs": [None, {"role": "Unknown"}, {"name": "  "}]})
    assert "No known people recorded." in recap


def test_recap_shows_latest_persisted_quest_checkpoint_and_next_step():
    state = {
        "campaign": {"location": "The Chapel"},
        "quests": [{
            "name": "The Missing Children",
            "status": "Active",
            "objectives": ["The first clue was found.", "x" * 300],
        }],
    }

    recap = campaign_recap(state)

    assert "Latest progress for The Missing Children: " + "x" * 180 in recap
    assert "Next action: Continue The Missing Children from its latest recorded progress" in recap
    assert "/quests to review objectives" in recap
    assert "/routes to choose a destination" in recap
    assert len(recap) < 1300


def test_completed_quests_do_not_offer_a_fabricated_follow_up():
    recap = campaign_recap({
        "quests": [{"name": "The Missing Children", "status": "Completed",
                    "objectives": ["Resolution: children found safe."]}],
    })

    assert "Latest progress for The Missing Children: Resolution: children found safe." in recap
    assert "Next actions: /look" in recap
    assert "Next action: Continue" not in recap


def test_recap_handles_legacy_quests_with_missing_or_non_text_names():
    recap = campaign_recap({
        "quests": [
            {"name": None, "status": "Active", "objectives": ["Found the cellar key."]},
            {"name": 42, "status": "Mystery", "objectives": ["A witness mentioned the river."]},
            {"name": "   ", "status": "Completed"},
        ],
    })

    assert recap.count("- Unnamed quest (") == 3
    assert "Latest progress for Unnamed quest: Found the cellar key." in recap
    assert "Next action: Continue Unnamed quest" in recap
    assert "42" not in recap


def test_recap_recovers_from_malformed_legacy_collection_containers():
    state = {
        "campaign": "old string campaign",
        "quests": {"name": "Lost quest", "status": "Active"},
        "npcs": "not-a-list",
        "events": {"text": "not-an-event-list"},
    }

    recap = campaign_recap(state)

    assert "Current location: Not recorded" in recap
    assert "No known people recorded." in recap
    assert "No known quests." in recap
    assert "No actions recorded yet." in recap
    assert "Lost quest" not in recap


def test_ai_context_uses_safe_defaults_for_malformed_campaign_and_events():
    import json
    from memory import build_ai_context

    context = json.loads(build_ai_context({
        "campaign": ["unexpected"],
        "events": "legacy event text",
    }, "look"))

    assert context["world"]["location"] == "Blackthorn Village"
    assert context["world"]["events"] == []


def test_ai_context_uses_empty_fallbacks_for_malformed_npc_and_quest_containers():
    import json
    from memory import build_ai_context

    context = json.loads(build_ai_context({
        "npcs": {"name": "not-a-list"},
        "quests": "not-a-list",
    }, "look"))

    assert context["world"]["npcs"] == []
    assert context["world"]["quests"] == []


def test_ai_context_preserves_valid_npc_and_quest_lists():
    import json
    from memory import build_ai_context

    npc = {"name": "Mira", "role": "Guide"}
    quest = {"name": "Find the bell", "status": "Active"}
    context = json.loads(build_ai_context({
        "npcs": [npc],
        "quests": [quest],
    }, "look"))

    assert context["world"]["npcs"] == [npc]
    assert context["world"]["quests"] == [quest]
