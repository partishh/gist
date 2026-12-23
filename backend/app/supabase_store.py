"""Supabase PostgREST storage & background cron sync orchestration."""

from __future__ import annotations

import asyncio
import gzip
import json
import logging
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from .config import Settings
from .gemini_extractor import GeminiRateLimitError
from .telegram_sync import sync_stateless_groups

logger = logging.getLogger(__name__)


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError:
        return None


class SupabaseRestClient:
    """Minimal dependency-free Supabase PostgREST client using the service role key."""

    def __init__(self, supabase_url: str, service_role_key: str) -> None:
        self.base_url = supabase_url.rstrip("/")
        self.service_role_key = service_role_key

    def _request_sync(
        self,
        method: str,
        path_and_query: str,
        payload: Any = None,
        prefer: str | None = None,
    ) -> Any:
        url = f"{self.base_url}/rest/v1/{path_and_query.lstrip('/')}"
        headers = {
            "apikey": self.service_role_key,
            "Authorization": f"Bearer {self.service_role_key}",
            "Accept": "application/json",
            "Accept-Encoding": "gzip",
        }
        data: bytes | None = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        if prefer:
            headers["Prefer"] = prefer

        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                raw_bytes = resp.read()
                if resp.headers.get("Content-Encoding", "").lower() == "gzip":
                    raw_bytes = gzip.decompress(raw_bytes)
                raw = raw_bytes.decode("utf-8")
                return json.loads(raw) if raw else None
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")[:300]
            raise RuntimeError(f"Supabase REST {exc.code}: {body}") from exc

    async def list_background_workspaces(self) -> list[dict[str, Any]]:
        rows = await asyncio.to_thread(
            self._request_sync,
            "GET",
            "user_workspaces?background_sync_enabled=eq.true&select=user_id,timezone,credentials,groups,last_synced_at",
        )
        return rows if isinstance(rows, list) else []

    async def acquire_sync_lock(self, user_id: str, lease_seconds: int = 75) -> dict[str, Any] | None:
        now_dt = datetime.now(UTC)
        now_iso = now_dt.isoformat()
        lease_iso = (now_dt + timedelta(seconds=lease_seconds)).isoformat()
        uid = urllib.parse.quote(str(user_id), safe="")
        now_q = urllib.parse.quote(now_iso, safe="")
        query = (
            f"user_workspaces?user_id=eq.{uid}"
            f"&or=(sync_lock_until.is.null,sync_lock_until.lt.{now_q})"
            "&select=user_id,timezone,credentials,groups,last_synced_at"
        )
        rows = await asyncio.to_thread(
            self._request_sync,
            "PATCH",
            query,
            {"sync_lock_until": lease_iso},
            "return=representation",
        )
        if isinstance(rows, list) and rows:
            return rows[0]
        return None

    async def fetch_user_updates(self, user_id: str) -> list[dict[str, Any]]:
        uid = urllib.parse.quote(str(user_id), safe="")
        rows = await asyncio.to_thread(
            self._request_sync,
            "GET",
            f"user_workspaces?user_id=eq.{uid}&select=updates",
        )
        if isinstance(rows, list) and rows and isinstance(rows[0].get("updates"), list):
            return [u for u in rows[0]["updates"] if isinstance(u, dict)]
        return []

    async def save_sync_result(
        self,
        user_id: str,
        *,
        updates: list[dict[str, Any]] | None,
        groups: list[dict[str, Any]],
        last_synced_at: str,
        last_error: str,
        last_sync_status: str,
    ) -> None:
        uid = urllib.parse.quote(str(user_id), safe="")
        body: dict[str, Any] = {
            "groups": groups,
            "last_synced_at": last_synced_at,
            "last_error": last_error,
            "last_sync_status": last_sync_status,
            "sync_lock_until": None,
        }
        if updates is not None:
            body["updates"] = updates
        await asyncio.to_thread(
            self._request_sync,
            "PATCH",
            f"user_workspaces?user_id=eq.{uid}",
            body,
            "return=minimal",
        )

    async def release_lock_on_error(
        self,
        user_id: str,
        *,
        last_error: str,
        last_sync_status: str,
    ) -> None:
        uid = urllib.parse.quote(str(user_id), safe="")
        await asyncio.to_thread(
            self._request_sync,
            "PATCH",
            f"user_workspaces?user_id=eq.{uid}",
            {
                "last_error": last_error,
                "last_sync_status": last_sync_status,
                "sync_lock_until": None,
            },
            "return=minimal",
        )


def merge_sync_into_workspace(
    existing_updates: list[dict[str, Any]],
    existing_groups: list[dict[str, Any]],
    sync_res: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Server-side mirror of frontend mergeSyncResponse preserving edits, dismisses, and dedupe."""
    now_iso = str(sync_res.get("last_synced_at") or datetime.now(UTC).isoformat())
    next_updates: list[dict[str, Any]] = [dict(u) for u in existing_updates]

    for incoming in sync_res.get("items") or []:
        supersedes_id = incoming.get("supersedes_local_id")
        if supersedes_id:
            idx = next(
                (
                    i
                    for i, u in enumerate(next_updates)
                    if u.get("id") == supersedes_id and not u.get("dismissed_at")
                ),
                -1,
            )
            if idx != -1:
                target = dict(next_updates[idx])
                history = list(target.get("history") or [])
                if any(h.get("source_msg_id") == incoming.get("primary_msg_id") for h in history):
                    continue
                if target.get("edited_by_user"):
                    target["last_seen_at"] = now_iso
                    target["suggested_change"] = {
                        "title": incoming.get("title", ""),
                        "summary": incoming.get("summary", ""),
                        "due_date": incoming.get("due_date"),
                        "due_time": incoming.get("due_time"),
                        "urgency": incoming.get("urgency", 3),
                        "note": incoming.get("change_note") or "Detected follow-up update",
                        "source_msg_id": incoming.get("primary_msg_id"),
                        "detected_at": now_iso,
                    }
                    next_updates[idx] = target
                else:
                    in_dt = _parse_iso(incoming.get("msg_timestamp"))
                    tgt_dt = _parse_iso(target.get("msg_timestamp"))
                    use_incoming_source = in_dt is not None and (tgt_dt is None or in_dt >= tgt_dt)
                    old_title = target.get("title", "")
                    old_due_date = target.get("due_date")
                    old_due_time = target.get("due_time")
                    target["title"] = incoming.get("title", old_title)
                    target["summary"] = incoming.get("summary") or target.get("summary", "")
                    target["due_date"] = incoming.get("due_date")
                    target["event_date"] = incoming.get("due_date")
                    target["due_time"] = incoming.get("due_time")
                    target["urgency"] = incoming.get("urgency", target.get("urgency", 3))
                    if use_incoming_source:
                        target["msg_timestamp"] = incoming.get("msg_timestamp", target.get("msg_timestamp"))
                        target["original_excerpt"] = incoming.get("original_excerpt") or target.get(
                            "original_excerpt", ""
                        )
                        target["sender_name"] = incoming.get("sender_name") or target.get("sender_name", "")
                        target["telegram_link"] = incoming.get("telegram_link") or target.get("telegram_link", "")
                    target["last_seen_at"] = now_iso
                    history.append(
                        {
                            "changed_at": now_iso,
                            "note": incoming.get("change_note") or "Updated from follow-up message",
                            "old_title": old_title,
                            "old_due_date": old_due_date,
                            "old_due_time": old_due_time,
                            "new_due_date": incoming.get("due_date"),
                            "new_due_time": incoming.get("due_time"),
                            "source_msg_id": incoming.get("primary_msg_id"),
                        }
                    )
                    target["history"] = history
                    next_updates[idx] = target
                continue

        g_chat_id = incoming.get("group_chat_id")
        p_msg_id = incoming.get("primary_msg_id")
        existing_idx = next(
            (
                i
                for i, u in enumerate(next_updates)
                if u.get("group_id") == g_chat_id and u.get("primary_msg_id") == p_msg_id
            ),
            -1,
        )
        if existing_idx != -1:
            existing = dict(next_updates[existing_idx])
            if existing.get("dismissed_at") or existing.get("edited_by_user"):
                continue
            existing.update(
                {
                    "group_title": incoming.get("group_title", existing.get("group_title", "")),
                    "section": incoming.get("section", existing.get("section", "academic")),
                    "tag": incoming.get("tag", existing.get("tag", "INFO")),
                    "kind": incoming.get("kind", existing.get("kind", "info")),
                    "subject": incoming.get("subject"),
                    "title": incoming.get("title", existing.get("title", "")),
                    "summary": incoming.get("summary", ""),
                    "urgency": incoming.get("urgency", 3),
                    "due_date": incoming.get("due_date"),
                    "event_date": incoming.get("due_date"),
                    "due_time": incoming.get("due_time"),
                    "confidence": incoming.get("confidence", 0.8),
                    "source_msg_ids": incoming.get("source_msg_ids", []),
                    "attachment_name": incoming.get("attachment_name", ""),
                    "original_excerpt": incoming.get("original_excerpt", ""),
                    "telegram_link": incoming.get("telegram_link", ""),
                    "last_seen_at": now_iso,
                }
            )
            next_updates[existing_idx] = existing
            continue

        norm_excerpt = str(incoming.get("original_excerpt") or "").strip().lower()
        norm_att = str(incoming.get("attachment_name") or "").strip().lower()
        in_dt = _parse_iso(incoming.get("msg_timestamp"))
        if (len(norm_excerpt) >= 24 or norm_att) and in_dt is not None:
            dup_forward = False
            for u in next_updates:
                if u.get("group_id") == g_chat_id:
                    continue
                u_dt = _parse_iso(u.get("msg_timestamp"))
                if u_dt is None or abs((in_dt - u_dt).total_seconds()) > 900:
                    continue
                same_excerpt = (
                    len(norm_excerpt) >= 24
                    and str(u.get("original_excerpt") or "").strip().lower() == norm_excerpt
                )
                same_att = bool(norm_att) and str(u.get("attachment_name") or "").strip().lower() == norm_att
                if same_excerpt or same_att:
                    dup_forward = True
                    break
            if dup_forward:
                continue

        next_updates.append(
            {
                "id": str(uuid.uuid4()),
                "group_id": g_chat_id,
                "group_title": incoming.get("group_title", ""),
                "section": incoming.get("section", "academic"),
                "kind": incoming.get("kind", "info"),
                "subject": incoming.get("subject"),
                "tag": incoming.get("tag", "INFO"),
                "title": incoming.get("title", ""),
                "summary": incoming.get("summary", ""),
                "urgency": incoming.get("urgency", 3),
                "due_date": incoming.get("due_date"),
                "due_time": incoming.get("due_time"),
                "event_date": incoming.get("due_date"),
                "confidence": incoming.get("confidence", 0.8),
                "lifecycle": "undated",
                "has_attachment": bool(incoming.get("attachment_name")),
                "sender_name": incoming.get("sender_name", ""),
                "sender_role": incoming.get("sender_role", "Member"),
                "primary_msg_id": p_msg_id,
                "source": "telegram",
                "source_msg_ids": incoming.get("source_msg_ids", []),
                "attachment_name": incoming.get("attachment_name", ""),
                "original_excerpt": incoming.get("original_excerpt", ""),
                "telegram_link": incoming.get("telegram_link", ""),
                "status": "active",
                "is_personal": False,
                "manual_order": None,
                "edited_by_user": False,
                "acknowledged_at": None,
                "dismissed_at": None,
                "first_seen_at": now_iso,
                "last_seen_at": now_iso,
                "history": [],
                "suggested_change": None,
                "msg_timestamp": incoming.get("msg_timestamp", now_iso),
                "created_at": now_iso,
            }
        )

    cursors = sync_res.get("group_cursors") or {}
    next_groups: list[dict[str, Any]] = []
    for g in existing_groups:
        g_copy = dict(g)
        cur = cursors.get(g_copy.get("chat_id"))
        if cur:
            g_copy["title"] = cur.get("title") or g_copy.get("title", "")
            g_copy["last_msg_id"] = max(int(g_copy.get("last_msg_id") or 0), int(cur.get("last_msg_id") or 0))
            if "backfill_done" in cur:
                g_copy["backfill_done"] = bool(cur["backfill_done"])
            if "backfill_min_id" in cur:
                g_copy["backfill_min_id"] = cur["backfill_min_id"]
            if "last_batch_tail" in cur:
                g_copy["last_batch_tail"] = cur["last_batch_tail"]
            g_copy["last_synced_at"] = now_iso
        next_groups.append(g_copy)

    return next_updates, next_groups


async def run_background_cron_sync(
    settings: Settings,
    *,
    min_interval_seconds: int = 180,
) -> dict[str, Any]:
    """Run one paced background sync pass across eligible Supabase user workspaces."""
    client = SupabaseRestClient(settings.supabase_url, settings.supabase_service_role_key)
    rows = await client.list_background_workspaces()

    synced_users = 0
    skipped_users = 0
    total_gemini_calls = 0
    total_items_extracted = 0
    errors: list[dict[str, str]] = []
    now_dt = datetime.now(UTC)

    for row in rows:
        user_id = str(row.get("user_id") or "")
        creds = row.get("credentials") if isinstance(row.get("credentials"), dict) else {}
        tg = creds.get("telegram") if isinstance(creds.get("telegram"), dict) else {}
        api_id = tg.get("apiId")
        api_hash = str(tg.get("apiHash") or "").strip()
        session_string = str(tg.get("sessionString") or "").strip()
        gemini_key = str(creds.get("gemini_api_key") or "").strip()
        groups = [g for g in (row.get("groups") or []) if isinstance(g, dict)]
        enabled_groups = [g for g in groups if g.get("enabled") and str(g.get("chat_id") or "").strip()]

        if not (user_id and api_id and api_hash and session_string and gemini_key and enabled_groups):
            skipped_users += 1
            continue

        has_pending_backfill = any(not bool(g.get("backfill_done")) for g in enabled_groups)
        last_synced_dt = _parse_iso(row.get("last_synced_at"))
        if (
            not has_pending_backfill
            and last_synced_dt is not None
            and (now_dt - last_synced_dt).total_seconds() < min_interval_seconds
        ):
            skipped_users += 1
            continue

        locked_row = await client.acquire_sync_lock(user_id, lease_seconds=75)
        if not locked_row:
            skipped_users += 1
            continue

        try:
            fresh_creds = locked_row.get("credentials") if isinstance(locked_row.get("credentials"), dict) else creds
            fresh_tg = fresh_creds.get("telegram") if isinstance(fresh_creds.get("telegram"), dict) else tg
            fresh_groups = [g for g in (locked_row.get("groups") or []) if isinstance(g, dict)]
            cached_updates: list[dict[str, Any]] | None = None

            async def _load_open_items() -> list[dict[str, Any]]:
                nonlocal cached_updates
                if cached_updates is None:
                    cached_updates = await client.fetch_user_updates(user_id)
                return [
                    {
                        "id": u.get("id"),
                        "group_id": u.get("group_id"),
                        "kind": u.get("kind", "info"),
                        "subject": u.get("subject"),
                        "due_date": u.get("due_date"),
                        "due_time": u.get("due_time"),
                        "title": u.get("title", ""),
                    }
                    for u in cached_updates
                    if not u.get("dismissed_at") and u.get("status") != "done"
                ]

            sync_res = await sync_stateless_groups(
                api_id=int(fresh_tg["apiId"]),
                api_hash=str(fresh_tg["apiHash"]).strip(),
                session_string=str(fresh_tg["sessionString"]).strip(),
                gemini_api_key=str(fresh_creds["gemini_api_key"]).strip(),
                groups=[
                    {
                        "chat_id": str(g.get("chat_id") or ""),
                        "title": str(g.get("title") or ""),
                        "enabled": bool(g.get("enabled", True)),
                        "last_msg_id": int(g.get("last_msg_id") or 0),
                        "backfill_done": bool(g.get("backfill_done", False)),
                        "backfill_min_id": int(g.get("backfill_min_id") or 0),
                        "last_batch_tail": g.get("last_batch_tail") or [],
                    }
                    for g in fresh_groups
                ],
                open_items=[],
                base_settings=settings,
                timezone_name=str(locked_row.get("timezone") or settings.timezone),
                mode="auto",
                load_open_items=_load_open_items,
            )

            extracted_items = sync_res.get("items") or []
            extracted_len = len(extracted_items)
            if extracted_len > 0:
                if cached_updates is None:
                    cached_updates = await client.fetch_user_updates(user_id)
                merged_updates: list[dict[str, Any]] | None
                merged_updates, merged_groups = merge_sync_into_workspace(cached_updates, fresh_groups, sync_res)
            else:
                merged_updates = None
                _, merged_groups = merge_sync_into_workspace([], fresh_groups, sync_res)

            synced_at_iso = str(sync_res.get("last_synced_at") or datetime.now(UTC).isoformat())
            groups_synced = int(sync_res.get("groups_synced") or len(enabled_groups))
            await client.save_sync_result(
                user_id,
                updates=merged_updates,
                groups=merged_groups,
                last_synced_at=synced_at_iso,
                last_error="",
                last_sync_status=f"Synced {extracted_len} item(s) across {groups_synced} group(s)",
            )
            synced_users += 1
            total_gemini_calls += int(sync_res.get("gemini_calls") or 0)
            total_items_extracted += extracted_len
        except GeminiRateLimitError as exc:
            await client.release_lock_on_error(
                user_id,
                last_error=str(exc),
                last_sync_status="Rate limit pause",
            )
            errors.append({"user_id": user_id, "error": str(exc)})
        except Exception as exc:
            logger.exception("Background cron sync error for user %s", user_id)
            await client.release_lock_on_error(
                user_id,
                last_error=str(exc),
                last_sync_status="Sync failed",
            )
            errors.append({"user_id": user_id, "error": str(exc)})

    return {
        "ok": True,
        "synced_users": synced_users,
        "skipped_users": skipped_users,
        "gemini_calls": total_gemini_calls,
        "items_extracted": total_items_extracted,
        "errors": errors,
    }
