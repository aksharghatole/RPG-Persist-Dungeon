"""Small encounter lifecycle for authored Blackthorn exploration."""
import re
from typing import Any, Callable

from game_engine import resolve_action, roll_d20
from models import Character, Enemy, Item

NONCOMBAT_RESOLUTION_LABELS = {"Persuad", "Convinc", "Search", "Inspect", "Decipher"}
NONCOMBAT_RESOLUTION_XP = 50
TERMINAL_ENCOUNTER_STATUSES = {"escaped", "defeated", "resolved"}
VALID_ENCOUNTER_STATUSES = TERMINAL_ENCOUNTER_STATUSES | {"active", "downed"}


def _validated_enemy(encounter: Any) -> tuple[str, Enemy] | None:
    """Decode persisted encounter data without trusting stale or malformed saves."""
    if not isinstance(encounter, dict):
        return None
    status = encounter.get("status", "active")
    turn = encounter.get("turn", 1)
    raw_enemy = encounter.get("enemy")
    if not isinstance(status, str) or status not in VALID_ENCOUNTER_STATUSES:
        return None
    if isinstance(turn, bool) or not isinstance(turn, int) or not 1 <= turn <= 1_000_000:
        return None
    if not isinstance(raw_enemy, dict):
        return None
    name = raw_enemy.get("name")
    hp, maximum = raw_enemy.get("hp"), raw_enemy.get("max_hp")
    attack, defense = raw_enemy.get("attack"), raw_enemy.get("defense")
    damage = raw_enemy.get("damage", "1d6")
    description = raw_enemy.get("description", "")
    if not isinstance(name, str) or not name.strip() or len(name) > 120:
        return None
    numeric = (hp, maximum, attack, defense)
    if any(isinstance(value, bool) or not isinstance(value, int) for value in numeric):
        return None
    if maximum < 1 or not 0 <= hp <= maximum or not 0 <= attack <= 100 or not 0 <= defense <= 100:
        return None
    damage_match = re.fullmatch(r"(\d+)d(\d+)(?:\+(\d+))?", damage) if isinstance(damage, str) and len(damage) <= 20 else None
    if damage_match is None or int(damage_match.group(1)) > 20 or int(damage_match.group(2)) > 100 or int(damage_match.group(3) or 0) > 1000:
        return None
        return None
    if not isinstance(description, str) or len(description) > 500:
        return None
    return status, Enemy(name, hp, maximum, attack, defense, damage, description)


def _invalid_encounter_result(encounter: Any) -> dict[str, Any]:
    return {
        "events": ["The saved encounter data is invalid. No turn was consumed; reload or restore a valid campaign save."],
        "encounter": encounter,
        "xp_awarded": 0,
    }


def start_encounter(location: str) -> dict[str, Any] | None:
    if location != "The Wayside Shrine":
        return None
    enemy = Enemy("Ash Wraith", 18, 18, 2, 12, "1d6",
                  "A figure of cinders peels itself from the shrine's shadow.")
    return {"enemy": enemy.__dict__, "turn": 1, "status": "active"}


def resolve_encounter_turn(action: str, character: Character, inventory: list[Item],
                           encounter: dict[str, Any], roller: Callable[[], int] = roll_d20) -> dict[str, Any]:
    validated = _validated_enemy(encounter)
    if validated is None:
        return _invalid_encounter_result(encounter)
    status, enemy = validated
    recovering = status == "downed"
    if recovering:
        if not re.search(r"\b(?:use|drink|consume)\b.*\bhealth\s+potion\b", action, re.IGNORECASE):
            return {"events": ["You are downed. Use a Health Potion to recover; other actions cannot be taken."],
                    "encounter": encounter, "xp_awarded": 0}
        result = resolve_action(action, character, inventory)
        events = list(result["events"])
        if not any("use a Health Potion" in event for event in events):
            return {"events": events, "encounter": encounter, "xp_awarded": 0}
    elif status in TERMINAL_ENCOUNTER_STATUSES:
        return {
            "events": [f"This encounter has already ended ({status}); no further action or reward can be claimed."],
            "encounter": None,
            "xp_awarded": 0,
        }
    else:
        result = resolve_action(action, character, inventory, enemy)
        events = list(result["events"])

    if recovering:
        events.append("You regain consciousness and struggle back to your feet.")
    if not events:
        return {
            "events": ["That action does not resolve during this encounter. Try attacking, using an ability, or fleeing."],
            "encounter": encounter,
            "xp_awarded": 0,
        }
    if not recovering and any("You escape." in event for event in events):
        encounter["status"] = "escaped"
        return {"events": events, "encounter": None, "xp_awarded": 0}
    if not recovering and enemy.hp <= 0:
        encounter["status"] = "defeated"
        return {"events": events, "encounter": None, "xp_awarded": result.get("xp_awarded", 0)}
    if not recovering and any(label in event and "SUCCESS" in event
           for label in NONCOMBAT_RESOLUTION_LABELS for event in events):
        encounter["status"] = "resolved"
        events.append("Your approach turns the Ash Wraith aside. The shrine is safe for now.")
        return {"events": events, "encounter": None, "xp_awarded": NONCOMBAT_RESOLUTION_XP}
    if character.hp > 0 and events:
        defense = 10 + max(0, (character.dexterity - 10) // 2)
        total = roller() + enemy.attack
        if total >= defense:
            from game_engine import parse_damage
            damage = parse_damage(enemy.damage)
            character.hp = max(0, character.hp - damage)
            events.append(f"{enemy.name} strikes back for {damage} damage. You have {character.hp}/{character.max_hp} HP.")
        else:
            events.append(f"{enemy.name}'s counterattack misses.")
    encounter["enemy"] = enemy.__dict__
    encounter["turn"] = int(encounter.get("turn", 1)) + 1
    if character.hp <= 0:
        encounter["status"] = "downed"
        events.append("You are downed. The encounter remains in your journal; your campaign is not erased.")
    else:
        encounter["status"] = "active"
    return {"events": events, "encounter": encounter, "xp_awarded": result.get("xp_awarded", 0)}


def encounter_status(encounter: dict[str, Any]) -> str:
    """Return a concise, player-facing summary of the persisted encounter state."""
    validated = _validated_enemy(encounter)
    if validated is None:
        return "INVALID · Saved encounter data needs recovery; no turn will be consumed."
    status, enemy = validated
    name, hp, maximum = enemy.name, enemy.hp, enemy.max_hp
    turn = encounter.get("turn", 1)
    if status == "downed":
        return f"DOWNED · {name} remains nearby ({hp}/{maximum} HP) · Turn {turn}. Use a Health Potion to recover."
    return f"{status.upper()} · {name} ({hp}/{maximum} HP) · Turn {turn}."
