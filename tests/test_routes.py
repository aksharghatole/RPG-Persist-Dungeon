from game_engine import available_routes, describe_location, resolve_inspection, resolve_route_inspection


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


def test_clear_natural_language_inspection_uses_current_location_without_moving():
    result = resolve_inspection("  What do I see?  ", "The Lantern Inn")

    assert result == {
        "location": "The Lantern Inn",
        "description": describe_location("The Lantern Inn"),
    }
    assert resolve_inspection("look around", "The Old Gate")["location"] == "The Old Gate"
    assert resolve_inspection("Where am I?", "The Chapel") == {
        "location": "The Chapel",
        "description": describe_location("The Chapel"),
    }


def test_ambiguous_inspection_phrases_are_left_for_the_dm():
    assert resolve_inspection("look at the locked door", "The Chapel") is None

def test_natural_language_route_questions_list_only_reachable_destinations():
    assert resolve_route_inspection("Where can I go?", "Blackthorn Village") == (
        "Available routes from Blackthorn Village: The Old Gate, The Lantern Inn, The Chapel"
    )
    assert resolve_route_inspection("show routes", "The Wayside Shrine") == (
        "Available routes from The Wayside Shrine: The Ashen Road"
    )
    assert resolve_route_inspection("where can I go", "Unmapped Ruins") == "No mapped routes from Unmapped Ruins."
    assert resolve_route_inspection("what should I do?", "Blackthorn Village") is None

def test_compound_travel_request_requires_one_destination():
    from game_engine import resolve_travel

    cases = (
        ("go to the inn, then the chapel", ("The Lantern Inn", "The Chapel")),
        ("go to the gate and the inn", ("The Old Gate", "The Lantern Inn")),
        ("travel to the chapel or the gate", ("The Chapel", "The Old Gate")),
    )
    for action, destinations in cases:
        result = resolve_travel(action, "Blackthorn Village")
        assert result["moved"] is False
        assert result["location"] == "Blackthorn Village"
        assert result["event"].startswith("Choose one destination:")
        for destination in destinations:
            assert destination in result["event"]
