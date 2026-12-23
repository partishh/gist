"""Minimal stateless configuration for Gist."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_DIR / ".env")


def _parse_vip_senders(raw: str) -> dict[str, str]:
    mapping: dict[str, str] = {}
    for entry in raw.split(","):
        parts = [p.strip() for p in entry.split(":") if p.strip()]
        if len(parts) >= 2:
            role = parts[-1]
            for identifier in parts[:-1]:
                mapping[identifier.lstrip("@").lower()] = role
    return mapping


def _safe_timezone(raw: str) -> str:
    tz_name = (raw or "Asia/Kolkata").strip()
    try:
        ZoneInfo(tz_name)
        return tz_name
    except (ZoneInfoNotFoundError, ValueError):
        return "Asia/Kolkata"


@dataclass
class Settings:
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.8-flash"
    telegram_group_id: str = ""
    batch_max_messages: int = 30
    backfill_limit: int = 50
    timezone: str = "Asia/Kolkata"
    vip_senders: dict[str, str] = field(default_factory=dict)
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""
    cron_secret: str = ""

    @property
    def gemini_configured(self) -> bool:
        return bool(self.gemini_api_key)

    @property
    def supabase_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)

    @property
    def supabase_admin_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_service_role_key)


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite",
        gemini_fallback_model=os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.8-flash").strip()
        or "gemini-3.8-flash",
        batch_max_messages=max(5, int(os.getenv("BATCH_MAX_MESSAGES", "30"))),
        backfill_limit=max(10, int(os.getenv("BACKFILL_LIMIT", "50"))),
        timezone=_safe_timezone(os.getenv("TIMEZONE", "Asia/Kolkata")),
        vip_senders=_parse_vip_senders(os.getenv("VIP_SENDERS", "")),
        supabase_url=(os.getenv("SUPABASE_URL") or os.getenv("VITE_SUPABASE_URL") or "").strip().rstrip("/"),
        supabase_anon_key=(os.getenv("SUPABASE_ANON_KEY") or os.getenv("VITE_SUPABASE_ANON_KEY") or "").strip(),
        supabase_service_role_key=os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip(),
        cron_secret=(os.getenv("CRON_SECRET") or os.getenv("SECRET_SYNC_TOKEN") or "").strip(),
    )
