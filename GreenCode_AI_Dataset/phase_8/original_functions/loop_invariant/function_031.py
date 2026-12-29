import unicodedata

def function_031(values, form):
    """Normalize Unicode strings using one fixed normalization form."""
    return [unicodedata.normalize(form,value) for value in values]
