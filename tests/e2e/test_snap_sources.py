# Copyright 2026 Canonical Ltd.

"""Checks for how the suite picks the source of each snap."""

import pytest
from conftest import SnapArtifact, get_snap_artifact


@pytest.fixture(autouse=True)
def _no_overrides(monkeypatch):
    monkeypatch.delenv("DERPER_TEST_SNAP", raising=False)
    monkeypatch.delenv("DERPER_TEST_CHANNEL", raising=False)


def test_default_is_latest_edge():
    assert get_snap_artifact("derper") == SnapArtifact(path="derper", channel="latest/edge")


def test_channel_override(monkeypatch):
    monkeypatch.setenv("DERPER_TEST_CHANNEL", "latest/stable")
    assert get_snap_artifact("derper") == SnapArtifact(path="derper", channel="latest/stable")


def test_local_file_wins_over_channel(monkeypatch):
    monkeypatch.setenv("DERPER_TEST_CHANNEL", "latest/stable")
    monkeypatch.setenv("DERPER_TEST_SNAP", "/tmp/derper.snap")
    assert get_snap_artifact("derper") == SnapArtifact(path="/tmp/derper.snap")


def test_relative_local_file_is_rejected(monkeypatch):
    monkeypatch.setenv("DERPER_TEST_SNAP", "derper.snap")
    with pytest.raises(pytest.fail.Exception):
        get_snap_artifact("derper")
