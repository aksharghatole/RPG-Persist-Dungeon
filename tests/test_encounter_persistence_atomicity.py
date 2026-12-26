import pytest

from database import Database
from game_engine import default_inventory, starting_character
from models import Quest


def make_campaign(db):
    hero = starting_character("Asha", "Human", "Warrior", "Adventurer")
    campaign_id = db.create_campaign("Ashen Kingdom", hero, default_inventory("Warrior"), [], [
        Quest("The Missing Children", "Find the children.", "Active")
    ])
    return campaign_id, hero


def test_save_commits_encounter_with_campaign_snapshot(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    campaign_id, hero = make_campaign(db)
    hero.hp -= 4
    encounter = {"enemy": {"name": "Ash Wraith", "hp": 12}, "turn": 2, "status": "active"}

    db.save(campaign_id, hero, default_inventory("Warrior"), [], [], "The Wayside Shrine",
            "Encounter turn", encounter=encounter)

    restored = db.load(campaign_id)
    assert restored["character"]["hp"] == hero.hp
    assert restored["campaign"]["location"] == "The Wayside Shrine"
    assert restored["encounter"] == encounter
    assert restored["events"][-1]["text"] == "Encounter turn"


def test_encounter_write_failure_rolls_back_campaign_state(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    campaign_id, hero = make_campaign(db)
    before = db.load(campaign_id)
    hero.hp -= 7
    encounter = {"enemy": {"name": "Ash Wraith", "hp": 10}, "turn": 3, "status": "active"}

    with db.connect() as connection:
        connection.execute("""
            CREATE TRIGGER reject_encounter_write BEFORE INSERT ON encounters
            BEGIN SELECT RAISE(ABORT, 'simulated encounter storage failure'); END;
        """)

    with pytest.raises(Exception, match="simulated encounter storage failure"):
        db.save(campaign_id, hero, default_inventory("Warrior"), [], [], "The Wayside Shrine",
                "Should roll back", encounter=encounter)

    after = db.load(campaign_id)
    assert after["character"] == before["character"]
    assert after["campaign"]["location"] == before["campaign"]["location"]
    assert after["encounter"] is None
    assert after["events"] == before["events"]


def test_save_clears_encounter_in_same_transaction(tmp_path):
    db = Database(tmp_path / "campaigns.db")
    campaign_id, hero = make_campaign(db)
    encounter = {"enemy": {"name": "Ash Wraith", "hp": 0}, "turn": 3, "status": "defeated"}
    db.save(campaign_id, hero, default_inventory("Warrior"), [], [], "The Wayside Shrine",
            encounter=encounter)
    db.save(campaign_id, hero, default_inventory("Warrior"), [], [], "The Wayside Shrine",
            "Encounter ended", encounter=None)
    assert db.load(campaign_id)["encounter"] is None
