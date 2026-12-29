"""LI_014: Apply gain and DC offset from sensor calibration metadata to samples.

Contract:
- Inputs: samples (list[int | float]), metadata (dict with 'gain', 'scale', 'offset')
- Output: list[float] where each entry is round(s * (gain * scale) + offset, 4).
- Edge cases: empty samples returns [] even if metadata is missing keys.
- Note: Small-input overhead test (arithmetic invariant is very cheap).
"""


def calibrate_signal_samples(samples, metadata):
    output = []
    for s in samples:
        mult = metadata["gain"] * metadata["scale"]
        offset = metadata["offset"]
        output.append(round(s * mult + offset, 4))
    return output
