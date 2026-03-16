import time
import requests
import pandas as pd
from utils import get_env
import logging

logger = logging.getLogger(__name__)

KTYPE_MAP = {"5m": 2, "1h": 5}

def fetch_kline(symbol, region, ktype_str, limit, base_url, et=None):
    """Fetch kline data from iTick API. Returns list of raw bar dicts."""
    token = get_env("ITICK_API_TOKEN")
    ktype = KTYPE_MAP[ktype_str]
    params = {
        "region": region,
        "code": symbol,
        "kType": ktype,
        "limit": limit,
    }
    if et is not None:
        params["et"] = et
    headers = {"token": token}
    try:
        resp = requests.get(base_url, params=params, headers=headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") not in (0, 200, "0", "200"):
            if "data" not in data:
                logger.warning(f"API error for {symbol} {ktype_str}: {data}")
                return []
        bars = data.get("data", [])
        if bars is None:
            return []
        return bars
    except Exception as e:
        logger.error(f"Failed to fetch {symbol} {ktype_str}: {e}")
        return []

def bars_to_df(bars):
    """Convert raw bars to a clean DataFrame."""
    if not bars:
        return pd.DataFrame()
    df = pd.DataFrame(bars)
    rename = {"t": "datetime", "o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"}
    df.rename(columns={k: v for k, v in rename.items() if k in df.columns}, inplace=True)
    for col in ["open", "high", "low", "close", "volume"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "datetime" in df.columns:
        df["datetime"] = pd.to_numeric(df["datetime"], errors="coerce")
        if df["datetime"].iloc[0] > 1e12:
            df["datetime"] = pd.to_datetime(df["datetime"], unit="ms", utc=True)
        else:
            df["datetime"] = pd.to_datetime(df["datetime"], unit="s", utc=True)
    if "tu" in bars[0]:
        df["turnover"] = pd.to_numeric(df.get("tu", 0), errors="coerce")
    df.drop_duplicates(subset=["datetime"], keep="last", inplace=True)
    df.sort_values("datetime", inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df

def fetch_full_kline(symbol, region, ktype_str, need_bars, base_url):
    """Fetch enough bars with pagination via et param."""
    all_bars = []
    et = None
    max_per_req = 500 if ktype_str == "1h" else 2000
    retries = 0
    while len(all_bars) < need_bars and retries < 10:
        limit = min(max_per_req, need_bars - len(all_bars) + 50)
        bars = fetch_kline(symbol, region, ktype_str, limit, base_url, et=et)
        if not bars:
            break
        all_bars = bars + all_bars
        oldest_t = bars[0].get("t")
        if oldest_t is not None:
            et = int(oldest_t) - 1
        else:
            break
        if len(bars) < limit:
            break
        retries += 1
        time.sleep(0.15)
    seen = set()
    unique = []
    for b in all_bars:
        t = b.get("t")
        if t not in seen:
            seen.add(t)
            unique.append(b)
    unique.sort(key=lambda x: x.get("t", 0))
    return unique[-need_bars:] if len(unique) > need_bars else unique
