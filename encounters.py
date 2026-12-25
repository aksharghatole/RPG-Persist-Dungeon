"""Small encounter lifecycle for authored Blackthorn exploration."""
import re
from typing import Any, Callable

from game_engine import resolve_action, roll_d20
from models import Character, Enemy, Item

NONCOMBAT_RESOLUTION_LABELS = {"Persuad", "Convinc", "Search", "Inspect", "Decipher"}
NONCOMBAT_RESOLUTION_XP = 50
TERMINAL_ENCOUNTER_STATUSES = {"escaped", "defeated", "resolved"}


def start_encounter(location: str) -> dict[str, Any] | None:
    if location != "The Wayside Shrine":
        return None
    enemy = Enemy("Ash Wraith", 18, 18, 2, 12, "1d6",
                  "A figure of cinders peels itself from the shrine's shadow.")
    return {"enemy": enemy.__dict__, "turn": 1, "status": "active"}


def resolve_encounter_turn(action: str, character: Character, inventory: list[Item],
                           encounter: dict[str, Any], roller: Callable[[], int] = roll_d20) -> dict[str, Any]:
    status = encounter.get("status")
    recovering = status == "downed"
    if recovering:
        if not re.search(r"\\b(?:use|drink|consume)\\b.*\\bhealth\\s+potion\\b", action, re.IGNORECASE):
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
        enemy = Enemy(**encounter["enemy"])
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
        enemy = Enemy(**encounter["enemy"])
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
    enemy = encounter.get("enemy", {})
    name = str(enemy.get("name", "Unknown threat"))
    hp = max(0, int(enemy.get("hp", 0)))
    maximum = max(1, int(enemy.get("max_hp", 1)))
    turn = max(1, int(encounter.get("turn", 1)))
    status = encounter.get("status", "active")
    if status == "downed":
        return f"DOWNED · {name} remains nearby ({hp}/{maximum} HP) · Turn {turn}. Use a Health Potion to recover."
    return f"{status.upper()} · {name} ({hp}/{maximum} HP) · Turn {turn}."
