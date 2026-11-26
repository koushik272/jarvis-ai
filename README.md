# ⚡ J.A.R.V.I.S. — Personal AI Desktop Assistant

> *"Sometimes you gotta run before you can walk."* — Tony Stark

A functional, modern desktop AI assistant inspired by the JARVIS concept from Iron Man. Built with Python 3.11, PySide6, offline text-to-speech, speech recognition, safe desktop automation, and optional AI intelligence via Google Gemini or OpenAI.

---

## 🌟 Key Features

- 🖥️ **JARVIS HUD User Interface (PySide6)**:
  - Sleek dark navy/black futuristic visual aesthetic with neon cyan and blue accents.
  - **Animated Arc Reactor**: Custom circular widget that spins, pulses, and dynamically changes color depending on assistant state (`Idle`, `Listening`, `Thinking`, `Speaking`, `Error`).
  - Chat history with timestamps, sender tags, and formatted responses.
  - Quick command chips for one-click common actions.
  - Full graphical Settings dialog for voice, microphone, AI, and desktop apps.

- 🌍 **Universal Multi-Language Engine**:
  - **Speaks & Understands Any Language**: Type or speak in Hindi, Spanish, French, German, Telugu, Tamil, Arabic, Japanese, Chinese, Hinglish, etc.
  - **Real-Time Translation**: Automatically translates directives to system actions seamlessly.
  - **One-Click Language Switcher**: Select your speaking language directly from the HUD control panel.
  - **Offline Fallback Dictionary**: Core commands across major languages work offline without internet.

- 🎙️ **Voice & Conversational Engine**:
  - **Text Commands**: Fast, responsive typed commands as the default input.
  - **Optional Voice Input**: Background microphone listening via `SpeechRecognition` without freezing the UI.
  - **Spoken Audio Output**: 100% offline text-to-speech using `pyttsx3` with adjustable speech rate and volume.
  - **Mute / Unmute Control**: Instantly mute or restore voice responses from the header bar.

- 🌐 **Full Voice-Controlled Browser Automation (Playwright)**:
  - **Zero Manual Typing**: Speak full commands (e.g. *"Jarvis, open YouTube and play Taarak Mehta Ka Ooltah Chashmah episode 500"*) and JARVIS navigates, searches, scores the most relevant video/episode, and initiates playback automatically.
  - **In-Page Playback Control**: Voice commands to pause, resume, seek forward/back (e.g. *"skip forward 30 seconds"*, *"go back 10 seconds"*), jump to next video, toggle captions, and adjust volume (e.g. *"set volume to 70%"*).
  - **Universal Website Navigation & Search**: Voice control for Google, Amazon, GitHub repositories, Google Maps directions, ChatGPT, Gmail, Python docs, and Wikipedia.
  - **Telugu & Bilingual Understanding**: Natively parses Telugu and Indian English commands (e.g. *"Jarvis, YouTube lo Taarak Mehta episode 500 play cheyyi"*, *"sound penchu"*, *"paduko"*).
  - **Wake Word & Sleep States**: Continuous listening with wake words (*"Hey Jarvis"*, *"Jarvis"*) and sleep commands (*"Jarvis, go to sleep"*).

- 🧠 **Optional AI Intelligence**:
  - Works 100% offline for all local commands without any API key.
  - Optional support for **Google Gemini** (`gemini-2.5-flash`) or **OpenAI** (`gpt-4o-mini`) official SDKs.
  - Safe credential management using `.env` or the in-app Settings dialog (keys are never exposed in logs or chat).

---

## 🚀 Live Vercel Cloud Deployment

JARVIS is deployed to Vercel and accessible in any modern web browser across desktop, tablets, and mobile devices:

- 🌐 **Production URL:** [https://jarvis-ai-assistant-smoky-beta.vercel.app](https://jarvis-ai-assistant-smoky-beta.vercel.app)
- ⚡ **Inspect / Analytics:** [Vercel Dashboard](https://vercel.com/koushikmallela19-gmailcoms-projects/jarvis-ai-assistant)
- 📡 **Serverless Health Endpoint:** [https://jarvis-ai-assistant-smoky-beta.vercel.app/api/health](https://jarvis-ai-assistant-smoky-beta.vercel.app/api/health)

### Cloud Features:
- **Interactive Holographic Arc Reactor:** Canvas & SVG animated core with state reactivity (`Listening`, `Processing`, `Speaking`, `Standby`).
- **Web Speech API Voice Recognition:** Continuous listening with `"Hey Jarvis"` wake-word detection, plus Indian English and Telugu accent handling (`en-IN`, `te-IN`).
- **YouTube Video Deck:** Embedded autoplay player with live in-page voice controls (Pause, Resume, Seek $\pm$30s, Volume, Fullscreen).
- **Python Serverless API:** Fast NLU `IntentParser` running on Vercel Functions (`/api/index.py`).

---

## 📱 J.A.R.V.I.S. Android Voice-Controlled Assistant

JARVIS is now upgraded for **Android compatibility**, supporting both progressive web app (PWA) instant use and native Android integration:

### 1. Voice-Controlled Android Application Launcher
Open installed Android applications hands-free using natural voice:
- *"Hey Jarvis, open WhatsApp"* $\rightarrow$ Opens native WhatsApp (`com.whatsapp`)
- *"Open YouTube"* $\rightarrow$ Launches YouTube app (`com.google.android.youtube`)
- *"Open Instagram"* $\rightarrow$ Launches Instagram app (`com.instagram.android`)
- *"Open Spotify"* $\rightarrow$ Launches Spotify app (`com.spotify.music`)
- *"Open Camera"* $\rightarrow$ Launches native device camera
- *"Open Settings"* $\rightarrow$ Opens Android system settings
- *"Open Calculator"* $\rightarrow$ Launches calculator
- *"Open Google Maps"* $\rightarrow$ Launches Maps navigation

### 2. Google Play Store Integration
Search and install apps directly using voice commands:
- *"Install Spotify from Play Store"* $\rightarrow$ Opens Play Store to Spotify download page (`market://details?id=com.spotify.music`)
- *"Search Play Store for photo editor"* $\rightarrow$ Searches Play Store (`market://search?q=photo+editor`)

### 3. File Downloads & Download Manager
- *"Open downloads"* $\rightarrow$ Opens device downloads directory (`content://downloads/all_downloads`)
- *"Download permitted file [url]"* $\rightarrow$ Enqueues file download to device storage via Android `DownloadManager`

### 4. How to Use on Android:
- **Instant Web/PWA:** Open **[https://jarvis-ai-assistant-smoky-beta.vercel.app](https://jarvis-ai-assistant-smoky-beta.vercel.app)** in Chrome on your Android phone, tap the three dots $\rightarrow$ **"Add to Home screen"** or **"Install app"**.
- **Native Android App (`android/`):** A complete Android Studio Kotlin companion project is located in [`android/`](file:///C:/Users/koush/.gemini/antigravity/scratch/JarvisAI/android). Open in Android Studio to build the standalone `.apk`.

---

## 📁 Project Architecture

```
JarvisAI/
├── main.py               # Main entry point (launches GUI or CLI mode)
├── requirements.txt      # Dependency manifest
├── run.bat               # Windows one-click batch launcher
├── start.ps1             # Windows PowerShell launcher
├── .env.example          # Template for optional AI keys
├── .gitignore            # Git exclusion rules
├── README.md             # Documentation and guide
├── app/
│   ├── __init__.py           # Package definition & version
│   ├── ui.py                 # PySide6 HUD GUI, Arc Reactor widget & Settings modal
│   ├── assistant.py          # Core coordinator, response pipeline & sleep state
│   ├── browser_automation.py # Playwright automation (YouTube, playback controls, web search)
│   ├── intent_parser.py      # Structured NLU intent parser & Telugu entity extraction
│   ├── commands.py           # Command dispatcher, allowlists & safety validations
│   ├── language.py           # Universal multilingual engine & offline dictionary
│   ├── voice_input.py        # Continuous microphone worker & wake-word recognition
│   ├── voice_output.py       # Offline speech queue & audio synthesizer
│   ├── ai_client.py          # Optional Google Gemini / OpenAI SDK client
│   └── settings.py           # Persistent configuration & approved app registry
└── tests/
    ├── __init__.py
    └── test_commands.py      # Unit tests for voice browser automation, safety & commands
```

---

## 🚀 Setup & Installation (Windows 10/11)

### 1. Prerequisites
- Windows 10 or 11
- Python 3.11.x installed (ensure **"Add python.exe to PATH"** was checked during installation).

### 2. Create and Activate Virtual Environment

Open **PowerShell** in the project directory:

```powershell
# 1. Navigate to the project root
cd JarvisAI

# 2. Create a virtual environment named .venv
python -m venv .venv

# 3. Activate the virtual environment
.\.venv\Scripts\Activate.ps1
```

> **Note on PowerShell Execution Policy:** If you encounter a script execution error (`cannot be loaded because running scripts is disabled`), run this command in PowerShell:
> ```powershell
> Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
> ```
> Then run `.\.venv\Scripts\Activate.ps1` again.

### 3. Install Dependencies

```powershell
pip install -r requirements.txt
```

---

## ⚙️ Optional AI Configuration

JARVIS works completely out-of-the-box for all local commands, system automation, and web searching without any API key.

To enable AI general question answering:

1. Copy `.env.example` to `.env`:
   ```powershell
   copy .env.example .env
   ```
2. Open `.env` and add your API key:
   - **Google Gemini (Recommended & Free):** Get a free API key at [Google AI Studio](https://aistudio.google.com/).
     ```env
     AI_PROVIDER=gemini
     GEMINI_API_KEY=AIzaSy...
     GEMINI_MODEL=gemini-2.5-flash
     ```
   - **OpenAI:** Get a key at [OpenAI Platform](https://platform.openai.com/api-keys).
     ```env
     AI_PROVIDER=openai
     OPENAI_API_KEY=sk-...
     OPENAI_MODEL=gpt-4o-mini
     ```
3. Alternatively, you can enter your key directly inside the desktop app: click **⚙️ Settings** > **AI Intelligence** tab.

---

## 🖥️ Running the Application

### Method 1: One-Click Launchers
- Double click `run.bat` in File Explorer.
- Or run in PowerShell:
  ```powershell
  .\start.ps1
  ```

### Method 2: Manual Python Command
```powershell
# Make sure virtual environment is active
python main.py
```

### Method 3: Command-Line (CLI) Mode
If you prefer running in a terminal or headless session:
```powershell
python main.py --cli
```

---

## 💬 Supported Voice & Automation Commands

| Category | Spoken Command Examples | Automation Executed by JARVIS |
| :--- | :--- | :--- |
| **Universal Shows & Episodes** | `Play Naruto Shippuden episode 167`<br>`Play CID episode 1120`<br>`Play Friends season 2 episode 14`<br>`Play Shinchan episode 45`<br>`Play Breaking Bad season 1 episode 1`<br>`Play episode 50 of Dragon Ball Z`<br>`Play Anupama latest episode`<br>`YouTube lo Karthika Deepam episode 1200 play cheyyi` | Universally recognizes **any TV show, anime, cartoon, web series, or serial** worldwide. Automatically extracts show title, season, and episode number, finds the exact video, and launches playback without manual typing. |
| **YouTube Media Automation** | `Jarvis, open YouTube and play Taarak Mehta Ka Ooltah Chashmah episode 500`<br>`Play today's latest Telugu news`<br>`Play Java full course for beginners`<br>`Search YouTube for Python tutorials and play the first relevant result` | Searches YouTube in Chrome, scores candidate video titles and channels, skips ads, and initiates playback. |
| **Playback Voice Controls** | `Pause the video`<br>`Resume playback`<br>`Skip forward 30 seconds`<br>`Go back 10 seconds`<br>`Play the next video`<br>`Increase volume to 70 percent`<br>`Turn on captions`<br>`Stop the video` | Controls the active video in real time using browser DOM & media player events without touching keyboard or mouse. |
| **Universal Web Search** | `Open Google and search for the latest Java interview questions`<br>`Open Amazon and search for wireless headphones` | Navigates directly to the target search engine, inputs the search term, and displays results on screen. |
| **Site Navigation** | `Open GitHub and open my repositories`<br>`Open Google Maps and show directions to Charminar`<br>`Open ChatGPT`<br>`Open Gmail inbox`<br>`Open the official Python documentation` | Directly navigates to the requested service or deep-linked page. |
| **Telugu & Bilingual** | `Jarvis, YouTube lo Taarak Mehta episode 500 play cheyyi`<br>`sound penchu` / `volume tagginchu`<br>`pause cheyyi`<br>`paduko` (go to sleep) | Natively extracts show, episode, and media actions from Telugu-English speech. |
| **Sleep & Wake Control** | `Jarvis, go to sleep`<br>`Hey Jarvis`<br>`Wake up` | Puts the assistant into low-power sleep mode; wakes up instantly upon hearing the wake word. |
| **Mood Telemetry** | `Any song according to my mood swing`<br>`Play something chill`<br>`Feeling stressed play some music` | Analyzes emotional telemetry and plays tailored mood booster or relaxation playlists. |
| **Desktop Apps** | `Open Notepad`<br>`Launch Calculator`<br>`Open Paint`<br>`Open VS Code` | Launches approved desktop application executables safely. |
| **Time & Date** | `What time is it?`<br>`What is today's date?` | Reports current time or date via text and offline voice. |
| **Safety Block** | `Delete system32`<br>`Format drive c:` | Blocked automatically by JARVIS safety protocols. |

---

## 🧪 Running Unit Tests

Unit tests verify all local commands, safety protocols, and text processing without making network or AI calls:

```powershell
pytest -v
```

All tests run in memory using mocks for web browser and subprocess calls.

---

## 🔧 Troubleshooting Guide

### 1. Microphone Access & Speech Recognition
- **Symptom:** `No audio input devices detected` or `Could not understand audio`.
- **Fix:**
  1. Open Windows **Settings** > **Privacy & security** > **Microphone**.
  2. Ensure **Microphone access** is turned **On**.
  3. Ensure **Let desktop apps access your microphone** is turned **On**.
  4. Ensure your microphone is plugged in and set as default recording device in Windows Sound Settings.

### 2. PyAudio Installation
- **Symptom:** `PyAudio is not installed` on older Python versions.
- **Fix:** Prebuilt wheels are included for Python 3.11 in `requirements.txt`. If you run into build errors on non-standard setups, run:
  ```powershell
  pip install pipwin
  pipwin install pyaudio
  ```

### 3. Text-to-Speech (pyttsx3) Audio Issues
- **Symptom:** `pyttsx3` produces no sound or error on initialization.
- **Fix:** Windows includes the built-in Microsoft SAPI5 speech engine (David / Zira).
  1. Verify your Windows speaker volume is not muted.
  2. In the Jarvis app, check the header button: click to toggle between `🔊 Voice On` and `🔇 Muted`.
  3. Open **⚙️ Settings** > **Audio & Voice** and click **Test Spoken Output**.

### 4. AI API Issues (Rate Limits, Network, Timeouts)
- **Symptom:** Error message in chat saying `Rate Limit Exceeded` or `Authentication Failed`.
- **Fix:**
  - Verify that your API key in `.env` or Settings is correct without trailing spaces.
  - Verify your computer has an active internet connection.
  - Local commands (`time`, `open youtube`, `notepad`) continue working regardless of AI status.

---

## 🛡️ Security & Privacy Notice
- Jarvis **never** executes raw, arbitrary shell commands passed from user input or AI models.
- Applications must be on the **Approved Applications Allowlist**.
- Potentially destructive commands are blocked by internal safety rules.
- API keys are stored locally on your machine in `.env` and are never logged or exposed in UI dialogs.
