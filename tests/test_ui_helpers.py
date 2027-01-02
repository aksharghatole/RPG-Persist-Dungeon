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


def test_event_markup_escapes_untrusted_html_and_attributes():
    from ui_helpers import event_markup

    markup = event_markup('</div><img src=x onerror="alert(1)">& more')

    assert '<img' not in markup
    assert 'onerror=' not in markup
    assert '&lt;/div&gt;&lt;img' in markup
    assert '&quot;alert(1)&quot;' in markup
    assert '&amp; more' in markup
