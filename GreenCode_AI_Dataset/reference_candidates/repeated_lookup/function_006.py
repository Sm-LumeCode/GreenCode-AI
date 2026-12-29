# Apply score events to a leaderboard.
def apply_score_events(leaderboard, events):
    """Add (player, points) events into leaderboard, mutating it."""
    for player, points in events:
        leaderboard[player] = leaderboard.get(player, 0) + points
    return leaderboard
