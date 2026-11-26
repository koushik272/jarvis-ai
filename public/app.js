/**
 * J.A.R.V.I.S. Cloud Edition - Client-Side Orchestrator
 * Integrates Web Speech Recognition, SpeechSynthesis,
 * YouTube IFrame Player API, and Vercel Serverless Backend.
 */

// -----------------------------------------------------------------------------
// State Management
// -----------------------------------------------------------------------------
const state = {
  isListening: false,
  isSleeping: false,
  continuous: true,
  ttsEnabled: true,
  currentLanguage: 'en-IN',
  wakeWordTriggered: false,
  ytPlayer: null,
  ytPlayerReady: false,
  currentVideoQuery: null,
};

// DOM Elements
const reactorButton = document.getElementById('reactorButton');
const coreStatus = document.getElementById('coreStatus');
const micStatus = document.getElementById('micStatus');
const statusHeadline = document.getElementById('statusHeadline');
const statusSubtext = document.getElementById('statusSubtext');
const waveform = document.getElementById('waveform');
const transcriptDisplay = document.getElementById('transcriptDisplay');
const responseDisplay = document.getElementById('responseDisplay');
const continuousToggle = document.getElementById('continuousToggle');
const ttsToggle = document.getElementById('ttsToggle');
const langSelect = document.getElementById('langSelect');
const textInputForm = document.getElementById('textInputForm');
const manualInput = document.getElementById('manualInput');
const mediaDeck = document.getElementById('mediaDeck');
const nowPlayingTitle = document.getElementById('nowPlayingTitle');
const closeDeckBtn = document.getElementById('closeDeckBtn');
const actionCard = document.getElementById('actionCard');
const actionBadge = document.getElementById('actionBadge');
const actionTitle = document.getElementById('actionTitle');
const actionLaunchBtn = document.getElementById('actionLaunchBtn');

// Media Control Buttons
const btnPause = document.getElementById('btnPause');
const btnPlay = document.getElementById('btnPlay');
const btnRewind = document.getElementById('btnRewind');
const btnForward = document.getElementById('btnForward');
const btnVolDown = document.getElementById('btnVolDown');
const btnVolUp = document.getElementById('btnVolUp');
const btnOpenYT = document.getElementById('btnOpenYT');

// -----------------------------------------------------------------------------
// Speech Recognition (Web Speech API)
// -----------------------------------------------------------------------------
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null;

if (SpeechRecognition) {
  recognition = new SpeechRecognition();
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.lang = state.currentLanguage;

  recognition.onstart = () => {
    state.isListening = true;
    micStatus.textContent = 'LISTENING';
    micStatus.className = 'tel-value active';
    reactorButton.classList.add('listening');
    waveform.classList.add('active');
    statusHeadline.textContent = 'LISTENING FOR AUDIO...';
    statusSubtext.textContent = state.continuous 
      ? 'Speak commands or say "Hey Jarvis"'
      : 'Listening to your command...';
  };

  recognition.onresult = (event) => {
    let interimTranscript = '';
    let finalTranscript = '';

    for (let i = event.resultIndex; i < event.results.length; ++i) {
      if (event.results[i].isFinal) {
        finalTranscript += event.results[i][0].transcript;
      } else {
        interimTranscript += event.results[i][0].transcript;
      }
    }

    const currentText = (finalTranscript || interimTranscript).trim();
    if (currentText) {
      transcriptDisplay.textContent = `"${currentText}"`;
    }

    if (finalTranscript.trim()) {
      handleFinalVoiceInput(finalTranscript.trim());
    }
  };

  recognition.onerror = (event) => {
    console.warn('[Jarvis] Speech recognition error:', event.error);
    if (event.error === 'not-allowed') {
      statusHeadline.textContent = 'MICROPHONE BLOCKED';
      statusSubtext.textContent = 'Please allow microphone access in your browser.';
      micStatus.textContent = 'BLOCKED';
      micStatus.className = 'tel-value standby';
      stopListening();
    }
  };

  recognition.onend = () => {
    state.isListening = false;
    micStatus.textContent = 'STANDBY';
    micStatus.className = 'tel-value standby';
    reactorButton.classList.remove('listening');
    waveform.classList.remove('active');

    // Auto-restart if continuous mode is enabled and not explicitly stopped
    if (state.continuous && !state.isSleeping) {
      try {
        recognition.start();
      } catch (e) {
        // Ignore restart exceptions
      }
    }
  };
} else {
  statusHeadline.textContent = 'VOICE API NOT SUPPORTED';
  statusSubtext.textContent = 'Speech recognition requires Chrome, Edge, or a Web Speech API browser.';
  micStatus.textContent = 'UNSUPPORTED';
}

function startListening() {
  if (!recognition) return;
  try {
    recognition.lang = state.currentLanguage;
    recognition.start();
  } catch (e) {
    // Already running
  }
}

function stopListening() {
  if (!recognition) return;
  try {
    recognition.stop();
  } catch (e) {
    // Ignore
  }
}

// -----------------------------------------------------------------------------
// Voice Output (SpeechSynthesis)
// -----------------------------------------------------------------------------
function speak(text) {
  if (!state.ttsEnabled || !window.speechSynthesis) return;

  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = state.currentLanguage;
  utterance.rate = 1.05;
  utterance.pitch = 0.95;

  // Prefer natural English voice if available
  const voices = window.speechSynthesis.getVoices();
  const preferredVoice = voices.find(v => 
    v.lang.startsWith(state.currentLanguage) || 
    v.name.includes('Natural') || 
    v.name.includes('Google UK English Male')
  );
  if (preferredVoice) {
    utterance.voice = preferredVoice;
  }

  waveform.classList.add('active');
  utterance.onend = () => {
    if (!state.isListening) {
      waveform.classList.remove('active');
    }
  };

  window.speechSynthesis.speak(utterance);
}

// -----------------------------------------------------------------------------
// Core Command Execution Engine
// -----------------------------------------------------------------------------
async function processCommand(rawCommand) {
  if (!rawCommand || !rawCommand.trim()) return;
  const cmd = rawCommand.trim();

  reactorButton.classList.add('processing');
  statusHeadline.textContent = 'ANALYZING INTENT...';
  statusSubtext.textContent = 'STARK Cloud Intelligence Processing';

  try {
    const endpoint = (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1')
      ? '/api/command'
      : '/api/index';

    const response = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ command: cmd, query: cmd, language: state.currentLanguage }),
    });

    if (!response.ok) {
      throw new Error(`Server returned HTTP ${response.status}`);
    }

    const data = await response.json();
    executeAssistantAction(data);
  } catch (error) {
    console.error('[Jarvis] API error:', error);
    // Client-side fallback if serverless API isn't reached
    fallbackLocalExecution(cmd);
  } finally {
    reactorButton.classList.remove('processing');
  }
}

function executeAssistantAction(data) {
  const spoken = data.spoken_response || data.response || 'Acknowledged, Sir.';
  responseDisplay.textContent = `"${spoken}"`;
  speak(spoken);

  const isLocalhost = window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1';
  statusHeadline.textContent = isLocalhost ? `DESKTOP: ${data.action ? data.action.toUpperCase() : 'COMPLETED'}` : `INTENT: ${data.intent || 'PROCESSED'}`;
  statusSubtext.textContent = spoken;

  // On localhost, if the Python automation engine performed the action directly on the desktop
  if (isLocalhost && (data.action === 'browser' || data.action === 'web')) {
    actionBadge.textContent = 'EXECUTED ON PC';
    actionBadge.className = 'action-badge highlight';
    actionTitle.textContent = data.response || spoken;
    actionLaunchBtn.style.display = 'none';
    return;
  }

  switch (data.action) {
    case 'play_youtube': {
      const query = data.query || 'Taarak Mehta Ka Ooltah Chashmah episode 500';
      const searchUrl = data.youtube_search_url || `https://www.youtube.com/results?search_query=${encodeURIComponent(query)}`;
      actionBadge.textContent = 'YOUTUBE';
      actionBadge.className = 'action-badge highlight';
      actionTitle.textContent = `Opening: ${query}`;
      actionLaunchBtn.href = searchUrl;
      actionLaunchBtn.textContent = 'WATCH ON YOUTUBE ↗';
      actionLaunchBtn.style.display = 'inline-block';
      handleYouTubePlay(data);
      try {
        window.open(searchUrl, '_blank');
      } catch (e) {
        console.warn('Popup blocked, button displayed');
      }
      break;
    }

    case 'pause_media':
      if (state.ytPlayer && state.ytPlayer.pauseVideo) {
        state.ytPlayer.pauseVideo();
      }
      break;

    case 'resume_media':
      if (state.ytPlayer && state.ytPlayer.playVideo) {
        state.ytPlayer.playVideo();
      }
      break;

    case 'stop_media':
      if (state.ytPlayer && state.ytPlayer.stopVideo) {
        state.ytPlayer.stopVideo();
      }
      mediaDeck.classList.remove('active');
      break;

    case 'seek_media':
      if (state.ytPlayer && state.ytPlayer.getCurrentTime) {
        const current = state.ytPlayer.getCurrentTime();
        state.ytPlayer.seekTo(Math.max(0, current + (data.offset_seconds || 30)), true);
      }
      break;

    case 'control_volume':
      if (state.ytPlayer && state.ytPlayer.setVolume) {
        state.ytPlayer.setVolume(data.volume_level);
      }
      break;

    case 'control_volume_relative':
      if (state.ytPlayer && state.ytPlayer.getVolume) {
        const curVol = state.ytPlayer.getVolume();
        const newVol = Math.max(0, Math.min(100, curVol + (data.volume_delta || 15)));
        state.ytPlayer.setVolume(newVol);
      }
      break;

    case 'open_app': {
      const appName = data.app_name || 'Application';
      const pkg = data.package || '';
      const intentUri = data.intent_uri || data.deep_link || data.target_url;

      actionBadge.textContent = 'ANDROID APP';
      actionBadge.className = 'action-badge highlight';
      actionTitle.textContent = `Opening ${appName}...`;
      actionLaunchBtn.href = intentUri || '#';
      actionLaunchBtn.textContent = `OPEN ${appName.toUpperCase()} ↗`;
      actionLaunchBtn.style.display = 'inline-block';

      // Haptic pulse on Android
      if (navigator.vibrate) navigator.vibrate([30, 20, 30]);

      // 1. If running inside Native Android Companion App WebView
      if (window.AndroidBridge && typeof window.AndroidBridge.launchApp === 'function') {
        const launched = window.AndroidBridge.launchApp(pkg, appName);
        if (launched) break;
      }

      // 2. Browser Intent / Deep Link navigation
      if (intentUri) {
        try {
          window.location.href = intentUri;
        } catch (e) {
          if (data.target_url) window.open(data.target_url, '_blank');
        }
      }
      break;
    }

    case 'install_app': {
      const query = data.app_query || 'App';
      const marketUri = data.market_uri || data.target_url;

      actionBadge.textContent = 'PLAY STORE';
      actionBadge.className = 'action-badge highlight';
      actionTitle.textContent = `Install: ${query.toUpperCase()}`;
      actionLaunchBtn.href = marketUri;
      actionLaunchBtn.textContent = 'OPEN IN PLAY STORE ↗';
      actionLaunchBtn.style.display = 'inline-block';

      if (navigator.vibrate) navigator.vibrate([40, 30, 40]);

      if (window.AndroidBridge && typeof window.AndroidBridge.openPlayStore === 'function') {
        window.AndroidBridge.openPlayStore(data.package || query);
        break;
      }

      if (marketUri) {
        try {
          window.location.href = marketUri;
        } catch (e) {
          if (data.target_url) window.open(data.target_url, '_blank');
        }
      }
      break;
    }

    case 'open_downloads': {
      actionBadge.textContent = 'DOWNLOADS';
      actionBadge.className = 'action-badge';
      actionTitle.textContent = 'Opening Device Downloads';
      actionLaunchBtn.href = 'content://downloads/all_downloads';
      actionLaunchBtn.textContent = 'OPEN DOWNLOADS ↗';
      actionLaunchBtn.style.display = 'inline-block';

      if (window.AndroidBridge && typeof window.AndroidBridge.openDownloads === 'function') {
        window.AndroidBridge.openDownloads();
        break;
      }
      try {
        window.location.href = 'content://downloads/all_downloads';
      } catch (e) {}
      break;
    }

    case 'download_file': {
      actionBadge.textContent = 'DOWNLOAD';
      actionBadge.className = 'action-badge highlight';
      actionTitle.textContent = 'Downloading sample permitted file';

      const sampleContent = 'STARK INDUSTRIES - J.A.R.V.I.S. Secure Data Document\nStatus: Authorized\nDevice: Android';
      const blob = new Blob([sampleContent], { type: 'text/plain' });
      const dlUrl = URL.createObjectURL(blob);

      const a = document.createElement('a');
      a.href = dlUrl;
      a.download = data.file_name || 'jarvis_document.txt';
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(dlUrl);
      break;
    }

    case 'open_url': {
      const url = data.target_url;
      if (url) {
        actionBadge.textContent = (data.website || 'NAVIGATE').toUpperCase();
        actionBadge.className = 'action-badge';
        actionTitle.textContent = `Destination: ${url}`;
        actionLaunchBtn.href = url;
        actionLaunchBtn.textContent = 'OPEN NOW ↗';
        actionLaunchBtn.style.display = 'inline-block';
        try {
          window.open(url, '_blank');
        } catch (e) {
          console.warn('Popup blocked, button displayed');
        }
      }
      break;
    }

    case 'go_to_sleep':
      state.isSleeping = true;
      coreStatus.textContent = 'STANDBY';
      coreStatus.className = 'tel-value standby';
      statusHeadline.textContent = 'SLEEP MODE ACTIVE';
      statusSubtext.textContent = 'Say "Hey Jarvis" or "Wake up" to resume.';
      reactorButton.style.opacity = '0.4';
      break;

    case 'wake_up':
      state.isSleeping = false;
      coreStatus.textContent = 'ONLINE';
      coreStatus.className = 'tel-value active';
      statusHeadline.textContent = 'JARVIS AWAKE & READY';
      statusSubtext.textContent = 'Awaiting your command, Sir.';
      reactorButton.style.opacity = '1';
      break;

    default:
      break;
  }
}

// -----------------------------------------------------------------------------
// YouTube Player Controller
// -----------------------------------------------------------------------------
function handleYouTubePlay(data) {
  const query = data.query || 'Taarak Mehta Ka Ooltah Chashmah episode 500';
  state.currentVideoQuery = query;

  mediaDeck.classList.add('active');
  nowPlayingTitle.textContent = `PLAYING: ${query.toUpperCase()}`;

  // Configure "Open in YouTube" button
  const searchUrl = data.youtube_search_url || `https://www.youtube.com/results?search_query=${encodeURIComponent(query)}`;
  btnOpenYT.onclick = () => window.open(searchUrl, '_blank');

  // Embed video player with search query autoplay
  loadYouTubeQuery(query);
}

function loadYouTubeQuery(query) {
  const container = document.querySelector('.player-container');
  // Use responsive embed URL with autoplay enabled
  const embedUrl = `https://www.youtube.com/embed?listType=search&list=${encodeURIComponent(query)}&autoplay=1&enablejsapi=1`;

  container.innerHTML = `<iframe id="ytIframe" src="${embedUrl}" allow="autoplay; encrypted-media" allowfullscreen></iframe>`;

  // Initialize YT Player API wrapper
  setTimeout(() => {
    if (window.YT && window.YT.Player) {
      try {
        state.ytPlayer = new YT.Player('ytIframe', {
          events: {
            onReady: () => { state.ytPlayerReady = true; },
          }
        });
      } catch (e) {
        console.warn('[Jarvis] YouTube API setup:', e);
      }
    }
  }, 1000);
}

// -----------------------------------------------------------------------------
// Fallback Local Execution (Client-side regex if offline or direct)
// -----------------------------------------------------------------------------
function fallbackLocalExecution(cmd) {
  const lower = cmd.toLowerCase();

  if (lower.includes('pause')) {
    executeAssistantAction({ action: 'pause_media', spoken_response: 'Playback paused, Sir.' });
  } else if (lower.includes('resume') || lower.includes('play again')) {
    executeAssistantAction({ action: 'resume_media', spoken_response: 'Resuming playback, Sir.' });
  } else if (lower.includes('youtube') || lower.includes('play')) {
    const q = cmd.replace(/^(?:open\s+youtube\s+and\s+play|play)\s+/i, '').trim();
    executeAssistantAction({
      action: 'play_youtube',
      query: q || 'trending songs',
      spoken_response: `Opening YouTube and playing ${q}, Sir.`
    });
  } else if (lower.includes('time')) {
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    executeAssistantAction({ action: 'speak', spoken_response: `It is currently ${timeStr}, Sir.` });
  } else {
    const url = `https://www.google.com/search?q=${encodeURIComponent(cmd)}`;
    executeAssistantAction({
      action: 'open_url',
      target_url: url,
      spoken_response: `Searching Google for ${cmd}, Sir.`
    });
  }
}

function handleFinalVoiceInput(text) {
  let normalized = text.replace(/\b(?:youtobe|you\s+tube|u\s*tube|utube)\b/gi, 'youtube');
  const lower = normalized.toLowerCase();

  // If sleeping, only wake-up triggers reactivate Jarvis
  if (state.isSleeping) {
    if (lower.includes('jarvis') || lower.includes('wake') || lower.includes('le') || lower.includes('meluko')) {
      processCommand('wake up');
    }
    return;
  }

  processCommand(normalized);
}

// -----------------------------------------------------------------------------
// Event Listeners & UI Wiring
// -----------------------------------------------------------------------------
reactorButton.addEventListener('click', () => {
  if (state.isListening) {
    stopListening();
  } else {
    startListening();
  }
});

continuousToggle.addEventListener('change', (e) => {
  state.continuous = e.target.checked;
  if (state.continuous && !state.isListening) {
    startListening();
  }
});

ttsToggle.addEventListener('change', (e) => {
  state.ttsEnabled = e.target.checked;
});

langSelect.addEventListener('change', (e) => {
  state.currentLanguage = e.target.value;
  if (recognition) {
    recognition.lang = state.currentLanguage;
  }
});

textInputForm.addEventListener('submit', (e) => {
  e.preventDefault();
  const val = manualInput.value.trim();
  if (val) {
    transcriptDisplay.textContent = `"${val}"`;
    processCommand(val);
    manualInput.value = '';
  }
});

closeDeckBtn.addEventListener('click', () => {
  mediaDeck.classList.remove('active');
  if (state.ytPlayer && state.ytPlayer.stopVideo) {
    state.ytPlayer.stopVideo();
  }
});

// Quick Command Chips
document.querySelectorAll('.chip').forEach(chip => {
  chip.addEventListener('click', () => {
    const cmd = chip.getAttribute('data-cmd');
    transcriptDisplay.textContent = `"${cmd}"`;
    processCommand(cmd);
  });
});

// Media Control Buttons
btnPause.addEventListener('click', () => processCommand('pause video'));
btnPlay.addEventListener('click', () => processCommand('resume playback'));
btnRewind.addEventListener('click', () => processCommand('go back 10 seconds'));
btnForward.addEventListener('click', () => processCommand('skip forward 30 seconds'));
btnVolDown.addEventListener('click', () => processCommand('decrease volume'));
btnVolUp.addEventListener('click', () => processCommand('increase volume'));

// Auto-start listening on user engagement
window.addEventListener('DOMContentLoaded', () => {
  // Prime SpeechSynthesis voices
  if (window.speechSynthesis) {
    window.speechSynthesis.onvoiceschanged = () => window.speechSynthesis.getVoices();
  }
  startListening();
});

// Activate microphone on first user interaction anywhere if blocked initially
document.addEventListener('click', () => {
  if (!state.isListening && !state.isSleeping) {
    startListening();
  }
});
