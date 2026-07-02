"""Regression guards for Telegram background-review delivery races.

These checks cover the post-upgrade class where a long Telegram turn finishes,
context compression/session rotation happens, a user follow-up is queued, and
the self-improvement background review fires against the same active DM lineage.
"""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_gateway_defers_background_review_until_confirmed_platform_delivery():
    run_py = _read("gateway/run.py")

    assert "defer_background_review_callback" in run_py
    assert "_bg_review_pending_reviews" in run_py
    assert "register_post_delivery_callback" in run_py
    assert "spawn_review = getattr(agent, \"_spawn_background_review\", None)" in run_py
    assert run_py.index("_bg_review_pending_reviews") < run_py.index(
        "spawn_review = getattr(agent, \"_spawn_background_review\", None)"
    )


def test_gateway_cancels_background_review_when_user_followup_is_queued():
    run_py = _read("gateway/run.py")

    assert "queued user message waiting after main response delivery" in run_py
    assert "queued user message arrived before background review spawn" in run_py
    assert "A real user follow-up is waiting. Do not launch or release" in run_py
    assert "intentionally do\n                    # not call it" in run_py


def test_agent_paths_use_defer_hook_instead_of_immediate_review_spawn():
    turn_finalizer = _read("agent/turn_finalizer.py")
    codex_runtime = _read("agent/codex_runtime.py")

    for source in (turn_finalizer, codex_runtime):
        assert "defer_background_review_callback" in source
        assert "messages_snapshot=list(messages)" in source
        assert "_spawn_background_review" in source
        assert source.index("defer_background_review_callback") < source.index(
            "_spawn_background_review"
        )


def test_background_review_fork_uses_review_specific_session_lineage():
    background_review = _read("agent/background_review.py")

    assert "_parent_session_id" in background_review
    assert "__background_review__" in background_review
    assert "compression_enabled = False" in background_review
