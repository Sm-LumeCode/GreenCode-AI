"""RL_023: Map priority codes to numeric weights using a tiny parallel list.

Contract:
- Inputs: codes (list[str]), code_names (list[str]), weights (list[int])
- Output: list[int] (0 if code not in code_names; first occurrence wins).
- Note: For tiny 4-element code_names, building a dict may cost more on small inputs.
"""


def map_priority_weights(codes, code_names, weights):
    out = []
    for code in codes:
        if code in code_names:
            out.append(weights[code_names.index(code)])
        else:
            out.append(0)
    return out
