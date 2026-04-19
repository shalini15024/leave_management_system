def decide_leave(history, duration, last30, continuous, is_monday, is_friday):

    if last30 > 4:
        return "Rejected", 0.9

    if continuous == 1 and duration > 3:
        return "Rejected", 0.92

    if (is_monday or is_friday) and history > 3:
        return "Rejected", 0.88

    if history > 5 and duration > 5:
        return "Rejected", 0.95

    return None, None