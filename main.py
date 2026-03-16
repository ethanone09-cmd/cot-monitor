#!/usr/bin/env python3
"""COT Monitor — Multi-product 1H + 5M Structure Monitor"""

import time
import logging
from datetime import datetime, timezone

from utils import load_config, get_all_symbols
from data_fetcher import fetch_full_kline, bars_to_df
from strategy import compute_status
from notifier import send_slack, format_signal_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("main")

# Global state: symbol -> last_status
state_cache = {}

def scan_all(config):
    """Run one full scan across all products."""
    symbols = get_all_symbols(config)
    base_url = config["api"]["base_url"]
    h1_limit = config["kline_limits"]["h1"]
    m5_limit = config["kline_limits"]["m5"]

    logger.info(f"=== Scan started at {datetime.now(timezone.utc).isoformat()} | {len(symbols)} products ===")

    results = []

    for item in symbols:
        sym = item["symbol"]
        region = item["region"]

        try:
            bars_1h = fetch_full_kline(sym, region, "1h", h1_limit, base_url)
            df_1h = bars_to_df(bars_1h)

            bars_5m = fetch_full_kline(sym, region, "5m", m5_limit, base_url)
            df_5m = bars_to_df(bars_5m)

            # Drop the last bar (potentially incomplete)
            if len(df_1h) > 1:
                df_1h = df_1h.iloc[:-1].reset_index(drop=True)
            if len(df_5m) > 1:
                df_5m = df_5m.iloc[:-1].reset_index(drop=True)

            status, detail = compute_status(df_1h, df_5m, config)

            prev = state_cache.get(sym, "NEUTRAL")
            logger.info(f"  {sym}: {status} (prev={prev}) | 1H={detail['h1_direction']}")

            if status != prev and status in ("WATCH_LONG", "WATCH_SHORT"):
                msg = format_signal_message(sym, status, detail)
                logger.info(f"  >>> Signal change: {sym} {prev} -> {status}")
                send_slack(msg)

            results.append({"symbol": sym, "status": status, "prev": prev})
            state_cache[sym] = status

            time.sleep(0.2)  # rate limit
        except Exception as e:
            logger.error(f"  Error processing {sym}: {e}", exc_info=True)
            results.append({"symbol": sym, "status": "ERROR", "prev": state_cache.get(sym, "NEUTRAL")})

    # Send summary with new/continuing tags
    total = len(results)

    def fmt_group(target):
        items = []
        for r in results:
            if r["status"] == target:
                tag = " \U0001f195" if r["prev"] != target else " \U0001f504"
                items.append(r["symbol"] + tag)
        return items

    watch_long = fmt_group("WATCH_LONG")
    watch_short = fmt_group("WATCH_SHORT")
    neutral = [r["symbol"] for r in results if r["status"] == "NEUTRAL"]

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary_lines = [
        f"\U0001f4ca *Scan Summary* | {now_utc}",
        f"  Total: {total} products",
        f"  \U0001f7e2 WATCH_LONG ({len(watch_long)}): {', '.join(watch_long) if watch_long else 'None'}",
        f"  \U0001f534 WATCH_SHORT ({len(watch_short)}): {', '.join(watch_short) if watch_short else 'None'}",
        f"  \u26aa NEUTRAL ({len(neutral)}): {', '.join(neutral) if neutral else 'None'}",
    ]
    summary_msg = "\n".join(summary_lines)
    send_slack(summary_msg)
    logger.info(summary_msg)

    logger.info("=== Scan complete ===\n")

def wait_for_next_5m():
    """Sleep until the next 5-minute boundary + small buffer."""
    now = datetime.now(timezone.utc)
    seconds_past = now.minute % 5 * 60 + now.second
    wait = 5 * 60 - seconds_past + 5  # 5s buffer after candle close
    if wait <= 5:
        wait += 300
    return wait

def main():
    config = load_config()
    interval = config.get("scan_interval_seconds", 300)

    logger.info("COT Monitor starting...")
    logger.info(f"Scan interval: {interval}s (aligned to 5M close)")

    # Initial scan
    scan_all(config)

    # Loop aligned to 5-minute boundaries
    while True:
        wait = wait_for_next_5m()
        logger.info(f"Next scan in {wait}s")
        time.sleep(wait)
        try:
            config = load_config()  # hot reload config
            scan_all(config)
        except Exception as e:
            logger.error(f"Scan loop error: {e}", exc_info=True)
            time.sleep(30)

if __name__ == "__main__":
    main()
