import json

from memory import build_ai_context


def test_narrator_inventory_excludes_consumed_items():
    state = {"inventory": [
        {"name": "Health Potion", "quantity": 0, "item_type": "consumable"},
        {"name": "Sword", "quantity": 1, "item_type": "weapon"},
    ]}
    context = json.loads(build_ai_context(state, "inspect"))
    assert context["inventory"] == {
        "items": [{"name": "Sword", "quantity": 1, "item_type": "weapon"}],
        "omitted_items": 0,
    }
    assert len(state["inventory"]) == 2


def test_narrator_inventory_is_bounded_and_missing_inventory_is_empty():
    state = {"inventory": [
        {"name": "x" * 200, "quantity": 1} for _ in range(45)
    ]}
    inventory = json.loads(build_ai_context(state, "look"))["inventory"]
    assert len(inventory["items"]) == 40
    assert inventory["omitted_items"] == 5
    assert len(inventory["items"][0]["name"]) == 120
    assert json.loads(build_ai_context({}, "look"))["inventory"] == {
        "items": [], "omitted_items": 0,
    }
