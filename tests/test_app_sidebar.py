from pathlib import Path

from streamlit.testing.v1 import AppTest

from mdc_audit import __version__

APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


def test_sidebar_shows_version_and_license_reminder():
    at = AppTest.from_file(str(APP_PATH), default_timeout=60)
    at.run()

    assert not at.exception
    captions = [caption.value for caption in at.sidebar.caption]
    assert any(f"v{__version__}" in text for text in captions)
    assert any(
        "license" in text.lower() and "Mozilla Data Collective" in text for text in captions
    )


def test_duplicate_audio_streamlit_warning_escapes_markdown(monkeypatch):
    from mdc_audit import auditor

    duplicate = 'Duplicate audio content (SHA-256): 2 files — "a.wav", "z![mix](demo).wav".'
    failure = 'Unable to hash audio file "[link](demo) `code` & _mix_.wav" for duplicate detection.'
    other = "Existing **warning**."
    audit = auditor.audit_audio_directory

    def with_warnings(*args, **kwargs):
        result = audit(*args, **kwargs)
        result.warnings.extend([duplicate, failure, other])
        return result

    monkeypatch.setattr(auditor, "audit_audio_directory", with_warnings)
    at = AppTest.from_file(str(APP_PATH), default_timeout=60).run()
    assert not at.exception
    assert [w.value for w in at.warning][-3:] == [f"`{duplicate}`", f"``{failure}``", other]
