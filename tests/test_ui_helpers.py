from ui_helpers import encounter_input_placeholder


def test_active_encounter_keeps_normal_action_prompt():
    assert encounter_input_placeholder({"status": "active"}) == "What do you do?"


def test_no_encounter_keeps_normal_action_prompt():
    assert encounter_input_placeholder(None) == "What do you do?"


def test_downed_encounter_explains_recovery_and_safe_commands():
    prompt = encounter_input_placeholder({"status": "downed"})
    assert "use a Health Potion to recover" in prompt
    assert "/recap" in prompt
    assert "/help" in prompt
