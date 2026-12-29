import decimal
import json

def function_035(values):
    """Parse JSON records using a fixed Decimal float parser."""
    decoder = json.JSONDecoder(parse_float=decimal.Decimal)
    return [decoder.decode(value) for value in values]
