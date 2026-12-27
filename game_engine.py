"""Deterministic RPG mechanics. AI output never mutates these values directly."""
import random
import re
from math import floor
from typing import Any

from models import Character, Enemy, Item


LOCATION_ROUTES = {
    "Blackthorn Village": {"gate": "The Old Gate", "inn": "The Lantern Inn", "chapel": "The Chapel"},
    "The Old Gate": {"village": "Blackthorn Village", "road": "The Ashen Road"},
    "The Lantern Inn": {"village": "Blackthorn Village"},
    "The Chapel": {"village": "Blackthorn Village"},
    "The Ashen Road": {"gate": "The Old Gate", "shrine": "The Wayside Shrine"},
    "The Wayside Shrine": {"road": "The Ashen Road"},
}


LOCATION_DESCRIPTIONS = {
    "Blackthorn Village": "Rain-dark cottages cluster around a cold square. The Old Gate, Lantern Inn, and Chapel are marked on the muddy lanes.",
    "The Old Gate": "The gate's black carvings hold rainwater. Beyond it, the Ashen Road disappears into low mist.",
    "The Lantern Inn": "A single amber lamp burns over the inn door. Wet bootprints lead inside, then stop beside the hearth.",
    "The Chapel": "The chapel bell hangs still. Fresh scratches mark the sealed lower door, and ash gathers on its stone step.",
    "The Ashen Road": "Grey ash drifts across the ruts. A broken milestone points back toward the Old Gate and onward to the Wayside Shrine.",
    "The Wayside Shrine": "A weather-worn shrine stands beside the road. Its offering bowl is empty, but a strip of blue cloth is caught beneath it.",
}


def describe_location(location: str) -> str:
    """Return authored, deterministic detail for a mapped campaign location."""
    return LOCATION_DESCRIPTIONS.get(location, "You see no familiar landmarks here.")


def resolve_inspection(action: str, current_location: str) -> dict[str, str] | None:
    """Resolve only clear inspection phrases; leave open-ended actions to the DM."""
    phrase = re.sub(r"[.!?]+$", "", " ".join(action.strip().casefold().split())).strip()
    if phrase not in {"look around", "inspect surroundings", "what do i see", "where am i"}:
        return None
    return {
        "location": current_location,
        "description": describe_location(current_location),
    }


def available_routes(current_location: str) -> list[str]:
    """Return authored destinations reachable from the current location."""
    return list(LOCATION_ROUTES.get(current_location, {}).values())


def resolve_route_inspection(action: str, current_location: str) -> str | None:
    """Resolve explicit route questions without asking the narrator to invent paths."""
    phrase = re.sub(r"[.!?]+$", "", " ".join(action.strip().casefold().split())).strip()
    if phrase not in {
        "where can i go",
        "what routes are available",
        "what routes are here",
        "show routes",
        "what paths are available",
    }:
        return None
    routes = available_routes(current_location)
    if not routes:
        return f"No mapped routes from {current_location}."
    return f"Available routes from {current_location}: " + ", ".join(routes)

def resolve_travel(action: str, current_location: str) -> dict[str, Any] | None:
    """Resolve explicit travel against the authored route graph; narration cannot move players."""
    lowered = action.strip().lower().replace("’", "\'")
    if re.match(r"^(?:if|unless|suppose|imagine|what\s+if)\b", lowered):
        return None
    if re.match(r"^(?:can|could|should|would|may)\s+(?:i|we)\b|^(?:how|where|why|when)\b", lowered):
        return None
    if re.search(r"\b(?:do not|don't|never)\s+(?:want to\s+)?(?:go|travel|head|walk|enter)\b", lowered):
        return None
    if not re.search(r"\b(?:go|travel|head|walk)\b.*\b(?:to|into)\b|\benter\s+", lowered):
        return None
    routes = LOCATION_ROUTES.get(current_location)
    if routes is None:
        return {"location": current_location, "moved": False,
                "event": "No mapped routes are available from this location."}

    # Ignore landmarks mentioned before the final travel connector, then choose the
    # first reachable destination named by the player in that target phrase.
    target_match = re.search(
        r"\b(?:go|travel|head|walk)\b.*\b(?:to|into)\b(.*)$|\benter\s+(.*)$",
        lowered,
    )
    target = next((part for part in target_match.groups() if part is not None), lowered) if target_match else lowered
    # A negated or conditional target is not an authoritative travel instruction.
    if re.search(r"\b(?:not|never|unless|if|except|instead of|rather than)\b", target):
        return {"location": current_location, "moved": False,
                "event": "Please choose one explicit destination without conditions."}
    matches = [
        (match.start(), destination)
        for alias, destination in routes.items()
        for match in re.finditer(rf"\b{re.escape(alias)}\b", target)
        # A named landmark introduced by "through", "via", or "past" is
        # part of the route description, not a second requested destination.
        if not re.search(r"\b(?:through|via|past|by)\s+(?:(?:the|a|an)\s+)?$", target[:match.start()])
    ]
    destinations = {destination for _, destination in matches}
    if len(destinations) > 1:
        # Never partially execute a compound journey. The player must choose a
        # single destination so a phrase like "go to the inn, then the chapel"
        # cannot silently move only to the first stop.
        return {"location": current_location, "moved": False,
                "event": "Choose one destination: " + ", ".join(sorted(destinations)) + "."}
    destination = min(matches, key=lambda item: item[0])[1] if matches else None
    if destination is None:
        options = ", ".join(routes.values())
        return {"location": current_location, "moved": False,
                "event": f"No matching route from {current_location}. Available routes: {options}."}
    return {"location": destination, "moved": True, "event": f"You travel from {current_location} to {destination}."}

def roll_dice(sides: int, count: int = 1) -> int:
    if sides not in (4, 6, 8, 10, 12, 20) or count < 1:
        raise ValueError("Unsupported dice configuration")
    return sum(random.randint(1, sides) for _ in range(count))


def roll_d20() -> int:
    return roll_dice(20)


def ability_modifier(stat: int) -> int:
    return floor((stat - 10) / 2)


def xp_to_next_level(level: int) -> int:
    return level * 300


def award_xp(character: Character, amount: int) -> list[str]:
    messages = []
    character.xp += max(0, amount)
    while character.xp >= xp_to_next_level(character.level):
        character.xp -= xp_to_next_level(character.level)
        character.level += 1
        character.max_hp += 5
        character.hp = character.max_hp
        messages.append(f"Level up! You are now level {character.level}.")
    return messages


def starting_character(name: str, race: str, character_class: str, background: str, custom: str = "") -> Character:
    character = Character(name=name.strip() or "Unnamed Hero", race=race, character_class=character_class,
                          background=background, custom_description=custom)
    for stat, amount in {"Elf": {"dexterity": 2, "intelligence": 1}, "Dwarf": {"constitution": 2, "strength": 1},
        "Orc": {"strength": 2, "constitution": 1}, "Halfling": {"dexterity": 2, "charisma": 1},
        "Dragonborn": {"strength": 2, "charisma": 1}, "Tiefling": {"intelligence": 1, "charisma": 2}}.get(race, {}).items():
        setattr(character, stat, getattr(character, stat) + amount)
    for stat, amount in {"Warrior": {"strength": 2, "constitution": 1}, "Mage": {"intelligence": 2, "wisdom": 1},
        "Rogue": {"dexterity": 2, "charisma": 1}, "Ranger": {"dexterity": 2, "wisdom": 1},
        "Paladin": {"strength": 1, "charisma": 2}, "Cleric": {"wisdom": 2, "constitution": 1},
        "Warlock": {"charisma": 2, "intelligence": 1}}.get(character_class, {}).items():
        setattr(character, stat, getattr(character, stat) + amount)
    character.max_hp = 20 + character.constitution
    character.hp = character.max_hp
    character.gold = 30 if background in ("Noble", "Merchant") else 20
    return character


def default_inventory(character_class: str) -> list[Item]:
    weapon = "Spellbook" if character_class == "Mage" else "Iron Sword"
    damage = "1d6" if weapon == "Spellbook" else "1d8"
    return [Item(weapon, "A reliable starting weapon.", item_type="Weapon", damage=damage),
            Item("Health Potion", "Restores 10 HP.", 2, "Consumable"),
            Item("Old Map", "A weathered map marked with a black symbol.", 1, "Quest Item")]


def parse_damage(expression: str) -> int:
    match = re.fullmatch(r"(\d+)d(\d+)(?:\+(\d+))?", expression.lower().strip())
    if not match:
        return 0
    return roll_dice(int(match.group(2)), int(match.group(1))) + int(match.group(3) or 0)


def ability_for_action(action: str) -> tuple[str, str] | None:
    rules = (("persuad", "CHA"), ("convinc", "CHA"), ("intimidat", "STR"), ("sneak", "DEX"),
             ("hide", "DEX"), ("climb", "STR"), ("search", "WIS"), ("inspect", "WIS"),
             ("cast", "INT"), ("decipher", "INT"))
    for word, stat in rules:
        if word in action.lower():
            return word, stat
    return None


def resolve_action(action: str, character: Character, inventory: list[Item], enemy: Enemy | None = None) -> dict[str, Any]:
    result: dict[str, Any] = {"events": [], "enemy": enemy, "inventory": inventory, "character": character}
    lowered = action.lower().replace("’", "'")
    if re.search(r"\b(?:do not|don't|never)\s+(?:attack|strike|hit|swing|cast|drink|use|consume|run|flee|escape)\b", lowered):
        return result
    if enemy and re.search(r"\b(?:attack|strike|hit|swing|fireball)\b", lowered):
        if enemy.hp <= 0:
            result["events"].append(f"{enemy.name} is already defeated.")
            return result
        weapon = next((item for item in inventory if item.item_type.lower() == "weapon" and item.quantity > 0), None)
        attack_roll = roll_d20()
        modifier = ability_modifier(character.intelligence if weapon and weapon.name == "Spellbook" else character.strength)
        total = attack_roll + modifier
        result["events"].append(f"Attack roll: {attack_roll} {modifier:+d} = {total} vs Defense {enemy.defense}")
        if total >= enemy.defense:
            damage = parse_damage(weapon.damage if weapon else "1d6") + max(0, modifier)
            enemy.hp = max(0, enemy.hp - damage)
            result["events"].append(f"Hit for {damage} damage. {enemy.name}: {enemy.hp}/{enemy.max_hp} HP.")
            if enemy.hp == 0:
                result["events"].append(f"{enemy.name} is defeated.")
                result["xp_awarded"] = 100
        else:
            result["events"].append("The attack misses.")
        return result
    if enemy and re.search(r"\b(?:run|flee|escape)\b", lowered):
        roll = roll_d20() + ability_modifier(character.dexterity)
        result["events"].append(f"Escape check: {roll} vs 12. " + ("You escape." if roll >= 12 else "You fail to get away."))
        return result
    if re.search(r"\b(?:drink|use|consume)\b", lowered) and re.search(r"\bpotion\b", lowered):
        potion = next((item for item in inventory if item.name.strip().casefold() == "health potion" and item.item_type.casefold() == "consumable" and item.quantity > 0), None)
        if potion and character.hp < character.max_hp:
            healed = min(10, character.max_hp - character.hp)
            character.hp += healed
            potion.quantity -= 1
            result["events"].append(f"You use a Health Potion and recover {healed} HP.")
        elif potion:
            result["events"].append("You are already at full health; the potion is not used.")
        else:
            result["events"].append("You have no health potion.")
        return result
    ability = ability_for_action(action)
    if ability:
        label, stat_name = ability
        stat = character.stats()[stat_name]
        roll = roll_d20()
        difficulty = 14
        total = roll + ability_modifier(stat)
        result["events"].append(f"{label.title()} check: {roll} {ability_modifier(stat):+d} = {total} vs {difficulty}. "
                                 + ("SUCCESS" if total >= difficulty else "FAILURE"))
    return result
