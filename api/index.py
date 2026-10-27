"""
JarvisAI - Vercel Serverless API
Handles natural language intent parsing, entity extraction,
and command processing for the web-based Jarvis assistant.
"""

from http.server import BaseHTTPRequestHandler
import json
import logging
import os
import re
import sys
import urllib.parse
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("JarvisAI.VercelAPI")


class IntentType:
    OPEN_YOUTUBE_AND_PLAY = "OPEN_YOUTUBE_AND_PLAY"
    PLAY_MEDIA = "PLAY_MEDIA"
    PAUSE_MEDIA = "PAUSE_MEDIA"
    RESUME_MEDIA = "RESUME_MEDIA"
    SEEK_MEDIA = "SEEK_MEDIA"
    NEXT_MEDIA = "NEXT_MEDIA"
    CONTROL_VOLUME = "CONTROL_VOLUME"
    TOGGLE_CAPTIONS = "TOGGLE_CAPTIONS"
    STOP_MEDIA = "STOP_MEDIA"
    SEARCH_WEBSITE = "SEARCH_WEBSITE"
    OPEN_WEBSITE = "OPEN_WEBSITE"
    SCROLL_PAGE = "SCROLL_PAGE"
    GO_TO_SLEEP = "GO_TO_SLEEP"
    WAKE_UP = "WAKE_UP"
    TIME_DATE = "TIME_DATE"
    HELP = "HELP"
    UNKNOWN = "UNKNOWN"


class WebIntentParser:
    """Parses natural voice commands into structured intent objects with entity extraction."""

    def __init__(self):
        self.show_aliases = {
            "taarak mehta": "Taarak Mehta Ka Ooltah Chashmah",
            "tarak mehta": "Taarak Mehta Ka Ooltah Chashmah",
            "tmkoc": "Taarak Mehta Ka Ooltah Chashmah",
            "taarak mehta ka ooltah chashmah": "Taarak Mehta Ka Ooltah Chashmah",
            "cid": "CID",
            "the kapil sharma show": "The Kapil Sharma Show",
            "kapil sharma": "The Kapil Sharma Show",
        }

    def clean_voice_prefix(self, text: str) -> str:
        t = text.strip()
        t = re.sub(r"^(?:hey\s+|hi\s+|ok\s+|hello\s+)?jarvis[,\s:]*", "", t, flags=re.IGNORECASE)
        t = re.sub(
            r"^(?:please|could you please|can you please|would you please|can you|could you|kindly)\s+",
            "",
            t,
            flags=re.IGNORECASE,
        )
        return t.strip()

    def parse(self, text: str) -> dict:
        raw = text.strip()
        raw_lower = re.sub(r"[.?!,]+$", "", raw.lower()).strip()

        # Wake-word alone
        if re.search(r"^(?:hey\s+|hi\s+|ok\s+|hello\s+)?jarvis$", raw_lower):
            return {
                "intent": IntentType.WAKE_UP,
                "action": "wake_up",
                "spoken_response": "Online and ready, Sir.",
                "raw_text": raw,
            }

        cleaned = self.clean_voice_prefix(raw)
        lower = re.sub(r"[.?!,]+$", "", cleaned.lower()).strip()

        # 1. Sleep & Wake Control
        if re.search(r"\b(?:go\s+to\s+sleep|sleep\s+now|take\s+a\s+rest|paduko)\b", lower):
            return {
                "intent": IntentType.GO_TO_SLEEP,
                "action": "go_to_sleep",
                "spoken_response": "Entering standby mode. Say 'Hey Jarvis' to wake me.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:wake\s+up|le|meluko|start\s+listening)\b", lower):
            return {
                "intent": IntentType.WAKE_UP,
                "action": "wake_up",
                "spoken_response": "Online and listening, Sir.",
                "raw_text": raw,
            }

        # 2. Time & Date
        if re.search(r"\b(?:what(?:\s+is|\s*'s)?\s+the\s+time|current\s+time|samayam\s+enta)\b", lower):
            now = datetime.now()
            time_str = now.strftime("%I:%M %p")
            return {
                "intent": IntentType.TIME_DATE,
                "action": "speak",
                "spoken_response": f"It is currently {time_str}, Sir.",
                "raw_text": raw,
            }

        # 3. Media Controls
        if re.search(r"\b(?:pause(?:\s+the)?(?:\s+video|\s+playback|\s+song)?|aapu|ruk)\b", lower):
            return {
                "intent": IntentType.PAUSE_MEDIA,
                "action": "pause_media",
                "spoken_response": "Playback paused, Sir.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:resume(?:\s+the)?(?:\s+video|\s+playback)?|continue\s+playback|mallii\s+play\s+cheyyi)\b", lower):
            return {
                "intent": IntentType.RESUME_MEDIA,
                "action": "resume_media",
                "spoken_response": "Resuming playback, Sir.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:stop(?:\s+the)?(?:\s+video|\s+playback|\s+music)?)\b", lower):
            return {
                "intent": IntentType.STOP_MEDIA,
                "action": "stop_media",
                "spoken_response": "Video stopped, Sir.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:next(?:\s+video|\s+episode|\s+song)?|skip\s+this\s+video)\b", lower):
            return {
                "intent": IntentType.NEXT_MEDIA,
                "action": "next_media",
                "spoken_response": "Playing next video, Sir.",
                "raw_text": raw,
            }

        # Seek media (e.g. "skip forward 30 seconds", "go back 10 seconds")
        seek_match = re.search(r"\b(?:skip|jump|go|forward|back|rewind)\b.*?(\d+)\s*(?:sec|second|seconds|s)\b", lower)
        if seek_match:
            seconds = int(seek_match.group(1))
            is_back = bool(re.search(r"\b(?:back|backward|rewind|previous)\b", lower))
            offset = -seconds if is_back else seconds
            direction_word = "backward" if is_back else "forward"
            return {
                "intent": IntentType.SEEK_MEDIA,
                "action": "seek_media",
                "offset_seconds": offset,
                "spoken_response": f"Skipping {direction_word} {seconds} seconds, Sir.",
                "raw_text": raw,
            }

        # Volume control (e.g. "set volume to 80 percent", "increase volume")
        vol_match = re.search(r"\b(?:volume|sound)\b.*?(\d+)\s*(?:%|percent)?", lower)
        if vol_match:
            level = max(0, min(100, int(vol_match.group(1))))
            return {
                "intent": IntentType.CONTROL_VOLUME,
                "action": "control_volume",
                "volume_level": level,
                "spoken_response": f"Volume set to {level} percent, Sir.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:increase\s+volume|sound\s+penchu|volume\s+up)\b", lower):
            return {
                "intent": IntentType.CONTROL_VOLUME,
                "action": "control_volume_relative",
                "volume_delta": +15,
                "spoken_response": "Increasing volume, Sir.",
                "raw_text": raw,
            }

        if re.search(r"\b(?:decrease\s+volume|sound\s+tagginchu|volume\s+down)\b", lower):
            return {
                "intent": IntentType.CONTROL_VOLUME,
                "action": "control_volume_relative",
                "volume_delta": -15,
                "spoken_response": "Lowering volume, Sir.",
                "raw_text": raw,
            }

        # 4. Universal YouTube Show & Episode Playback
        # Matches patterns like:
        # "open youtube and play taarak mehta episode 500"
        # "play naruto shippuden episode 167"
        # "youtube lo taarak mehta episode 500 play cheyyi"
        show_match = self._extract_show_and_episode(lower)
        if show_match:
            show, episode, full_query = show_match
            encoded_query = urllib.parse.quote_plus(full_query)
            return {
                "intent": IntentType.PLAY_MEDIA,
                "action": "play_youtube",
                "show": show,
                "episode": episode,
                "query": full_query,
                "youtube_search_url": f"https://www.youtube.com/results?search_query={encoded_query}",
                "spoken_response": f"Opening YouTube and playing {show} episode {episode}, Sir.",
                "raw_text": raw,
            }

        # 5. General YouTube Playback (Songs, News, Tutorials, Moods)
        yt_general = re.search(
            r"\b(?:open\s+youtube\s+and\s+play|play|search\s+youtube\s+for|youtube\s+lo\s+(?:.*)\s+play\s+cheyyi)\s+(.+)",
            lower,
        )
        if yt_general or "youtube" in lower:
            target_query = yt_general.group(1) if yt_general else lower
            # Clean fillers
            target_query = re.sub(r"^(?:on\s+youtube|in\s+youtube|youtube\s+lo)\s*", "", target_query).strip()
            target_query = re.sub(r"\s+(?:on\s+youtube|in\s+youtube|youtube\s+lo)$", "", target_query).strip()
            if not target_query:
                target_query = "trending videos"

            encoded_query = urllib.parse.quote_plus(target_query)
            return {
                "intent": IntentType.PLAY_MEDIA,
                "action": "play_youtube",
                "query": target_query,
                "youtube_search_url": f"https://www.youtube.com/results?search_query={encoded_query}",
                "spoken_response": f"Playing {target_query} on YouTube, Sir.",
                "raw_text": raw,
            }

        # 6. Mood-Based Music
        mood_match = re.search(r"\b(?:mood|happy|sad|chill|relax|focus|workout|energetic)\b", lower)
        if mood_match:
            mood_word = mood_match.group(0)
            mood_queries = {
                "happy": "happy upbeat feel good songs",
                "energetic": "energetic workout motivational songs",
                "chill": "chill lofi hip hop beats to relax",
                "relax": "relaxing soothing acoustic melodies",
                "sad": "comforting emotional melodies",
                "focus": "deep focus ambient study music",
            }
            q = mood_queries.get(mood_word, f"{mood_word} vibe songs")
            encoded_query = urllib.parse.quote_plus(q)
            return {
                "intent": IntentType.PLAY_MEDIA,
                "action": "play_youtube",
                "query": q,
                "youtube_search_url": f"https://www.youtube.com/results?search_query={encoded_query}",
                "spoken_response": f"Playing curated {mood_word} tracks to elevate your mood, Sir.",
                "raw_text": raw,
            }

        # 7. Universal Website Search & Navigation
        # e.g. "open google and search for latest java interview questions"
        search_site_match = re.search(
            r"\bopen\s+([a-zA-Z0-9_\-\.]+)\s+(?:and\s+)?search(?:\s+for)?\s+(.+)",
            lower,
        )
        if search_site_match:
            site = search_site_match.group(1).lower()
            query = search_site_match.group(2).strip()
            url = self._build_search_url(site, query)
            return {
                "intent": IntentType.SEARCH_WEBSITE,
                "action": "open_url",
                "website": site,
                "query": query,
                "target_url": url,
                "spoken_response": f"Searching {site.title()} for {query}, Sir.",
                "raw_text": raw,
            }

        # Direct search commands: "search amazon for wireless headphones"
        direct_search = re.search(r"\bsearch\s+([a-zA-Z0-9_\-\.]+)\s+for\s+(.+)", lower)
        if direct_search:
            site = direct_search.group(1).lower()
            query = direct_search.group(2).strip()
            url = self._build_search_url(site, query)
            return {
                "intent": IntentType.SEARCH_WEBSITE,
                "action": "open_url",
                "website": site,
                "query": query,
                "target_url": url,
                "spoken_response": f"Searching {site.title()} for {query}, Sir.",
                "raw_text": raw,
            }

        # Open website: "open github", "open chatgpt", "open gmail"
        open_site = re.search(r"\bopen\s+([a-zA-Z0-9_\-\.\s]+)", lower)
        if open_site:
            site_target = open_site.group(1).strip()
            url = self._resolve_site_url(site_target)
            return {
                "intent": IntentType.OPEN_WEBSITE,
                "action": "open_url",
                "website": site_target,
                "target_url": url,
                "spoken_response": f"Opening {site_target.title()}, Sir.",
                "raw_text": raw,
            }

        # Fallback Google search
        encoded = urllib.parse.quote_plus(cleaned)
        return {
            "intent": IntentType.SEARCH_WEBSITE,
            "action": "open_url",
            "website": "google",
            "query": cleaned,
            "target_url": f"https://www.google.com/search?q={encoded}",
            "spoken_response": f"Searching Google for {cleaned}, Sir.",
            "raw_text": raw,
        }

    def _extract_show_and_episode(self, text: str) -> tuple | None:
        """Universal regex extracting any TV show title and episode number."""
        clean = re.sub(
            r"^(?:open\s+youtube\s+and\s+play|play|watch|start|youtube\s+lo)\s+",
            "",
            text,
            flags=re.IGNORECASE,
        ).strip()
        clean = re.sub(r"\s+play\s+cheyyi$", "", clean, flags=re.IGNORECASE).strip()

        # Pattern 1: <show> season <S> episode <E>
        s_e_match = re.search(r"^(.*?)\s+season\s+(\d+)\s+episode\s+(\d+)", clean, flags=re.IGNORECASE)
        if s_e_match:
            show = s_e_match.group(1).strip().title()
            s_num = s_e_match.group(2)
            e_num = s_e_match.group(3)
            show_name = self.show_aliases.get(show.lower(), show)
            full_query = f"{show_name} season {s_num} episode {e_num}"
            return show_name, f"S{s_num}E{e_num}", full_query

        # Pattern 2: <show> episode <E>
        ep_match = re.search(r"^(.*?)\s+episode\s+(\d+)", clean, flags=re.IGNORECASE)
        if ep_match:
            raw_show = ep_match.group(1).strip().title()
            ep_num = ep_match.group(2)
            show_name = self.show_aliases.get(raw_show.lower(), raw_show)
            full_query = f"{show_name} episode {ep_num}"
            return show_name, ep_num, full_query

        # Pattern 3: episode <E> of <show>
        ep_of_match = re.search(r"episode\s+(\d+)\s+(?:of|in)\s+(.*)", clean, flags=re.IGNORECASE)
        if ep_of_match:
            ep_num = ep_of_match.group(1)
            raw_show = ep_of_match.group(2).strip().title()
            show_name = self.show_aliases.get(raw_show.lower(), raw_show)
            full_query = f"{show_name} episode {ep_num}"
            return show_name, ep_num, full_query

        return None

    def _build_search_url(self, site: str, query: str) -> str:
        q = urllib.parse.quote_plus(query)
        site_clean = site.lower().replace(" ", "").replace(".com", "")
        if "google" in site_clean:
            return f"https://www.google.com/search?q={q}"
        elif "amazon" in site_clean:
            return f"https://www.amazon.in/s?k={q}"
        elif "github" in site_clean:
            return f"https://github.com/search?q={q}"
        elif "youtube" in site_clean:
            return f"https://www.youtube.com/results?search_query={q}"
        elif "map" in site_clean:
            return f"https://www.google.com/maps/search/{q}"
        elif "reddit" in site_clean:
            return f"https://www.reddit.com/search/?q={q}"
        elif "wiki" in site_clean:
            return f"https://en.wikipedia.org/wiki/Special:Search?search={q}"
        return f"https://www.google.com/search?q=site%3A{site}++{q}"

    def _resolve_site_url(self, site: str) -> str:
        s = site.lower().strip()
        shortcuts = {
            "google": "https://www.google.com",
            "youtube": "https://www.youtube.com",
            "github": "https://github.com",
            "gmail": "https://mail.google.com",
            "chatgpt": "https://chatgpt.com",
            "amazon": "https://www.amazon.in",
            "maps": "https://maps.google.com",
            "google maps": "https://maps.google.com",
            "spotify": "https://open.spotify.com",
            "netflix": "https://www.netflix.com",
            "twitter": "https://twitter.com",
            "x": "https://x.com",
            "linkedin": "https://www.linkedin.com",
            "reddit": "https://www.reddit.com",
            "python": "https://docs.python.org/3/",
            "python docs": "https://docs.python.org/3/",
        }
        if s in shortcuts:
            return shortcuts[s]
        if "." in s:
            return f"https://{s}" if not s.startswith("http") else s
        return f"https://www.{s}.com"


# Initialize parser singleton
parser = WebIntentParser()


class handler(BaseHTTPRequestHandler):
    """Vercel Serverless HTTP Handler."""

    def _set_cors_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")

    def do_OPTIONS(self):
        self.send_response(200)
        self._set_cors_headers()
        self.end_headers()

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed_url.query)

        if parsed_url.path.endswith("/health"):
            self.send_response(200)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            response = {"status": "healthy", "service": "JarvisAI Serverless API", "version": "1.0.0"}
            self.wfile.write(json.dumps(response).encode("utf-8"))
            return

        # Query parsing via GET param ?q=
        query = params.get("q", [""])[0]
        if not query:
            self.send_response(200)
            self._set_cors_headers()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(
                json.dumps({"status": "ready", "hint": "Pass ?q=<voice_command> or POST JSON"}).encode("utf-8")
            )
            return

        result = parser.parse(query)
        self.send_response(200)
        self._set_cors_headers()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode("utf-8"))

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)

        try:
            body = json.loads(post_data.decode("utf-8")) if post_data else {}
        except Exception:
            body = {}

        query = body.get("query", body.get("text", body.get("command", "")))
        result = parser.parse(query)

        self.send_response(200)
        self._set_cors_headers()
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode("utf-8"))
