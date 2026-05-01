"""Gateway tests for /goal session goal command."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from gateway.config import GatewayConfig, Platform, PlatformConfig
from gateway.platforms.base import MessageEvent
from gateway.session import SessionEntry, SessionSource, build_session_key
from hermes_state import SessionDB


def _make_source(platform: Platform = Platform.TELEGRAM) -> SessionSource:
    return SessionSource(
        platform=platform,
        user_id="u1",
        chat_id="c1",
        user_name="tester",
        chat_type="dm",
    )


def _make_event(text: str, *, platform: Platform = Platform.TELEGRAM) -> MessageEvent:
    return MessageEvent(
        text=text,
        source=_make_source(platform),
        message_id="m1",
    )


def _make_runner(session_entry: SessionEntry, db: SessionDB, *, platform: Platform = Platform.TELEGRAM):
    from gateway.run import GatewayRunner

    runner = object.__new__(GatewayRunner)
    runner.config = GatewayConfig(
        platforms={platform: PlatformConfig(enabled=True, token="***")}
    )
    adapter = MagicMock()
    adapter.send = AsyncMock()
    runner.adapters = {platform: adapter}
    runner.hooks = SimpleNamespace(
        emit=AsyncMock(),
        emit_collect=AsyncMock(return_value=[]),
        loaded_hooks=False,
    )
    runner.session_store = MagicMock()
    runner.session_store.get_or_create_session.return_value = session_entry
    runner.session_store.load_transcript.return_value = []
    runner.session_store.has_any_sessions.return_value = True
    runner.session_store.append_to_transcript = MagicMock()
    runner.session_store.rewrite_transcript = MagicMock()
    runner.session_store.update_session = MagicMock()
    runner._running_agents = {}
    runner._running_agents_ts = {}
    runner._session_run_generation = {}
    runner._pending_messages = {}
    runner._pending_approvals = {}
    runner._pending_approval_meta = {}
    runner._background_tasks = set()
    runner._voice_mode = {}
    runner._session_db = db
    runner._draining = False
    runner._busy_input_mode = "interrupt"
    runner._provider_routing = {}
    runner._session_model_overrides = {}
    runner._resolve_session_agent_runtime = lambda **_kwargs: ("test-model", {})
    runner._is_user_authorized = lambda _source: True
    runner._set_session_env = lambda _context: None
    runner._should_send_voice_reply = lambda *_args, **_kwargs: False
    runner._send_voice_reply = AsyncMock()
    runner._capture_gateway_honcho_if_configured = lambda *args, **kwargs: None
    runner._emit_gateway_run_progress = AsyncMock()
    return runner


def _entry(source: SessionSource) -> SessionEntry:
    return SessionEntry(
        session_key=build_session_key(source),
        session_id="sess-1",
        created_at=datetime.now(),
        updated_at=datetime.now(),
        platform=source.platform,
        chat_type="dm",
        total_tokens=0,
    )


@pytest.mark.asyncio
async def test_gateway_goal_command_sets_session_goal(tmp_path):
    source = _make_source()
    db = SessionDB(db_path=tmp_path / "state.db")
    try:
        runner = _make_runner(_entry(source), db)

        result = await runner._handle_message(_make_event("/goal set ship gateway parity"))

        assert "Goal set" in result
        assert db.get_session_goal("sess-1")["objective"] == "ship gateway parity"
    finally:
        db.close()


@pytest.mark.asyncio
async def test_gateway_goals_alias_reports_goal_while_agent_running(tmp_path):
    source = _make_source()
    session_key = build_session_key(source)
    db = SessionDB(db_path=tmp_path / "state.db")
    try:
        runner = _make_runner(_entry(source), db)
        db.create_session(session_id="sess-1", source="telegram")
        db.set_session_goal("sess-1", "keep working")
        running_agent = MagicMock()
        runner._running_agents[session_key] = running_agent

        result = await runner._handle_message(_make_event("/goals"))

        assert "keep working" in result
        running_agent.interrupt.assert_not_called()
    finally:
        db.close()
