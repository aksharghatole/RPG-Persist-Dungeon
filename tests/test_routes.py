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
