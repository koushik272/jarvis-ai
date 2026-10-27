"""
JarvisAI - Test Suite for Local Commands, Security, and Core Logic
Ensures all local commands execute reliably without requiring an external AI API key.
"""

import datetime
from unittest.mock import MagicMock, patch

import pytest

from app.assistant import clean_text_for_speech, JarvisAssistant
from app.commands import CommandHandler, CommandResult
from app.settings import AppConfig, VoiceConfig, AIConfig


@pytest.fixture
def test_config():
    """Provides an isolated AppConfig without active AI keys."""
    config = AppConfig(
        voice=VoiceConfig(enabled=False),
        ai=AIConfig(enabled=False, gemini_api_key="", openai_api_key=""),
        user_name="Tony",
        assistant_name="JARVIS",
    )
    return config


@pytest.fixture
def command_handler(test_config):
    handler = CommandHandler(config=test_config)
    mock_b = MagicMock()
    mock_b.play_youtube.side_effect = lambda query, show="", episode="": (
        True, f"Playing {show or query} {episode} on YouTube, Sir.".strip()
    )
    mock_b.pause_media.return_value = (True, "Playback paused, Sir.")
    mock_b.resume_media.return_value = (True, "Resuming playback, Sir.")
    mock_b.seek_media.return_value = (True, "Skipped forward 30 seconds.")
    mock_b.control_volume.return_value = (True, "Volume adjusted to 70 percent, Sir.")
    mock_b.toggle_captions.return_value = (True, "Subtitles toggled, Sir.")
    mock_b.stop_media.return_value = (True, "Video stopped, Sir.")
    mock_b.search_google.return_value = (True, "Searching Google for latest Java interview questions.")
    mock_b.search_amazon.return_value = (True, "Searching Amazon for wireless headphones.")
    mock_b.navigate_github.return_value = (True, "Opening your GitHub repositories, Sir.")
    mock_b.open_maps_directions.return_value = (True, "Opening Google Maps and showing directions to Charminar, Sir.")
    mock_b.navigate_url.return_value = (True, "Opening website.")
    mock_b.scroll_page.return_value = (True, "Scrolled down, Sir.")
    handler._browser_ctrl = mock_b
    return handler


# ==============================================================================
# Time and Date Tests
# ==============================================================================
def test_time_command(command_handler):
    queries = ["what time is it", "tell me the time", "current time", "what's the time", "time"]
    for q in queries:
        result = command_handler.process_command(q)
        assert result.handled is True, f"Failed for query: {q}"
        assert "current time is" in result.response.lower()
        assert ("am" in result.response.lower() or "pm" in result.response.lower())


def test_date_command(command_handler):
    queries = ["what is today's date", "what is the date", "what day is it", "date", "today's date"]
    current_year = str(datetime.datetime.now().year)
    for q in queries:
        result = command_handler.process_command(q)
        assert result.handled is True, f"Failed for query: {q}"
        assert "today is" in result.response.lower()
        assert current_year in result.response


# ==============================================================================
# Greetings and Conversational Tests
# ==============================================================================
def test_greetings(command_handler):
    queries = ["hello", "hi", "hey jarvis", "greetings"]
    for q in queries:
        res = command_handler.process_command(q)
        assert res.handled is True
        assert "Tony" in res.response or "JARVIS" in res.response or "online" in res.response.lower()


def test_status_check(command_handler):
    res = command_handler.process_command("how are you")
    assert res.handled is True
    assert "optimal" in res.response.lower() or "operational" in res.response.lower()


def test_identity_check(command_handler):
    res = command_handler.process_command("who are you")
    assert res.handled is True
    assert "JARVIS" in res.response


def test_exit_command(command_handler):
    res = command_handler.process_command("exit")
    assert res.handled is True
    assert res.action == "exit"
    assert "goodbye" in res.response.lower() or "powering down" in res.response.lower()


# ==============================================================================
# Web Commands Tests
# ==============================================================================
@patch("webbrowser.open")
def test_open_approved_website(mock_browser, command_handler):
    res = command_handler.process_command("open youtube")
    assert res.handled is True
    assert res.action in ("web", "browser")
    assert "youtube.com" in res.data


@patch("webbrowser.open")
def test_open_website_with_typo(mock_browser, command_handler):
    # Typo tolerance: "youtobe" -> "youtube"
    res = command_handler.process_command("open youtobe")
    assert res.handled is True
    assert res.action in ("web", "browser")
    assert "youtube.com" in res.data


@patch("webbrowser.open")
def test_play_music_command(mock_browser, command_handler):
    res = command_handler.process_command("play music")
    assert res.handled is True
    assert res.action in ("web", "browser")
    assert "Playing" in res.response or "youtube" in str(res.data).lower()


@patch("webbrowser.open")
def test_play_specific_song(mock_browser, command_handler):
    res = command_handler.process_command("play believer")
    assert res.handled is True
    assert res.action in ("web", "browser")
    assert "Believer" in res.response or "believer" in str(res.data).lower()


@patch("webbrowser.open")
def test_play_anything_and_polite(mock_browser, command_handler):
    # Test "play anything"
    res1 = command_handler.process_command("play anything")
    assert res1.handled is True
    assert res1.action in ("web", "browser")

    # Test "can you play shape of you"
    res2 = command_handler.process_command("can you play shape of you")
    assert res2.handled is True
    assert res2.action in ("web", "browser")

    # Test "jarvis open youtobe"
    res3 = command_handler.process_command("jarvis open youtobe")
    assert res3.handled is True
    assert res3.action in ("web", "browser")


@patch("webbrowser.open")
def test_mood_swing_and_mood_music(mock_browser, command_handler):
    # User's exact prompt: "any song according to my mood swing"
    res1 = command_handler.process_command("any song according to my mood swing")
    assert res1.handled is True
    assert res1.action in ("web", "browser")
    assert "emotional telemetry" in res1.response
    assert "youtube.com" in res1.data

    # "play something chill"
    res2 = command_handler.process_command("play something chill")
    assert res2.handled is True
    assert res2.action in ("web", "browser")

    # "what causes mood swings" (should NOT trigger music playback, should be AI question)
    res3 = command_handler.process_command("what causes mood swings")
    assert res3.handled is False
    assert res3.action == "ai_fallback"


@patch("webbrowser.open")
def test_open_github(mock_browser, command_handler):
    res = command_handler.process_command("open github")
    assert res.handled is True
    assert res.action in ("web", "browser")
    assert "github.com" in res.data


@patch("webbrowser.open")
def test_web_search(mock_browser, command_handler):
    res = command_handler.process_command("search for arc reactor blueprint")
    assert res.handled is True
    assert res.action == "web"
    assert "google.com/search?q=arc+reactor+blueprint" in res.data
    mock_browser.assert_called_once()


@patch("webbrowser.open")
def test_google_command(mock_browser, command_handler):
    res = command_handler.process_command("google quantum entanglement")
    assert res.handled is True
    assert res.action == "web"
    assert "google.com/search?q=quantum+entanglement" in res.data


# ==============================================================================
# Application Launching & Safety Tests
# ==============================================================================
@patch("subprocess.Popen")
def test_open_approved_app(mock_popen, command_handler):
    res = command_handler.process_command("open notepad")
    assert res.handled is True
    assert res.action == "app"
    assert "Notepad" in res.response
    mock_popen.assert_called_once()


def test_unapproved_application(command_handler):
    # An app not on allowlist should fall back to AI / unhandled
    res = command_handler.process_command("open definitely_fake_app_12345")
    assert res.handled is False
    assert res.action == "ai_fallback"


def test_sensitive_operation_blocking(command_handler):
    dangerous_queries = [
        "delete system files",
        "format drive c",
        "shutdown computer",
        "restart pc",
        "rmdir project",
        "kill all tasks",
    ]
    for q in dangerous_queries:
        res = command_handler.process_command(q)
        assert res.handled is True
        assert res.action == "blocked"
        assert "safety protocol" in res.response.lower()


# ==============================================================================
# Text Cleaning for Speech Tests
# ==============================================================================
def test_clean_text_for_speech():
    raw_markdown = "**Greetings, Sir.** Check out [Google](https://google.com) and `python code`."
    cleaned = clean_text_for_speech(raw_markdown)
    assert "**" not in cleaned
    assert "`" not in cleaned
    assert "[" not in cleaned
    assert "https://" not in cleaned
    assert "Google" in cleaned
    assert "Greetings, Sir." in cleaned


# ==============================================================================
# Full Assistant Offline Fallback Tests
# ==============================================================================
def test_assistant_offline_fallback(test_config):
    assistant = JarvisAssistant(config=test_config)
    # Ensure AI is disabled / unconfigured
    assistant.config.ai.enabled = False

    resp = assistant.process_message("Explain the theory of relativity")
    assert resp.success is False
    assert "did not recognize" in resp.text.lower()
    assert "Settings" in resp.text
    assistant.shutdown()


# ==============================================================================
# Multi-Language Tests
# ==============================================================================
@patch("webbrowser.open")
def test_multilingual_commands(mock_browser, command_handler):
    # Hindi
    res_hi = command_handler.process_command("यूट्यूब खोलो")
    assert res_hi.handled is True
    assert res_hi.action in ("web", "browser")
    assert "youtube.com" in res_hi.data

    # Spanish
    res_es = command_handler.process_command("¿Qué hora es?")
    assert res_es.handled is True
    assert "current time" in res_es.response.lower()

    # Hinglish
    res_hinglish = command_handler.process_command("kya time hua hai")
    assert res_hinglish.handled is True
    assert "current time" in res_hinglish.response.lower()


# ==============================================================================
# Voice-Controlled Browser Automation Tests
# ==============================================================================
def test_voice_browser_youtube_episode(command_handler):
    # Test 1: Taarak Mehta episode 500
    res1 = command_handler.process_command(
        "Jarvis, open YouTube and play Taarak Mehta Ka Ooltah Chashmah episode 500."
    )
    assert res1.handled is True
    assert res1.action == "browser"
    assert "Taarak Mehta Ka Ooltah Chashmah" in res1.response
    assert "500" in res1.response

    # Test 2: Any anime (Naruto Shippuden episode 167)
    res_naruto = command_handler.process_command("play Naruto Shippuden episode 167")
    assert res_naruto.handled is True
    assert res_naruto.action == "browser"
    assert "Naruto Shippuden" in res_naruto.response
    assert "167" in res_naruto.response

    # Test 3: Any detective/drama show (CID episode 1120)
    res_cid = command_handler.process_command("play CID episode 1120")
    assert res_cid.handled is True
    assert res_cid.action == "browser"
    assert "CID" in res_cid.response
    assert "1120" in res_cid.response

    # Test 4: Any international sitcom with Season + Episode (Friends season 2 episode 14)
    res_friends = command_handler.process_command("play Friends season 2 episode 14")
    assert res_friends.handled is True
    assert res_friends.action == "browser"
    assert "Friends" in res_friends.response
    assert "Season 2 Episode 14" in res_friends.response

    # Test 5: Any cartoon (Shinchan episode 45)
    res_shinchan = command_handler.process_command("play Shinchan episode 45")
    assert res_shinchan.handled is True
    assert res_shinchan.action == "browser"
    assert "Shinchan" in res_shinchan.response
    assert "45" in res_shinchan.response

    # Test 6: Inverted pattern "episode 50 of Dragon Ball Z"
    res_dbz = command_handler.process_command("play episode 50 of Dragon Ball Z")
    assert res_dbz.handled is True
    assert res_dbz.action == "browser"
    assert "Dragon Ball Z" in res_dbz.response
    assert "50" in res_dbz.response

    # Test 7: Telugu serial (YouTube lo Karthika Deepam episode 1200 play cheyyi)
    res_telugu = command_handler.process_command(
        "YouTube lo Karthika Deepam episode 1200 play cheyyi."
    )
    assert res_telugu.handled is True
    assert res_telugu.action == "browser"
    assert "Karthika Deepam" in res_telugu.response
    assert "1200" in res_telugu.response


def test_voice_browser_playback_controls(command_handler):
    # Pause
    res_pause = command_handler.process_command("Pause the video.")
    assert res_pause.handled is True
    assert res_pause.action == "browser"
    assert "paused" in res_pause.response.lower()

    # Resume
    res_resume = command_handler.process_command("Resume playback.")
    assert res_resume.handled is True
    assert res_resume.action == "browser"
    assert "resuming" in res_resume.response.lower()

    # Skip 30 seconds
    res_skip = command_handler.process_command("Skip forward 30 seconds.")
    assert res_skip.handled is True
    assert res_skip.action == "browser"
    assert "30" in res_skip.response

    # Volume control
    res_vol = command_handler.process_command("Increase the volume to 70 percent.")
    assert res_vol.handled is True
    assert res_vol.action == "browser"
    assert "70" in res_vol.response


def test_voice_browser_universal_search(command_handler):
    # Google search
    res_g = command_handler.process_command(
        "Open Google and search for the latest Java interview questions."
    )
    assert res_g.handled is True
    assert res_g.action == "browser"

    # Amazon search
    res_amz = command_handler.process_command(
        "Open Amazon and search for wireless headphones."
    )
    assert res_amz.handled is True
    assert res_amz.action == "browser"

    # GitHub repos
    res_gh = command_handler.process_command("Open GitHub and open my repositories.")
    assert res_gh.handled is True
    assert res_gh.action == "browser"

    # Google Maps directions
    res_maps = command_handler.process_command(
        "Open Google Maps and show directions to Charminar."
    )
    assert res_maps.handled is True
    assert res_maps.action == "browser"


def test_voice_sleep_and_wake(command_handler):
    # Go to sleep
    res_sleep = command_handler.process_command("Jarvis, go to sleep.")
    assert res_sleep.handled is True
    assert res_sleep.action == "sleep"
    assert "going to sleep" in res_sleep.response.lower()

    # Wake up
    res_wake = command_handler.process_command("Hey Jarvis.")
    assert res_wake.handled is True
    assert res_wake.action in ("wake", "none")

