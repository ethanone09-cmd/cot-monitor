import requests
import logging
from utils import get_env

logger = logging.getLogger(__name__)

def send_slack(message):
    """Send a message to Slack via webhook."""
    url = get_env("SLACK_WEBHOOK_URL", "")
    if not url:
        logger.warning("SLACK_WEBHOOK_URL not set, skipping notification.")
        return False
    try:
        resp = requests.post(url, json={"text": message},
                             headers={"Content-Type": "application/json"},
                             timeout=10)
        if resp.status_code == 200:
            logger.info("Slack notification sent.")
            return True
        else:
            logger.warning(f"Slack returned {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Slack send failed: {e}")
        return False

def fmt_time(dt):
    """Format datetime to clean UTC string."""
    if dt is None:
        return "N/A"
    try:
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return str(dt).replace("+00:00", " UTC")

def format_signal_message(symbol, status, detail):
    """Format a human-readable signal message."""
    from datetime import datetime, timezone

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    direction = detail.get("h1_direction", "?")
    h1_cot = detail.get("h1_cot")
    m5_cot = detail.get("m5_cot")

    h1_time = fmt_time(h1_cot["trigger_datetime"]) if h1_cot else "N/A"
    m5_time = fmt_time(m5_cot["trigger_datetime"]) if m5_cot else "N/A"

    emoji = "\U0001f7e2" if status == "WATCH_LONG" else "\U0001f534"
    lines = [
        f"{emoji} *{symbol}* \u2192 *{status}*",
        f"  \U0001f4c5 Scan Time: {now_utc}",
        f"  1H Direction: {direction}",
        f"  1H COT Time: {h1_time}",
        f"  5M COT Time: {m5_time}",
    ]
    return "\n".join(lines)
