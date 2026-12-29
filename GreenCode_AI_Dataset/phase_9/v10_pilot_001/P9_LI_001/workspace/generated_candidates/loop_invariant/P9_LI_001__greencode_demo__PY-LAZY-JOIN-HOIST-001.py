def render_station_receipts(stations, tariff):
    """Render station labels with the shared tariff suffix."""
    if (type(stations) not in (list, tuple) or type(tariff) not in (list, tuple)
            or any(type(value) is not str for value in stations)
            or any(type(value) is not str for value in tariff)):
        out = []
        for station in stations:
            suffix = " / ".join(tariff)
            out.append(station + suffix)
        return out
    out = []
    suffix_ready = False
    suffix = None
    for station in stations:
        if not suffix_ready:
            suffix = " / ".join(tariff)
            suffix_ready = True
        out.append(station + suffix)
    return out
