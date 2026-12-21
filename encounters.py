"""Small encounter lifecycle for authored Blackthorn exploration."""
from typing import Any, Callable

from game_engine import resolve_action, roll_d20
from models import Character, Enemy, Item


def start_encounter(location: str) -> dict[str, Any] | None:
    if location != "The Wayside Shrine":
        return None
    enemy = Enemy("Ash Wraith", 18, 18, 2, 12, "1d6",
                  "A figure of cinders peels itself from the shrine's shadow.")
    return {"enemy": enemy.__dict__, "turn": 1, "status": "active"}


def resolve_encounter_turn(action: str, character: Character, inventory: list[Item],
                           encounter: dict[str, Any], roller: Callable[[], int] = roll_d20) -> dict[str, Any]:
    if encounter.get("status") == "downed":
        return {"events": ["You are downed and cannot act until recovery is implemented."], "encounter": encounter, "xp_awarded": 0}
    enemy = Enemy(**encounter["enemy"])
    result = resolve_action(action, character, inventory, enemy)
    events = list(result["events"])
    if any("You escape." in event for event in events):
        encounter["status"] = "escaped"
        return {"events": events, "encounter": None, "xp_awarded": 0}
    if enemy.hp <= 0:
        encounter["status"] = "defeated"
        return {"events": events, "encounter": None, "xp_awarded": result.get("xp_awarded", 0)}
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
    return {"events": events, "encounter": encounter, "xp_awarded": result.get("xp_awarded", 0)}
