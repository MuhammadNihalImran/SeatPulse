import math


def find_seats(table_center, seated, seat_count):
    """
    Determines which seat positions around table_center are taken in this frame.
    Seats are distributed radially around the table center.
    Returns a list of occupied seat indices (0 to seat_count - 1).
    """
    if not seated or seat_count <= 0:
        return []

    cx, cy = table_center
    step = 2 * math.pi / seat_count
    taken = set()

    for x, y in seated:
        angle = math.atan2(y - cy, x - cx)
        if angle < 0:
            angle += 2 * math.pi

        # Align so seat 0 is at top / north: offset by pi/2
        # angle_from_top = (angle + math.pi / 2) % (2 * math.pi)
        seat_index = int(round(angle / step)) % seat_count
        taken.add(seat_index)

    return list(taken)


def steady_seats(seat_scores, taken_now, target_count):
    """
    Smoothes seat occupation over consecutive frames to prevent flickering.
    Updates seat_scores in place and returns the top `target_count` seat indices.
    """
    if target_count <= 0 or not seat_scores:
        return []

    num_seats = len(seat_scores)
    target_count = min(target_count, num_seats)

    # Accumulate score for occupied seats, decay for vacant seats
    for i in range(num_seats):
        if i in taken_now:
            seat_scores[i] = min(1.0, seat_scores[i] + 0.15)
        else:
            seat_scores[i] = max(0.0, seat_scores[i] - 0.05)

    # Pick the top target_count seats with the highest scores
    ranked = sorted(range(num_seats), key=lambda i: seat_scores[i], reverse=True)
    return sorted(ranked[:target_count])

