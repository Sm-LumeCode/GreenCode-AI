stopwords = set(["a", "an", "the", "of", "to"])
return [word for word in sentence.lower().split() if word not in stopwords]