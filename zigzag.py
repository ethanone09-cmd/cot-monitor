import pandas as pd

def find_swing_points(df, left=2, right=2):
    """Find confirmed swing highs and lows using left-N right-N.
    Returns list of dicts: {index, datetime, type('high'/'low'), price}
    Only uses completed bars (right bars must exist).
    """
    highs = df["high"].values
    lows = df["low"].values
    n = len(df)
    swings = []

    for i in range(left, n - right):
        is_sh = True
        for j in range(i - left, i + right + 1):
            if j == i:
                continue
            if highs[i] < highs[j]:
                is_sh = False
                break
        if is_sh:
            swings.append({
                "idx": i,
                "datetime": df.iloc[i]["datetime"],
                "type": "high",
                "price": highs[i],
            })

        is_sl = True
        for j in range(i - left, i + right + 1):
            if j == i:
                continue
            if lows[i] > lows[j]:
                is_sl = False
                break
        if is_sl:
            swings.append({
                "idx": i,
                "datetime": df.iloc[i]["datetime"],
                "type": "low",
                "price": lows[i],
            })

    swings.sort(key=lambda x: x["idx"])
    return swings

def label_structure(swings):
    """Label each swing point as HH/LH/HL/LL."""
    last_high = None
    last_low = None

    for s in swings:
        if s["type"] == "high":
            if last_high is None:
                s["label"] = "HH"
            elif s["price"] >= last_high:
                s["label"] = "HH"
            else:
                s["label"] = "LH"
            last_high = s["price"]
        else:
            if last_low is None:
                s["label"] = "LL"
            elif s["price"] >= last_low:
                s["label"] = "HL"
            else:
                s["label"] = "LL"
            last_low = s["price"]

    return swings
