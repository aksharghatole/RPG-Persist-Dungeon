import pytest

from game_engine import resolve_travel


@pytest.mark.parametrize('action', [
    'go to the inn if it is open',
    'go to the inn rather than the chapel',
    'go to the gate, not the inn',
    'enter the chapel unless it is locked',
])
def test_conditional_target_requires_clarification(action):
    result = resolve_travel(action, 'Blackthorn Village')
    assert result['moved'] is False
    assert result['location'] == 'Blackthorn Village'


def test_explicit_target_still_moves():
    result = resolve_travel('go to the inn', 'Blackthorn Village')
    assert result['moved'] is True
    assert result['location'] == 'The Lantern Inn'
