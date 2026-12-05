from game_engine import available_routes, describe_location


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


def test_location_inspection_is_authored_and_unknown_places_stay_generic():
    assert "black carvings" in describe_location("The Old Gate").lower()
    assert "blue cloth" in describe_location("The Wayside Shrine").lower()
    assert describe_location("Unmapped Ruins") == "You see no familiar landmarks here."
