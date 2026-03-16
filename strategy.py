from zigzag import find_swing_points, label_structure
from cot_detector import detect_cots, filter_failed_cots
import logging

logger = logging.getLogger(__name__)

def get_1h_direction(df_1h, left=2, right=2, failed_bars=3):
    """Determine 1H main direction from latest valid COT."""
    if df_1h.empty or len(df_1h) < 10:
        return "NONE", None

    swings = find_swing_points(df_1h, left, right)
    swings = label_structure(swings)
    cots = detect_cots(df_1h, swings)
    valid_cots = filter_failed_cots(df_1h, cots, failed_bars)

    if not valid_cots:
        return "NONE", None

    latest = valid_cots[-1]
    if latest["type"] == "COT_UP":
        return "UP", latest
    elif latest["type"] == "COT_DOWN":
        return "DOWN", latest
    return "NONE", None

def get_5m_cot(df_5m, direction, left=2, right=2, max_age_bars=50):
    """Check if 5M has a recent COT in the same direction as 1H.
    The matching COT must be the LATEST COT overall (not just latest of that type).
    If a newer opposite COT exists, the signal is invalidated.
    """
    if df_5m.empty or len(df_5m) < 10:
        return None

    swings = find_swing_points(df_5m, left, right)
    swings = label_structure(swings)
    cots = detect_cots(df_5m, swings)

    if not cots:
        return None

    latest_cot = cots[-1]

    target = "COT_UP" if direction == "UP" else "COT_DOWN"
    if latest_cot["type"] != target:
        return None

    cutoff_idx = len(df_5m) - 1 - max_age_bars
    if latest_cot["trigger_idx"] < cutoff_idx:
        return None

    return latest_cot

def compute_status(df_1h, df_5m, config):
    """Compute the signal status for one product."""
    zz = config.get("zigzag", {})
    left = zz.get("left", 2)
    right = zz.get("right", 2)
    failed_bars = config.get("cot_failed_bars", 3)
    max_age = config.get("m5_cot_max_age_bars", 50)

    direction, h1_cot = get_1h_direction(df_1h, left, right, failed_bars)

    detail = {
        "h1_direction": direction,
        "h1_cot": h1_cot,
        "m5_cot": None,
        "status": "NEUTRAL",
    }

    if direction == "NONE":
        return "NEUTRAL", detail

    m5_cot = get_5m_cot(df_5m, direction, left, right, max_age)
    detail["m5_cot"] = m5_cot

    if m5_cot is None:
        return "NEUTRAL", detail

    if direction == "UP":
        detail["status"] = "WATCH_LONG"
        return "WATCH_LONG", detail
    elif direction == "DOWN":
        detail["status"] = "WATCH_SHORT"
        return "WATCH_SHORT", detail

    return "NEUTRAL", detail
