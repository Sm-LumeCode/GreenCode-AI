import html

def function_033(values, quote):
    """HTML-escape each text fragment with a fixed quote policy."""
    return [html.escape(value,quote=quote) for value in values]
