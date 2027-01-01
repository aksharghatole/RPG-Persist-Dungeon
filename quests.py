"""Deterministic, persisted steps for the Missing Children story thread."""
import re

QUEST_NAME = "The Missing Children"
CLUES = (
    "Mira's lead: a blue ribbon was found near the Lantern Inn.",
    "Mira's account: the children followed a bell toward the chapel.",
    "Chapel clue: small footprints lead from the lower door toward the Wayside Shrine.",
)


def resolve_missing_children_action(action: str, location: str, quests: list[dict]) -> str | None:
    """Apply one authored quest transition; return None when the action is unrelated."""
    # Ignore malformed caller payloads rather than letting an invalid action or
    # quest container crash the game loop. Persisted entries inside a valid list
    # are handled individually below for backward-compatible save recovery.
    if not isinstance(action, str) or not isinstance(quests, list):
        return None

    # Older saves may contain non-dictionary entries in the quest list. Ignore
    # those entries rather than allowing one malformed record to block every quest.
    quest = next(
        (item for item in quests if isinstance(item, dict) and item.get("name") == QUEST_NAME),
        None,
    )
    if quest is None:
        return None
    if quest.get("status") == "Completed":
        return None

    phrase = " ".join(action.casefold().replace("’", "'").split()).strip(" .!?")
    # Quest transitions are authoritative: explicit refusals must never be
    # interpreted as consent merely because they contain a matching keyword.
    if re.search(
        r"\\b(?:don't|do not|never|can't|cannot|won't|will not|shouldn't|should not|"
        r"refuse(?: to)?|decline(?: to)?|choose not to|not willing to|would rather not|"
        r"not going to|unwilling to|prefer not to|would prefer not to|"
        r"don't intend to|do not intend to|don't plan to|do not plan to|"
        r"have no intention of|ain't going to)\\b",
        phrase,
    ):
        return None
    objectives = quest.setdefault("objectives", [])
    if not isinstance(objectives, list):
        objectives = []
        quest["objectives"] = objectives

    # Persisted objectives are untrusted campaign data. Only a contiguous prefix of
    # the authored clue chain counts as progress; a later clue must not unlock an
    # earlier transition or let a malformed save jump directly to the final choice.
    progress = 0
    while progress < len(CLUES) and CLUES[progress] in objectives:
        progress += 1
    if any(clue in objectives for clue in CLUES[progress + 1:]):
        return "The saved quest clues are out of order. No progress was changed; restore an earlier valid campaign save."

    if progress == 0 and any(term in phrase for term in (
        "investigate missing children", "look for missing children", "find the missing children"
    )):
        if location != "Blackthorn Village":
            return "The first lead begins in Blackthorn Village. Return there and ask about the missing children."
        objectives.append(CLUES[0])
        return "You ask around the square. Mira at the Lantern Inn found a blue ribbon near her door; she may know more."

    if progress == 1 and any(term in phrase for term in (
        "ask mira", "question mira", "speak to mira", "ask the innkeeper"
    )):
        if location != "The Lantern Inn":
            return "Mira is at the Lantern Inn. Travel there before asking her about the ribbon."
        objectives.append(CLUES[1])
        return "Mira remembers the children following a bell toward the chapel. She urges you to inspect the marks by its lower door."

    if progress == 2 and any(term in phrase for term in (
        "inspect the chalk marks", "search the chapel marks", "examine the lower door marks"
    )):
        if location != "The Chapel":
            return "The trail's marks are at the Chapel. Travel there before examining the lower door."
        objectives.append(CLUES[2])
        return "The small footprints lead toward the Wayside Shrine. You can follow them there, or return to Orin and organize a village search."

    if progress == 3:
        shrine_choice = any(term in phrase for term in (
            "follow the footprints", "follow the tracks", "search for the children"
        ))
        village_choice = any(term in phrase for term in (
            "organize a village search", "ask orin to lead a search", "organize the search"
        ))
        if shrine_choice:
            if location != "The Wayside Shrine":
                return "The footprints end at the Wayside Shrine. Travel there to follow them."
            quest["status"] = "Completed"
            quest["objectives"].append("Resolution: the children were found sheltering beside the shrine.")
            return "You follow the prints beyond the shrine stones and find the children sheltering from the storm. The Missing Children quest is complete."
        if village_choice:
            if location != "Blackthorn Village":
                return "Orin can organize the search from Blackthorn Village. Return to the square and ask him."
            quest["status"] = "Completed"
            quest["objectives"].append("Resolution: Orin's village search found the children safe near the old boundary stones.")
            return "Orin gathers the villagers and coordinates a search along the boundary stones. The children are found safe; The Missing Children quest is complete."

    return None
