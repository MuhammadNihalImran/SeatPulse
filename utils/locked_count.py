from collections import Counter


def update_locked_count(locked, recent_counts, up_frames):
  # Stage 1: Going up (examine last 2 seconds)
  recent_slice = list(recent_counts)[-up_frames:]
  if recent_slice:
    steady = Counter(recent_slice).most_common(1)[0][0]
    if steady > locked:
      return steady

  # Stage 2: Going down (examine entire 10 seconds history)
  highest = max(recent_counts)
  if highest < locked:
    return highest

  return locked