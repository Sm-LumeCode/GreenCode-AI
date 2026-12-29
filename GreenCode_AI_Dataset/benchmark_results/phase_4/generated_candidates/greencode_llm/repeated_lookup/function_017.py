if len(first) != len(second):
    return False
from collections import Counter
return Counter(first) == Counter(second)
