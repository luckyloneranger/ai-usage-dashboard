"""GitHub Copilot provider — reads CLI sessions and VS Code state."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ai_usage.config import Config
from ai_usage.helpers import month_key, month_keys_for_scope, parse_ts, scope_names, ts_from_ms
from ai_usage.models import SCOPES, BillingEstimate, ProviderResult, UsageBucket
from ai_usage.paths import all_vscode_global_storages, copilot_cli_session_dir


class CopilotProvider:
    name = "copilot"

    def collect(
        self,
        cli_session_path: Path | None = None,
        vscode_session_dirs: list[Path] | None = None,
        vscode_state_db_paths: list[Path] | None = None,
    ) -> ProviderResult:
        if cli_session_path is None:
            cli_session_path = copilot_cli_session_dir()

        if vscode_session_dirs is None or vscode_state_db_paths is None:
            all_gs = all_vscode_global_storages()

        if vscode_session_dirs is None:
            vscode_session_dirs = []
            for gs in all_gs:
                ew = gs / "emptyWindowChatSessions"
                if ew.exists():
                    vscode_session_dirs.append(ew)
                ws_root = gs.parent / "workspaceStorage"
                if ws_root.exists():
                    for ws in ws_root.iterdir():
                        cp_dir = ws / "GitHub.copilot-chat" / "chat-session-resources"
                        if cp_dir.exists():
                            vscode_session_dirs.append(cp_dir)

        if vscode_state_db_paths is None:
            vscode_state_db_paths = []
            for gs in all_gs:
                main_db = gs / "state.vscdb"
                if main_db.exists():
                    vscode_state_db_paths.append(main_db)
                ws_root = gs.parent / "workspaceStorage"
                if ws_root.exists():
                    for ws in ws_root.iterdir():
                        ws_db = ws / "state.vscdb"
                        if ws_db.exists():
                            vscode_state_db_paths.append(ws_db)

        session_ids: dict[str, set[str]] = {s: set() for s in SCOPES}
        premium_reqs = {s: 0 for s in SCOPES}
        asst_msgs = {s: 0 for s in SCOPES}
        asst_tokens = {s: 0 for s in SCOPES}
        model_counter: Counter = Counter()
        monthly_data: dict[str, dict] = {}
        daily_data: dict[str, dict] = {}
        metadata: dict = {"sources": [], "recently_used_models": []}
        warnings: list[str] = []

        # CLI sessions
        if cli_session_path.exists():
            metadata["sources"].append(f"CLI:{cli_session_path}")
            for events in cli_session_path.glob("**/events.jsonl"):
                sid = events.parent.name
                with events.open("r", encoding="utf-8", errors="ignore") as fh:
                    for line in fh:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            event = json.loads(line)
                        except Exception:
                            continue
                        ts = parse_ts(event.get("timestamp") or event.get("data", {}).get("startTime"))
                        if ts is None:
                            continue
                        key = month_key(ts)
                        if key not in monthly_data:
                            monthly_data[key] = _empty_monthly()
                        day_key = ts.strftime("%Y-%m-%d") if ts else None
                        if day_key and day_key not in daily_data:
                            daily_data[day_key] = _empty_monthly()
                        for s in scope_names(ts):
                            session_ids[s].add(sid)
                        monthly_data[key]["session_ids"].add(sid)
                        if day_key:
                            daily_data[day_key]["session_ids"].add(sid)
                        if event.get("type") == "user.message":
                            for s in scope_names(ts):
                                premium_reqs[s] += 1
                            monthly_data[key]["premium_reqs"] += 1
                            if day_key:
                                daily_data[day_key]["premium_reqs"] += 1
                        elif event.get("type") == "assistant.message":
                            ot = event.get("data", {}).get("outputTokens")
                            model = event.get("data", {}).get("model") or ""
                            for s in scope_names(ts):
                                asst_msgs[s] += 1
                                if isinstance(ot, (int, float)):
                                    asst_tokens[s] += int(ot)
                                if model:
                                    model_counter[model] += 1
                            monthly_data[key]["asst_msgs"] += 1
                            if day_key:
                                daily_data[day_key]["asst_msgs"] += 1
                            if isinstance(ot, (int, float)):
                                monthly_data[key]["asst_tokens"] += int(ot)
                                if day_key:
                                    daily_data[day_key]["asst_tokens"] += int(ot)

        # VS Code state DBs (session index)
        for db_path in vscode_state_db_paths:
            try:
                with sqlite3.connect(str(db_path)) as conn:
                    cur = conn.cursor()
                    # Recently used models
                    cur.execute("SELECT value FROM ItemTable WHERE key='chatModelRecentlyUsed'")
                    row = cur.fetchone()
                    if row:
                        try:
                            metadata["recently_used_models"] = json.loads(row[0]) or []
                        except Exception:
                            pass
                    # Session index
                    cur.execute("SELECT value FROM ItemTable WHERE key='chat.ChatSessionStore.index'")
                    row = cur.fetchone()
                    if row:
                        store = json.loads(row[0])
                        for entry in (store.get("entries") or {}).values():
                            if entry.get("isEmpty"):
                                continue
                            timing = entry.get("timing") or {}
                            ms = timing.get("startTime") or timing.get("created") or timing.get("lastRequestStarted")
                            ts = ts_from_ms(ms)
                            if ts is None:
                                continue
                            sid = entry.get("sessionId", "")
                            key = month_key(ts)
                            if key not in monthly_data:
                                monthly_data[key] = _empty_monthly()
                            day_key = ts.strftime("%Y-%m-%d") if ts else None
                            if day_key and day_key not in daily_data:
                                daily_data[day_key] = _empty_monthly()
                            for s in scope_names(ts):
                                session_ids[s].add(sid)
                            monthly_data[key]["session_ids"].add(sid)
                            if day_key:
                                daily_data[day_key]["session_ids"].add(sid)
            except Exception:
                pass

        # VS Code session JSON/JSONL files
        for sdir in vscode_session_dirs:
            if not sdir.exists():
                continue
            metadata["sources"].append(f"VSCode:{sdir}")
            for sf in list(sdir.glob("*.json")) + list(sdir.glob("*.jsonl")):
                if sf.is_dir():
                    continue
                try:
                    raw = sf.read_text(encoding="utf-8", errors="ignore")
                    if sf.suffix == ".jsonl":
                        data = None
                        for line in raw.splitlines():
                            line = line.strip()
                            if not line:
                                continue
                            try:
                                obj = json.loads(line)
                                if isinstance(obj, dict) and obj.get("kind") == 0 and isinstance(obj.get("v"), dict):
                                    data = obj["v"]
                                    break
                            except Exception:
                                continue
                        if not data:
                            continue
                    else:
                        data = json.loads(raw)
                except Exception:
                    continue

                requests = data.get("requests") or []
                timing_obj = data.get("timing") if isinstance(data.get("timing"), dict) else {}
                base_ts = (
                    ts_from_ms(data.get("creationDate"))
                    or ts_from_ms(timing_obj.get("startTime"))
                    or datetime.fromtimestamp(sf.stat().st_mtime, tz=timezone.utc)
                )

                sid = sf.stem
                key = month_key(base_ts)
                if key not in monthly_data:
                    monthly_data[key] = _empty_monthly()
                day_key = base_ts.strftime("%Y-%m-%d") if base_ts else None
                if day_key and day_key not in daily_data:
                    daily_data[day_key] = _empty_monthly()

                if requests:
                    for req in requests:
                        model = req.get("modelId") or req.get("model") or ""
                        for s in scope_names(base_ts):
                            session_ids[s].add(sid)
                            premium_reqs[s] += 1
                            asst_msgs[s] += 1
                            if model:
                                model_counter[model] += 1
                        monthly_data[key]["session_ids"].add(sid)
                        monthly_data[key]["premium_reqs"] += 1
                        monthly_data[key]["asst_msgs"] += 1
                        if day_key:
                            daily_data[day_key]["session_ids"].add(sid)
                            daily_data[day_key]["premium_reqs"] += 1
                            daily_data[day_key]["asst_msgs"] += 1
                else:
                    for s in scope_names(base_ts):
                        session_ids[s].add(sid)
                    monthly_data[key]["session_ids"].add(sid)
                    if day_key:
                        daily_data[day_key]["session_ids"].add(sid)

        if not any(session_ids[s] for s in SCOPES):
            warnings.append("No Copilot session data found.")

        favorite = model_counter.most_common(1)[0][0] if model_counter else None
        metadata["favorite_model"] = favorite
        metadata["model_counts"] = dict(model_counter)

        summary = {}
        for s in SCOPES:
            summary[s] = UsageBucket(
                sessions=len(session_ids[s]),
                tokens=asst_tokens[s],
                messages=asst_msgs[s],
                favorite_model=favorite,
            )

        monthly = {}
        for key in sorted(monthly_data):
            m = monthly_data[key]
            monthly[key] = UsageBucket(
                sessions=len(m["session_ids"]),
                tokens=m["asst_tokens"],
                messages=m["asst_msgs"],
                favorite_model=favorite,
            )

        daily = {}
        for key in sorted(daily_data):
            dd = daily_data[key]
            daily[key] = UsageBucket(
                sessions=len(dd["session_ids"]),
                tokens=dd["asst_tokens"],
                messages=dd["asst_msgs"],
                favorite_model=favorite,
            )

        return ProviderResult(
            provider_name=self.name,
            metadata=metadata,
            summary=summary,
            monthly=monthly,
            daily=daily,
            billing_summary=[],
            billing_monthly=[],
            warnings=warnings,
        )

    def estimate_billing(
        self,
        result: ProviderResult,
        fx_rate: float,
        config: Config,
    ) -> list[BillingEstimate]:
        estimates: list[BillingEstimate] = []
        monthly_keys = sorted(result.monthly.keys())
        monthly_estimates: dict[str, BillingEstimate] = {}

        for key in monthly_keys:
            bucket = result.monthly[key]
            weighted = bucket.messages * config.copilot_gpt54_xhigh_multiplier
            included = config.copilot_included_requests_per_month if bucket.messages else 0
            overage = max(0.0, weighted - included)
            seat_usd = config.copilot_enterprise_seat_usd_per_month if bucket.messages else 0.0
            overage_usd = overage * config.copilot_premium_request_usd
            total_usd = seat_usd + overage_usd
            monthly_estimates[key] = BillingEstimate(
                scope=key,
                est_input_tokens=0,
                est_output_tokens=float(bucket.tokens),
                total_usd=round(total_usd, 2),
                total_local=round(total_usd * fx_rate, 2),
                local_currency=config.local_currency,
            )

        for scope in SCOPES:
            keys = month_keys_for_scope(monthly_keys, scope)
            total = sum(monthly_estimates[k].total_usd for k in keys if k in monthly_estimates)
            total_local = sum(monthly_estimates[k].total_local for k in keys if k in monthly_estimates)
            estimates.append(BillingEstimate(
                scope=scope,
                est_input_tokens=0,
                est_output_tokens=sum(monthly_estimates[k].est_output_tokens for k in keys if k in monthly_estimates),
                total_usd=round(total, 2),
                total_local=round(total_local, 2),
                local_currency=config.local_currency,
            ))

        return estimates + list(monthly_estimates.values())


def _empty_monthly() -> dict:
    return {"session_ids": set(), "premium_reqs": 0, "asst_msgs": 0, "asst_tokens": 0}
