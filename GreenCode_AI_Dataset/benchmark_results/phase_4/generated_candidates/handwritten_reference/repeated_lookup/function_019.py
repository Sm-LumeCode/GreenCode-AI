def assign_letter_grades(scores, brackets):
    if not scores:
        return []
    if not brackets:
        return ["F"] * len(scores)
    cache = {}
    grades = []
    for score in scores:
        cached = cache.get(score)
        if cached is None:
            letter = "F"
            for min_score, label in brackets:
                if score >= min_score:
                    letter = label
                    break
            cache[score] = letter
            cached = letter
        grades.append(cached)
    return grades
