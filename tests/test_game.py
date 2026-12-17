from pathlib import Path

from database import Database
from game_engine import ability_modifier, award_xp, default_inventory, resolve_action, resolve_travel, starting_character
from models import NPC, Quest


def test_modifiers_and_character_creation():
    assert ability_modifier(9) == -1
    character = starting_character("Asha", "Elf", "Mage", "Scholar")
    assert character.intelligence == 13
    assert character.hp == character.max_hp


def test_potion_and_leveling():
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp -= 8
    inventory = default_inventory("Warrior")
    result = resolve_action("I drink a health potion", character, inventory)
    assert character.hp == character.max_hp - 0
    assert inventory[1].quantity == 1
    assert award_xp(character, 300)
    assert character.level == 2


def test_campaign_round_trip(tmp_path: Path):
    db = Database(tmp_path / "campaign.db")
    character = starting_character("Asha", "Human", "Rogue", "Thief")
    campaign_id = db.create_campaign("Ashen Test", character, default_inventory("Rogue"),
                                     [NPC("Mira", "Innkeeper", "Careful", "Village")],
                                     [Quest("Test Quest", "Do the thing", "Active")])
    loaded = db.load(campaign_id)
    assert loaded is not None
    assert loaded["character"]["name"] == "Asha"
    assert loaded["quests"][0]["status"] == "Active"


def test_potion_is_not_consumed_at_full_health():
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    potion = inventory[1]

    result = resolve_action("I drink a health potion", character, inventory)

    assert character.hp == character.max_hp
    assert potion.quantity == 2
    assert "already at full health" in result["events"][0]


def test_campaign_list_breaks_update_time_ties_by_newer_id(tmp_path: Path):
    db = Database(tmp_path / "campaign.db")
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    older_id = db.create_campaign("Older", character, inventory, [], [])
    newer_id = db.create_campaign("Newer", character, inventory, [], [])

    with db.connect() as connection:
        connection.execute(
            "UPDATE campaigns SET updated_at = ? WHERE id IN (?, ?)",
            ("2026-01-01 00:00:00", older_id, newer_id),
        )

    assert [campaign["id"] for campaign in db.list_campaigns()] == [newer_id, older_id]


def test_authored_travel_updates_location_and_rejects_unconnected_routes():
    first = resolve_travel("go to the inn", "Blackthorn Village")
    assert first == {"location": "The Lantern Inn", "moved": True,
                     "event": "You travel from Blackthorn Village to The Lantern Inn."}

    impossible = resolve_travel("travel to the chapel", "The Lantern Inn")
    assert impossible is not None
    assert impossible["location"] == "The Lantern Inn"
    assert impossible["moved"] is False

    assert resolve_travel("tell me about the inn", "Blackthorn Village") is None


def test_authored_travel_location_survives_campaign_reload(tmp_path: Path):
    db = Database(tmp_path / "campaign.db")
    character = starting_character("Asha", "Human", "Rogue", "Thief")
    inventory = default_inventory("Rogue")
    campaign_id = db.create_campaign("Ashen Test", character, inventory, [], [])
    travel = resolve_travel("travel to the gate", "Blackthorn Village")
    assert travel is not None and travel["moved"]
    db.save(campaign_id, character, inventory, [], [], travel["location"], travel["event"])
    loaded = db.load(campaign_id)
    assert loaded["campaign"]["location"] == "The Old Gate"



def test_travel_targets_the_destination_after_an_intermediate_landmark():
    result = resolve_travel(
        "go through the gate to the inn",
        "Blackthorn Village",
    )

    assert result is not None
    assert result["location"] == "The Lantern Inn"
    assert result["moved"] is True


def test_travel_uses_the_first_reachable_destination_in_the_target_phrase():
    result = resolve_travel(
        "go to the inn through the gate",
        "Blackthorn Village",
    )

    assert result is not None
    assert result["location"] == "The Lantern Inn"
    assert result["moved"] is True


def test_defeated_enemy_only_awards_xp_once(monkeypatch):
    from models import Enemy
    monkeypatch.setattr("game_engine.roll_d20", lambda: 20)
    monkeypatch.setattr("game_engine.parse_damage", lambda _: 8)
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    enemy = Enemy("Ash Wraith", 1, 10, 2, 10)
    first = resolve_action("attack", character, inventory, enemy)
    assert first["xp_awarded"] == 100
    assert enemy.hp == 0
    second = resolve_action("attack", character, inventory, enemy)
    assert "xp_awarded" not in second
    assert "already defeated" in second["events"][0]


def test_healing_does_not_consume_unrelated_potions():
    from models import Item
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp -= 10
    inventory = [Item("Poison Potion", "Not medicine.", 1, "Consumable"),
                 Item("Health Potion", "Quest replica.", 1, "Quest Item")]
    result = resolve_action("drink health potion", character, inventory)
    assert character.hp == character.max_hp - 10
    assert all(item.quantity == 1 for item in inventory)
    assert "no health potion" in result["events"][0]
    inventory.extend(default_inventory("Warrior"))
    resolve_action("drink health potion", character, inventory)
    assert character.hp == character.max_hp
    assert inventory[3].quantity == 1


def test_combat_ignores_depleted_weapons(monkeypatch):
    from models import Enemy
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    inventory = default_inventory("Warrior")
    inventory[0].quantity = 0
    damage_dice = []
    monkeypatch.setattr("game_engine.roll_d20", lambda: 20)
    monkeypatch.setattr("game_engine.parse_damage", lambda dice: damage_dice.append(dice) or 1)
    resolve_action("attack", character, inventory, Enemy("Ash Wraith", 10, 10, 2, 10))
    assert damage_dice == ["1d6"]


def test_unarmed_attack_uses_strength_not_intelligence(monkeypatch):
    from models import Enemy
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.strength = 18
    character.intelligence = 8
    monkeypatch.setattr("game_engine.roll_d20", lambda: 10)
    monkeypatch.setattr("game_engine.parse_damage", lambda _: 2)
    enemy = Enemy("Ash Wraith", 10, 10, 2, 10)
    result = resolve_action("attack", character, [], enemy)
    assert "10 +4 = 14" in result["events"][0]
    assert enemy.hp == 4


def test_negated_actions_and_unrelated_words_do_not_attack(monkeypatch):
    from models import Enemy
    character = starting_character("Asha", "Human", "Warrior", "Adventurer")
    character.hp -= 5
    inventory = default_inventory("Warrior")
    enemy = Enemy("Ash Wraith", 10, 10, 2, 10)

    def unexpected_roll():
        raise AssertionError("No roll expected")

    monkeypatch.setattr("game_engine.roll_d20", unexpected_roll)
    for action in ("Don't attack", "Do not strike", "Never flee", "I admire the white wall", "Don’t drink a health potion", "I see a trunk", "I inspect the fleet", "I refuse the potion", "I see a potionhouse"):
        resolve_action(action, character, inventory, enemy)
    assert enemy.hp == 10
    assert inventory[1].quantity == 2
    assert character.hp == character.max_hp - 5
