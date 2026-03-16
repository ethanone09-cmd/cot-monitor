import os
import yaml
from dotenv import load_dotenv

load_dotenv()

def load_config(path="config.yaml"):
    with open(path, "r") as f:
        return yaml.safe_load(f)

def get_env(key, default=None):
    val = os.getenv(key, default)
    if val is None:
        raise ValueError(f"Environment variable {key} is not set")
    return val

def get_all_symbols(config):
    """Return list of (symbol, region) from config."""
    result = []
    for group_name, group in config["products"].items():
        region = group.get("region", "GB")
        for sym in group["symbols"]:
            result.append({"symbol": sym, "region": region, "group": group_name})
    return result
