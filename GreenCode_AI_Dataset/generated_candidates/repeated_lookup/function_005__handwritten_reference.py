# Pick the winner of a vote.
def election_winner(votes):
    """Return the most common vote, breaking ties by first appearance."""
    if not votes:
        return None
    counts = {}
    for vote in votes:
        counts[vote] = counts.get(vote, 0) + 1
    best_vote = None
    best_count = -1
    for vote, count in counts.items():
        if count > best_count:
            best_count = count
            best_vote = vote
    return best_vote
