def count_array_inversions(values):
    def _sort_count(arr):
        n = len(arr)
        if n <= 1:
            return arr, 0
        mid = n // 2
        left, lc = _sort_count(arr[:mid])
        right, rc = _sort_count(arr[mid:])
        merged = []
        i = j = 0
        inv = lc + rc
        len_l = len(left)
        while i < len_l and j < len(right):
            if left[i] <= right[j]:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                inv += len_l - i
                j += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged, inv

    _, total = _sort_count(list(values))
    return total
