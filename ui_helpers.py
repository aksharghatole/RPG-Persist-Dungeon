"""Small deterministic presentation helpers for encounter controls."""


def encounter_input_placeholder(encounter: dict | None) -> str:
    """Tell players the valid next action without implying narration changes state."""
    if encounter and encounter.get("status") == "downed":
        return "You are downed — use a Health Potion to recover. You can also use /recap or /help."
    return "What do you do?"
