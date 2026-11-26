"""
Tests for J.A.R.V.I.S. Android Voice-Controlled Features
Verifies Android application launching, Play Store installation, and downloads management.
"""

import pytest
from app.intent_parser import IntentParser, IntentType
from api.index import parser as web_parser


def test_android_app_launcher_web_parser():
    # WhatsApp
    res = web_parser.parse("Hey Jarvis, open WhatsApp")
    assert res["intent"] == "OPEN_APP"
    assert res["package"] == "com.whatsapp"
    assert "com.whatsapp" in res["intent_uri"]

    # YouTube
    res = web_parser.parse("Open YouTube")
    assert res["intent"] in ("OPEN_APP", "OPEN_WEBSITE")

    # Camera
    res = web_parser.parse("Open Camera")
    assert res["intent"] == "OPEN_APP"
    assert "IMAGE_CAPTURE" in res["intent_uri"]

    # Settings
    res = web_parser.parse("Open Settings")
    assert res["intent"] == "OPEN_APP"
    assert "SETTINGS" in res["intent_uri"]


def test_android_play_store_installation():
    res = web_parser.parse("Install Spotify on Play Store")
    assert res["intent"] == "INSTALL_APP"
    assert "com.spotify.music" in res["market_uri"]

    res_search = web_parser.parse("Search Play Store for photo editor")
    assert res_search["intent"] == "INSTALL_APP"
    assert "market://search?q=photo" in res_search["market_uri"]


def test_android_downloads_management():
    res = web_parser.parse("Open downloads")
    assert res["intent"] == "MANAGE_DOWNLOADS"
    assert "downloads" in res["intent_uri"]

    res_dl = web_parser.parse("Download permitted file https://example.com/test.pdf")
    assert res_dl["intent"] == "DOWNLOAD_FILE"
    assert res_dl["target_url"] == "https://example.com/test.pdf"
