# Apply score events to a leaderboard.
def apply_score_events(leaderboard, events):
    """Add (player, points) events into leaderboard, mutating it."""
    for player, points in events:
        if player in leaderboard:
            leaderboard[player] = leaderboard[player] + points
        else:
            leaderboard[player] = points
    return leaderboard
