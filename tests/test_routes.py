from game_engine import available_routes


def test_available_routes_follow_current_location():
    assert available_routes("Blackthorn Village") == [
        "The Old Gate",
        "The Lantern Inn",
        "The Chapel",
    ]
    assert available_routes("The Ashen Road") == [
        "The Old Gate",
        "The Wayside Shrine",
    ]


def test_unknown_location_has_no_authored_routes():
    assert available_routes("Unmapped Ruins") == []


def test_travel_requires_a_complete_route_alias():
    from game_engine import resolve_travel

    assert resolve_travel("go to gatehouse", "Blackthorn Village")["moved"] is False
    assert resolve_travel("go to gate", "Blackthorn Village")["location"] == "The Old Gate"



def test_unresolved_action_requests_clarification_without_calling_provider(monkeypatch):
    from ai_dm import narrate

    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    state = {"campaign": {"location": "The Lantern Inn"}}

    response = narrate(state, "do something mysterious", [])

    assert response.startswith("At The Lantern Inn, I couldn't resolve")
    assert "nothing changes yet" in response
    assert "Try describing a specific approach" in response
