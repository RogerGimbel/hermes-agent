"""Codex-style persistent session goal commands for Hermes.

The command layer is intentionally pure-ish and shared by CLI and gateway so
`/goal` behaves the same from terminal, Telegram, Discord, Slack, etc.
"""

from __future__ import annotations

import re
from typing import Any


GoalDB = Any


def _clean_objective(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "")).strip()


def _preview(text: str, limit: int = 160) -> str:
    text = _clean_objective(text)
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _format_goal(goal: dict[str, Any]) -> str:
    objective = goal.get("objective") or ""
    status = goal.get("status") or "unknown"
    usage_bits: list[str] = []
    api_calls = int(goal.get("api_call_count") or 0)
    input_tokens = int(goal.get("input_tokens") or 0)
    output_tokens = int(goal.get("output_tokens") or 0)
    if api_calls:
        usage_bits.append(f"api calls: {api_calls}")
    if input_tokens or output_tokens:
        usage_bits.append(f"tokens: {input_tokens:,} in / {output_tokens:,} out")
    usage = f"\nUsage: {', '.join(usage_bits)}" if usage_bits else ""
    return f"Goal: **{objective}**\nStatus: `{status}`{usage}"


def handle_goal_command(db: GoalDB | None, session_id: str | None, raw_args: str) -> str:
    """Handle `/goal` or `/goals` for a single session.

    Supported forms:
    - /goal or /goal status
    - /goal set <objective>
    - /goal <objective>      (convenience alias for set)
    - /goal pause | resume | complete | clear
    """
    if db is None:
        return "Session database not available."
    if not session_id:
        return "Session ID not available."

    raw_args = (raw_args or "").strip()
    if not raw_args:
        goal = db.get_session_goal(session_id, include_inactive=True)
        if not goal:
            return "No active goal. Use `/goal set <objective>`."
        return _format_goal(goal)

    first, _, rest = raw_args.partition(" ")
    subcommand = first.strip().lower()
    payload = rest.strip()

    if subcommand in {"status", "show"}:
        goal = db.get_session_goal(session_id, include_inactive=True)
        if not goal:
            return "No active goal. Use `/goal set <objective>`."
        return _format_goal(goal)

    if subcommand in {"set", "update"}:
        objective = _clean_objective(payload)
        if not objective:
            return "Usage: `/goal set <objective>`"
        if not db.set_session_goal(session_id, objective):
            return "Session not found in database."
        return f"Goal set: **{_preview(objective)}**"

    if subcommand == "pause":
        goal = db.get_session_goal(session_id, include_inactive=True)
        if not goal:
            return "No goal to pause. Use `/goal set <objective>`."
        if goal.get("status") == "paused":
            return "Goal already paused."
        if not db.update_session_goal_status(session_id, "paused"):
            return "No goal to pause."
        return "Goal paused. Use `/goal resume` to reactivate it."

    if subcommand == "resume":
        goal = db.get_session_goal(session_id, include_inactive=True)
        if not goal:
            return "No goal to resume. Use `/goal set <objective>`."
        if goal.get("status") == "active":
            return "Goal already active."
        if not db.update_session_goal_status(session_id, "active"):
            return "No goal to resume."
        return f"Goal resumed: **{_preview(goal.get('objective') or '')}**"

    if subcommand in {"complete", "done"}:
        goal = db.get_session_goal(session_id, include_inactive=True)
        if not goal:
            return "No goal to complete."
        if not db.update_session_goal_status(session_id, "completed"):
            return "No goal to complete."
        return f"Goal completed: **{_preview(goal.get('objective') or '')}**"

    if subcommand == "clear":
        if not db.clear_session_goal(session_id):
            return "No goal to clear."
        return "Goal cleared."

    # Convenience: `/goal finish rollout` sets the objective.
    objective = _clean_objective(raw_args)
    if not objective:
        return "Usage: `/goal set <objective>`"
    if not db.set_session_goal(session_id, objective):
        return "Session not found in database."
    return f"Goal set: **{_preview(objective)}**"


def build_active_goal_context(db: GoalDB | None, session_id: str | None) -> str:
    """Return ephemeral per-turn context for the active session goal.

    This is injected into the current user turn, not the cached system prompt,
    so prompt-cache stability is preserved and a changed goal is picked up on
    the next model call.
    """
    if db is None or not session_id:
        return ""
    try:
        goal = db.get_session_goal(session_id)
    except Exception:
        return ""
    if not goal:
        return ""
    objective = _clean_objective(str(goal.get("objective") or ""))
    if not objective:
        return ""
    return (
        "<session_goal>\n"
        f"Active session goal: {objective}\n"
        "Use this goal to prioritize the current turn; continue making progress toward it, "
        "but do not invent requirements or perform unsafe side effects without the usual checks.\n"
        "</session_goal>"
    )
