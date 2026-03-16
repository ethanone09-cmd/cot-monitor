def detect_cots(df, swings):
    """Detect COT events from labeled swing points.
    COT_UP: close breaks above most recent LH high.
    COT_DOWN: close breaks below most recent HL low.
    """
    cots = []
    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    n = len(df)

    points_by_idx = {}
    for s in swings:
        points_by_idx[s["idx"]] = s

    last_lh_price = None
    last_lh_idx = None
    last_hl_price = None
    last_hl_idx = None

    for i in range(n):
        if i in points_by_idx:
            p = points_by_idx[i]
            if p.get("label") == "LH":
                last_lh_price = highs[p["idx"]]
                last_lh_idx = p["idx"]
            elif p.get("label") == "HL":
                last_hl_price = lows[p["idx"]]
                last_hl_idx = p["idx"]

        if last_lh_price is not None and closes[i] > last_lh_price:
            cots.append({
                "type": "COT_UP",
                "trigger_idx": i,
                "trigger_datetime": df.iloc[i]["datetime"],
                "trigger_close": closes[i],
                "trigger_high": highs[i],
                "trigger_low": lows[i],
                "ref_swing_idx": last_lh_idx,
                "ref_price": last_lh_price,
            })
            last_lh_price = None
            last_lh_idx = None

        if last_hl_price is not None and closes[i] < last_hl_price:
            cots.append({
                "type": "COT_DOWN",
                "trigger_idx": i,
                "trigger_datetime": df.iloc[i]["datetime"],
                "trigger_close": closes[i],
                "trigger_high": highs[i],
                "trigger_low": lows[i],
                "ref_swing_idx": last_hl_idx,
                "ref_price": last_hl_price,
            })
            last_hl_price = None
            last_hl_idx = None

    return cots


def filter_failed_cots(df, cots, failed_bars=3):
    """Filter failed COTs and restore consumed LH/HL for re-detection.
    If a COT fails, the LH/HL is restored and available for next breakout.
    """
    if not cots:
        return []

    closes = df["close"].values
    highs = df["high"].values
    lows = df["low"].values
    n = len(df)

    # First pass: mark failed
    for cot in cots:
        idx = cot["trigger_idx"]
        failed = False
        check_end = min(idx + failed_bars + 1, n)

        if cot["type"] == "COT_UP":
            for j in range(idx + 1, check_end):
                if closes[j] < cot["trigger_low"]:
                    failed = True
                    break
        else:
            for j in range(idx + 1, check_end):
                if closes[j] > cot["trigger_high"]:
                    failed = True
                    break

        cot["failed"] = failed

    has_failed = any(c["failed"] for c in cots)
    if not has_failed:
        return cots

    # Re-detect with failed COTs ignored: LH/HL restored after failed COT
    from zigzag import find_swing_points, label_structure
    swings = label_structure(find_swing_points(df))

    points_by_idx = {}
    for s in swings:
        points_by_idx[s["idx"]] = s

    failed_triggers = set()
    for c in cots:
        if c["failed"]:
            failed_triggers.add(c["trigger_idx"])

    final_cots = []
    last_lh_price = None
    last_lh_idx = None
    last_hl_price = None
    last_hl_idx = None

    for i in range(n):
        if i in points_by_idx:
            p = points_by_idx[i]
            if p.get("label") == "LH":
                last_lh_price = highs[p["idx"]]
                last_lh_idx = p["idx"]
            elif p.get("label") == "HL":
                last_hl_price = lows[p["idx"]]
                last_hl_idx = p["idx"]

        if last_lh_price is not None and closes[i] > last_lh_price:
            cot = {
                "type": "COT_UP",
                "trigger_idx": i,
                "trigger_datetime": df.iloc[i]["datetime"],
                "trigger_close": closes[i],
                "trigger_high": highs[i],
                "trigger_low": lows[i],
                "ref_swing_idx": last_lh_idx,
                "ref_price": last_lh_price,
            }
            if i in failed_triggers:
                cot["failed"] = True
                continue
            else:
                failed = False
                check_end = min(i + failed_bars + 1, n)
                for j in range(i + 1, check_end):
                    if closes[j] < lows[i]:
                        failed = True
                        break
                if failed:
                    cot["failed"] = True
                    continue
                else:
                    cot["failed"] = False
                    final_cots.append(cot)
                    last_lh_price = None
                    last_lh_idx = None

        if last_hl_price is not None and closes[i] < last_hl_price:
            cot = {
                "type": "COT_DOWN",
                "trigger_idx": i,
                "trigger_datetime": df.iloc[i]["datetime"],
                "trigger_close": closes[i],
                "trigger_high": highs[i],
                "trigger_low": lows[i],
                "ref_swing_idx": last_hl_idx,
                "ref_price": last_hl_price,
            }
            if i in failed_triggers:
                cot["failed"] = True
                continue
            else:
                failed = False
                check_end = min(i + failed_bars + 1, n)
                for j in range(i + 1, check_end):
                    if closes[j] > highs[i]:
                        failed = True
                        break
                if failed:
                    cot["failed"] = True
                    continue
                else:
                    cot["failed"] = False
                    final_cots.append(cot)
                    last_hl_price = None
                    last_hl_idx = None

    return final_cots
