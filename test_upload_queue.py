"""Tests for clearing the dashboard uploader's pending file."""
from nicegui_app.cards.upload import clear_pending_upload


def test_clear_pending_upload_removes_file_and_state(tmp_path):
    temp = tmp_path / "variosync_sample.json"
    temp.write_text("[]")
    info = {"name": "sample.json", "content": None, "temp_path": str(temp)}

    clear_pending_upload(info)

    assert not temp.exists()
    assert info == {"name": None, "content": None, "temp_path": None}


def test_clear_pending_upload_is_idempotent(tmp_path):
    info = {"name": "gone.json", "content": None, "temp_path": str(tmp_path / "gone.json")}
    clear_pending_upload(info)
    clear_pending_upload(info)
    assert info["temp_path"] is None
