import os
import json
import asyncio
import random
from datetime import datetime
from typing import List, Any
from dotenv import load_dotenv
from src.types import Config


def load_config() -> Config:
    """Load configuration from .env file"""
    load_dotenv()

    api_id = int(os.getenv("TELEGRAM_API_ID", "0"))
    api_hash = os.getenv("TELEGRAM_API_HASH", "")
    phone = os.getenv("TELEGRAM_PHONE", "")

    if not api_id or not api_hash or not phone:
        raise ValueError(
            "Missing required env vars: TELEGRAM_API_ID, TELEGRAM_API_HASH, TELEGRAM_PHONE"
        )

    return Config(
        api_id=api_id,
        api_hash=api_hash,
        phone=phone,
        output_dir=os.getenv("OUTPUT_DIR", "./exports"),
        delay_ms=int(os.getenv("DELAY_BETWEEN_REQUESTS_MS", "2000")),
        jitter_ms=int(os.getenv("DELAY_JITTER_MS", "1000")),
        max_groups=int(os.getenv("MAX_GROUPS", "0")),
        max_members_per_group=int(os.getenv("MAX_MEMBERS_PER_GROUP", "0")),
        dry_run=os.getenv("DRY_RUN", "false").lower() == "true",
    )


async def safe_delay(config: Config, label: str = "") -> None:
    """Wait with jitter to avoid rate limiting"""
    jitter = random.randint(0, config.jitter_ms)
    total_delay = (config.delay_ms + jitter) / 1000.0  # Convert to seconds
    if label:
        log("DELAY", f"{label}: waiting {total_delay:.2f}s...")
    await asyncio.sleep(total_delay)


def sanitize_filename(filename: str) -> str:
    """Remove invalid characters from filenames"""
    sanitized = filename
    for char in ['/', '\\', '?', '%', '*', ':', '|', '"', '<', '>']:
        sanitized = sanitized.replace(char, '_')
    sanitized = sanitized.replace(' ', '_')
    return sanitized[:200]


def ensure_output_dir(output_dir: str) -> None:
    """Create output directory if it doesn't exist"""
    if not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)
        log("OUTPUT", f"Created directory: {output_dir}")


def save_json(filepath: str, data: Any, dry_run: bool = False) -> None:
    """Save data to JSON file"""
    if dry_run:
        log("DRY-RUN", f"Would save to: {filepath}")
        data_str = json.dumps(data, indent=2)[:200]
        log("DRY-RUN", f"Data: {data_str}...")
        return

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    log("SAVED", filepath)


def deduplicate_members(members: List[dict]) -> List[dict]:
    """Remove duplicate members based on telegram_username"""
    seen = set()
    deduplicated = []
    for member in members:
        key = member.get("telegram_username") or f"user_{random.random()}"
        if key not in seen:
            seen.add(key)
            deduplicated.append(member)
    return deduplicated


def log(level: str, message: str) -> None:
    """Log message with timestamp"""
    timestamp = datetime.utcnow().isoformat() + "Z"
    print(f"[{timestamp}] [{level}] {message}")


def load_exclude_list(filename: str = "exclude_list.json") -> set:
    """Load exclude list from JSON file if it exists"""
    if not os.path.exists(filename):
        return set()

    try:
        with open(filename, 'r', encoding='utf-8') as f:
            excludes = json.load(f)

        # Normalize handles: remove @ prefix if present
        normalized = set()
        for handle in excludes:
            if isinstance(handle, str):
                # Remove @ prefix if present
                clean_handle = handle.lstrip('@')
                normalized.add(clean_handle)

        if normalized:
            log("INFO", f"Loaded exclude list with {len(normalized)} handle(s)")
        return normalized

    except json.JSONDecodeError:
        log("WARN", f"Invalid JSON in {filename}, ignoring exclude list")
        return set()
    except Exception as error:
        log("WARN", f"Error loading exclude list: {error}")
        return set()
