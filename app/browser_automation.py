"""
JarvisAI - Voice-Controlled Browser Automation Engine
Powered by Playwright with thread-safe controller, intelligent YouTube video selection,
in-page playback controls (pause/resume/seek/volume/next/captions),
and universal website navigation.
"""

from __future__ import annotations

import logging
import os
import queue
import re
import threading
import time
import urllib.parse
from typing import Any, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger("JarvisAI.BrowserAutomation")


class BrowserAutomationController:
    """
    Manages a persistent, visible Playwright browser instance across user voice commands.
    All Playwright operations run on a dedicated worker thread to ensure strict thread-affinity.
    """

    _instance: Optional[BrowserAutomationController] = None
    _lock = threading.Lock()

    @classmethod
    def get_instance(cls) -> BrowserAutomationController:
        with cls._lock:
            if cls._instance is None:
                cls._instance = BrowserAutomationController()
                cls._instance.start()
            return cls._instance

    def __init__(self):
        self._cmd_queue: queue.Queue = queue.Queue()
        self._worker_thread = threading.Thread(
            target=self._run_browser_loop, daemon=True, name="Playwright-BrowserWorker"
        )
        self._is_running = True
        self._is_ready = threading.Event()

        # Playwright references (only accessed inside worker thread)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        self._last_active_site: str = "none"

    def start(self) -> None:
        """Starts the background Playwright worker thread."""
        if not self._worker_thread.is_alive():
            self._worker_thread.start()
            # Wait up to 5s for worker initialization
            self._is_ready.wait(timeout=5.0)

    def _run_browser_loop(self) -> None:
        """Main loop of the dedicated browser thread."""
        from playwright.sync_api import sync_playwright

        try:
            with sync_playwright() as p:
                self._playwright = p
                self._is_ready.set()
                logger.info("Playwright worker thread initialized successfully.")

                while self._is_running:
                    try:
                        task_item = self._cmd_queue.get(timeout=0.2)
                    except queue.Empty:
                        continue

                    func, args, kwargs, res_queue = task_item
                    try:
                        result = func(*args, **kwargs)
                        res_queue.put((True, result))
                    except Exception as err:
                        logger.error(f"Browser task error in {func.__name__}: {err}", exc_info=True)
                        res_queue.put((False, str(err)))
                    finally:
                        self._cmd_queue.task_done()

                # Clean shutdown
                self._cleanup_browser_resources()
        except Exception as e:
            logger.error(f"Fatal error in Playwright worker loop: {e}", exc_info=True)
            self._is_ready.set()

    def _cleanup_browser_resources(self) -> None:
        """Closes pages, context, and browser."""
        try:
            if self._page and not self._page.is_closed():
                self._page.close()
        except Exception:
            pass
        try:
            if self._context:
                self._context.close()
        except Exception:
            pass
        try:
            if self._browser:
                self._browser.close()
        except Exception:
            pass
        self._page = None
        self._context = None
        self._browser = None

    def _dispatch(self, func: Callable, *args, timeout: float = 25.0, **kwargs) -> Tuple[bool, Any]:
        """Dispatches a method to be executed on the dedicated Playwright thread."""
        if not self._worker_thread.is_alive():
            return False, "Browser engine is not running."

        res_queue: queue.Queue = queue.Queue()
        self._cmd_queue.put((func, args, kwargs, res_queue))
        try:
            success, val = res_queue.get(timeout=timeout)
            return success, val
        except queue.Empty:
            return False, f"Browser operation timed out after {timeout} seconds."

    # =========================================================================
    # Internal Thread-Worker Methods (Run strictly inside _run_browser_loop)
    # =========================================================================

    def _ensure_browser_on_thread(self) -> Any:
        """Ensures a visible browser window and page exist."""
        if self._page and not self._page.is_closed():
            return self._page

        # Launch visible browser (prefer Chrome, fallback to Edge, then Chromium)
        launch_kwargs = {
            "headless": False,
            "args": [
                "--start-maximized",
                "--autoplay-policy=no-user-gesture-required",
                "--disable-blink-features=AutomationControlled",
            ],
        }

        # Check for local Chrome or Edge
        browser_inst = None
        for channel in ["chrome", "msedge", None]:
            try:
                if channel:
                    browser_inst = self._playwright.chromium.launch(channel=channel, **launch_kwargs)
                else:
                    browser_inst = self._playwright.chromium.launch(**launch_kwargs)
                if browser_inst:
                    logger.info(f"Launched browser using channel: {channel or 'bundled chromium'}")
                    break
            except Exception as e:
                logger.warning(f"Could not launch browser with channel '{channel}': {e}")

        if not browser_inst:
            raise RuntimeError("Failed to launch Chrome, Edge, or Chromium via Playwright.")

        self._browser = browser_inst
        # Setup context with high-fidelity realistic user-agent & viewport
        self._context = self._browser.new_context(
            no_viewport=True,
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/126.0.0.0 Safari/537.36"
            ),
        )
        self._page = self._context.new_page()
        return self._page

    def _dismiss_popups_on_thread(self, page: Any) -> None:
        """Attempts to dismiss cookie, consent, and subscription banners."""
        popup_selectors = [
            "button:has-text('Accept all')",
            "button:has-text('I agree')",
            "button:has-text('Accept')",
            "button:has-text('Dismiss')",
            "button:has-text('No thanks')",
            "ytd-consent-bump-v2-lightbox button",
            "tp-yt-paper-button:has-text('No thanks')",
            "#dismiss-button",
        ]
        for sel in popup_selectors:
            try:
                elem = page.locator(sel).first
                if elem.is_visible(timeout=500):
                    elem.click(timeout=1000)
                    time.sleep(0.3)
                    break
            except Exception:
                pass

    # =========================================================================
    # YouTube Automation Core
    # =========================================================================

    def _play_youtube_on_thread(
        self, query: str, show: str = "", episode: str = ""
    ) -> Tuple[bool, str]:
        """
        Searches YouTube for the query, selects the best matching video
        (evaluating episode number, title match, official channels), and starts playback.
        """
        page = self._ensure_browser_on_thread()
        self._last_active_site = "youtube"

        search_query = query.strip()
        if not search_query:
            search_query = "trending music playlist"

        encoded = urllib.parse.quote_plus(search_query)
        search_url = f"https://www.youtube.com/results?search_query={encoded}"
        logger.info(f"Navigating to YouTube search: {search_url}")

        page.goto(search_url, wait_until="domcontentloaded", timeout=15000)
        self._dismiss_popups_on_thread(page)

        # Wait for video renderer list
        try:
            page.wait_for_selector("ytd-video-renderer, ytd-rich-item-renderer", timeout=7000)
        except Exception:
            pass

        time.sleep(1.0)
        self._dismiss_popups_on_thread(page)

        # Extract candidates from top results
        candidate_count = 0
        best_href = None
        best_title = ""
        highest_score = -1

        try:
            # Evaluate top 8 video renderers in page context
            raw_candidates = page.evaluate(
                """() => {
                    const renderers = Array.from(document.querySelectorAll('ytd-video-renderer')).slice(0, 8);
                    return renderers.map(r => {
                        const titleElem = r.querySelector('#video-title');
                        const channelElem = r.querySelector('#channel-info #text, .ytd-channel-name #text');
                        const isVerified = !!r.querySelector('ytd-badge-supported-renderer, [aria-label*="Verified"]');
                        return {
                            title: titleElem ? titleElem.innerText.trim() : '',
                            href: titleElem ? titleElem.href : '',
                            channel: channelElem ? channelElem.innerText.trim() : '',
                            verified: isVerified
                        };
                    }).filter(c => c.href && c.title);
                }"""
            )
            candidate_count = len(raw_candidates)
        except Exception as e:
            logger.warning(f"Error extracting video renderers: {e}")
            raw_candidates = []

        # Target episode matching normalization
        ep_lower = str(episode).lower().strip() if episode else ""
        ep_num = ""
        season_num = ""

        # Extract season and episode numbers if present
        s_match = re.search(r"season\s*(\d+)", ep_lower)
        if s_match:
            season_num = s_match.group(1)

        ep_match = re.search(r"(?:episode|ep|part)?\s*(\d+)", ep_lower)
        if ep_match:
            ep_num = ep_match.group(1)

        is_latest_tag = any(k in ep_lower for k in ["latest", "today", "new", "recent"])

        for cand in raw_candidates:
            title = cand.get("title", "")
            title_lower = title.lower()
            channel = cand.get("channel", "")
            channel_lower = channel.lower()
            score = 10  # baseline

            # 1. Episode and Season Matching (Massive weight)
            if season_num and ep_num:
                # Look for "S01E05", "Season 1 Episode 5", "S1 E5", etc.
                s_pattern = rf"(?:season\s*{season_num}|s0?{season_num})"
                e_pattern = rf"(?:episode\s*{ep_num}|ep\s*{ep_num}|e0?{ep_num})"
                if re.search(s_pattern, title_lower) and re.search(e_pattern, title_lower):
                    score += 150
                elif re.search(rf"\b{ep_num}\b", title_lower):
                    score += 60
            elif ep_num:
                # Look for exact episode number: "500", "ep 500", "episode 500", "ep. 500", "#500"
                if re.search(rf"\b(?:ep|episode|part|#)?\s*{re.escape(ep_num)}\b", title_lower):
                    score += 120
                elif ep_num in title_lower:
                    score += 50
                else:
                    # Penalize videos with a distinctly different episode number
                    diff_ep = re.search(r"\b(?:ep|episode|part)\s*(\d+)\b", title_lower)
                    if diff_ep and diff_ep.group(1) != ep_num:
                        score -= 80
            elif is_latest_tag:
                if any(w in title_lower for w in ["latest", "today", "full episode", "new episode"]):
                    score += 80

            # 2. Show Keyword Matches
            if show:
                show_clean = show.lower().strip()
                if show_clean in title_lower:
                    score += 60
                else:
                    words = [w for w in show_clean.split() if len(w) > 2]
                    matched_words = sum(1 for w in words if w in title_lower)
                    if words:
                        score += int(50 * (matched_words / len(words)))

            # 3. Channel Verification & Authority
            if cand.get("verified"):
                score += 30

            # If channel matches show name or major studio/network
            if show and any(w in channel_lower for w in show.lower().split() if len(w) > 2):
                score += 35

            for net_kw in [
                "official", "verified", "tv", "entertainment", "studios", "network",
                "media", "channel", "sab", "sonyliv", "zee", "star", "colors", "etv",
                "crunchyroll", "netflix", "prime", "warner", "hbo", "disney", "cartoon"
            ]:
                if net_kw in channel_lower:
                    score += 20
                    break

            if score > highest_score:
                highest_score = score
                best_href = cand.get("href")
                best_title = title

        # Fallback if candidates couldn't be parsed: click the first video title link directly
        if not best_href:
            try:
                first_link = page.locator("ytd-video-renderer #video-title").first
                if first_link.is_visible(timeout=3000):
                    best_title = first_link.inner_text()
                    best_href = first_link.get_attribute("href")
                    if best_href and not best_href.startswith("http"):
                        best_href = f"https://www.youtube.com{best_href}"
            except Exception:
                pass

        if not best_href:
            return False, f"Could not locate a suitable video for '{search_query}' on YouTube."

        logger.info(f"Selected best video (score={highest_score}): {best_title} -> {best_href}")
        page.goto(best_href, wait_until="domcontentloaded", timeout=15000)
        self._dismiss_popups_on_thread(page)

        # Ensure video starts playing and unmuted
        time.sleep(1.2)
        try:
            page.evaluate(
                """() => {
                    const v = document.querySelector('video');
                    if (v) {
                        v.muted = false;
                        v.play().catch(() => {});
                    }
                }"""
            )
        except Exception:
            pass

        # Skip ads if available
        self._skip_ad_on_thread(page)

        # Formulate voice response
        if show and episode:
            response = f"Playing {show} {episode} on YouTube, Sir."
        elif show:
            response = f"Playing {show} on YouTube, Sir."
        else:
            response = f"Playing '{best_title}' on YouTube, Sir."

        return True, response

    def _skip_ad_on_thread(self, page: Any) -> None:
        """Attempts to click skip ad buttons if present."""
        ad_selectors = [
            ".ytp-ad-skip-button",
            ".ytp-ad-skip-button-modern",
            "button.ytp-skip-ad-button",
            ".ytp-ad-overlay-close-button",
        ]
        for sel in ad_selectors:
            try:
                elem = page.locator(sel).first
                if elem.is_visible(timeout=600):
                    elem.click(timeout=1000)
                    break
            except Exception:
                pass

    def _pause_media_on_thread(self) -> Tuple[bool, str]:
        """Pauses the currently active media player."""
        page = self._ensure_browser_on_thread()
        paused = page.evaluate(
            """() => {
                const v = document.querySelector('video, audio');
                if (v && !v.paused) {
                    v.pause();
                    return true;
                }
                return false;
            }"""
        )
        if not paused:
            # Fallback keyboard press 'k'
            page.keyboard.press("k")
        return True, "Playback paused, Sir."

    def _resume_media_on_thread(self) -> Tuple[bool, str]:
        """Resumes playback on the active media player."""
        page = self._ensure_browser_on_thread()
        resumed = page.evaluate(
            """() => {
                const v = document.querySelector('video, audio');
                if (v && v.paused) {
                    v.play().catch(() => {});
                    return true;
                }
                return false;
            }"""
        )
        if not resumed:
            page.keyboard.press("k")
        return True, "Resuming playback, Sir."

    def _seek_media_on_thread(self, seconds: int) -> Tuple[bool, str]:
        """Seeks forward or backward by N seconds."""
        page = self._ensure_browser_on_thread()
        new_time = page.evaluate(
            """(sec) => {
                const v = document.querySelector('video, audio');
                if (v) {
                    v.currentTime = Math.max(0, v.currentTime + sec);
                    return Math.round(v.currentTime);
                }
                return -1;
            }""",
            seconds,
        )
        if seconds > 0:
            return True, f"Skipped forward {seconds} seconds."
        else:
            return True, f"Rewound {abs(seconds)} seconds."

    def _next_media_on_thread(self) -> Tuple[bool, str]:
        """Plays the next video / track."""
        page = self._ensure_browser_on_thread()
        # Try YouTube next button or Shift+N
        clicked = False
        try:
            next_btn = page.locator(".ytp-next-button").first
            if next_btn.is_visible(timeout=1000):
                next_btn.click()
                clicked = True
        except Exception:
            pass

        if not clicked:
            page.keyboard.press("Shift+N")

        time.sleep(1.0)
        self._skip_ad_on_thread(page)
        return True, "Playing the next video, Sir."

    def _control_volume_on_thread(self, percent: int) -> Tuple[bool, str]:
        """Sets media player volume from 0 to 100 percent."""
        page = self._ensure_browser_on_thread()
        pct = max(0, min(100, percent))
        page.evaluate(
            """(vol) => {
                const v = document.querySelector('video, audio');
                if (v) {
                    v.volume = vol / 100.0;
                    v.muted = false;
                }
            }""",
            pct,
        )
        return True, f"Volume adjusted to {pct} percent, Sir."

    def _toggle_captions_on_thread(self) -> Tuple[bool, str]:
        """Toggles subtitles/captions on or off."""
        page = self._ensure_browser_on_thread()
        page.keyboard.press("c")
        return True, "Subtitles toggled, Sir."

    def _stop_media_on_thread(self) -> Tuple[bool, str]:
        """Stops video playback and pauses media."""
        page = self._ensure_browser_on_thread()
        page.evaluate(
            """() => {
                const v = document.querySelector('video, audio');
                if (v) {
                    v.pause();
                    v.currentTime = 0;
                }
            }"""
        )
        return True, "Video stopped, Sir."

    # =========================================================================
    # Universal Website Navigation & Search
    # =========================================================================

    def _search_google_on_thread(self, query: str) -> Tuple[bool, str]:
        """Navigates to Google and performs an automated search."""
        page = self._ensure_browser_on_thread()
        self._last_active_site = "google"
        encoded = urllib.parse.quote_plus(query)
        url = f"https://www.google.com/search?q={encoded}"
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        self._dismiss_popups_on_thread(page)
        return True, f"Searching Google for '{query}', Sir. Results are on screen."

    def _search_amazon_on_thread(self, query: str) -> Tuple[bool, str]:
        """Searches Amazon for products."""
        page = self._ensure_browser_on_thread()
        self._last_active_site = "amazon"
        encoded = urllib.parse.quote_plus(query)
        # Default to amazon.in for Indian locale with fallback
        url = f"https://www.amazon.in/s?k={encoded}"
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=15000)
        except Exception:
            page.goto(f"https://www.amazon.com/s?k={encoded}", wait_until="domcontentloaded", timeout=15000)
        self._dismiss_popups_on_thread(page)
        return True, f"Searching Amazon for '{query}', Sir."

    def _navigate_github_on_thread(self, subpath: str = "") -> Tuple[bool, str]:
        """Navigates to GitHub or GitHub repositories."""
        page = self._ensure_browser_on_thread()
        self._last_active_site = "github"
        if "repo" in subpath.lower():
            url = "https://github.com?tab=repositories"
            resp = "Opening your GitHub repositories, Sir."
        else:
            url = "https://github.com"
            resp = "Opening GitHub, Sir."
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        return True, resp

    def _open_maps_directions_on_thread(self, destination: str) -> Tuple[bool, str]:
        """Opens Google Maps with directions to destination."""
        page = self._ensure_browser_on_thread()
        self._last_active_site = "maps"
        encoded = urllib.parse.quote_plus(destination)
        url = f"https://www.google.com/maps/dir//{encoded}"
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        return True, f"Opening Google Maps and showing directions to {destination}, Sir."

    def _navigate_url_on_thread(self, url: str, display_name: str = "") -> Tuple[bool, str]:
        """Navigates directly to any approved or requested web URL."""
        page = self._ensure_browser_on_thread()
        if not url.startswith("http://") and not url.startswith("https://"):
            url = f"https://{url}"
        page.goto(url, wait_until="domcontentloaded", timeout=15000)
        self._dismiss_popups_on_thread(page)
        name = display_name or url
        return True, f"Opening {name} for you, Sir."

    def _scroll_page_on_thread(self, direction: str, pixels: int = 500) -> Tuple[bool, str]:
        """Scrolls the current webpage down or up."""
        page = self._ensure_browser_on_thread()
        px = pixels if direction.lower() == "down" else -pixels
        page.evaluate(f"window.scrollBy({{top: {px}, behavior: 'smooth'}})")
        return True, f"Scrolled {direction}, Sir."

    def _close_browser_on_thread(self) -> Tuple[bool, str]:
        """Closes the browser window."""
        self._cleanup_browser_resources()
        return True, "Browser closed, Sir."

    # =========================================================================
    # Public API Methods (Callable from any thread safely)
    # =========================================================================

    def play_youtube(self, query: str, show: str = "", episode: str = "") -> Tuple[bool, str]:
        """Plays YouTube video matching query, show, and episode."""
        ok, res = self._dispatch(self._play_youtube_on_thread, query, show, episode, timeout=30.0)
        if ok and isinstance(res, tuple):
            return res
        return ok, str(res)

    def pause_media(self) -> Tuple[bool, str]:
        """Pauses currently playing media."""
        ok, res = self._dispatch(self._pause_media_on_thread, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def resume_media(self) -> Tuple[bool, str]:
        """Resumes media playback."""
        ok, res = self._dispatch(self._resume_media_on_thread, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def seek_media(self, seconds: int) -> Tuple[bool, str]:
        """Seeks forward (+seconds) or backward (-seconds)."""
        ok, res = self._dispatch(self._seek_media_on_thread, seconds, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def next_media(self) -> Tuple[bool, str]:
        """Plays the next video."""
        ok, res = self._dispatch(self._next_media_on_thread, timeout=10.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def control_volume(self, percent: int) -> Tuple[bool, str]:
        """Sets player volume to percentage (0 - 100)."""
        ok, res = self._dispatch(self._control_volume_on_thread, percent, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def toggle_captions(self) -> Tuple[bool, str]:
        """Toggles subtitles/captions."""
        ok, res = self._dispatch(self._toggle_captions_on_thread, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def stop_media(self) -> Tuple[bool, str]:
        """Stops media playback."""
        ok, res = self._dispatch(self._stop_media_on_thread, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def search_google(self, query: str) -> Tuple[bool, str]:
        """Searches Google for query."""
        ok, res = self._dispatch(self._search_google_on_thread, query, timeout=20.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def search_amazon(self, query: str) -> Tuple[bool, str]:
        """Searches Amazon for product query."""
        ok, res = self._dispatch(self._search_amazon_on_thread, query, timeout=20.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def navigate_github(self, subpath: str = "") -> Tuple[bool, str]:
        """Navigates GitHub."""
        ok, res = self._dispatch(self._navigate_github_on_thread, subpath, timeout=20.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def open_maps_directions(self, destination: str) -> Tuple[bool, str]:
        """Opens Google Maps directions."""
        ok, res = self._dispatch(self._open_maps_directions_on_thread, destination, timeout=20.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def navigate_url(self, url: str, display_name: str = "") -> Tuple[bool, str]:
        """Navigates to URL."""
        ok, res = self._dispatch(self._navigate_url_on_thread, url, display_name, timeout=20.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def scroll_page(self, direction: str = "down", pixels: int = 500) -> Tuple[bool, str]:
        """Scrolls webpage."""
        ok, res = self._dispatch(self._scroll_page_on_thread, direction, pixels, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))

    def close_browser(self) -> Tuple[bool, str]:
        """Closes browser."""
        ok, res = self._dispatch(self._close_browser_on_thread, timeout=5.0)
        return res if ok and isinstance(res, tuple) else (ok, str(res))
