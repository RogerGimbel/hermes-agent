"""Tests for Codex-style session goal command handling."""

from hermes_cli.goal_commands import build_active_goal_context, handle_goal_command
from hermes_state import SessionDB


def _db(tmp_path):
    return SessionDB(db_path=tmp_path / "state.db")


def test_goal_command_sets_status_pauses_resumes_completes_and_clears(tmp_path):
    db = _db(tmp_path)
    try:
        db.create_session(session_id="s1", source="cli")

        assert "Goal set" in handle_goal_command(db, "s1", "set ship the feature")
        goal = db.get_session_goal("s1")
        assert goal["objective"] == "ship the feature"
        assert goal["status"] == "active"

        status = handle_goal_command(db, "s1", "status")
        assert "ship the feature" in status
        assert "active" in status

        assert "Goal paused" in handle_goal_command(db, "s1", "pause")
        assert db.get_session_goal("s1", include_inactive=True)["status"] == "paused"
        assert db.get_session_goal("s1") is None

        assert "Goal resumed" in handle_goal_command(db, "s1", "resume")
        assert db.get_session_goal("s1")["status"] == "active"

        assert "Goal completed" in handle_goal_command(db, "s1", "complete")
        assert db.get_session_goal("s1") is None
        assert db.get_session_goal("s1", include_inactive=True)["status"] == "completed"

        assert "Goal cleared" in handle_goal_command(db, "s1", "clear")
        assert db.get_session_goal("s1", include_inactive=True) is None
    finally:
        db.close()


def test_goal_command_bare_text_sets_goal(tmp_path):
    db = _db(tmp_path)
    try:
        db.create_session(session_id="s1", source="cli")
        result = handle_goal_command(db, "s1", "finish OAuth cleanup")
        assert "Goal set" in result
        assert db.get_session_goal("s1")["objective"] == "finish OAuth cleanup"
    finally:
        db.close()


def test_goal_command_empty_status_when_no_goal(tmp_path):
    db = _db(tmp_path)
    try:
        db.create_session(session_id="s1", source="cli")
        assert handle_goal_command(db, "s1", "") == "No active goal. Use `/goal set <objective>`."
    finally:
        db.close()


def test_active_goal_context_only_includes_active_goal(tmp_path):
    db = _db(tmp_path)
    try:
        db.create_session(session_id="s1", source="cli")
        db.set_session_goal("s1", "stabilize Hermes")
        context = build_active_goal_context(db, "s1")
        assert "Active session goal" in context
        assert "stabilize Hermes" in context
        assert "continue making progress" in context

        db.update_session_goal_status("s1", "paused")
        assert build_active_goal_context(db, "s1") == ""
    finally:
        db.close()
