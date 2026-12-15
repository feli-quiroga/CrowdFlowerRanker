# Defines a proximity function that calculates the smallest window size that contains all query terms in the document body. The function returns the magnitude of the query divided by the window size
def proximity(query_terms, body_hits):
    if not query_terms or not body_hits:
        return float('inf')

    # Create a list of all positions of the query terms in the document body
    positions = []
    for term in query_terms:
        if term in body_hits:
            positions.extend(body_hits[term])

    if not positions:
        return float('inf')

    # Sort the positions to find the smallest window
    positions.sort()

    # Initialize variables to find the smallest window
    min_window_size = float('inf')

    # Use a sliding window approach to find the smallest window containing all query terms
    left = 0
    right = 0
    term_count = {term: 0 for term in query_terms}
    unique_terms_in_window = 0

    while right < len(positions):
        # Expand the window by moving the right pointer
        term_at_right = next((term for term in query_terms if positions[right] in body_hits.get(term, [])), None)
        if term_at_right is not None:
            term_count[term_at_right] += 1
            if term_count[term_at_right] == 1:
                unique_terms_in_window += 1

        # Contract the window by moving the left pointer when all terms are included
        while unique_terms_in_window == len(query_terms) and left <= right:
            current_window_size = positions[right] - positions[left] + 1
            if current_window_size < min_window_size:
                min_window_size = current_window_size

            term_at_left = next((term for term in query_terms if positions[left] in body_hits.get(term, [])), None)
            if term_at_left is not None:
                term_count[term_at_left] -= 1
                if term_count[term_at_left] == 0:
                    unique_terms_in_window -= 1

            left += 1

        right += 1

    if min_window_size == float('inf'):
        return float('inf')
    return len(query_terms) / min_window_size