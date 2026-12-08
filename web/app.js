(() => {
  'use strict';

  // ==================== 1. 常數與預設資料 ====================
  const EQ_FREQS = [
    { hz: 70, label: '70' },
    { hz: 180, label: '180' },
    { hz: 320, label: '320' },
    { hz: 600, label: '600' },
    { hz: 1000, label: '1K' },
    { hz: 3000, label: '3K' },
    { hz: 6000, label: '6K' },
    { hz: 12000, label: '12K' },
    { hz: 14000, label: '14K' },
    { hz: 16000, label: '16K' }
  ];

  const EQ_PRESETS = {
    flat:       { preamp: 0,   bands: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0] },
    rock:       { preamp: 0,   bands: [4.5, 3, -2.5, -4, -1.5, 2.5, 5, 6.5, 6.5, 6.5] },
    pop:        { preamp: 0,   bands: [-1.5, 2.5, 4, 4.5, 3, -0.5, -1.5, -1.5, -1, -1] },
    classic:    { preamp: 0,   bands: [0, 0, 0, 0, 0, 0, -4, -4, -4, -5.5] },
    bass:       { preamp: -1,  bands: [6, 6, 5.5, 3.5, 1, -2, -4.5, -5.5, -6, -6] },
    treble:     { preamp: -1,  bands: [-5.5, -5.5, -5.5, -2, 1.5, 6, 8.5, 9, 9, 9.5] },
    electronic: { preamp: 0,   bands: [4.5, 3.5, 0, -3, -2.5, 0, 4.5, 5.5, 5.5, 5] },
    vocal:      { preamp: 0,   bands: [-2, -3, -2, 1.5, 4.5, 5, 3.5, 1, -1, -2] },
    reset:      { preamp: 0,   bands: [0, 0, 0, 0, 0, 0, 0, 0, 0, 0] }
  };

  const AUDIO_EXT_RE = /\.(mp3|wav|ogg|flac|m4a|aac|opus|webm)$/i;

  const I18N = {
    en: {
      langBtn: '中文化',
      miniLang: '中',
      titleMain: 'WINAMP',
      titleEq: 'WINAMP EQUALIZER',
      titlePl: 'WINAMP PLAYLIST',
      mono: 'mono',
      stereo: 'stereo',
      eq: 'EQ',
      pl: 'PL',
      shuffle: 'SHUFFLE',
      on: 'ON',
      auto: 'AUTO',
      presets: 'PRESETS',
      preamp: 'PREAMP',
      add: 'ADD',
      rem: 'REM',
      sel: 'SEL',
      misc: 'MISC',
      listOpts: 'LIST<br>OPTS',
      swFlash: '*** 已切換為經典英文介面 (Classic EN) ***'
    },
    zh: {
      langBtn: 'English',
      miniLang: 'EN',
      titleMain: '經典音樂播放器',
      titleEq: '等化器',
      titlePl: '播放清單',
      mono: '單聲道',
      stereo: '立體聲',
      eq: '等化',
      pl: '清單',
      shuffle: '隨機播放',
      on: '開啟',
      auto: '自動',
      presets: '預設組',
      preamp: '前級',
      add: '加入',
      rem: '移除',
      sel: '選取',
      misc: '雜項',
      listOpts: '清單<br>選項',
      swFlash: '*** 已切換為繁體中文介面 ***'
    }
  };

  // ==================== 2. DOM 參照 ====================
  const el = {
    dropZone: document.getElementById('drop-zone'),
    dropOverlay: document.getElementById('drop-overlay'),
    wrapper: document.getElementById('winamp-wrapper'),
    stack: document.getElementById('winamp-stack'),
    winMain: document.getElementById('win-main'),
    winEq: document.getElementById('win-eq'),
    winPl: document.getElementById('win-pl'),

    quickAddFiles: document.getElementById('quick-add-files'),
    quickAddFolder: document.getElementById('quick-add-folder'),
    btnLangToggle: document.getElementById('btn-lang-toggle'),
    btnMiniLang: document.getElementById('btn-mini-lang'),
    titleMain: document.getElementById('title-main'),
    titleEq: document.getElementById('title-eq'),
    titlePl: document.getElementById('title-pl'),
    lblBtnEq: document.getElementById('lbl-btn-eq'),
    lblBtnPl: document.getElementById('lbl-btn-pl'),
    lblBtnShuffle: document.getElementById('lbl-btn-shuffle'),
    lblEqOn: document.getElementById('lbl-eq-on'),
    lblEqAuto: document.getElementById('lbl-eq-auto'),
    lblPreamp: document.getElementById('lbl-preamp'),
    presetsTrigger: document.getElementById('presets-trigger'),
    addTrigger: document.getElementById('add-trigger'),
    remTrigger: document.getElementById('rem-trigger'),
    selTrigger: document.getElementById('sel-trigger'),
    miscTrigger: document.getElementById('misc-trigger'),
    optsTrigger: document.getElementById('opts-trigger'),
    scaleBtns: [...document.querySelectorAll('.scale-btn')],

    btnShadeMain: document.getElementById('btn-shade-main'),
    btnDemoPlay: document.getElementById('btn-demo-play'),
    statusIndicator: document.getElementById('status-indicator'),
    statusGlyph: document.getElementById('status-glyph'),
    timeDisplay: document.getElementById('time-display'),
    visualizerCanvas: document.getElementById('visualizer-canvas'),
    marqueeBox: document.getElementById('marquee-box'),
    marqueeText: document.getElementById('marquee-text'),

    specKbps: document.getElementById('spec-kbps'),
    specKhz: document.getElementById('spec-khz'),
    badgeMono: document.getElementById('badge-mono'),
    badgeStereo: document.getElementById('badge-stereo'),

    volumeSlider: document.getElementById('volume-slider'),
    balanceSlider: document.getElementById('balance-slider'),
    btnToggleEq: document.getElementById('btn-toggle-eq'),
    btnTogglePl: document.getElementById('btn-toggle-pl'),
    seekSlider: document.getElementById('seek-slider'),

    btnPrev: document.getElementById('btn-prev'),
    btnPlay: document.getElementById('btn-play'),
    btnPause: document.getElementById('btn-pause'),
    btnStop: document.getElementById('btn-stop'),
    btnNext: document.getElementById('btn-next'),
    btnEject: document.getElementById('btn-eject'),
    btnShuffle: document.getElementById('btn-shuffle'),
    btnRepeat: document.getElementById('btn-repeat'),

    btnCloseEq: document.getElementById('btn-close-eq'),
    btnClosePl: document.getElementById('btn-close-pl'),
    btnEqOn: document.getElementById('btn-eq-on'),
    btnEqAuto: document.getElementById('btn-eq-auto'),
    eqGraphCanvas: document.getElementById('eq-graph-canvas'),
    eqPreamp: document.getElementById('eq-preamp'),
    eqBandsContainer: document.getElementById('eq-bands-container'),

    playlistEl: document.getElementById('playlist-el'),
    plTotalTime: document.getElementById('pl-total-time'),
    plMiniTime: document.getElementById('pl-mini-time'),

    fileInput: document.getElementById('file-input'),
    folderInput: document.getElementById('folder-input'),
    audioEl: document.getElementById('audio-el')
  };

  // ==================== 3. 應用狀態 ====================
  const state = {
    lang: 'en',
    scale: 1.45,
    playlist: [],          // { id, title, url, duration, bitrate, sampleRate, isDemo, isObjectUrl, selected }
    currentIndex: -1,
    isPlaying: false,
    isPaused: false,
    isSeeking: false,
    showRemaining: false,
    shuffle: false,
    repeat: true,
    eqEnabled: true,
    eqAuto: false,
    preampDb: 0,
    bandGains: new Array(10).fill(0),
    vizMode: 'spectrum',   // 'spectrum' | 'oscilloscope'
    demoBlobUrl: null,
    marqueeOffset: 0,
    marqueeTextBase: '',
    statusFlashUntil: 0,
    nextId: 1
  };

  // Web Audio 節點
  let audioCtx = null;
  let sourceNode = null;
  let preampNode = null;
  let eqFilters = [];
  let pannerNode = null;
  let volumeNode = null;
  let analyserNode = null;

  // 頻譜峰值資料
  const NUM_BARS = 19;
  const peaks = new Float32Array(NUM_BARS);
  const peakHold = new Float32Array(NUM_BARS);
  const smoothedBars = new Float32Array(NUM_BARS);

  // ==================== 4. 工具函式 ====================
  function formatTime(sec) {
    if (!Number.isFinite(sec) || sec < 0) return '0:00';
    const s = Math.floor(sec);
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${m}:${String(r).padStart(2, '0')}`;
  }

  function formatLcdTime(sec, negative = false) {
    if (!Number.isFinite(sec) || sec < 0) sec = 0;
    const s = Math.floor(sec);
    const m = Math.floor(s / 60);
    const r = s % 60;
    const prefix = negative ? '-' : '';
    return `${prefix}${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`;
  }

  function stripExtension(filename) {
    return filename.replace(/\.[^/.]+$/, '');
  }

  function flashMarquee(msg, durationMs = 1500) {
    state.statusFlashUntil = performance.now() + durationMs;
    el.marqueeText.textContent = msg;
    el.marqueeText.style.transform = 'translateX(0px)';
  }

  // ==================== 5. 內建復古合成示範音軌（免外部檔案即可試聽） ====================
  function createDemoSynthWavUrl() {
    if (state.demoBlobUrl) return state.demoBlobUrl;

    const sampleRate = 22050;
    const durationSec = 16;
    const totalSamples = sampleRate * durationSec;
    const buffer = new ArrayBuffer(44 + totalSamples * 2);
    const view = new DataView(buffer);

    const writeStr = (offset, str) => {
      for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i));
    };
    writeStr(0, 'RIFF');
    view.setUint32(4, 36 + totalSamples * 2, true);
    writeStr(8, 'WAVE');
    writeStr(12, 'fmt ');
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);          // PCM
    view.setUint16(22, 1, true);          // mono->stereo handled by web audio
    view.setUint32(24, sampleRate, true);
    view.setUint32(28, sampleRate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeStr(36, 'data');
    view.setUint32(40, totalSamples * 2, true);

    // 80s Synthwave 旋律 + 貝斯 + 節拍
    const bassNotes = [110.0, 110.0, 87.31, 98.0]; // A2, A2, F2, G2
    const arpNotes = [
      220, 261.63, 329.63, 440, 329.63, 261.63, 220, 329.63,
      220, 261.63, 329.63, 523.25, 440, 329.63, 261.63, 329.63,
      174.61, 220, 261.63, 349.23, 261.63, 220, 174.61, 261.63,
      196.0, 246.94, 293.66, 392.0, 293.66, 246.94, 196.0, 293.66
    ];

    const bpm = 120;
    const beatSec = 60 / bpm;
    const stepSec = beatSec / 2; // 8th notes

    let offset = 44;
    for (let i = 0; i < totalSamples; i++) {
      const t = i / sampleRate;
      const barIdx = Math.floor(t / (beatSec * 4)) % bassNotes.length;
      const stepIdx = Math.floor(t / stepSec) % arpNotes.length;
      const stepLocal = t % stepSec;
      const beatLocal = t % beatSec;

      // Kick drum
      const kickEnv = Math.exp(-beatLocal * 22);
      const kickFreq = 52 + 120 * Math.exp(-beatLocal * 38);
      const kick = Math.sin(2 * Math.PI * kickFreq * beatLocal) * kickEnv * 0.42;

      // Saw-like Bass
      const bf = bassNotes[barIdx];
      const bassPhase = (t * bf) % 1;
      const bass = ((bassPhase * 2 - 1) * 0.55 + Math.sin(2 * Math.PI * bf * t) * 0.45)
        * (0.28 * Math.exp(-stepLocal * 4.5) + 0.08);

      // Lead Arp
      const af = arpNotes[stepIdx];
      const arpEnv = Math.exp(-stepLocal * 7.5);
      const arp = (Math.sin(2 * Math.PI * af * t) * 0.65
        + Math.sin(2 * Math.PI * af * 2 * t) * 0.25
        + Math.sin(2 * Math.PI * af * 3 * t) * 0.1) * arpEnv * 0.28;

      // Hi-hat on offbeats
      const hatLocal = (t + stepSec * 0.5) % stepSec;
      const hatEnv = Math.exp(-hatLocal * 65);
      const noise = (Math.sin(i * 12.9898) * 43758.5453) % 1;
      const hat = noise * hatEnv * 0.09;

      // 淡入淡出避免首尾爆音
      let fade = 1;
      if (t < 0.08) fade = t / 0.08;
      else if (t > durationSec - 0.15) fade = Math.max(0, (durationSec - t) / 0.15);

      const mixed = Math.max(-0.95, Math.min(0.95, (kick + bass + arp + hat) * fade));
      view.setInt16(offset, Math.round(mixed * 32767), true);
      offset += 2;
    }

    const blob = new Blob([buffer], { type: 'audio/wav' });
    state.demoBlobUrl = URL.createObjectURL(blob);
    return state.demoBlobUrl;
  }

  function loadDefaultDemoPlaylist() {
    clearObjectUrls();
    const demoUrl = createDemoSynthWavUrl();
    const demoTracks = [
      { title: 'Winamp Classic - Synthwave Demo (內建試聽)', duration: 16, bitrate: 192, sampleRate: 44 },
      { title: 'Retro EQ Test - 拖曳本機 MP3 可直接取代', duration: 16, bitrate: 128, sampleRate: 48 },
      { title: 'Crusher-P - Echo (Demo Synth)', duration: 16, bitrate: 128, sampleRate: 48 },
      { title: 'M83 - Midnight City (Demo Synth)', duration: 16, bitrate: 320, sampleRate: 44 }
    ];

    state.playlist = demoTracks.map((t) => ({
      id: state.nextId++,
      title: t.title,
      url: demoUrl,
      duration: t.duration,
      bitrate: t.bitrate,
      sampleRate: t.sampleRate,
      isDemo: true,
      isObjectUrl: false,
      selected: false
    }));
    state.currentIndex = 0;
    renderPlaylist();
    updateTrackInfoUi();
  }

  function clearObjectUrls() {
    for (const item of state.playlist) {
      if (item.isObjectUrl && item.url) {
        URL.revokeObjectURL(item.url);
      }
    }
  }

  // ==================== 6. Web Audio 管線（真 10 段 EQ + Balance + 頻譜） ====================
  function ensureAudioGraph() {
    if (audioCtx) {
      if (audioCtx.state === 'suspended') {
        audioCtx.resume().catch(() => {});
      }
      return;
    }

    const AudioContextCtor = window.AudioContext || window.webkitAudioContext;
    if (!AudioContextCtor) return;

    audioCtx = new AudioContextCtor();
    sourceNode = audioCtx.createMediaElementSource(el.audioEl);

    preampNode = audioCtx.createGain();
    eqFilters = EQ_FREQS.map(({ hz }) => {
      const f = audioCtx.createBiquadFilter();
      f.type = 'peaking';
      f.frequency.value = hz;
      f.Q.value = 1.4;
      f.gain.value = 0;
      return f;
    });

    pannerNode = audioCtx.createStereoPanner ? audioCtx.createStereoPanner() : null;
    volumeNode = audioCtx.createGain();
    analyserNode = audioCtx.createAnalyser();
    analyserNode.fftSize = 512;
    analyserNode.smoothingTimeConstant = 0.72;

    let node = sourceNode;
    node.connect(preampNode);
    node = preampNode;
    for (const filter of eqFilters) {
      node.connect(filter);
      node = filter;
    }
    if (pannerNode) {
      node.connect(pannerNode);
      node = pannerNode;
    }
    node.connect(volumeNode);
    volumeNode.connect(analyserNode);
    analyserNode.connect(audioCtx.destination);

    applyAudioParams();
  }

  function dbToGain(db) {
    return Math.pow(10, db / 20);
  }

  function applyAudioParams() {
    const vol = Number(el.volumeSlider.value) / 100;
    if (volumeNode) {
      volumeNode.gain.value = vol;
      el.audioEl.volume = 1;
    } else {
      el.audioEl.volume = vol;
    }

    if (pannerNode) {
      pannerNode.pan.value = Number(el.balanceSlider.value) / 100;
    }

    if (preampNode && eqFilters.length) {
      if (state.eqEnabled) {
        preampNode.gain.value = dbToGain(state.preampDb);
        eqFilters.forEach((f, idx) => {
          f.gain.value = state.bandGains[idx];
        });
      } else {
        preampNode.gain.value = 1;
        eqFilters.forEach((f) => {
          f.gain.value = 0;
        });
      }
    }
  }

  // ==================== 7. 播放控制 ====================
  function playTrack(index, autoplay = true) {
    if (state.playlist.length === 0) {
      flashMarquee('*** 請先拖曳或選擇本機 MP3 檔案 ***', 2200);
      return;
    }
    if (index < 0 || index >= state.playlist.length) {
      index = 0;
    }
    state.currentIndex = index;
    const track = state.playlist[index];

    ensureAudioGraph();
    if (track.url.startsWith('http://') || track.url.startsWith('https://')) {
      el.audioEl.crossOrigin = 'anonymous';
    } else {
      el.audioEl.removeAttribute('crossorigin');
    }

    el.audioEl.src = track.url;
    el.audioEl.load();

    updateTrackInfoUi();
    renderPlaylist();

    if (autoplay) {
      el.audioEl.play().then(() => {
        state.isPlaying = true;
        state.isPaused = false;
        updateTransportUi();
      }).catch((err) => {
        console.warn('無法自動播放：', err);
        flashMarquee('*** 點擊播放按鈕開始播放 ***', 2000);
      });
    }
  }

  function handlePlay() {
    if (state.playlist.length === 0) {
      el.fileInput.click();
      return;
    }
    ensureAudioGraph();
    if (state.isPaused && el.audioEl.src) {
      el.audioEl.play().then(() => {
        state.isPlaying = true;
        state.isPaused = false;
        updateTransportUi();
      }).catch(() => {});
      return;
    }
    const target = state.currentIndex >= 0 ? state.currentIndex : 0;
    playTrack(target, true);
  }

  function handlePause() {
    if (!el.audioEl.src) return;
    if (el.audioEl.paused) {
      ensureAudioGraph();
      el.audioEl.play().then(() => {
        state.isPlaying = true;
        state.isPaused = false;
        updateTransportUi();
      }).catch(() => {});
    } else {
      el.audioEl.pause();
      state.isPlaying = false;
      state.isPaused = true;
      updateTransportUi();
    }
  }

  function handleStop() {
    el.audioEl.pause();
    el.audioEl.currentTime = 0;
    state.isPlaying = false;
    state.isPaused = false;
    el.seekSlider.value = 0;
    updateTimeDisplays(0, el.audioEl.duration || 0);
    updateTransportUi();
  }

  function handleNext() {
    if (state.playlist.length === 0) return;
    let nextIdx;
    if (state.shuffle && state.playlist.length > 1) {
      do {
        nextIdx = Math.floor(Math.random() * state.playlist.length);
      } while (nextIdx === state.currentIndex);
    } else {
      nextIdx = state.currentIndex + 1;
      if (nextIdx >= state.playlist.length) {
        if (state.repeat) nextIdx = 0;
        else {
          handleStop();
          return;
        }
      }
    }
    playTrack(nextIdx, true);
  }

  function handlePrev() {
    if (state.playlist.length === 0) return;
    if (el.audioEl.currentTime > 3) {
      el.audioEl.currentTime = 0;
      return;
    }
    let prevIdx = state.currentIndex - 1;
    if (prevIdx < 0) prevIdx = state.repeat ? state.playlist.length - 1 : 0;
    playTrack(prevIdx, true);
  }

  function updateTransportUi() {
    el.btnPlay.classList.toggle('is-active', state.isPlaying);
    el.btnPause.classList.toggle('is-active', state.isPaused);

    el.statusIndicator.classList.remove('is-playing', 'is-paused', 'is-stopped');
    if (state.isPlaying) {
      el.statusIndicator.classList.add('is-playing');
      el.statusGlyph.textContent = '▶';
    } else if (state.isPaused) {
      el.statusIndicator.classList.add('is-paused');
      el.statusGlyph.textContent = '❚❚';
    } else {
      el.statusIndicator.classList.add('is-stopped');
      el.statusGlyph.textContent = '■';
    }
  }

  function updateTrackInfoUi() {
    const track = state.playlist[state.currentIndex];
    if (!track) {
      state.marqueeTextBase = 'Winamp Classic Web *** 拖曳 MP3 或按開啟鈕播放 ***';
      el.specKbps.textContent = '---';
      el.specKhz.textContent = '--';
    } else {
      const durText = track.duration > 0 ? ` (${formatTime(track.duration)})` : '';
      state.marqueeTextBase = `${state.currentIndex + 1}. ${track.title}${durText}`;
      el.specKbps.textContent = track.bitrate ? String(track.bitrate) : '128';
      const sr = track.sampleRate || (audioCtx ? Math.round(audioCtx.sampleRate / 1000) : 44);
      el.specKhz.textContent = String(sr);
    }
    state.marqueeOffset = 0;
    if (performance.now() >= state.statusFlashUntil) {
      el.marqueeText.textContent = state.marqueeTextBase;
    }
    updateTotalTimeDisplay();
  }

  function updateTimeDisplays(current, duration) {
    if (state.showRemaining && Number.isFinite(duration) && duration > 0) {
      const rem = Math.max(0, duration - current);
      el.timeDisplay.textContent = formatLcdTime(rem, true);
      el.plMiniTime.textContent = formatLcdTime(rem, true);
    } else {
      el.timeDisplay.textContent = formatLcdTime(current, false);
      el.plMiniTime.textContent = formatLcdTime(current, false);
    }
  }

  function updateTotalTimeDisplay() {
    const currentTrack = state.playlist[state.currentIndex];
    const currentDur = currentTrack && Number.isFinite(currentTrack.duration) ? currentTrack.duration : 0;
    const totalDur = state.playlist.reduce((acc, t) => acc + (Number.isFinite(t.duration) ? t.duration : 0), 0);
    el.plTotalTime.textContent = `${formatTime(currentDur)}/${formatTime(totalDur)}`;
  }

  // ==================== 8. 本機檔案與資料夾匯入 ====================
  async function addLocalFiles(fileList, replaceDemoIfFirst = true) {
    const audioFiles = [...fileList]
      .filter((f) => AUDIO_EXT_RE.test(f.name) || (f.type && f.type.startsWith('audio/')))
      .sort((a, b) => a.name.localeCompare(b.name, 'zh-Hant', { numeric: true }));

    if (audioFiles.length === 0) {
      flashMarquee('*** 未偵測到支援的音訊檔 (MP3/WAV/OGG/FLAC/M4A) ***', 2400);
      return;
    }

    const onlyDemoPresent = replaceDemoIfFirst
      && state.playlist.length > 0
      && state.playlist.every((t) => t.isDemo);

    if (onlyDemoPresent) {
      handleStop();
      state.playlist = [];
      state.currentIndex = -1;
    }

    const startIdx = state.playlist.length;

    for (const file of audioFiles) {
      const url = URL.createObjectURL(file);
      const track = {
        id: state.nextId++,
        title: stripExtension(file.name),
        url,
        fileSize: file.size,
        duration: 0,
        bitrate: 128,
        sampleRate: audioCtx ? Math.round(audioCtx.sampleRate / 1000) : 44,
        isDemo: false,
        isObjectUrl: true,
        selected: false
      };
      state.playlist.push(track);
      probeTrackDuration(track);
    }

    renderPlaylist();
    updateTotalTimeDisplay();
    flashMarquee(`*** 已加入 ${audioFiles.length} 首本機音軌 ***`, 1800);

    if (onlyDemoPresent || state.currentIndex < 0) {
      playTrack(startIdx, true);
    }
  }

  function probeTrackDuration(track) {
    const probe = new Audio();
    probe.preload = 'metadata';
    probe.src = track.url;
    probe.addEventListener('loadedmetadata', () => {
      if (Number.isFinite(probe.duration) && probe.duration > 0) {
        track.duration = probe.duration;
        if (track.fileSize) {
          const estKbps = Math.round((track.fileSize * 8) / probe.duration / 1000);
          // 吸附到常見位元率或保留合理值
          if (estKbps >= 32 && estKbps <= 1500) {
            track.bitrate = estKbps;
          }
        }
        renderPlaylist();
        updateTotalTimeDisplay();
        if (state.playlist[state.currentIndex] === track) {
          updateTrackInfoUi();
        }
      }
      probe.src = '';
    }, { once: true });
  }

  // 遞迴讀取拖曳的資料夾
  async function extractDroppedFiles(dataTransfer) {
    const files = [];
    const items = [...(dataTransfer.items || [])];

    const readEntry = (entry) => new Promise((resolve) => {
      if (!entry) return resolve();
      if (entry.isFile) {
        entry.file((file) => {
          files.push(file);
          resolve();
        }, () => resolve());
      } else if (entry.isDirectory) {
        const reader = entry.createReader();
        const readAll = () => {
          reader.readEntries(async (entries) => {
            if (!entries.length) return resolve();
            for (const sub of entries) {
              await readEntry(sub);
            }
            readAll();
          }, () => resolve());
        };
        readAll();
      } else {
        resolve();
      }
    });

    if (items.length && typeof items[0].webkitGetAsEntry === 'function') {
      for (const item of items) {
        const entry = item.webkitGetAsEntry();
        if (entry) await readEntry(entry);
      }
      return files;
    }
    return [...(dataTransfer.files || [])];
  }

  async function loadServerPlaylist() {
    try {
      const resp = await fetch('music/playlist.json', { cache: 'no-store' });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      const data = await resp.json();
      const tracks = Array.isArray(data) ? data : (data.tracks || []);
      if (!tracks.length) {
        flashMarquee('*** music/playlist.json 目前沒有曲目 ***', 2400);
        return;
      }

      handleStop();
      clearObjectUrls();
      state.playlist = tracks.map((t) => ({
        id: state.nextId++,
        title: t.title || stripExtension(String(t.url || 'Unknown')),
        url: t.url,
        duration: Number(t.duration) || 0,
        bitrate: Number(t.bitrate) || 128,
        sampleRate: Number(t.sampleRate) || 44,
        isDemo: false,
        isObjectUrl: false,
        selected: false
      }));

      state.playlist.forEach((tr) => {
        if (!tr.duration) probeTrackDuration(tr);
      });

      state.currentIndex = 0;
      renderPlaylist();
      updateTrackInfoUi();
      flashMarquee(`*** 已從 IIS 載入 ${state.playlist.length} 首曲目 ***`, 2000);
    } catch (err) {
      flashMarquee('*** 找不到伺服器歌單（或為 file:// 本機開啟） ***', 2600);
    }
  }

  // ==================== 9. 播放清單繪製與操作 ====================
  function renderPlaylist() {
    el.playlistEl.innerHTML = '';

    if (state.playlist.length === 0) {
      const empty = document.createElement('li');
      empty.className = 'wa-pl-empty';
      empty.innerHTML = '<span>播放清單為空</span><span>拖曳 MP3 到此處，或點擊 ADD 加入</span>';
      el.playlistEl.appendChild(empty);
      updateTotalTimeDisplay();
      return;
    }

    const frag = document.createDocumentFragment();
    state.playlist.forEach((track, idx) => {
      const li = document.createElement('li');
      li.className = 'wa-pl-item';
      li.setAttribute('role', 'option');
      li.setAttribute('aria-selected', String(track.selected));
      if (track.selected) li.classList.add('is-selected');
      if (idx === state.currentIndex) li.classList.add('is-current');
      li.dataset.index = String(idx);

      const titleSpan = document.createElement('span');
      titleSpan.className = 'wa-pl-item-title';
      titleSpan.textContent = `${idx + 1}. ${track.title}`;

      const durSpan = document.createElement('span');
      durSpan.className = 'wa-pl-item-dur';
      durSpan.textContent = track.duration > 0 ? formatTime(track.duration) : '--:--';

      li.append(titleSpan, durSpan);

      li.addEventListener('click', (evt) => {
        if (!evt.ctrlKey && !evt.metaKey) {
          state.playlist.forEach((t) => { t.selected = false; });
        }
        track.selected = !track.selected;
        renderPlaylist();
      });

      li.addEventListener('dblclick', () => {
        playTrack(idx, true);
      });

      frag.appendChild(li);
    });

    el.playlistEl.appendChild(frag);
    updateTotalTimeDisplay();
  }

  function exportM3u() {
    if (!state.playlist.length) return;
    const lines = ['#EXTM3U'];
    for (const t of state.playlist) {
      lines.push(`#EXTINF:${Math.round(t.duration || 0)},${t.title}`);
      lines.push(t.isObjectUrl ? `${t.title}.mp3` : t.url);
    }
    const blob = new Blob([lines.join('\r\n')], { type: 'audio/x-mpegurl;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'winamp_playlist.m3u';
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // ==================== 10. 等化器 UI 與頻率曲線 ====================
  const bandSliders = [];

  function buildEqSliders() {
    el.eqBandsContainer.innerHTML = '';
    EQ_FREQS.forEach((band, idx) => {
      const col = document.createElement('div');
      col.className = 'wa-eq-col';

      const shell = document.createElement('div');
      shell.className = 'wa-vslider-shell';

      const meter = document.createElement('div');
      meter.className = 'wa-vslider-meter';

      const input = document.createElement('input');
      input.type = 'range';
      input.className = 'wa-vslider';
      input.min = '-12';
      input.max = '12';
      input.step = '0.5';
      input.value = '0';
      input.setAttribute('aria-label', `${band.label} Hz 等化器增益`);

      input.addEventListener('input', () => {
        state.bandGains[idx] = Number(input.value);
        applyAudioParams();
        drawEqGraph();
        const sign = state.bandGains[idx] > 0 ? '+' : '';
        flashMarquee(`EQ ${band.label} Hz: ${sign}${state.bandGains[idx].toFixed(1)} dB`, 1100);
      });

      shell.append(meter, input);

      const label = document.createElement('span');
      label.className = 'wa-eq-label';
      label.textContent = band.label;

      col.append(shell, label);
      el.eqBandsContainer.appendChild(col);
      bandSliders.push(input);
    });
  }

  function applyEqPreset(name) {
    const preset = EQ_PRESETS[name];
    if (!preset) return;
    state.preampDb = preset.preamp;
    el.eqPreamp.value = String(preset.preamp);
    preset.bands.forEach((val, idx) => {
      state.bandGains[idx] = val;
      if (bandSliders[idx]) bandSliders[idx].value = String(val);
    });
    applyAudioParams();
    drawEqGraph();
    flashMarquee(`EQ Preset: ${name.toUpperCase()}`, 1400);
  }

  function drawEqGraph() {
    const canvas = el.eqGraphCanvas;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;

    ctx.fillStyle = '#0d101b';
    ctx.fillRect(0, 0, w, h);

    // 垂直網格線
    ctx.strokeStyle = '#252b44';
    ctx.lineWidth = 1;
    for (let i = 1; i < 10; i++) {
      const x = Math.round((w / 10) * i) + 0.5;
      ctx.beginPath();
      ctx.moveTo(x, 0);
      ctx.lineTo(x, h);
      ctx.stroke();
    }

    // 中線 0 dB
    const midY = Math.round(h / 2) + 0.5;
    ctx.strokeStyle = '#363f62';
    ctx.beginPath();
    ctx.moveTo(0, midY);
    ctx.lineTo(w, midY);
    ctx.stroke();

    // 畫曲線
    const padX = 8;
    const stepX = (w - padX * 2) / (EQ_FREQS.length - 1);
    const pts = state.bandGains.map((db, idx) => {
      const effective = state.eqEnabled ? Math.max(-12, Math.min(12, db + state.preampDb * 0.5)) : 0;
      const y = h / 2 - (effective / 12) * (h * 0.42);
      return { x: padX + idx * stepX, y };
    });

    ctx.strokeStyle = state.eqEnabled ? '#f2d92c' : '#58607e';
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 0; i < pts.length - 1; i++) {
      const xc = (pts[i].x + pts[i + 1].x) / 2;
      const yc = (pts[i].y + pts[i + 1].y) / 2;
      ctx.quadraticCurveTo(pts[i].x, pts[i].y, xc, yc);
    }
    const last = pts[pts.length - 1];
    ctx.lineTo(last.x, last.y);
    ctx.stroke();
  }

  // ==================== 11. 60fps 經典頻譜分析儀 + 跑馬燈動畫 ====================
  const freqData = new Uint8Array(256);
  const timeData = new Uint8Array(256);

  function renderVisualizerFrame() {
    const canvas = el.visualizerCanvas;
    const ctx = canvas.getContext('2d');
    const w = canvas.width;
    const h = canvas.height;

    ctx.fillStyle = '#000000';
    ctx.fillRect(0, 0, w, h);

    // 細緻深色底格線
    ctx.fillStyle = '#0b1410';
    for (let y = 2; y < h; y += 4) {
      ctx.fillRect(0, y, w, 1);
    }

    if (state.vizMode === 'oscilloscope') {
      ctx.strokeStyle = '#20ff20';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      if (analyserNode && state.isPlaying) {
        analyserNode.getByteTimeDomainData(timeData);
        const slice = w / timeData.length;
        for (let i = 0; i < timeData.length; i++) {
          const v = timeData[i] / 128.0;
          const y = (v * h) / 2;
          if (i === 0) ctx.moveTo(0, y);
          else ctx.lineTo(i * slice, y);
        }
      } else {
        ctx.moveTo(0, h / 2);
        ctx.lineTo(w, h / 2);
      }
      ctx.stroke();
    } else {
      // 19 柱 Winamp 經典頻譜
      const barGap = 2;
      const barW = Math.floor((w - barGap * (NUM_BARS - 1)) / NUM_BARS);
      const startX = Math.floor((w - (barW * NUM_BARS + barGap * (NUM_BARS - 1))) / 2);

      if (analyserNode && state.isPlaying) {
        analyserNode.getByteFrequencyData(freqData);
      }

      const maxLevels = 12;
      const segH = 2;
      const segGap = 1;

      for (let i = 0; i < NUM_BARS; i++) {
        let target = 0;
        if (analyserNode && state.isPlaying) {
          // 對數頻帶取樣讓高音低音都活躍
          const binStart = Math.floor(Math.pow(i / NUM_BARS, 1.55) * 95) + 1;
          const binEnd = Math.max(binStart + 1, Math.floor(Math.pow((i + 1) / NUM_BARS, 1.55) * 95) + 2);
          let sum = 0;
          for (let b = binStart; b < binEnd && b < freqData.length; b++) {
            sum += freqData[b];
          }
          target = (sum / Math.max(1, binEnd - binStart)) / 255;
        }

        // 平滑上升與回落
        if (target > smoothedBars[i]) {
          smoothedBars[i] = smoothedBars[i] * 0.35 + target * 0.65;
        } else {
          smoothedBars[i] = Math.max(0, smoothedBars[i] - 0.045);
        }

        const level = Math.round(smoothedBars[i] * maxLevels);

        if (level >= peaks[i]) {
          peaks[i] = level;
          peakHold[i] = 16;
        } else if (peakHold[i] > 0) {
          peakHold[i] -= 1;
        } else if (peaks[i] > 0) {
          peaks[i] = Math.max(0, peaks[i] - 0.25);
        }

        const x = startX + i * (barW + barGap);

        for (let seg = 0; seg < level; seg++) {
          const y = h - (seg + 1) * (segH + segGap);
          const ratio = seg / (maxLevels - 1);
          if (ratio < 0.42) ctx.fillStyle = '#00e600';
          else if (ratio < 0.65) ctx.fillStyle = '#a4f000';
          else if (ratio < 0.82) ctx.fillStyle = '#ffd800';
          else if (ratio < 0.92) ctx.fillStyle = '#ff7800';
          else ctx.fillStyle = '#ff1c1c';
          ctx.fillRect(x, y, barW, segH);
        }

        // 峰值小白方塊
        const peakSeg = Math.floor(peaks[i]);
        if (peakSeg > 0) {
          const py = h - Math.min(maxLevels, peakSeg) * (segH + segGap);
          ctx.fillStyle = '#d4d8ec';
          ctx.fillRect(x, Math.max(0, py - 2), barW, 2);
        }
      }
    }

    // 跑馬燈捲動
    const now = performance.now();
    if (now >= state.statusFlashUntil) {
      if (el.marqueeText.textContent !== state.marqueeTextBase) {
        el.marqueeText.textContent = state.marqueeTextBase;
        state.marqueeOffset = 0;
      }
      const overflow = el.marqueeText.scrollWidth - el.marqueeBox.clientWidth + 12;
      if (overflow > 4) {
        state.marqueeOffset += 0.35;
        if (state.marqueeOffset > overflow + 48) {
          state.marqueeOffset = -24;
        }
        const tx = Math.max(0, Math.min(overflow, state.marqueeOffset));
        el.marqueeText.style.transform = `translateX(${-tx}px)`;
      } else {
        el.marqueeText.style.transform = 'translateX(0px)';
      }
    }

    requestAnimationFrame(renderVisualizerFrame);
  }

  // ==================== 12. 縮放比例與語言切換 ====================
  function applyLanguage(lang, announce = false) {
    state.lang = lang === 'zh' ? 'zh' : 'en';
    const t = I18N[state.lang];

    el.btnLangToggle.textContent = t.langBtn;
    el.btnMiniLang.textContent = t.miniLang;
    el.titleMain.textContent = t.titleMain;
    el.titleEq.textContent = t.titleEq;
    el.titlePl.textContent = t.titlePl;
    el.badgeMono.textContent = t.mono;
    el.badgeStereo.textContent = t.stereo;
    el.lblBtnEq.textContent = t.eq;
    el.lblBtnPl.textContent = t.pl;
    el.lblBtnShuffle.textContent = t.shuffle;
    el.lblEqOn.textContent = t.on;
    el.lblEqAuto.textContent = t.auto;
    el.presetsTrigger.textContent = t.presets;
    el.lblPreamp.textContent = t.preamp;
    el.addTrigger.textContent = t.add;
    el.remTrigger.textContent = t.rem;
    el.selTrigger.textContent = t.sel;
    el.miscTrigger.textContent = t.misc;
    el.optsTrigger.innerHTML = t.listOpts;

    try {
      localStorage.setItem('winamp_web_lang', state.lang);
    } catch (_) {}

    if (announce) {
      flashMarquee(t.swFlash, 1600);
    }
  }

  function toggleLanguage() {
    applyLanguage(state.lang === 'en' ? 'zh' : 'en', true);
  }

  function applyScale(scale) {
    state.scale = scale;
    document.documentElement.style.setProperty('--wa-scale', String(scale));
    el.scaleBtns.forEach((btn) => {
      btn.classList.toggle('is-active', Number(btn.dataset.scale) === scale);
    });
    syncWrapperSize();
  }

  function syncWrapperSize() {
    requestAnimationFrame(() => {
      const rect = el.stack.getBoundingClientRect();
      el.wrapper.style.width = `${Math.ceil(rect.width)}px`;
      el.wrapper.style.height = `${Math.ceil(rect.height)}px`;
    });
  }

  // ==================== 13. Popover Menu 與現代鍵盤相容層 ====================
  function setupMenus() {
    const supportsInvoker = 'commandForElement' in HTMLButtonElement.prototype;
    const supportsAnchor = CSS.supports('position-area: block-end');
    const triggers = [...document.querySelectorAll('[commandfor]')];

    triggers.forEach((trigger) => {
      const menuId = trigger.getAttribute('commandfor');
      const popover = document.getElementById(menuId);
      if (!popover) return;

      // 若瀏覽器尚未支援 Invoker Commands (commandfor)，自動降級手動切換 popover
      if (!supportsInvoker) {
        trigger.addEventListener('click', () => {
          if (typeof popover.togglePopover === 'function') {
            popover.togglePopover();
          } else {
            popover.classList.toggle(':popover-open');
          }
        });
      }

      popover.addEventListener('toggle', (evt) => {
        const isOpen = evt.newState === 'open';
        trigger.setAttribute('aria-expanded', String(isOpen));

        if (isOpen && !supportsAnchor) {
          const rect = trigger.getBoundingClientRect();
          const menuRect = popover.getBoundingClientRect();
          let left = rect.left;
          let top = rect.bottom + 4;
          if (left + menuRect.width > window.innerWidth - 8) {
            left = Math.max(8, window.innerWidth - menuRect.width - 8);
          }
          if (top + menuRect.height > window.innerHeight - 8) {
            top = Math.max(8, rect.top - menuRect.height - 4);
          }
          popover.style.left = `${left}px`;
          popover.style.top = `${top}px`;
        }
      });

      // 點選選單項目後自動關閉
      popover.addEventListener('click', (evt) => {
        const btn = evt.target.closest('button');
        if (!btn) return;
        const preset = btn.dataset.preset;
        const action = btn.dataset.action;

        if (preset) applyEqPreset(preset);
        if (action) handleMenuAction(action);

        if (typeof popover.hidePopover === 'function' && popover.matches(':popover-open')) {
          popover.hidePopover();
        }
      });
    });

    // Focusgroup fallback（Modern Web Guidance）
    if (!('focusGroup' in HTMLElement.prototype)) {
      document.querySelectorAll('[focusgroup~="menu"]').forEach((group) => {
        group.setAttribute('role', 'menu');
        group.querySelectorAll('button:not([role])').forEach((item) => {
          item.setAttribute('role', 'menuitem');
        });
        group.addEventListener('keydown', (event) => {
          if (!['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key)) return;
          const items = [...group.querySelectorAll('button')].filter(
            (item) => item.closest('[focusgroup]') === group && !item.disabled
          );
          const current = items.indexOf(document.activeElement);
          if (current < 0 || !items.length) return;
          const next = event.key === 'Home'
            ? 0
            : event.key === 'End'
              ? items.length - 1
              : (current + (event.key === 'ArrowUp' ? -1 : 1) + items.length) % items.length;
          event.preventDefault();
          event.stopImmediatePropagation();
          items[next].focus({ preventScroll: true });
        }, true);
      });
    }
  }

  function handleMenuAction(action) {
    switch (action) {
      case 'add-files':
        el.fileInput.click();
        break;
      case 'add-folder':
        el.folderInput.click();
        break;
      case 'load-iis':
        loadServerPlaylist();
        break;
      case 'add-demo': {
        const demoUrl = createDemoSynthWavUrl();
        state.playlist.push({
          id: state.nextId++,
          title: 'Winamp Classic - Synthwave Demo (內建試聽)',
          url: demoUrl,
          duration: 16,
          bitrate: 192,
          sampleRate: 44,
          isDemo: true,
          isObjectUrl: false,
          selected: false
        });
        renderPlaylist();
        if (state.currentIndex < 0) playTrack(state.playlist.length - 1, true);
        break;
      }
      case 'rem-selected': {
        const currentTrack = state.playlist[state.currentIndex];
        state.playlist.forEach((t) => {
          if (t.selected && t.isObjectUrl) URL.revokeObjectURL(t.url);
        });
        state.playlist = state.playlist.filter((t) => !t.selected);
        state.currentIndex = currentTrack ? state.playlist.indexOf(currentTrack) : -1;
        if (state.currentIndex < 0) handleStop();
        renderPlaylist();
        updateTrackInfoUi();
        break;
      }
      case 'rem-crop': {
        if (!state.playlist.some((t) => t.selected)) break;
        const currentTrack = state.playlist[state.currentIndex];
        state.playlist.forEach((t) => {
          if (!t.selected && t.isObjectUrl) URL.revokeObjectURL(t.url);
        });
        state.playlist = state.playlist.filter((t) => t.selected);
        state.currentIndex = currentTrack ? state.playlist.indexOf(currentTrack) : -1;
        if (state.currentIndex < 0) handleStop();
        renderPlaylist();
        updateTrackInfoUi();
        break;
      }
      case 'rem-all':
        handleStop();
        clearObjectUrls();
        state.playlist = [];
        state.currentIndex = -1;
        renderPlaylist();
        updateTrackInfoUi();
        break;
      case 'sel-all':
        state.playlist.forEach((t) => { t.selected = true; });
        renderPlaylist();
        break;
      case 'sel-none':
        state.playlist.forEach((t) => { t.selected = false; });
        renderPlaylist();
        break;
      case 'sel-invert':
        state.playlist.forEach((t) => { t.selected = !t.selected; });
        renderPlaylist();
        break;
      case 'sort-title': {
        const cur = state.playlist[state.currentIndex];
        state.playlist.sort((a, b) => a.title.localeCompare(b.title, 'zh-Hant', { numeric: true }));
        state.currentIndex = cur ? state.playlist.indexOf(cur) : -1;
        renderPlaylist();
        break;
      }
      case 'sort-reverse': {
        const cur = state.playlist[state.currentIndex];
        state.playlist.reverse();
        state.currentIndex = cur ? state.playlist.indexOf(cur) : -1;
        renderPlaylist();
        break;
      }
      case 'sort-shuffle': {
        const cur = state.playlist[state.currentIndex];
        for (let i = state.playlist.length - 1; i > 0; i--) {
          const j = Math.floor(Math.random() * (i + 1));
          [state.playlist[i], state.playlist[j]] = [state.playlist[j], state.playlist[i]];
        }
        state.currentIndex = cur ? state.playlist.indexOf(cur) : -1;
        renderPlaylist();
        break;
      }
      case 'export-m3u':
        exportM3u();
        break;
      case 'reset-demo':
        handleStop();
        loadDefaultDemoPlaylist();
        break;
      default:
        break;
    }
  }

  // ==================== 14. 事件綁定 ====================
  function bindEvents() {
    // 頂部快捷鈕與縮放
    el.quickAddFiles.addEventListener('click', () => el.fileInput.click());
    el.quickAddFolder.addEventListener('click', () => el.folderInput.click());
    el.btnLangToggle.addEventListener('click', toggleLanguage);
    el.btnMiniLang.addEventListener('click', toggleLanguage);
    el.scaleBtns.forEach((btn) => {
      btn.addEventListener('click', () => applyScale(Number(btn.dataset.scale)));
    });

    // 檔案選擇器
    el.fileInput.addEventListener('change', () => {
      if (el.fileInput.files.length) addLocalFiles(el.fileInput.files, true);
      el.fileInput.value = '';
    });
    el.folderInput.addEventListener('change', () => {
      if (el.folderInput.files.length) addLocalFiles(el.folderInput.files, true);
      el.folderInput.value = '';
    });

    // 全視窗拖曳
    let dragDepth = 0;
    window.addEventListener('dragenter', (evt) => {
      evt.preventDefault();
      dragDepth += 1;
      el.dropOverlay.classList.add('is-visible');
    });
    window.addEventListener('dragover', (evt) => {
      evt.preventDefault();
    });
    window.addEventListener('dragleave', (evt) => {
      evt.preventDefault();
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) el.dropOverlay.classList.remove('is-visible');
    });
    window.addEventListener('drop', async (evt) => {
      evt.preventDefault();
      dragDepth = 0;
      el.dropOverlay.classList.remove('is-visible');
      const files = await extractDroppedFiles(evt.dataTransfer);
      if (files.length) addLocalFiles(files, true);
    });

    // 傳輸按鈕
    el.btnPrev.addEventListener('click', handlePrev);
    el.btnPlay.addEventListener('click', handlePlay);
    el.btnPause.addEventListener('click', handlePause);
    el.btnStop.addEventListener('click', handleStop);
    el.btnNext.addEventListener('click', handleNext);
    el.btnEject.addEventListener('click', () => el.fileInput.click());
    el.btnDemoPlay.addEventListener('click', handlePlay);

    // Playlist 底部迷你控制列
    document.querySelectorAll('[data-mini]').forEach((btn) => {
      btn.addEventListener('click', () => {
        const m = btn.dataset.mini;
        if (m === 'prev') handlePrev();
        else if (m === 'play') handlePlay();
        else if (m === 'pause') handlePause();
        else if (m === 'stop') handleStop();
        else if (m === 'next') handleNext();
        else if (m === 'eject') el.fileInput.click();
      });
    });

    // SHUFFLE / REPEAT
    el.btnShuffle.addEventListener('click', () => {
      state.shuffle = !state.shuffle;
      el.btnShuffle.classList.toggle('is-on', state.shuffle);
      el.btnShuffle.setAttribute('aria-pressed', String(state.shuffle));
      flashMarquee(`SHUFFLE: ${state.shuffle ? 'ON' : 'OFF'}`, 1000);
    });
    el.btnRepeat.addEventListener('click', () => {
      state.repeat = !state.repeat;
      el.btnRepeat.classList.toggle('is-on', state.repeat);
      el.btnRepeat.setAttribute('aria-pressed', String(state.repeat));
      flashMarquee(`REPEAT: ${state.repeat ? 'ON' : 'OFF'}`, 1000);
    });

    // EQ / PL 面板切換
    const toggleEqPanel = (force) => {
      const hidden = typeof force === 'boolean' ? !force : !el.winEq.classList.contains('is-hidden');
      el.winEq.classList.toggle('is-hidden', hidden);
      el.btnToggleEq.classList.toggle('is-on', !hidden);
      el.btnToggleEq.setAttribute('aria-pressed', String(!hidden));
      syncWrapperSize();
    };
    const togglePlPanel = (force) => {
      const hidden = typeof force === 'boolean' ? !force : !el.winPl.classList.contains('is-hidden');
      el.winPl.classList.toggle('is-hidden', hidden);
      el.btnTogglePl.classList.toggle('is-on', !hidden);
      el.btnTogglePl.setAttribute('aria-pressed', String(!hidden));
      syncWrapperSize();
    };

    el.btnToggleEq.addEventListener('click', () => toggleEqPanel());
    el.btnTogglePl.addEventListener('click', () => togglePlPanel());
    el.btnCloseEq.addEventListener('click', () => toggleEqPanel(false));
    el.btnClosePl.addEventListener('click', () => togglePlPanel(false));

    el.btnShadeMain.addEventListener('click', () => {
      el.winMain.classList.toggle('is-shaded');
      syncWrapperSize();
    });

    // 音量與左右平衡
    el.volumeSlider.addEventListener('input', () => {
      applyAudioParams();
      flashMarquee(`VOLUME: ${el.volumeSlider.value}%`, 900);
    });
    el.balanceSlider.addEventListener('input', () => {
      const val = Number(el.balanceSlider.value);
      applyAudioParams();
      const label = val === 0 ? 'CENTER' : val < 0 ? `${Math.abs(val)}% LEFT` : `${val}% RIGHT`;
      flashMarquee(`BALANCE: ${label}`, 900);
    });
    el.balanceSlider.addEventListener('dblclick', () => {
      el.balanceSlider.value = '0';
      applyAudioParams();
      flashMarquee('BALANCE: CENTER', 900);
    });

    // EQ 開關與 Preamp
    el.btnEqOn.addEventListener('click', () => {
      state.eqEnabled = !state.eqEnabled;
      el.btnEqOn.classList.toggle('is-on', state.eqEnabled);
      el.btnEqOn.setAttribute('aria-pressed', String(state.eqEnabled));
      el.winEq.classList.toggle('is-disabled', !state.eqEnabled);
      applyAudioParams();
      drawEqGraph();
      flashMarquee(`EQUALIZER: ${state.eqEnabled ? 'ON' : 'OFF'}`, 1000);
    });
    el.btnEqAuto.addEventListener('click', () => {
      state.eqAuto = !state.eqAuto;
      el.btnEqAuto.classList.toggle('is-on', state.eqAuto);
      el.btnEqAuto.setAttribute('aria-pressed', String(state.eqAuto));
      flashMarquee(`EQ AUTO: ${state.eqAuto ? 'ON' : 'OFF'}`, 1000);
    });
    el.eqPreamp.addEventListener('input', () => {
      state.preampDb = Number(el.eqPreamp.value);
      applyAudioParams();
      drawEqGraph();
      const sign = state.preampDb > 0 ? '+' : '';
      flashMarquee(`PREAMP: ${sign}${state.preampDb.toFixed(1)} dB`, 1000);
    });

    // 時間模式與視覺模式切換
    el.timeDisplay.addEventListener('click', () => {
      state.showRemaining = !state.showRemaining;
      updateTimeDisplays(el.audioEl.currentTime || 0, el.audioEl.duration || 0);
    });
    el.visualizerCanvas.addEventListener('click', () => {
      state.vizMode = state.vizMode === 'spectrum' ? 'oscilloscope' : 'spectrum';
      flashMarquee(`VISUALIZER: ${state.vizMode === 'spectrum' ? 'SPECTRUM' : 'OSCILLOSCOPE'}`, 1100);
    });

    // 進度條拖曳
    el.seekSlider.addEventListener('pointerdown', () => { state.isSeeking = true; });
    el.seekSlider.addEventListener('input', () => {
      const dur = el.audioEl.duration;
      if (Number.isFinite(dur) && dur > 0) {
        const target = (Number(el.seekSlider.value) / 1000) * dur;
        updateTimeDisplays(target, dur);
        flashMarquee(`SEEK TO: ${formatTime(target)} / ${formatTime(dur)}`, 700);
      }
    });
    el.seekSlider.addEventListener('change', () => {
      const dur = el.audioEl.duration;
      if (Number.isFinite(dur) && dur > 0) {
        el.audioEl.currentTime = (Number(el.seekSlider.value) / 1000) * dur;
      }
      state.isSeeking = false;
    });
    window.addEventListener('pointerup', () => { state.isSeeking = false; });

    // Audio 元素事件
    el.audioEl.addEventListener('timeupdate', () => {
      const cur = el.audioEl.currentTime || 0;
      const dur = el.audioEl.duration || 0;
      if (!state.isSeeking && Number.isFinite(dur) && dur > 0) {
        el.seekSlider.value = String(Math.round((cur / dur) * 1000));
      }
      updateTimeDisplays(cur, dur);
    });

    el.audioEl.addEventListener('loadedmetadata', () => {
      const track = state.playlist[state.currentIndex];
      if (track && Number.isFinite(el.audioEl.duration) && el.audioEl.duration > 0) {
        track.duration = el.audioEl.duration;
        updateTrackInfoUi();
        renderPlaylist();
      }
    });

    el.audioEl.addEventListener('ended', () => {
      handleNext();
    });

    // 經典 Winamp 鍵盤快捷鍵（Z/X/C/V/B/L/S/R/Space）
    window.addEventListener('keydown', (evt) => {
      if (evt.target && (evt.target.tagName === 'INPUT' || evt.target.tagName === 'TEXTAREA')) return;
      const key = evt.key.toLowerCase();
      if (key === 'z') handlePrev();
      else if (key === 'x') handlePlay();
      else if (key === 'c') handlePause();
      else if (key === 'v') handleStop();
      else if (key === 'b') handleNext();
      else if (key === 'l') el.fileInput.click();
      else if (key === 's') el.btnShuffle.click();
      else if (key === 'r') el.btnRepeat.click();
      else if (evt.code === 'Space') {
        evt.preventDefault();
        if (state.isPlaying) handlePause();
        else handlePlay();
      } else if (evt.key === 'Delete') {
        handleMenuAction('rem-selected');
      }
    });

    window.addEventListener('resize', syncWrapperSize);
  }

  // ==================== 15. 初始化 ====================
  function init() {
    buildEqSliders();
    setupMenus();
    bindEvents();
    drawEqGraph();
    loadDefaultDemoPlaylist();
    updateTransportUi();
    try {
      const savedLang = localStorage.getItem('winamp_web_lang');
      if (savedLang === 'zh' || savedLang === 'en') applyLanguage(savedLang, false);
    } catch (_) {}
    applyScale(state.scale);
    requestAnimationFrame(renderVisualizerFrame);

    // 若是透過 HTTP/IIS 託管，靜默嘗試檢查是否有預設伺服器歌單（有曲目才會套用）
    if (window.location.protocol === 'http:' || window.location.protocol === 'https:') {
      fetch('music/playlist.json', { cache: 'no-store' })
        .then((r) => (r.ok ? r.json() : null))
        .then((data) => {
          const tracks = Array.isArray(data) ? data : (data && data.tracks) || [];
          if (tracks.length > 0) {
            loadServerPlaylist();
          }
        })
        .catch(() => {});
    }
  }

  init();
})();
