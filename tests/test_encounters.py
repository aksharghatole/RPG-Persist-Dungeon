import pytest

from database import Database
from encounters import resolve_encounter_turn, start_encounter
from game_engine import default_inventory, starting_character


def test_shrine_encounter_is_location_gated():
    assert start_encounter("The Lantern Inn") is None
    encounter = start_encounter("The Wayside Shrine")
    assert encounter["enemy"]["name"] == "Ash Wraith"
    assert encounter["status"] == "active"


def test_active_encounter_persists_and_reloads_without_affecting_other_campaigns(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    first = db.create_campaign("A", character, [], [], [])
    second = db.create_campaign("B", character, [], [], [])
    db.save_encounter(first, start_encounter("The Wayside Shrine"))
    assert db.load(first)["encounter"]["enemy"]["hp"] == 18
    assert db.load(second)["encounter"] is None
    db.clear_encounter(first)
    assert db.load(first)["encounter"] is None


def test_wraith_retaliates_and_enemy_hp_is_saved_in_encounter(monkeypatch):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    encounter = start_encounter("The Wayside Shrine")

    def hit(action, character, inventory, enemy):
        enemy.hp = 12
        return {"events": ["Hit."], "xp_awarded": 0}

    monkeypatch.setattr("encounters.resolve_action", hit)
    monkeypatch.setattr("game_engine.parse_damage", lambda _: 3)
    result = resolve_encounter_turn("attack", character, [], encounter, roller=lambda: 20)
    assert result["encounter"]["enemy"]["hp"] == 12
    assert character.hp == character.max_hp - 3
    assert result["encounter"]["turn"] == 2


def test_escape_ends_encounter_without_retaliation(monkeypatch):
    character = starting_character("Asha", "Human", "Rogue", "Thief")
    encounter = start_encounter("The Wayside Shrine")
    monkeypatch.setattr("encounters.resolve_action", lambda *args: {"events": ["You escape."], "xp_awarded": 0})
    result = resolve_encounter_turn("flee", character, [], encounter)
    assert result["encounter"] is None
    assert encounter["status"] == "escaped"
    assert character.hp == character.max_hp


def test_encounter_status_explains_active_and_downed_states():
    from encounters import encounter_status
    encounter = start_encounter("The Wayside Shrine")
    assert encounter_status(encounter) == "ACTIVE · Ash Wraith (18/18 HP) · Turn 1."
    encounter["status"] = "downed"
    encounter["turn"] = 3
    assert "DOWNED" in encounter_status(encounter)
    assert "18/18 HP" in encounter_status(encounter)
    assert "Use a Health Potion to recover." in encounter_status(encounter)


@pytest.mark.parametrize("action", ["attack", "flee", "cast a spell"])
def test_downed_encounter_rejects_actions_without_mutating_campaign_state(monkeypatch, action):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp = 0
    inventory = default_inventory("Warrior")
    encounter = start_encounter("The Wayside Shrine")
    encounter.update(status="downed", turn=4)
    original_encounter = {"enemy": dict(encounter["enemy"]), "turn": encounter["turn"], "status": encounter["status"]}
    original_character = character.to_dict()
    original_inventory = [item.__dict__.copy() for item in inventory]

    def unexpected_action(*args, **kwargs):
        raise AssertionError("A downed character must not resolve another action.")

    def unexpected_roll():
        raise AssertionError("A downed character must not trigger an enemy turn.")

    monkeypatch.setattr("encounters.resolve_action", unexpected_action)
    result = resolve_encounter_turn(action, character, inventory, encounter, roller=unexpected_roll)
    assert result["encounter"] == original_encounter
    assert "Use a Health Potion to recover" in result["events"][0]
    assert result["xp_awarded"] == 0
    assert character.to_dict() == original_character
    assert [item.__dict__ for item in inventory] == original_inventory


@pytest.mark.parametrize("action", ["search the shrine for a way to calm it", "persuade the spirit to leave"])
def test_successful_noncombat_check_resolves_encounter_without_retaliation(monkeypatch, action):
    character = starting_character("Asha", "Human", "Scholar", "Adventurer")
    encounter = start_encounter("The Wayside Shrine")
    original_hp = character.hp
    monkeypatch.setattr("game_engine.roll_d20", lambda: 20)
    result = resolve_encounter_turn(action, character, default_inventory("Mage"), encounter,
                                    roller=lambda: (_ for _ in ()).throw(AssertionError("No retaliation expected")))
    assert result["encounter"] is None
    assert encounter["status"] == "resolved"
    assert result["xp_awarded"] == 50
    assert character.hp == original_hp
    assert any("turns the Ash Wraith aside" in event for event in result["events"])


def test_failed_noncombat_check_keeps_encounter_active(monkeypatch):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    encounter = start_encounter("The Wayside Shrine")
    monkeypatch.setattr("game_engine.roll_d20", lambda: 1)
    monkeypatch.setattr("game_engine.parse_damage", lambda _: 0)
    result = resolve_encounter_turn("search the shrine", character, default_inventory("Warrior"), encounter,
                                    roller=lambda: 20)
    assert result["encounter"]["status"] == "active"
    assert result["encounter"]["turn"] == 2
    assert result["xp_awarded"] == 0
    assert any("FAILURE" in event for event in result["events"])


@pytest.mark.parametrize("terminal_status", ["escaped", "defeated", "resolved"])
def test_terminal_encounter_cannot_be_replayed_for_actions_or_rewards(monkeypatch, terminal_status):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    encounter = start_encounter("The Wayside Shrine")
    encounter["status"] = terminal_status
    original_encounter = {"enemy": dict(encounter["enemy"]), "turn": encounter["turn"], "status": terminal_status}
    original_character = character.to_dict()
    original_inventory = [item.__dict__.copy() for item in inventory]

    def unexpected_action(*args, **kwargs):
        raise AssertionError("A terminal encounter must not resolve another action.")

    monkeypatch.setattr("encounters.resolve_action", unexpected_action)
    result = resolve_encounter_turn("persuade the wraith", character, inventory, encounter)
    assert result["encounter"] is None
    assert result["xp_awarded"] == 0
    assert "already ended" in result["events"][0]
    assert encounter == original_encounter
    assert character.to_dict() == original_character
    assert [item.__dict__ for item in inventory] == original_inventory


def test_downed_character_can_recover_with_a_potion_and_encounter_resumes(monkeypatch, tmp_path):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp = 0
    inventory = default_inventory("Warrior")
    encounter = start_encounter("The Wayside Shrine")
    encounter.update(status="downed", turn=4)
    monkeypatch.setattr("game_engine.parse_damage", lambda _: 0)

    result = resolve_encounter_turn("use health potion", character, inventory, encounter, roller=lambda: 0)

    assert character.hp == 10
    assert next(item for item in inventory if item.name == "Health Potion").quantity == 1
    assert result["encounter"]["status"] == "active"
    assert result["encounter"]["turn"] == 5
    assert any("regain consciousness" in event for event in result["events"])
    assert any("counterattack misses" in event for event in result["events"])

    db = Database(tmp_path / "recovery.db")
    campaign_id = db.create_campaign("Recovery", character, inventory, [], [])
    db.save_encounter(campaign_id, result["encounter"])
    restored = db.load(campaign_id)
    assert restored["character"]["hp"] == 10
    assert next(item for item in restored["inventory"] if item["name"] == "Health Potion")["quantity"] == 1
    assert restored["encounter"]["status"] == "active"


def test_downed_character_without_potion_stays_downed_without_consuming_a_turn(monkeypatch):
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp = 0
    encounter = start_encounter("The Wayside Shrine")
    encounter.update(status="downed", turn=4)
    original = {"enemy": dict(encounter["enemy"]), "turn": encounter["turn"], "status": encounter["status"]}
    result = resolve_encounter_turn("use health potion", character, [], encounter,
                                    roller=lambda: (_ for _ in ()).throw(AssertionError("No enemy turn expected")))
    assert result["events"] == ["You have no health potion."]
    assert result["encounter"] == original
    assert character.hp == 0



@pytest.mark.parametrize("mutate", [
    lambda value: value.update(status="teleported"),
    lambda value: value.update(status=[]),
    lambda value: value.update(turn=True),
    lambda value: value.update(turn=0),
    lambda value: value.update(enemy=None),
    lambda value: value["enemy"].update(hp="18"),
    lambda value: value["enemy"].update(hp=19),
    lambda value: value["enemy"].update(max_hp=0),
    lambda value: value["enemy"].update(attack=True),
    lambda value: value["enemy"].update(damage="999d999"),
    lambda value: value["enemy"].update(damage="999999999d6"),
    lambda value: value["enemy"].update(name="W" * 121),
])
def test_malformed_persisted_encounter_is_rejected_without_consuming_turn(monkeypatch, mutate):
    import copy

    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    encounter = start_encounter("The Wayside Shrine")
    mutate(encounter)
    original = copy.deepcopy(encounter)

    def unexpected_action(*args, **kwargs):
        raise AssertionError("Invalid saved encounters must not reach mechanics.")

    monkeypatch.setattr("encounters.resolve_action", unexpected_action)
    result = resolve_encounter_turn("attack", character, inventory, encounter,
                                    roller=lambda: (_ for _ in ()).throw(AssertionError("No roll expected")))

    assert result["encounter"] == original
    assert result["xp_awarded"] == 0
    assert "saved encounter data is invalid" in result["events"][0]
    assert encounter == original


def test_encounter_status_handles_corrupt_persisted_data():
    from encounters import encounter_status

    assert encounter_status({"status": "active", "turn": "oops", "enemy": {}}).startswith("INVALID ·")
