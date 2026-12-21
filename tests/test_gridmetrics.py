import sqlite3
import pytest
from pipeline.gridmetrics import true_first_pick, pick_position_profile

@pytest.fixture
def conn():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
    CREATE TABLE grid_drafts(
      series_id TEXT, game_id TEXT, seq INTEGER, action TEXT,
      team_name TEXT, side TEXT, character TEXT,
      PRIMARY KEY(series_id, game_id, seq)
    );
    """)
    # Add some sample data
    # Team A: 3 initial games
    data = [
        # Game 1: Team A blue side. Picks: 1, 4, 5, 8, 9
        ("s1", "g1", 1, "pick", "Team A", "blue", "Lee Sin"),
        ("s1", "g1", 2, "pick", "Team B", "red", "Orianna"),
        ("s1", "g1", 3, "pick", "Team B", "red", "Viego"),
        ("s1", "g1", 4, "pick", "Team A", "blue", "Jinx"),
        ("s1", "g1", 5, "pick", "Team A", "blue", "Thresh"),
        
        # Game 2: Team A blue side
        ("s2", "g1", 1, "pick", "Team A", "blue", "Lee Sin"),
        ("s2", "g1", 2, "pick", "Team C", "red", "Leona"),
        
        # Game 3: Team A red side. Picks: 2, 3, 6, 7, 10
        ("s1", "g2", 1, "pick", "Team B", "blue", "Renekton"),
        ("s1", "g2", 2, "pick", "Team A", "red", "Ezreal"),
        ("s1", "g2", 3, "pick", "Team A", "red", "Braum"),
        ("s1", "g2", 4, "pick", "Team B", "blue", "Kaisa"),
    ]
    conn.executemany("INSERT INTO grid_drafts VALUES (?,?,?,?,?,?,?)", data)
    return conn

def test_true_first_pick(conn):
    res = true_first_pick(conn, "Team A")
    assert res["drafts"] == 3
    assert res["top_first_pick"] == "Lee Sin"
    assert res["top_rate"] == 0.667 # 2/3
    assert res["distinct"] == 2 # Lee Sin, Ezreal

def test_pick_position_profile(conn):
    # Lee Sin already has 2 games (pos 1 in both)
    # Add 3 more games with Lee Sin at different positions
    data = [
        # Game 4: Team A blue side. Lee Sin at seq 1 (pos 1)
        ("s3", "g1", 1, "pick", "Team A", "blue", "Lee Sin"),
        ("s3", "g1", 4, "pick", "Team A", "blue", "Jinx"),
        
        # Game 5: Team A blue side. Lee Sin at seq 4 (pos 2)
        ("s4", "g1", 1, "pick", "Team A", "blue", "Jinx"),
        ("s4", "g1", 4, "pick", "Team A", "blue", "Lee Sin"),
        ("s4", "g1", 5, "pick", "Team A", "blue", "Thresh"),
        
        # Game 6: Team A blue side. Lee Sin at seq 8 (pos 4)
        ("s5", "g1", 1, "pick", "Team A", "blue", "Jinx"),
        ("s5", "g1", 4, "pick", "Team A", "blue", "Thresh"),
        ("s5", "g1", 5, "pick", "Team A", "blue", "Ashe"),
        ("s5", "g1", 8, "pick", "Team A", "blue", "Lee Sin"),
        ("s5", "g1", 9, "pick", "Team A", "blue", "Braum"),
    ]
    conn.executemany("INSERT INTO grid_drafts VALUES (?,?,?,?,?,?,?)", data)
    
    # Lee Sin picks: 
    # g1s1: pos 1
    # g1s2: pos 1
    # s3g1: pos 1
    # s4g1: pos 2
    # s5g1: pos 4
    # Total Lee Sin games: 5. Positions: [1, 1, 1, 2, 4]
    # Avg pick slot: (1+1+1+2+4)/5 = 9/5 = 1.8
    # early_rate (pos <= 2): 4/5 = 0.8
    # late_rate (pos >= 4): 1/5 = 0.2
    
    res = pick_position_profile(conn, "Team A")
    assert "Lee Sin" in res
    assert res["Lee Sin"]["games"] == 5
    assert res["Lee Sin"]["avg_pick_slot"] == 1.8
    assert res["Lee Sin"]["early_rate"] == 0.8
    assert res["Lee Sin"]["late_rate"] == 0.2
    
    # Ezreal only has 1 game, should not be in result
    assert "Ezreal" not in res
