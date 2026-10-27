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
    const response = await fetch('/api/index', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ query: cmd, language: state.currentLanguage }),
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
  const spoken = data.spoken_response || 'Acknowledged, Sir.';
  responseDisplay.textContent = `"${spoken}"`;
  speak(spoken);

  statusHeadline.textContent = `INTENT: ${data.intent || 'PROCESSED'}`;
  statusSubtext.textContent = spoken;

  switch (data.action) {
    case 'play_youtube':
      handleYouTubePlay(data);
      break;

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

    case 'open_url':
      if (data.target_url) {
        window.open(data.target_url, '_blank');
      }
      break;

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
  const lower = text.toLowerCase();

  // If sleeping, only wake-up triggers reactivate Jarvis
  if (state.isSleeping) {
    if (lower.includes('jarvis') || lower.includes('wake') || lower.includes('le') || lower.includes('meluko')) {
      processCommand('wake up');
    }
    return;
  }

  processCommand(text);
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
