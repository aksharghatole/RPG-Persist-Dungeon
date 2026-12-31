"""Compact, structured context for the Dungeon Master prompt."""
import json
import os
from typing import Any


DEFAULT_RECENT_MESSAGE_LIMIT = 20
MAX_RECENT_MESSAGE_LIMIT = 40


def get_recent_messages(messages: list[dict[str, Any]], limit: int | None = None) -> list[dict[str, Any]]:
    """Return a bounded tail of conversation history, including safe env fallbacks."""
    if limit is None:
        try:
            requested = int(os.getenv("MAX_RECENT_MESSAGES", str(DEFAULT_RECENT_MESSAGE_LIMIT)))
        except (TypeError, ValueError):
            requested = DEFAULT_RECENT_MESSAGE_LIMIT
    elif isinstance(limit, bool) or not isinstance(limit, int):
        requested = DEFAULT_RECENT_MESSAGE_LIMIT
    else:
        requested = limit

    bounded_limit = min(MAX_RECENT_MESSAGE_LIMIT, max(0, requested))
    return messages[-bounded_limit:] if bounded_limit else []


def get_encounter_context(state: dict[str, Any]) -> dict[str, Any] | None:
    """Expose only bounded, authoritative facts about the current encounter."""
    encounter = state.get("encounter")
    if not isinstance(encounter, dict):
        return None

    status = encounter.get("status")
    if not isinstance(status, str) or status not in {"active", "downed"}:
        return None

    enemy = encounter.get("enemy")
    if not isinstance(enemy, dict):
        return None

    name = enemy.get("name")
    hp = enemy.get("hp")
    max_hp = enemy.get("max_hp")
    turn = encounter.get("turn")
    if not isinstance(name, str) or not name.strip():
        return None
    if any(isinstance(value, bool) or not isinstance(value, int)
           for value in (hp, max_hp, turn)):
        return None
    if max_hp < 1 or hp < 0 or turn < 1:
        return None

    return {
        "status": status,
        "turn": min(turn, 9999),
        "enemy": {
            "name": name.strip()[:80],
            "hp": min(hp, max_hp),
            "max_hp": min(max_hp, 9999),
        },
    }


def get_relevant_memories(state: dict[str, Any]) -> dict[str, Any]:
    campaign = state.get("campaign")
    if not isinstance(campaign, dict):
        campaign = {}
    npcs = state.get("npcs")
    if not isinstance(npcs, list):
        npcs = []
    quests = state.get("quests")
    if not isinstance(quests, list):
        quests = []
    events = state.get("events")
    if not isinstance(events, list):
        events = []
    return {"location": campaign.get("location", "Blackthorn Village"),
            "npcs": npcs, "quests": quests,
            "events": events[-12:],
            "encounter": get_encounter_context(state)}


def get_inventory_context(state: dict[str, Any]) -> dict[str, Any]:
    """Expose held items safely, with an explicit indication of omitted entries."""
    inventory = state.get("inventory", [])
    if not isinstance(inventory, list):
        inventory = []

    held = []
    for item in inventory:
        if not isinstance(item, dict):
            continue
        quantity = item.get("quantity", 0)
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            continue
        name = item.get("name", "")
        item_type = item.get("item_type", "misc")
        held.append({
            "name": name[:120] if isinstance(name, str) else "",
            "quantity": quantity,
            "item_type": item_type[:40] if isinstance(item_type, str) else "misc",
        })

    return {
        "items": held[:40],
        "omitted_items": max(0, len(held) - 40),
    }


def build_ai_context(state: dict[str, Any], latest_action: str) -> str:
    return json.dumps({"character": state.get("character", {}), "world": get_relevant_memories(state),
                       "inventory": get_inventory_context(state),
                       "recent_conversation": get_recent_messages(state.get("messages", [])),
                       "player_action": latest_action}, indent=2)


def add_memory(state: dict[str, Any], text: str) -> None:
    state.setdefault("events", []).append({"text": text})


def update_memory(state: dict[str, Any], text: str) -> None:
    add_memory(state, text)


def _quest_display_name(quest: dict[str, Any]) -> str:
    """Return a bounded, human-readable name for partially migrated quest records."""
    name = quest.get("name")
    return name.strip()[:100] if isinstance(name, str) and name.strip() else "Unnamed quest"


def campaign_recap(state: dict[str, Any]) -> str:
    """Summarize persisted facts and turn the latest quest checkpoint into a safe next step."""
    campaign = state.get("campaign")
    if not isinstance(campaign, dict):
        campaign = {}
    location = campaign.get("location")
    lines = ["Campaign journal", f"Current location: {location or 'Not recorded'}"]
    raw_quests = state.get("quests")
    quests = [quest for quest in raw_quests
              if isinstance(quest, dict) and quest.get("status") in ("Active", "Mystery", "Completed")] \
        if isinstance(raw_quests, list) else []
    raw_npcs = state.get("npcs")
    people = [npc for npc in raw_npcs
              if isinstance(npc, dict) and isinstance(npc.get("name"), str) and npc["name"].strip()] \
        if isinstance(raw_npcs, list) else []
    lines.append("Known people:")
    lines.extend(
        f"- {npc['name'].strip()[:80]}"
        + (f" — {npc['role'].strip()[:60]}" if isinstance(npc.get("role"), str) and npc["role"].strip() else "")
        + (f" (last known: {npc['location'].strip()[:80]})" if isinstance(npc.get("location"), str) and npc["location"].strip() else "")
        for npc in people[:4]
    )
    if not people:
        lines.append("- No known people recorded.")
    lines.append("Known quests:")
    lines.extend(f"- {_quest_display_name(quest)} ({quest['status']})" for quest in quests[:8])
    if not quests:
        lines.append("- No known quests.")
    for quest in quests[:8]:
        objectives = quest.get("objectives", [])
        if isinstance(objectives, list):
            recorded = [item.strip()[:180] for item in objectives
                        if isinstance(item, str) and item.strip()]
            if recorded:
                lines.append(f"Latest progress for {_quest_display_name(quest)[:80]}: {recorded[-1]}")
    raw_events = state.get("events")
    events = [event["text"] for event in raw_events
              if isinstance(event, dict) and isinstance(event.get("text"), str) and event["text"].strip()] \
        if isinstance(raw_events, list) else []
    lines.append("Recent logged actions:")
    lines.extend(f"- {event[:180]}" for event in events[-5:])
    if not events:
        lines.append("- No actions recorded yet.")
    active_quest = next((quest for quest in quests
                         if quest.get("status") in ("Active", "Mystery")), None)
    if active_quest:
        name = _quest_display_name(active_quest)
        objectives = active_quest.get("objectives", [])
        has_checkpoint = isinstance(objectives, list) and any(
            isinstance(item, str) and item.strip() for item in objectives
        )
        if has_checkpoint:
            lines.append(
                f"Next action: Continue {name} from its latest recorded progress; "
                "use /quests to review objectives and /routes to choose a destination."
            )
        else:
            lines.append(
                f"Next action: Begin {name}; use /quests to review its objective and /routes to explore."
            )
    else:
        lines.append("Next actions: /look to inspect your surroundings; /routes to check mapped travel.")
    return "\n".join(lines)
