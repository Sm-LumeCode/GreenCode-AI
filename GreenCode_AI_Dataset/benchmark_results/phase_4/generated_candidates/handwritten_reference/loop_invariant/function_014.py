def calibrate_signal_samples(samples, metadata):
    if not samples:
        return []
    mult = metadata["gain"] * metadata["scale"]
    offset = metadata["offset"]
    return [round(s * mult + offset, 4) for s in samples]
