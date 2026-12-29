# Pick the winner of a vote.
def election_winner(votes):
    """Return the most common vote, breaking ties by first appearance."""
    if not votes:
        return None
    return max(dict.fromkeys(votes), key=votes.count)
