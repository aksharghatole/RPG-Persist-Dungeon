from database import Database
from encounters import resolve_encounter_turn, start_encounter
from game_engine import starting_character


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
    import game_engine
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
    assert "recovery is not yet available" in encounter_status(encounter)
