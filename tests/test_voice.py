"""Voice output (listen-only) guards.

The receptionist speaks its replies out loud so visitors who prefer
listening don't have to read — but it must NEVER listen back. These
tests pin that scope: speech synthesis present, speech recognition
absent. No picture/avatar is shipped (the user will decide about a
picture herself later), so any avatar reference is a failure.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"


def test_no_avatar_anywhere():
    """No picture: no avatar file, no avatar markup, no avatar CSS."""
    assert not (STATIC / "avatar.png").exists(), "avatar.png must not ship"
    leftovers = [p for p in STATIC.iterdir() if "avatar" in p.name.lower()]
    assert leftovers == [], f"avatar files still in static/: {leftovers}"
    for path in list(STATIC.rglob("*")) + list((ROOT / "app").rglob("*.py")):
        if path.is_file() and path.suffix in {".js", ".html", ".css", ".py"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            assert "avatar" not in text.lower(), f"avatar reference in {path}"


def test_voice_output_wired_in_js():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "speechSynthesis" in js
    assert "SpeechSynthesisUtterance" in js
    assert "voiceschanged" in js
    assert "readAloudBtn" in js
    assert "speak-btn" in js
    # Per-reply language drives the voice choice.
    assert "pickVoice" in js
    assert '"ro-ur"' in js


def test_voice_toggle_and_note_in_chat_page():
    html = (STATIC / "chat.html").read_text(encoding="utf-8")
    assert 'id="readAloudBtn"' in html
    assert 'id="voiceNote"' in html
    assert "Voice playback is not supported in this browser" in html


def test_no_voice_input_anywhere():
    """Listen-only by design: no microphone, no recognition, no permission."""
    banned = (
        "SpeechRecognition",
        "webkitSpeechRecognition",
        "getUserMedia",
        "SpeechGrammar",
    )
    for path in list(STATIC.rglob("*")) + list((ROOT / "app").rglob("*.py")):
        if path.is_file() and path.suffix in {".js", ".html", ".py"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            for word in banned:
                assert word not in text, f"{word} found in {path}"
    # The only mention of a microphone is the comment in app.js that
    # documents the listen-only rule.
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert js.lower().count("microphone") == 1
    assert "No microphone, no speech recognition" in js
