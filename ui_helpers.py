"""Small deterministic presentation helpers for encounter controls."""

import html


def encounter_input_placeholder(encounter: dict | None) -> str:
    """Tell players the valid next action without implying narration changes state."""
    if encounter and encounter.get("status") == "downed":
        return "You are downed — use a Health Potion to recover. You can also use /recap or /help."
    return "What do you do?"


def event_markup(content: object) -> str:
    """Render a system event while escaping untrusted persisted/player text."""
    return '<div class="event">GAME EVENT<br>' + html.escape(str(content), quote=True) + '</div>'
