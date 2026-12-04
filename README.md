# JarvisAI

A personal voice and text assistant inspired by Iron Man's J.A.R.V.I.S., built to work across three environments: a **Windows desktop HUD** (PySide6 + Playwright), a **browser-based Web HUD** deployed on Vercel, and an **Android companion app** that wraps the web interface with native app-launching and download hooks.

Live web deployment: [jarvis-ai-assistant-smoky-beta.vercel.app](https://jarvis-ai-assistant-smoky-beta.vercel.app)

---

## Why I Built This

Most hobby voice assistants either stay stuck in a terminal or break the moment you try to use them outside your laptop. I wanted one project that could handle everyday desktop automation locally (opening apps, controlling YouTube playback hands-free in Chrome, speaking in English or Telugu) while also giving me a lightweight web interface I could pull up on my phone.

Core local commands work offline without any API keys. When a prompt goes beyond predefined actions—like general Q&A—it optionally falls back to Google Gemini or OpenAI if you configure a key.

---

## System Architecture

JarvisAI shares the same core command-parsing philosophy across three runtime modes:

```mermaid
flowchart TB
    subgraph Clients["Client Interfaces"]
        Desktop["Desktop HUD / CLI<br/>(main.py + app/ui.py)"]
        WebHUD["Web HUD PWA<br/>(public/index.html + public/app.js)"]
        Android["Android WebView App<br/>(MainActivity.kt + AndroidBridge)"]
    end

    subgraph Runtime["Execution Backends"]
        LocalCore["JarvisAssistant<br/>(app/assistant.py)"]
        LocalWeb["Localhost HTTP Server<br/>(app/web_server.py)"]
        VercelAPI["Vercel Serverless Function<br/>(api/index.py)"]
    end

    subgraph Engines["Processing & Automation"]
        Lang["Multilingual Normalization<br/>(app/language.py)"]
        Parser["Intent & Entity Parser<br/>(IntentParser / WebIntentParser)"]
        Safety["Allowlist & Safety Guard<br/>(app/commands.py)"]
        Playwright["Playwright Browser Worker<br/>(app/browser_automation.py)"]
        LLM["Optional LLM Fallback<br/>(Gemini / OpenAI via app/ai_client.py)"]
        TTS["Voice Output<br/>(speaker.ps1 / pyttsx3 / Web Speech)"]
    end

    Desktop --> LocalCore
    WebHUD -->|"Local Mode (:3000)"| LocalWeb --> LocalCore
    WebHUD -->|"Cloud Mode (/api/command)"| VercelAPI
    Android -->|"Loads Web HUD + JS Bridge"| WebHUD

    LocalCore --> Lang --> Parser --> Safety
    Safety -->|"Play / Seek / Search"| Playwright
    Safety -->|"General Question"| LLM
    LocalCore --> TTS

    VercelAPI -->|"Intent JSON + Deep Links"| WebHUD
    WebHUD -->|"window.AndroidBridge"| Android
```

### How a Command Flows

Depending on where you trigger a command, it takes one of two paths:

```mermaid
sequenceDiagram
    actor User
    participant UI as Web HUD / Desktop HUD
    participant Parser as IntentParser / WebIntentParser
    participant Guard as Safety & Allowlist Check
    participant Exec as Playwright / AndroidBridge / LLM

    User->>UI: Voice ("Hey Jarvis, ...") or Text input
    UI->>UI: Check wake-word / sleep state

    alt Desktop or Localhost Mode
        UI->>Parser: Normalize language & extract intent
        Parser->>Guard: ParsedIntent (action, query, app, url)
        Guard-->>UI: Block destructive commands (delete, format, shutdown)
        Guard->>Exec: Dispatch to Playwright, approved app, or Gemini/OpenAI
        Exec-->>UI: Result + clean text for TTS
    else Vercel Cloud / Android Mode
        UI->>Parser: POST /api/command
        Parser-->>UI: Structured JSON (intent, target_url, intent_uri, market_uri)
        UI->>Exec: Embedded YouTube IFrame / window.AndroidBridge / window.open
    end

    UI-->>User: Spoken response + HUD status update
```

---

## Features at a Glance

### 1. Desktop Mode (Windows)
- **PySide6 HUD (`app/ui.py`)**: Dark futuristic interface with an animated Arc Reactor status indicator (`Idle`, `Listening`, `Thinking`, `Speaking`, `Sleeping`), chat log, quick command chips, and a Settings modal.
- **Voice Input & Offline TTS**: Uses `SpeechRecognition` with hardware microphone filtering (`app/voice_input.py`) and Windows native `SpeechSynthesizer` (`app/speaker.ps1`) with `pyttsx3` fallback (`app/voice_output.py`).
- **Playwright Browser Automation (`app/browser_automation.py`)**: Runs a dedicated browser worker thread so you can search YouTube, pick and play specific show episodes (e.g., *"Play Naruto Shippuden episode 167"* or *"Play Taarak Mehta episode 500"*), pause, resume, seek forward/back, adjust volume, and toggle captions by voice.
- **Multilingual Support (`app/language.py`)**: Handles English, Indian English, Hindi, Telugu (including transliterated Telugu commands like *"YouTube lo ... play cheyyi"*, *"sound penchu"*, *"paduko"*), and several other languages.
- **Safety Guardrails (`app/commands.py`)**: Desktop applications only launch if they are on the approved allowlist (`app/settings.py`), and destructive phrases (`delete`, `format`, `shutdown`, `drop database`, etc.) are blocked or gated.

### 2. Cloud Web HUD & Localhost Bridge
- **Static Frontend (`public/`)**: Built with vanilla HTML/CSS/JS, Web Speech API for continuous wake-word listening (`"Hey Jarvis"`), SpeechSynthesis for voice feedback, and an embedded YouTube IFrame player deck.
- **Vercel Serverless API (`api/index.py`)**: Parses natural language commands over `GET /api/command?q=...` or `POST /api/command` and provides a health endpoint at `/api/health`.
- **Localhost Mode (`app/web_server.py`)**: Serves the exact same `public/` Web HUD locally on `http://localhost:3000` while wiring `/api/command` directly into the local `JarvisAssistant` + Playwright engine.

### 3. Android Companion (`android/`)
- A Kotlin `WebView` wrapper (`MainActivity.kt`) pointing to the deployed Web HUD with microphone permissions pre-wired and a native `@JavascriptInterface` (`AndroidBridge`).
- Supports launching installed Android packages (WhatsApp, YouTube, Instagram, Spotify, Gmail, Maps, PhonePe, GPay, etc.), opening Google Play Store listings (`market://`), opening the device downloads screen, and enqueueing permitted downloads via `DownloadManager`.
- Also ships with a `manifest.json` so you can install the Web HUD directly as a PWA from Chrome on Android.

---

## Repository Layout

```text
JarvisAI/
├── main.py                      # Entry point: Desktop GUI (default), --cli, or --web
├── vercel.json                  # Vercel routing (/api/* -> api/index.py, / -> public/)
├── requirements.txt             # Python dependencies for desktop/local runtime
├── .env.example                 # Template for optional Gemini / OpenAI API keys
├── run.bat                      # Windows launcher (Desktop GUI)
├── start.ps1                    # PowerShell launcher (Desktop GUI)
├── start_localhost.bat          # Windows launcher for local Web HUD on port 3000
├── api/
│   └── index.py                 # Vercel serverless intent parser & health API
├── app/
│   ├── assistant.py             # Core coordinator, sleep/wake state, response flow
│   ├── intent_parser.py         # Structured NLU & Telugu/English entity extraction
│   ├── commands.py              # Command dispatcher, mood table & safety checks
│   ├── browser_automation.py    # Thread-safe Playwright YouTube & web automation
│   ├── language.py              # Language codes, translation & offline phrase map
│   ├── voice_input.py           # Microphone selection & background listener
│   ├── voice_output.py          # Queued TTS worker
│   ├── speaker.ps1              # Windows SAPI speech helper
│   ├── ai_client.py             # Optional Google Gemini / OpenAI client
│   ├── settings.py              # Config persistence & approved app allowlist
│   ├── ui.py                    # PySide6 HUD & settings window
│   └── web_server.py            # Local HTTP bridge connecting Web HUD to desktop
├── public/
│   ├── index.html               # Web HUD markup & media deck
│   ├── app.js                   # Web Speech, YouTube IFrame & AndroidBridge client
│   ├── style.css                # HUD styling & Arc Reactor animations
│   └── manifest.json            # PWA manifest
├── android/
│   ├── build.gradle.kts
│   ├── settings.gradle.kts
│   └── app/src/main/
│       ├── AndroidManifest.xml  # Permissions & Android 11+ package visibility queries
│       └── java/com/stark/jarvis/MainActivity.kt
└── tests/
    ├── test_commands.py         # Unit tests for command parsing, safety & browser actions
    └── test_android.py          # Unit tests for Android intent & Play Store parsing
```

---

## Getting Started (Local Setup)

### Prerequisites
- Windows 10 or 11 (for Desktop GUI, `speaker.ps1`, and local app launching)
- Python 3.11+

### 1. Clone and Install

```powershell
git clone https://github.com/koushik272/jarvis-ai.git
cd jarvis-ai

python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If PowerShell blocks script activation, allow it for the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

If you want Playwright browser automation locally, install the browser binaries as well:

```powershell
playwright install chromium
```

### 2. Optional AI Keys

All local commands, media controls, and website launchers work without any API keys. To enable general AI answers:

```powershell
copy .env.example .env
```

Edit `.env` and fill in either Gemini or OpenAI:

```env
AI_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
```

*(You can also set keys inside the desktop app under **Settings > AI Intelligence**.)*

### 3. Run

- **Desktop HUD**: `python main.py` (or double-click `run.bat` / run `.\start.ps1`)
- **Terminal / CLI mode**: `python main.py --cli`
- **Localhost Web HUD**: `python main.py --web --port 3000` (or run `start_localhost.bat`)

---

## Example Commands

| What you say or type | What happens |
| :--- | :--- |
| `"Hey Jarvis"` / `"Wake up"` | Wakes the assistant from standby |
| `"Jarvis, go to sleep"` / `"paduko"` | Puts the assistant into sleep mode until the wake word is heard |
| `"Play Naruto Shippuden episode 167"` | Extracts show + episode, searches YouTube, and starts playback |
| `"YouTube lo Taarak Mehta episode 500 play cheyyi"` | Parses bilingual Telugu-English show request and launches playback |
| `"Pause the video"` / `"Skip forward 30 seconds"` / `"Set volume to 70%"` | Controls active media playback |
| `"Feeling stressed, play some music"` | Matches mood telemetry table to play an appropriate playlist |
| `"Open GitHub"` / `"Open Google and search for FastAPI"` | Opens approved sites or triggers site-specific search |
| `"Open WhatsApp"` / `"Install Spotify from Play Store"` | Launches native Android apps or Play Store pages via deep links / `AndroidBridge` |
| `"Open Notepad"` / `"Launch Calculator"` | Launches allowlisted Windows desktop programs |

---

## Running Tests

The test suite mocks browser and subprocess calls so it runs quickly offline:

```powershell
pytest -v
```

---

## Deploying to Vercel & Building the Android App

- **Vercel**: The repo includes `vercel.json`, which routes `/api/(.*)` to `api/index.py` and static files to `public/`. Running `vercel --prod` from the project root deploys both the Web HUD and the Python serverless endpoint.
- **Android**: Open the `android/` directory in Android Studio. If you want the APK to point to a different backend URL, update `JARVIS_URL` in `android/app/src/main/java/com/stark/jarvis/MainActivity.kt` before building.
