def render_station_receipts(stations, tariff):
    """Render station labels with the shared tariff suffix."""
    out = []
    for station in stations:
        suffix = " / ".join(tariff)
        out.append(station + suffix)
    return out
