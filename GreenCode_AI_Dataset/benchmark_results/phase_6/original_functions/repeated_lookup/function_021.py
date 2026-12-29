"""RL_021: Count occurrences of each of the 4 cardinal compass directions.

Contract:
- Inputs: moves (list[str] from {'N','S','E','W'})
- Output: dict[str, int] with fixed keys 'N', 'S', 'E', 'W'.
- Note: C-level list.count on 4 fixed keys may outperform Python Counter on small inputs.
"""


def count_cardinal_moves(moves):
    return {
        "N": moves.count("N"),
        "S": moves.count("S"),
        "E": moves.count("E"),
        "W": moves.count("W"),
    }
