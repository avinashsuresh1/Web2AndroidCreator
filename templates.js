const TEMPLATES = {
  zentimer: {
    appName: "Zen Timer",
    packageName: "com.sekai.zentimer",
    description: "An aesthetic, minimalist Pomodoro timer with breathing focus animations, sound synthesis, and productivity logging.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#8B5CF6" />
      <stop offset="100%" stop-color="#EC4899" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#g)" />
  <circle cx="50" cy="50" r="30" fill="none" stroke="#FFFFFF" stroke-width="4" stroke-dasharray="10 4" />
  <path d="M50 28 L50 50 L65 50" fill="none" stroke="#FFFFFF" stroke-width="5" stroke-linecap="round" stroke-linejoin="round" />
  <circle cx="50" cy="20" r="4" fill="#FFFFFF" />
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Zen Timer</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/zen-pomodoro.js"></script>
</head>
<body>
  <div class="container">
    <zen-pomodoro></zen-pomodoro>
  </div>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: 'Outfit', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: #0B0F19;
  color: #F3F4F6;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  overflow: hidden;
}
.container {
  width: 100%;
  max-width: 480px;
  padding: 20px;
}`,
      "components/zen-pomodoro.js": `class ZenPomodoro extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.state = {
      minutes: 25,
      seconds: 0,
      isActive: false,
      isBreak: false,
      workDuration: 25,
      breakDuration: 5,
      intervalId: null,
      sessionsCompleted: 0
    };
  }

  connectedCallback() {
    this.render();
    this.setupListeners();
  }

  disconnectedCallback() {
    if (this.state.intervalId) clearInterval(this.state.intervalId);
  }

  setupListeners() {
    const shadow = this.shadowRoot;
    
    shadow.getElementById('start-btn').addEventListener('click', () => this.toggleTimer());
    shadow.getElementById('reset-btn').addEventListener('click', () => this.resetTimer());
    
    shadow.getElementById('work-input').addEventListener('change', (e) => {
      let val = parseInt(e.target.value) || 25;
      val = Math.max(1, Math.min(60, val));
      e.target.value = val;
      this.state.workDuration = val;
      if (!this.state.isActive && !this.state.isBreak) {
        this.state.minutes = val;
        this.state.seconds = 0;
        this.updateDisplay();
      }
    });

    shadow.getElementById('break-input').addEventListener('change', (e) => {
      let val = parseInt(e.target.value) || 5;
      val = Math.max(1, Math.min(30, val));
      e.target.value = val;
      this.state.breakDuration = val;
      if (!this.state.isActive && this.state.isBreak) {
        this.state.minutes = val;
        this.state.seconds = 0;
        this.updateDisplay();
      }
    });
  }

  toggleTimer() {
    const startBtn = this.shadowRoot.getElementById('start-btn');
    const ring = this.shadowRoot.getElementById('progress-ring');
    
    if (this.state.isActive) {
      // Pause
      clearInterval(this.state.intervalId);
      this.state.isActive = false;
      startBtn.textContent = 'START';
      startBtn.classList.remove('active');
      ring.style.animationPlayState = 'paused';
      this.playSynthSound(440, 0.1); // Synth sound feedback
    } else {
      // Start
      this.state.isActive = true;
      startBtn.textContent = 'PAUSE';
      startBtn.classList.add('active');
      ring.style.animationPlayState = 'running';
      this.playSynthSound(660, 0.15);
      
      this.state.intervalId = setInterval(() => {
        this.tick();
      }, 1000);
    }
  }

  tick() {
    if (this.state.seconds === 0) {
      if (this.state.minutes === 0) {
        this.timerCompleted();
        return;
      }
      this.state.minutes--;
      this.state.seconds = 59;
    } else {
      this.state.seconds--;
    }
    this.updateDisplay();
  }

  timerCompleted() {
    clearInterval(this.state.intervalId);
    this.state.isActive = false;
    
    const startBtn = this.shadowRoot.getElementById('start-btn');
    startBtn.textContent = 'START';
    startBtn.classList.remove('active');
    
    // Play completed synth fan-fare
    this.playCompletionFanfare();

    if (!this.state.isBreak) {
      // Work session finished -> switch to break
      this.state.isBreak = true;
      this.state.minutes = this.state.breakDuration;
      this.state.seconds = 0;
      this.state.sessionsCompleted++;
      this.shadowRoot.getElementById('sessions-count').textContent = this.state.sessionsCompleted;
      this.shadowRoot.getElementById('status-title').textContent = 'Break Time';
      this.shadowRoot.querySelector('.card').classList.add('break-mode');
    } else {
      // Break finished -> switch to work
      this.state.isBreak = false;
      this.state.minutes = this.state.workDuration;
      this.state.seconds = 0;
      this.shadowRoot.getElementById('status-title').textContent = 'Focus Session';
      this.shadowRoot.querySelector('.card').classList.remove('break-mode');
    }
    
    this.updateDisplay();
  }

  resetTimer() {
    clearInterval(this.state.intervalId);
    this.state.isActive = false;
    this.state.isBreak = false;
    this.state.minutes = this.state.workDuration;
    this.state.seconds = 0;
    
    const startBtn = this.shadowRoot.getElementById('start-btn');
    startBtn.textContent = 'START';
    startBtn.classList.remove('active');
    
    this.shadowRoot.getElementById('status-title').textContent = 'Focus Session';
    this.shadowRoot.querySelector('.card').classList.remove('break-mode');
    
    this.playSynthSound(330, 0.2);
    this.updateDisplay();
  }

  updateDisplay() {
    const minStr = String(this.state.minutes).padStart(2, '0');
    const secStr = String(this.state.seconds).padStart(2, '0');
    this.shadowRoot.getElementById('time-display').textContent = \`\${minStr}:\${secStr}\`;
    
    // Calculate progress ring dashoffset
    const totalSeconds = (this.state.isBreak ? this.state.breakDuration : this.state.workDuration) * 60;
    const currentSeconds = this.state.minutes * 60 + this.state.seconds;
    const progressFraction = currentSeconds / totalSeconds;
    const strokeDashoffset = 565 - (progressFraction * 565);
    this.shadowRoot.getElementById('progress-ring-circle').style.strokeDashoffset = strokeDashoffset;
  }

  playSynthSound(freq, duration) {
    try {
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      
      osc.type = 'sine';
      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.1, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + duration);
      
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start();
      osc.stop(audioCtx.currentTime + duration);
    } catch(e) {
      console.log('Web Audio not supported or blocked by user gesture');
    }
  }

  playCompletionFanfare() {
    try {
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const playTone = (freq, time, dur) => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(freq, time);
        gain.gain.setValueAtTime(0.15, time);
        gain.gain.exponentialRampToValueAtTime(0.001, time + dur);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(time);
        osc.stop(time + dur);
      };
      
      const now = audioCtx.currentTime;
      playTone(523.25, now, 0.15); // C5
      playTone(659.25, now + 0.15, 0.15); // E5
      playTone(783.99, now + 0.30, 0.15); // G5
      playTone(1046.50, now + 0.45, 0.4); // C6
    } catch(e) {}
  }

  render() {
    const minStr = String(this.state.minutes).padStart(2, '0');
    const secStr = String(this.state.seconds).padStart(2, '0');
    
    this.shadowRoot.innerHTML = \`
      <style>
        .card {
          background: rgba(17, 24, 39, 0.85);
          border: 1px solid rgba(139, 92, 246, 0.2);
          border-radius: 24px;
          padding: 40px 30px;
          box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.3), 0 0 20px rgba(139, 92, 246, 0.1);
          backdrop-filter: blur(16px);
          display: flex;
          flex-direction: column;
          align-items: center;
          text-align: center;
          transition: all 0.4s ease;
        }
        .card.break-mode {
          border-color: rgba(16, 185, 129, 0.2);
          box-shadow: 0 10px 30px -5px rgba(0, 0, 0, 0.3), 0 0 20px rgba(16, 185, 129, 0.1);
        }
        .title {
          font-size: 20px;
          font-weight: 600;
          color: #D1D5DB;
          letter-spacing: 2px;
          text-transform: uppercase;
          margin-bottom: 30px;
        }
        .timer-wrapper {
          position: relative;
          width: 200px;
          height: 200px;
          display: flex;
          justify-content: center;
          align-items: center;
          margin-bottom: 30px;
        }
        svg.progress-svg {
          position: absolute;
          top: 0;
          left: 0;
          width: 100%;
          height: 100%;
          transform: rotate(-90deg);
        }
        svg.progress-svg circle {
          fill: none;
          stroke-width: 6;
        }
        svg.progress-svg .bg-circle {
          stroke: #1F2937;
        }
        svg.progress-svg .fg-circle {
          stroke: url(#timer-gradient);
          stroke-dasharray: 565;
          stroke-dashoffset: 0;
          stroke-linecap: round;
          transition: stroke-dashoffset 0.3s linear;
        }
        .break-mode svg.progress-svg .fg-circle {
          stroke: url(#break-gradient);
        }
        .time {
          font-size: 40px;
          font-weight: 700;
          color: #FFFFFF;
          font-variant-numeric: tabular-nums;
          letter-spacing: 1px;
          z-index: 10;
        }
        .btn-group {
          display: flex;
          gap: 15px;
          width: 100%;
          margin-bottom: 30px;
        }
        button {
          flex: 1;
          background: #1F2937;
          border: 1px solid rgba(255, 255, 255, 0.05);
          color: #E5E7EB;
          font-size: 14px;
          font-weight: 600;
          letter-spacing: 1.5px;
          padding: 14px;
          border-radius: 12px;
          cursor: pointer;
          transition: all 0.2s ease;
        }
        button:hover {
          background: #374151;
        }
        button#start-btn {
          background: linear-gradient(135deg, #8B5CF6, #EC4899);
          border: none;
          color: #FFFFFF;
        }
        .break-mode button#start-btn {
          background: linear-gradient(135deg, #10B981, #059669);
        }
        button#start-btn:hover {
          transform: translateY(-2px);
          box-shadow: 0 4px 12px rgba(139, 92, 246, 0.3);
        }
        .break-mode button#start-btn:hover {
          box-shadow: 0 4px 12px rgba(16, 185, 129, 0.3);
        }
        button#start-btn.active {
          background: #EF4444;
          box-shadow: none;
        }
        button#start-btn.active:hover {
          background: #DC2626;
          box-shadow: 0 4px 12px rgba(239, 68, 68, 0.3);
        }
        .settings {
          border-top: 1px solid #1F2937;
          padding-top: 25px;
          width: 100%;
          display: flex;
          justify-content: space-between;
          gap: 20px;
        }
        .setting-field {
          flex: 1;
          display: flex;
          flex-direction: column;
          align-items: flex-start;
          gap: 6px;
        }
        .setting-field label {
          font-size: 11px;
          color: #9CA3AF;
          font-weight: 500;
          letter-spacing: 0.5px;
          text-transform: uppercase;
        }
        .setting-field input {
          width: 100%;
          background: #111827;
          border: 1px solid #1F2937;
          color: #FFFFFF;
          font-size: 14px;
          font-weight: 600;
          padding: 8px 12px;
          border-radius: 8px;
          text-align: center;
        }
        .setting-field input:focus {
          outline: none;
          border-color: #8B5CF6;
        }
        .break-mode .setting-field input:focus {
          border-color: #10B981;
        }
        .stats {
          margin-top: 25px;
          font-size: 12px;
          color: #9CA3AF;
          display: flex;
          align-items: center;
          gap: 8px;
        }
        .stats span {
          color: #8B5CF6;
          font-weight: 700;
        }
        .break-mode .stats span {
          color: #10B981;
        }
      </style>

      <div class="card">
        <h2 class="title" id="status-title">Focus Session</h2>
        
        <div class="timer-wrapper" id="progress-ring">
          <svg class="progress-svg" viewBox="0 0 200 200">
            <defs>
              <linearGradient id="timer-gradient" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#8B5CF6" />
                <stop offset="100%" stop-color="#EC4899" />
              </linearGradient>
              <linearGradient id="break-gradient" x1="0%" y1="0%" x2="100%" y2="100%">
                <stop offset="0%" stop-color="#10B981" />
                <stop offset="100%" stop-color="#059669" />
              </linearGradient>
            </defs>
            <circle class="bg-circle" cx="100" cy="100" r="90" />
            <circle class="fg-circle" id="progress-ring-circle" cx="100" cy="100" r="90" />
          </svg>
          <div class="time" id="time-display">\${minStr}:\${secStr}</div>
        </div>

        <div class="btn-group">
          <button id="start-btn">START</button>
          <button id="reset-btn">RESET</button>
        </div>

        <div class="settings">
          <div class="setting-field">
            <label>Work (min)</label>
            <input type="number" id="work-input" value="\${this.state.workDuration}">
          </div>
          <div class="setting-field">
            <label>Break (min)</label>
            <input type="number" id="break-input" value="\${this.state.breakDuration}">
          </div>
        </div>

        <div class="stats">
          Completed Focus Sessions: <span id="sessions-count">0</span>
        </div>
      </div>
    \`;
  }
}
customElements.define('zen-pomodoro', ZenPomodoro);
`
    }
  },

  synthcalc: {
    appName: "Synth Calculator",
    packageName: "com.sekai.synthcalc",
    description: "A gorgeous retro-synth style calculator featuring custom Web Audio beep synthesizers, responsive grids, and glowing mathematical layouts.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="c" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#FF007F" />
      <stop offset="100%" stop-color="#7B2CBF" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#c)" />
  <rect x="25" y="25" width="50" height="15" rx="4" fill="#1A1829" stroke="#FF007F" stroke-width="2" />
  <path d="M30 55 H45 M55 55 H70 M30 70 H45 M55 70 H70" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round" />
  <path d="M62.5 62.5 V77.5" stroke="#FFFFFF" stroke-width="4" stroke-linecap="round" />
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Synth Calculator</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/synth-calculator.js"></script>
</head>
<body>
  <div class="container">
    <synth-calculator></synth-calculator>
  </div>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: 'Outfit', sans-serif;
  background: #0E0B16;
  color: #FFFFFF;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}
.container {
  width: 100%;
  max-width: 400px;
  padding: 20px;
}`,
      "components/synth-calculator.js": `class SynthCalculator extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.displayVal = '0';
    this.equation = '';
    this.shouldReset = false;
  }

  connectedCallback() {
    this.render();
    this.setupListeners();
  }

  setupListeners() {
    const shadow = this.shadowRoot;
    const keys = shadow.querySelectorAll('.key');
    keys.forEach(key => {
      key.addEventListener('click', (e) => {
        const val = e.target.getAttribute('data-val');
        const action = e.target.getAttribute('data-action');
        this.playKeySound(val, action);
        this.handleInput(val, action);
      });
    });
  }

  handleInput(val, action) {
    const display = this.shadowRoot.getElementById('screen');
    const equationDisplay = this.shadowRoot.getElementById('eq');

    if (action === 'clear') {
      this.displayVal = '0';
      this.equation = '';
      this.shouldReset = false;
    } else if (action === 'backspace') {
      if (this.displayVal.length > 1) {
        this.displayVal = this.displayVal.slice(0, -1);
      } else {
        this.displayVal = '0';
      }
    } else if (action === 'op') {
      this.equation += this.displayVal + ' ' + val + ' ';
      this.shouldReset = true;
    } else if (action === 'equals') {
      try {
        this.equation += this.displayVal;
        // Sanitizing equation input to only numbers and ops
        const cleanEq = this.equation.replace(/[^0-9+\-*/. ]/g, '');
        const result = Function('"use strict";return (' + cleanEq + ')')();
        this.displayVal = String(Number(result.toFixed(8))); // Cap decimals
        this.equation = '';
        this.shouldReset = true;
      } catch (err) {
        this.displayVal = 'ERROR';
        this.equation = '';
        this.shouldReset = true;
      }
    } else { // Number or dot
      if (this.displayVal === '0' || this.shouldReset) {
        this.displayVal = val;
        this.shouldReset = false;
      } else {
        if (val === '.' && this.displayVal.includes('.')) return;
        this.displayVal += val;
      }
    }

    display.textContent = this.displayVal;
    equationDisplay.textContent = this.equation;
  }

  playKeySound(val, action) {
    try {
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      
      let freq = 440;
      let dur = 0.08;
      
      if (action === 'equals') {
        freq = 659.25; // High tone
        dur = 0.15;
      } else if (action === 'op') {
        freq = 349.23; // Control tone
      } else if (action === 'clear') {
        freq = 220.00;
        dur = 0.12;
      } else {
        // Map number values to frequencies
        const num = parseInt(val) || 0;
        freq = 261.63 + (num * 30); // scale C4 upwards
      }

      osc.frequency.setValueAtTime(freq, audioCtx.currentTime);
      gain.gain.setValueAtTime(0.08, audioCtx.currentTime);
      gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + dur);
      
      osc.start();
      osc.stop(audioCtx.currentTime + dur);
    } catch(e) {}
  }

  render() {
    this.shadowRoot.innerHTML = \`
      <style>
        .calc-shell {
          background: #120D26;
          border: 2px solid #FF007F;
          border-radius: 20px;
          padding: 24px;
          box-shadow: 0 0 20px rgba(255, 0, 127, 0.25), inset 0 0 15px rgba(255, 0, 127, 0.15);
        }
        .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 20px;
        }
        .logo {
          font-size: 14px;
          font-weight: 700;
          letter-spacing: 3px;
          color: #00F0FF;
          text-shadow: 0 0 5px rgba(0, 240, 255, 0.5);
          text-transform: uppercase;
        }
        .badge {
          background: #FF007F;
          color: #120D26;
          font-size: 8px;
          font-weight: 800;
          padding: 3px 6px;
          border-radius: 4px;
          letter-spacing: 1px;
        }
        .screen-container {
          background: #090615;
          border: 1px solid rgba(0, 240, 255, 0.3);
          border-radius: 12px;
          padding: 16px;
          text-align: right;
          margin-bottom: 24px;
          box-shadow: inset 0 0 10px rgba(0, 240, 255, 0.1);
        }
        .equation {
          height: 16px;
          font-size: 11px;
          color: rgba(0, 240, 255, 0.6);
          margin-bottom: 4px;
          font-variant-numeric: tabular-nums;
          font-family: monospace;
          word-wrap: break-word;
          overflow: hidden;
        }
        .display {
          font-size: 32px;
          font-weight: 700;
          color: #00F0FF;
          font-variant-numeric: tabular-nums;
          text-shadow: 0 0 8px rgba(0, 240, 255, 0.4);
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
          font-family: monospace;
        }
        .grid {
          display: grid;
          grid-template-columns: repeat(4, 1fr);
          gap: 12px;
        }
        .key {
          background: #1B1536;
          border: 1px solid rgba(255, 255, 255, 0.05);
          border-radius: 10px;
          padding: 18px 0;
          color: #E5E7EB;
          font-size: 16px;
          font-weight: 600;
          cursor: pointer;
          user-select: none;
          text-align: center;
          transition: all 0.15s ease;
        }
        .key:hover {
          background: #251D4A;
          color: #FFFFFF;
          border-color: rgba(255, 0, 127, 0.2);
        }
        .key:active {
          transform: scale(0.95);
        }
        .key.clear {
          color: #EF4444;
          grid-column: span 2;
        }
        .key.op {
          color: #00F0FF;
          font-weight: 700;
        }
        .key.equals {
          background: #FF007F;
          color: #FFFFFF;
          grid-column: span 2;
          font-weight: 700;
        }
        .key.equals:hover {
          background: #E0006C;
          box-shadow: 0 0 10px rgba(255, 0, 127, 0.4);
        }
      </style>
      <div class="calc-shell">
        <div class="header">
          <div class="logo">SYNTH-80</div>
          <div class="badge">NIGHTDRIVE</div>
        </div>
        <div class="screen-container">
          <div class="equation" id="eq"></div>
          <div class="display" id="screen">0</div>
        </div>
        <div class="grid">
          <div class="key clear" data-action="clear">AC</div>
          <div class="key op" data-action="backspace">DEL</div>
          <div class="key op" data-val="/" data-action="op">/</div>
          
          <div class="key" data-val="7">7</div>
          <div class="key" data-val="8">8</div>
          <div class="key" data-val="9">9</div>
          <div class="key" data-val="*" data-action="op">×</div>
          
          <div class="key" data-val="4">4</div>
          <div class="key" data-val="5">5</div>
          <div class="key" data-val="6">6</div>
          <div class="key" data-val="-" data-action="op">-</div>
          
          <div class="key" data-val="1">1</div>
          <div class="key" data-val="2">2</div>
          <div class="key" data-val="3">3</div>
          <div class="key" data-val="+" data-action="op">+</div>
          
          <div class="key" data-val="0">0</div>
          <div class="key" data-val=".">.</div>
          <div class="key equals" data-action="equals">=</div>
        </div>
      </div>
    \`;
  }
}
customElements.define('synth-calculator', SynthCalculator);
`
    }
  },

  paintboard: {
    appName: "Paintboard",
    packageName: "com.sekai.paintboard",
    description: "An elegant interactive sketchpad supporting color swatches, adjustable sizes, transparency, stroke history undo/redo, and direct file download.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="p" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#3B82F6" />
      <stop offset="100%" stop-color="#10B981" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#p)" />
  <path d="M35 45 C40 30 65 30 70 45 C75 55 60 75 45 70 C30 65 30 60 35 45 Z" fill="#FFFFFF" />
  <circle cx="45" cy="42" r="5" fill="#3B82F6" />
  <circle cx="58" cy="42" r="5" fill="#10B981" />
  <circle cx="62" cy="55" r="5" fill="#F59E0B" />
  <circle cx="50" cy="60" r="5" fill="#EF4444" />
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Canvas Paintboard</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/paint-board.js"></script>
</head>
<body>
  <paint-board></paint-board>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  background: #111827;
  color: #FFFFFF;
  min-height: 100vh;
  overflow: hidden;
}`,
      "components/paint-board.js": `class PaintBoard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.isDrawing = false;
    this.color = '#3B82F6';
    this.brushSize = 8;
    this.opacity = 1;
    this.undoStack = [];
    this.redoStack = [];
  }

  connectedCallback() {
    this.render();
    this.initCanvas();
    this.setupListeners();
  }

  initCanvas() {
    const canvas = this.shadowRoot.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    
    // Fit canvas to parent container
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width || window.innerWidth;
    canvas.height = (rect.height - 70) || 500; // Subtract header height
    
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    
    // Fill canvas white initially
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    
    this.saveState();
  }

  setupListeners() {
    const canvas = this.shadowRoot.getElementById('canvas');
    
    // Desktop Drawing
    canvas.addEventListener('mousedown', (e) => this.startDraw(e.offsetX, e.offsetY));
    canvas.addEventListener('mousemove', (e) => this.draw(e.offsetX, e.offsetY));
    canvas.addEventListener('mouseup', () => this.stopDraw());
    canvas.addEventListener('mouseleave', () => this.stopDraw());
    
    // Mobile Drawing
    canvas.addEventListener('touchstart', (e) => {
      const rect = canvas.getBoundingClientRect();
      const touch = e.touches[0];
      this.startDraw(touch.clientX - rect.left, touch.clientY - rect.top);
      e.preventDefault();
    }, { passive: false });

    canvas.addEventListener('touchmove', (e) => {
      const rect = canvas.getBoundingClientRect();
      const touch = e.touches[0];
      this.draw(touch.clientX - rect.left, touch.clientY - rect.top);
      e.preventDefault();
    }, { passive: false });

    canvas.addEventListener('touchend', () => this.stopDraw());

    // Tools & Settings
    const colors = this.shadowRoot.querySelectorAll('.color-swatch');
    colors.forEach(swatch => {
      swatch.addEventListener('click', (e) => {
        colors.forEach(s => s.classList.remove('active'));
        e.target.classList.add('active');
        this.color = e.target.getAttribute('data-color');
      });
    });

    const customColor = this.shadowRoot.getElementById('custom-color');
    customColor.addEventListener('input', (e) => {
      colors.forEach(s => s.classList.remove('active'));
      this.color = e.target.value;
    });

    const brushSizeSlider = this.shadowRoot.getElementById('brush-size');
    brushSizeSlider.addEventListener('input', (e) => {
      this.brushSize = e.target.value;
      this.shadowRoot.getElementById('size-val').textContent = e.target.value + 'px';
    });

    const clearBtn = this.shadowRoot.getElementById('clear-btn');
    clearBtn.addEventListener('click', () => this.clearCanvas());

    const undoBtn = this.shadowRoot.getElementById('undo-btn');
    undoBtn.addEventListener('click', () => this.undo());

    const saveBtn = this.shadowRoot.getElementById('save-btn');
    saveBtn.addEventListener('click', () => this.downloadImage());
  }

  startDraw(x, y) {
    this.isDrawing = true;
    this.lastX = x;
    this.lastY = y;
    this.redoStack = []; // Clear redo on new actions
  }

  draw(x, y) {
    if (!this.isDrawing) return;
    const canvas = this.shadowRoot.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    
    ctx.strokeStyle = this.color;
    ctx.lineWidth = this.brushSize;
    ctx.globalAlpha = this.opacity;
    
    ctx.beginPath();
    ctx.moveTo(this.lastX, this.lastY);
    ctx.lineTo(x, y);
    ctx.stroke();
    
    this.lastX = x;
    this.lastY = y;
  }

  stopDraw() {
    if (this.isDrawing) {
      this.isDrawing = false;
      this.saveState();
    }
  }

  saveState() {
    const canvas = this.shadowRoot.getElementById('canvas');
    this.undoStack.push(canvas.toDataURL());
    if (this.undoStack.length > 20) this.undoStack.shift(); // Cap undo history
  }

  undo() {
    if (this.undoStack.length <= 1) return; // Need at least initial state
    const canvas = this.shadowRoot.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    
    // Save current to redo
    this.redoStack.push(this.undoStack.pop());
    const prevState = this.undoStack[this.undoStack.length - 1];
    
    const img = new Image();
    img.src = prevState;
    img.onload = () => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0);
    };
  }

  clearCanvas() {
    const canvas = this.shadowRoot.getElementById('canvas');
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    this.saveState();
  }

  downloadImage() {
    const canvas = this.shadowRoot.getElementById('canvas');
    const link = document.createElement('a');
    link.download = 'sketchpad_painting.png';
    link.href = canvas.toDataURL();
    link.click();
  }

  render() {
    this.shadowRoot.innerHTML = \`
      <style>
        .app-container {
          display: flex;
          flex-direction: column;
          height: 100vh;
          width: 100%;
        }
        .toolbar {
          background: #1F2937;
          border-bottom: 1px solid #374151;
          padding: 12px 16px;
          display: flex;
          flex-wrap: wrap;
          align-items: center;
          justify-content: space-between;
          gap: 16px;
        }
        .tool-group {
          display: flex;
          align-items: center;
          gap: 12px;
        }
        .tool-label {
          font-size: 12px;
          color: #9CA3AF;
          text-transform: uppercase;
          letter-spacing: 0.5px;
        }
        .color-list {
          display: flex;
          gap: 8px;
        }
        .color-swatch {
          width: 28px;
          height: 28px;
          border-radius: 50%;
          cursor: pointer;
          border: 2px solid transparent;
          transition: all 0.15s ease;
        }
        .color-swatch.active {
          border-color: #FFFFFF;
          transform: scale(1.15);
        }
        .color-picker-input {
          width: 28px;
          height: 28px;
          border: none;
          background: none;
          cursor: pointer;
        }
        .slider-container {
          display: flex;
          align-items: center;
          gap: 8px;
        }
        input[type="range"] {
          width: 100px;
          cursor: pointer;
        }
        .val-indicator {
          font-size: 12px;
          color: #F3F4F6;
          width: 40px;
        }
        .btn {
          background: #374151;
          color: #FFFFFF;
          border: none;
          padding: 8px 14px;
          border-radius: 6px;
          font-size: 13px;
          font-weight: 500;
          cursor: pointer;
          transition: all 0.15s ease;
        }
        .btn:hover {
          background: #4B5563;
        }
        .btn.primary {
          background: #3B82F6;
        }
        .btn.primary:hover {
          background: #2563EB;
        }
        .btn.danger {
          background: #EF4444;
        }
        .btn.danger:hover {
          background: #DC2626;
        }
        .canvas-area {
          flex: 1;
          background: #374151;
          display: flex;
          justify-content: center;
          align-items: center;
          position: relative;
        }
        canvas {
          background: #FFFFFF;
          box-shadow: 0 4px 20px rgba(0,0,0,0.25);
          cursor: crosshair;
        }
      </style>
      <div class="app-container">
        <div class="toolbar">
          <div class="tool-group">
            <span class="tool-label">Colors:</span>
            <div class="color-list">
              <div class="color-swatch active" style="background:#3B82F6" data-color="#3B82F6"></div>
              <div class="color-swatch" style="background:#10B981" data-color="#10B981"></div>
              <div class="color-swatch" style="background:#EF4444" data-color="#EF4444"></div>
              <div class="color-swatch" style="background:#F59E0B" data-color="#F59E0B"></div>
              <div class="color-swatch" style="background:#111827" data-color="#111827"></div>
            </div>
            <input type="color" id="custom-color" class="color-picker-input" value="#3B82F6">
          </div>
          
          <div class="tool-group">
            <span class="tool-label">Size:</span>
            <div class="slider-container">
              <input type="range" id="brush-size" min="1" max="40" value="8">
              <span class="val-indicator" id="size-val">8px</span>
            </div>
          </div>
          
          <div class="tool-group">
            <button class="btn" id="undo-btn">Undo</button>
            <button class="btn danger" id="clear-btn">Clear</button>
            <button class="btn primary" id="save-btn">Export</button>
          </div>
        </div>
        <div class="canvas-area">
          <canvas id="canvas"></canvas>
        </div>
      </div>
    \`;
  }
}
customElements.define('paint-board', PaintBoard);
`
    }
  },

  synthpad: {
    appName: "Synth Drums",
    packageName: "com.sekai.synthpad",
    description: "An audio synthesizer and drum pad project utilizing the Web Audio API. Play synth kicks, snares, hats, and leads with zero loading delay.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="d" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#F59E0B" />
      <stop offset="100%" stop-color="#EF4444" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#d)" />
  <rect x="20" y="20" width="24" height="24" rx="6" fill="#FFFFFF" fill-opacity="0.2" stroke="#FFFFFF" stroke-width="2" />
  <rect x="56" y="20" width="24" height="24" rx="6" fill="#FFFFFF" fill-opacity="0.2" stroke="#FFFFFF" stroke-width="2" />
  <rect x="20" y="56" width="24" height="24" rx="6" fill="#FFFFFF" fill-opacity="0.2" stroke="#FFFFFF" stroke-width="2" />
  <rect x="56" y="56" width="24" height="24" rx="6" fill="#FFFFFF" fill-opacity="0.2" stroke="#FFFFFF" stroke-width="2" />
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Synth Drum pad</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/synth-pad.js"></script>
</head>
<body>
  <div class="container">
    <synth-pad></synth-pad>
  </div>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: 'Outfit', sans-serif;
  background: #090514;
  color: #FFFFFF;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}
.container {
  width: 100%;
  max-width: 440px;
  padding: 20px;
}`,
      "components/synth-pad.js": `class SynthPad extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
  }

  connectedCallback() {
    this.render();
    this.setupListeners();
  }

  setupListeners() {
    const shadow = this.shadowRoot;
    const pads = shadow.querySelectorAll('.pad');
    
    pads.forEach(pad => {
      const type = pad.getAttribute('data-sound');
      
      const triggerSound = () => {
        pad.classList.add('hit');
        this.playSound(type);
        setTimeout(() => pad.classList.remove('hit'), 150);
      };
      
      pad.addEventListener('click', triggerSound);
      pad.addEventListener('touchstart', (e) => {
        triggerSound();
        e.preventDefault();
      }, { passive: false });
    });

    // Keyboard support
    window.addEventListener('keydown', (e) => {
      const keyMap = {
        '1': 'kick', '2': 'snare', '3': 'hihat', '4': 'perc',
        'q': 'lead1', 'w': 'lead2', 'e': 'lead3', 'r': 'lead4'
      };
      const type = keyMap[e.key.toLowerCase()];
      if (type) {
        const pad = shadow.querySelector(\`[data-sound="\${type}"]\`);
        if (pad) {
          pad.classList.add('hit');
          this.playSound(type);
          setTimeout(() => pad.classList.remove('hit'), 150);
        }
      }
    });
  }

  playSound(type) {
    try {
      const audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      const dest = audioCtx.destination;
      
      if (type === 'kick') {
        // Synth Kick Drum
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.connect(gain);
        gain.connect(dest);
        
        osc.frequency.setValueAtTime(150, audioCtx.currentTime);
        osc.frequency.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.3);
        
        gain.gain.setValueAtTime(1, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.3);
        
        osc.start();
        osc.stop(audioCtx.currentTime + 0.3);
      } 
      else if (type === 'snare') {
        // Synth Snare
        // Noise buffer
        const bufferSize = audioCtx.sampleRate * 0.2;
        const buffer = audioCtx.createBuffer(1, bufferSize, audioCtx.sampleRate);
        const data = buffer.getChannelData(0);
        for (let i = 0; i < bufferSize; i++) {
          data[i] = Math.random() * 2 - 1;
        }
        
        const noise = audioCtx.createBufferSource();
        noise.buffer = buffer;
        
        // Lowpass Filter for snare crunch
        const filter = audioCtx.createBiquadFilter();
        filter.type = 'lowpass';
        filter.frequency.value = 1000;
        
        const noiseGain = audioCtx.createGain();
        noiseGain.gain.setValueAtTime(0.5, audioCtx.currentTime);
        noiseGain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.2);
        
        noise.connect(filter);
        filter.connect(noiseGain);
        noiseGain.connect(dest);
        
        // Snare Tone component
        const osc = audioCtx.createOscillator();
        const toneGain = audioCtx.createGain();
        osc.frequency.value = 180;
        toneGain.gain.setValueAtTime(0.3, audioCtx.currentTime);
        toneGain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.1);
        
        osc.connect(toneGain);
        toneGain.connect(dest);
        
        noise.start();
        osc.start();
        noise.stop(audioCtx.currentTime + 0.2);
        osc.stop(audioCtx.currentTime + 0.2);
      } 
      else if (type === 'hihat') {
        // Highpass Filtered white noise
        const bufferSize = audioCtx.sampleRate * 0.05;
        const buffer = audioCtx.createBuffer(1, bufferSize, audioCtx.sampleRate);
        const data = buffer.getChannelData(0);
        for (let i = 0; i < bufferSize; i++) {
          data[i] = Math.random() * 2 - 1;
        }
        
        const noise = audioCtx.createBufferSource();
        noise.buffer = buffer;
        
        const filter = audioCtx.createBiquadFilter();
        filter.type = 'highpass';
        filter.frequency.value = 7000;
        
        const gain = audioCtx.createGain();
        gain.gain.setValueAtTime(0.3, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, audioCtx.currentTime + 0.05);
        
        noise.connect(filter);
        filter.connect(gain);
        gain.connect(dest);
        
        noise.start();
        noise.stop(audioCtx.currentTime + 0.05);
      }
      else if (type === 'perc') {
        // Rimshot/metallic percussion
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'triangle';
        osc.frequency.setValueAtTime(800, audioCtx.currentTime);
        osc.frequency.setValueAtTime(400, audioCtx.currentTime + 0.03);
        
        gain.gain.setValueAtTime(0.4, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.08);
        
        osc.connect(gain);
        gain.connect(dest);
        osc.start();
        osc.stop(audioCtx.currentTime + 0.08);
      }
      else {
        // Lead synth tones
        const notes = { lead1: 261.63, lead2: 293.66, lead3: 329.63, lead4: 392.00 }; // Pentatonic scale (C, D, E, G)
        const freq = notes[type] || 440;
        
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = 'sawtooth';
        osc.frequency.value = freq;
        
        // Lowpass filter envelope
        const filter = audioCtx.createBiquadFilter();
        filter.type = 'lowpass';
        filter.frequency.setValueAtTime(1000, audioCtx.currentTime);
        filter.frequency.exponentialRampToValueAtTime(200, audioCtx.currentTime + 0.4);
        
        gain.gain.setValueAtTime(0.2, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, audioCtx.currentTime + 0.4);
        
        osc.connect(filter);
        filter.connect(gain);
        gain.connect(dest);
        
        osc.start();
        osc.stop(audioCtx.currentTime + 0.4);
      }
    } catch(e) {}
  }

  render() {
    this.shadowRoot.innerHTML = \`
      <style>
        .synth-grid {
          background: #140E26;
          border: 2px solid #F59E0B;
          border-radius: 20px;
          padding: 24px;
          box-shadow: 0 0 20px rgba(245, 158, 11, 0.2), inset 0 0 15px rgba(245, 158, 11, 0.1);
        }
        .header {
          text-align: center;
          margin-bottom: 24px;
        }
        .title {
          font-size: 18px;
          font-weight: 700;
          color: #F59E0B;
          letter-spacing: 2px;
          text-shadow: 0 0 5px rgba(245, 158, 11, 0.4);
        }
        .sub {
          font-size: 10px;
          color: #9CA3AF;
          text-transform: uppercase;
          margin-top: 4px;
          letter-spacing: 1px;
        }
        .grid {
          display: grid;
          grid-template-columns: repeat(4, 1fr);
          gap: 12px;
          margin-bottom: 16px;
        }
        .pad {
          aspect-ratio: 1;
          background: #241D3B;
          border: 1px solid rgba(255, 255, 255, 0.05);
          border-radius: 12px;
          display: flex;
          flex-direction: column;
          justify-content: center;
          align-items: center;
          cursor: pointer;
          user-select: none;
          transition: all 0.1s ease;
        }
        .pad.hit {
          transform: scale(0.95);
        }
        .pad[data-group="drum"] {
          border-bottom: 3px solid #EF4444;
        }
        .pad[data-group="drum"].hit {
          background: #EF4444;
          box-shadow: 0 0 15px rgba(239, 68, 68, 0.6);
        }
        .pad[data-group="synth"] {
          border-bottom: 3px solid #3B82F6;
        }
        .pad[data-group="synth"].hit {
          background: #3B82F6;
          box-shadow: 0 0 15px rgba(59, 130, 246, 0.6);
        }
        .pad-label {
          font-size: 12px;
          font-weight: 700;
          text-transform: uppercase;
        }
        .pad-key {
          font-size: 9px;
          color: #9CA3AF;
          margin-top: 4px;
        }
        .instructions {
          font-size: 10px;
          color: #9CA3AF;
          text-align: center;
          line-height: 1.5;
        }
      </style>
      <div class="synth-grid">
        <div class="header">
          <div class="title">MPC-ANALOG</div>
          <div class="sub">Web Audio Drum & Synthesizer</div>
        </div>
        <div class="grid">
          <div class="pad" data-sound="kick" data-group="drum">
            <span class="pad-label">KICK</span>
            <span class="pad-key">Key 1</span>
          </div>
          <div class="pad" data-sound="snare" data-group="drum">
            <span class="pad-label">SNARE</span>
            <span class="pad-key">Key 2</span>
          </div>
          <div class="pad" data-sound="hihat" data-group="drum">
            <span class="pad-label">HIHAT</span>
            <span class="pad-key">Key 3</span>
          </div>
          <div class="pad" data-sound="perc" data-group="drum">
            <span class="pad-label">PERC</span>
            <span class="pad-key">Key 4</span>
          </div>
          
          <div class="pad" data-sound="lead1" data-group="synth">
            <span class="pad-label">DO</span>
            <span class="pad-key">Key Q</span>
          </div>
          <div class="pad" data-sound="lead2" data-group="synth">
            <span class="pad-label">RE</span>
            <span class="pad-key">Key W</span>
          </div>
          <div class="pad" data-sound="lead3" data-group="synth">
            <span class="pad-label">MI</span>
            <span class="pad-key">Key E</span>
          </div>
          <div class="pad" data-sound="lead4" data-group="synth">
            <span class="pad-label">SOL</span>
            <span class="pad-key">Key R</span>
          </div>
        </div>
        <div class="instructions">
          Tap pads or press keyboard inputs (1-4 and Q-R) to trigger. Runs entirely offline in browser sandbox.
        </div>
      </div>
    \`;
  }
}
customElements.define('synth-pad', SynthPad);
`
    }
  },

  pixelart: {
    appName: "Pixel Painter",
    packageName: "com.sekai.pixelart",
    description: "An grid-based drawing canvas. Edit size, toggle gridlines, swap palettes, paint pixels, and export drawings as SVG graphics.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="px" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#10B981" />
      <stop offset="100%" stop-color="#3B82F6" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#px)" />
  <rect x="20" y="20" width="20" height="20" fill="#FFFFFF" />
  <rect x="40" y="20" width="20" height="20" fill="#111827" fill-opacity="0.4" />
  <rect x="60" y="20" width="20" height="20" fill="#FFFFFF" />
  <rect x="20" y="40" width="20" height="20" fill="#111827" fill-opacity="0.4" />
  <rect x="40" y="40" width="20" height="20" fill="#FFFFFF" />
  <rect x="60" y="40" width="20" height="20" fill="#111827" fill-opacity="0.4" />
  <rect x="20" y="60" width="20" height="20" fill="#FFFFFF" />
  <rect x="40" y="60" width="20" height="20" fill="#111827" fill-opacity="0.4" />
  <rect x="60" y="60" width="20" height="20" fill="#FFFFFF" />
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Pixel Art Editor</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/pixel-grid.js"></script>
</head>
<body>
  <div class="container">
    <pixel-grid></pixel-grid>
  </div>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: -apple-system, sans-serif;
  background: #111827;
  color: #ECEFF1;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}
.container {
  width: 100%;
  max-width: 480px;
  padding: 20px;
}`,
      "components/pixel-grid.js": `class PixelGrid extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.gridSize = 16;
    this.selectedColor = '#EF4444';
    this.isMouseDown = false;
    this.gridCells = [];
  }

  connectedCallback() {
    this.render();
    this.setupGrid();
    this.setupListeners();
  }

  setupGrid() {
    const grid = this.shadowRoot.getElementById('grid-container');
    grid.innerHTML = '';
    grid.style.gridTemplateColumns = \`repeat(\${this.gridSize}, 1fr)\`;
    
    this.gridCells = [];
    for (let i = 0; i < this.gridSize * this.gridSize; i++) {
      const cell = document.createElement('div');
      cell.classList.add('cell');
      cell.style.backgroundColor = '#FFFFFF';
      
      const paintCell = () => {
        cell.style.backgroundColor = this.selectedColor;
      };
      
      cell.addEventListener('mousedown', () => {
        this.isMouseDown = true;
        paintCell();
      });
      cell.addEventListener('mouseenter', () => {
        if (this.isMouseDown) paintCell();
      });
      
      // Touch support
      cell.addEventListener('touchstart', (e) => {
        this.isMouseDown = true;
        paintCell();
      });

      grid.appendChild(cell);
      this.gridCells.push(cell);
    }
  }

  setupListeners() {
    // Mouse tracking on document level
    this.shadowRoot.addEventListener('mouseup', () => this.isMouseDown = false);
    this.shadowRoot.addEventListener('touchend', () => this.isMouseDown = false);

    // Color Swatches
    const swatches = this.shadowRoot.querySelectorAll('.swatch');
    swatches.forEach(swatch => {
      swatch.addEventListener('click', (e) => {
        swatches.forEach(s => s.classList.remove('active'));
        e.target.classList.add('active');
        this.selectedColor = e.target.getAttribute('data-color');
      });
    });

    // Custom Color Input
    const colorPicker = this.shadowRoot.getElementById('custom-picker');
    colorPicker.addEventListener('input', (e) => {
      swatches.forEach(s => s.classList.remove('active'));
      this.selectedColor = e.target.value;
    });

    // Control buttons
    const clearBtn = this.shadowRoot.getElementById('clear-btn');
    clearBtn.addEventListener('click', () => {
      this.gridCells.forEach(cell => cell.style.backgroundColor = '#FFFFFF');
    });

    const exportBtn = this.shadowRoot.getElementById('export-btn');
    exportBtn.addEventListener('click', () => this.exportSVG());

    const sizeSelect = this.shadowRoot.getElementById('size-select');
    sizeSelect.addEventListener('change', (e) => {
      this.gridSize = parseInt(e.target.value);
      this.setupGrid();
    });
  }

  exportSVG() {
    const cellSize = 20;
    const totalSize = this.gridSize * cellSize;
    
    let svgContent = \`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 \${totalSize} \${totalSize}" width="\${totalSize}" height="\${totalSize}">\`;
    
    for (let r = 0; r < this.gridSize; r++) {
      for (let c = 0; c < this.gridSize; c++) {
        const index = r * this.gridSize + c;
        const color = this.gridCells[index].style.backgroundColor;
        // Convert rgb(r, g, b) to hex for cleanest SVG compliance
        const hexColor = this.rgbToHex(color);
        svgContent += \`\\n  <rect x="\${c * cellSize}" y="\${r * cellSize}" width="\${cellSize}" height="\${cellSize}" fill="\${hexColor}" />\`;
      }
    }
    svgContent += '\\n</svg>';

    const blob = new Blob([svgContent], { type: 'image/svg+xml' });
    const link = document.createElement('a');
    link.download = 'pixel_painting.svg';
    link.href = URL.createObjectURL(blob);
    link.click();
  }

  rgbToHex(rgbStr) {
    if (rgbStr.startsWith('#')) return rgbStr;
    const match = rgbStr.match(/\\d+/g);
    if (!match) return '#FFFFFF';
    const r = parseInt(match[0]);
    const g = parseInt(match[1]);
    const b = parseInt(match[2]);
    return "#" + ((1 << 24) + (r << 16) + (g << 8) + b).toString(16).slice(1).toUpperCase();
  }

  render() {
    this.shadowRoot.innerHTML = \`
      <style>
        .editor-card {
          background: #1F2937;
          border-radius: 16px;
          padding: 24px;
          box-shadow: 0 4px 15px rgba(0,0,0,0.3);
        }
        .header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          margin-bottom: 20px;
        }
        .title {
          font-size: 16px;
          font-weight: 700;
          color: #10B981;
        }
        .controls {
          display: flex;
          gap: 10px;
        }
        select, button {
          background: #374151;
          border: 1px solid #4B5563;
          color: #FFFFFF;
          padding: 6px 12px;
          font-size: 12px;
          border-radius: 6px;
          cursor: pointer;
        }
        button.primary {
          background: #10B981;
          border-color: #10B981;
        }
        button.primary:hover {
          background: #059669;
        }
        #grid-container {
          display: grid;
          gap: 1px;
          background: #374151;
          border: 2px solid #374151;
          border-radius: 8px;
          aspect-ratio: 1;
          overflow: hidden;
          margin-bottom: 20px;
          touch-action: none;
        }
        .cell {
          aspect-ratio: 1;
          cursor: pointer;
          transition: background-color 0.1s ease;
        }
        .palette {
          display: flex;
          align-items: center;
          gap: 8px;
          justify-content: center;
          flex-wrap: wrap;
        }
        .swatch {
          width: 24px;
          height: 24px;
          border-radius: 4px;
          cursor: pointer;
          border: 2px solid transparent;
        }
        .swatch.active {
          border-color: #FFFFFF;
          transform: scale(1.1);
        }
        .custom-color-container {
          position: relative;
          width: 24px;
          height: 24px;
          overflow: hidden;
          border-radius: 4px;
        }
        #custom-picker {
          position: absolute;
          top: -4px;
          left: -4px;
          width: 32px;
          height: 32px;
          border: none;
          cursor: pointer;
          background: none;
        }
      </style>
      <div class="editor-card">
        <div class="header">
          <div class="title">PIXEL ART STUDIO</div>
          <div class="controls">
            <select id="size-select">
              <option value="8">8x8</option>
              <option value="16" selected>16x16</option>
              <option value="24">24x24</option>
            </select>
            <button id="clear-btn">Clear</button>
            <button class="primary" id="export-btn">SVG</button>
          </div>
        </div>
        
        <div id="grid-container"></div>
        
        <div class="palette">
          <div class="swatch active" style="background:#EF4444" data-color="#EF4444"></div>
          <div class="swatch" style="background:#F59E0B" data-color="#F59E0B"></div>
          <div class="swatch" style="background:#10B981" data-color="#10B981"></div>
          <div class="swatch" style="background:#3B82F6" data-color="#3B82F6"></div>
          <div class="swatch" style="background:#8B5CF6" data-color="#8B5CF6"></div>
          <div class="swatch" style="background:#EC4899" data-color="#EC4899"></div>
          <div class="swatch" style="background:#111827" data-color="#111827"></div>
          <div class="swatch" style="background:#FFFFFF" data-color="#FFFFFF"></div>
          <div class="custom-color-container">
            <input type="color" id="custom-picker" value="#10B981">
          </div>
        </div>
      </div>
    \`;
  }
}
customElements.define('pixel-grid', PixelGrid);
`
    }
  },

  wordle: {
    appName: "Wordle Game",
    packageName: "com.sekai.wordle",
    description: "A Wordle-like word puzzle game built inside modular Web Components. Supports virtual keyboards, color clues, animations, and game state checks.",
    iconSvg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100" width="100" height="100">
  <defs>
    <linearGradient id="w" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#0F172A" />
      <stop offset="100%" stop-color="#1E293B" />
    </linearGradient>
  </defs>
  <rect width="100" height="100" rx="22" fill="url(#w)" />
  <rect x="15" y="35" width="20" height="20" rx="4" fill="#6AAA64" />
  <rect x="40" y="35" width="20" height="20" rx="4" fill="#C9B458" />
  <rect x="65" y="35" width="20" height="20" rx="4" fill="#787C7E" />
  <text x="25" y="50" font-size="14" font-weight="900" fill="#FFFFFF" text-anchor="middle" dominant-baseline="middle">W</text>
  <text x="50" y="50" font-size="14" font-weight="900" fill="#FFFFFF" text-anchor="middle" dominant-baseline="middle">O</text>
  <text x="75" y="50" font-size="14" font-weight="900" fill="#FFFFFF" text-anchor="middle" dominant-baseline="middle">R</text>
</svg>`,
    files: {
      "index.html": `<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Wordle Game</title>
  <link rel="stylesheet" href="style.css">
  <script type="module" src="components/wordle-game.js"></script>
</head>
<body>
  <div class="container">
    <wordle-game></wordle-game>
  </div>
</body>
</html>`,
      "style.css": `* {
  box-sizing: border-box;
  margin: 0;
  padding: 0;
}
body {
  font-family: 'Outfit', sans-serif;
  background: #121213;
  color: #FFFFFF;
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
}
.container {
  width: 100%;
  max-width: 440px;
  padding: 10px;
}`,
      "components/wordle-game.js": `class WordleGame extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.solution = 'CODEY';
    this.guesses = Array(6).fill('');
    this.currentRow = 0;
    this.gameOver = false;
    this.message = '';
  }

  connectedCallback() {
    this.render();
    this.setupListeners();
  }

  setupListeners() {
    // Physical Keyboard listener
    window.addEventListener('keydown', (e) => this.handleKeyInput(e.key));

    // Virtual Keyboard listener
    const keys = this.shadowRoot.querySelectorAll('.key');
    keys.forEach(key => {
      key.addEventListener('click', (e) => {
        const val = e.target.textContent;
        this.handleKeyInput(val);
      });
    });

    const resetBtn = this.shadowRoot.getElementById('reset-btn');
    resetBtn.addEventListener('click', () => this.resetGame());
  }

  handleKeyInput(key) {
    if (this.gameOver) return;

    const row = this.currentRow;
    let guess = this.guesses[row];

    if (key === 'Enter' || key === 'ENTER') {
      if (guess.length === 5) {
        this.submitGuess();
      } else {
        this.showMessage('Not enough letters');
      }
    } 
    else if (key === 'Backspace' || key === 'BACK') {
      if (guess.length > 0) {
        this.guesses[row] = guess.slice(0, -1);
        this.updateBoard();
      }
    } 
    else if (/^[a-zA-Z]$/.test(key) && guess.length < 5) {
      this.guesses[row] += key.toUpperCase();
      this.updateBoard();
    }
  }

  submitGuess() {
    const guess = this.guesses[this.currentRow];
    
    // Evaluate cells in current row
    const rowCells = this.shadowRoot.querySelectorAll(\`.row:nth-child(\${this.currentRow + 1}) .cell\`);
    
    let solCopy = this.solution;
    let statuses = Array(5).fill('absent');

    // First pass for corrects (greens)
    for (let i = 0; i < 5; i++) {
      if (guess[i] === this.solution[i]) {
        statuses[i] = 'correct';
        solCopy = solCopy.slice(0, i) + '_' + solCopy.slice(i + 1);
      }
    }

    // Second pass for presents (yellows)
    for (let i = 0; i < 5; i++) {
      if (statuses[i] === 'correct') continue;
      const idx = solCopy.indexOf(guess[i]);
      if (idx !== -1) {
        statuses[i] = 'present';
        solCopy = solCopy.slice(0, idx) + '_' + solCopy.slice(idx + 1);
      }
    }

    // Apply animation classes
    rowCells.forEach((cell, idx) => {
      setTimeout(() => {
        cell.classList.add(statuses[idx]);
        cell.classList.add('flip');
        
        // Color keys in Virtual Keyboard
        const keyEl = this.shadowRoot.getElementById(\`key-\${guess[idx]}\`);
        if (keyEl) {
          if (statuses[idx] === 'correct') {
            keyEl.className = 'key correct';
          } else if (statuses[idx] === 'present' && !keyEl.classList.contains('correct')) {
            keyEl.className = 'key present';
          } else if (statuses[idx] === 'absent' && !keyEl.classList.contains('correct') && !keyEl.classList.contains('present')) {
            keyEl.className = 'key absent';
          }
        }
      }, idx * 250);
    });

    setTimeout(() => {
      if (guess === this.solution) {
        this.showMessage('Genius! You Won!');
        this.gameOver = true;
        this.shadowRoot.getElementById('reset-btn').style.display = 'block';
      } else if (this.currentRow === 5) {
        this.showMessage(\`Game Over! Word: \${this.solution}\`);
        this.gameOver = true;
        this.shadowRoot.getElementById('reset-btn').style.display = 'block';
      } else {
        this.currentRow++;
      }
    }, 1500);
  }

  updateBoard() {
    const row = this.currentRow;
    const guess = this.guesses[row];
    const rowCells = this.shadowRoot.querySelectorAll(\`.row:nth-child(\${row + 1}) .cell\`);
    
    rowCells.forEach((cell, idx) => {
      if (guess[idx]) {
        cell.textContent = guess[idx];
        cell.classList.add('pop');
      } else {
        cell.textContent = '';
        cell.classList.remove('pop');
      }
    });
  }

  showMessage(msg) {
    const msgBox = this.shadowRoot.getElementById('message-box');
    msgBox.textContent = msg;
    msgBox.style.opacity = 1;
    setTimeout(() => {
      msgBox.style.opacity = 0;
    }, 2500);
  }

  resetGame() {
    const words = ['CODEY', 'STACK', 'PROMP', 'BUILD', 'SHELL', 'ROBOT', 'VAPOR', 'RETRO'];
    this.solution = words[Math.floor(Math.random() * words.length)];
    this.guesses = Array(6).fill('');
    this.currentRow = 0;
    this.gameOver = false;
    
    // Clear Board
    const cells = this.shadowRoot.querySelectorAll('.cell');
    cells.forEach(cell => {
      cell.textContent = '';
      cell.className = 'cell';
    });

    // Clear Keyboard
    const keys = this.shadowRoot.querySelectorAll('.key');
    keys.forEach(k => {
      k.className = 'key';
    });

    this.shadowRoot.getElementById('reset-btn').style.display = 'none';
  }

  render() {
    this.shadowRoot.innerHTML = \`
      <style>
        .game-wrapper {
          display: flex;
          flex-direction: column;
          align-items: center;
          width: 100%;
        }
        .header {
          font-size: 24px;
          font-weight: 800;
          letter-spacing: 3px;
          color: #FFFFFF;
          margin-bottom: 12px;
          text-align: center;
          border-bottom: 1px solid #1A1A1B;
          width: 100%;
          padding-bottom: 10px;
        }
        .grid {
          display: grid;
          grid-template-rows: repeat(6, 1fr);
          gap: 5px;
          margin-bottom: 24px;
        }
        .row {
          display: grid;
          grid-template-columns: repeat(5, 1fr);
          gap: 5px;
          width: 250px;
        }
        .cell {
          aspect-ratio: 1;
          border: 2px solid #3A3A3C;
          display: flex;
          justify-content: center;
          align-items: center;
          font-size: 20px;
          font-weight: 700;
          color: #FFFFFF;
          text-transform: uppercase;
          transition: all 0.25s ease;
        }
        .cell.pop {
          border-color: #565758;
          transform: scale(1.05);
        }
        .cell.correct {
          background: #6AAA64;
          border-color: #6AAA64;
        }
        .cell.present {
          background: #C9B458;
          border-color: #C9B458;
        }
        .cell.absent {
          background: #3A3A3C;
          border-color: #3A3A3C;
        }
        .cell.flip {
          transform: rotateX(180deg);
        }
        .keyboard {
          display: flex;
          flex-direction: column;
          gap: 6px;
          width: 100%;
          max-width: 380px;
        }
        .kb-row {
          display: flex;
          justify-content: center;
          gap: 4px;
        }
        .key {
          background: #818384;
          color: #FFFFFF;
          font-size: 11px;
          font-weight: 700;
          padding: 14px 0;
          flex: 1;
          text-align: center;
          border-radius: 4px;
          cursor: pointer;
          user-select: none;
        }
        .key.correct {
          background: #6AAA64;
        }
        .key.present {
          background: #C9B458;
        }
        .key.absent {
          background: #3A3A3C;
        }
        .key:active {
          opacity: 0.8;
        }
        .key#key-ENTER, .key#key-BACK {
          flex: 1.5;
          font-size: 9px;
        }
        #message-box {
          background: #111;
          color: #FFF;
          padding: 8px 16px;
          border-radius: 4px;
          font-weight: 700;
          font-size: 13px;
          opacity: 0;
          transition: opacity 0.3s ease;
          position: absolute;
          top: 60px;
          z-index: 100;
        }
        #reset-btn {
          margin-top: 16px;
          background: #6AAA64;
          color: #FFF;
          border: none;
          font-weight: 700;
          font-size: 13px;
          padding: 8px 20px;
          border-radius: 6px;
          cursor: pointer;
          display: none;
        }
      </style>
      <div class="game-wrapper">
        <h1 class="header">WORDLE</h1>
        <div id="message-box"></div>
        <div class="grid">
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
          <div class="row"><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div><div class="cell"></div></div>
        </div>
        
        <div class="keyboard">
          <div class="kb-row">
            <div class="key" id="key-Q">Q</div><div class="key" id="key-W">W</div><div class="key" id="key-E">E</div><div class="key" id="key-R">R</div><div class="key" id="key-T">T</div>
            <div class="key" id="key-Y">Y</div><div class="key" id="key-U">U</div><div class="key" id="key-I">I</div><div class="key" id="key-O">O</div><div class="key" id="key-P">P</div>
          </div>
          <div class="kb-row">
            <div class="key" id="key-A">A</div><div class="key" id="key-S">S</div><div class="key" id="key-D">D</div><div class="key" id="key-F">F</div><div class="key" id="key-G">G</div>
            <div class="key" id="key-H">H</div><div class="key" id="key-J">J</div><div class="key" id="key-K">K</div><div class="key" id="key-L">L</div>
          </div>
          <div class="kb-row">
            <div class="key" id="key-ENTER">ENTER</div>
            <div class="key" id="key-Z">Z</div><div class="key" id="key-X">X</div><div class="key" id="key-C">C</div><div class="key" id="key-V">V</div>
            <div class="key" id="key-B">B</div><div class="key" id="key-N">N</div><div class="key" id="key-M">M</div>
            <div class="key" id="key-BACK">BACK</div>
          </div>
        </div>
        
        <button id="reset-btn">PLAY AGAIN</button>
      </div>
    \`;
  }
}
customElements.define('wordle-game', WordleGame);
`
    }
  }
};
