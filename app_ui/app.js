// Template-Variablen (werden von Flask ersetzt)
    let AVATAR_NAME = "{{ avatar_name }}";
    const USER_NAME = {{ user_name | tojson }};
    const TODO_DELAY_MS = {{ todo_delay_ms }};
    const DEFAULT_MODEL_JSON = {{ default_model | tojson }};
    const DEFAULT_TEMPERATURE = {{ default_temperature }};
    // Cache-Buster: beim Seitenladen frischer Zeitstempel, damit ausgetauschte Avatar-Bilder sofort sichtbar sind
    const AVATAR_CACHE_BUST = Date.now();
    const avatarSrc = (state) => `/avatar/${state}.png?t=${AVATAR_CACHE_BUST}`;
    const DEFAULT_TIMEOUT = {{ default_timeout }};
    
    const DEFAULT_MODEL = DEFAULT_MODEL_JSON;
    // Aktive Konfiguration (config.json); Template-Wert nur als Fallback, wird in window.onload vom Backend geladen
    let uiConfig = {{ ui_config | tojson }};
    let savedContext = uiConfig.context;
    
    // Initialisiere HTML-Elemente mit Template-Werten
    document.addEventListener('DOMContentLoaded', function() {
        // Input-Felder
        const tempInput = document.getElementById('temp-input');
        const timeoutInput = document.getElementById('timeout-input');
        
        if (tempInput) tempInput.value = DEFAULT_TEMPERATURE;
        if (timeoutInput) timeoutInput.value = DEFAULT_TIMEOUT;
    });

    /* =====================================================================
       Sound-Engine (Web Audio API, prozedural – keine externen Dateien)
       ===================================================================== */
    const Sound = (function () {
        let ctx = null, master = null, volume = 0.65;
        let enabled = true;

        function ensureCtx() {
            if (!ctx) {
                const AC = window.AudioContext || window.webkitAudioContext;
                ctx = new AC();
                master = ctx.createGain();
                master.gain.value = volume;
                master.connect(ctx.destination);
            }
            if (ctx.state === 'suspended') ctx.resume();
            return ctx;
        }

        function tone(freq, dur, type, vol, when, slideTo) {
            if (!enabled) return;
            const c = ensureCtx();
            try {
                const t0 = c.currentTime + (when || 0);
                const osc = c.createOscillator();
                const g = c.createGain();
                osc.type = type || 'sine';
                osc.frequency.setValueAtTime(freq, t0);
                if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, t0 + dur);
                g.gain.setValueAtTime(0.0001, t0);
                g.gain.exponentialRampToValueAtTime(vol || 0.06, t0 + 0.012);
                g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
                osc.connect(g); g.connect(master);
                osc.start(t0); osc.stop(t0 + dur + 0.05);
            } catch (e) {}
        }

        function noise(dur, vol, when, filterFreq) {
            if (!enabled) return;
            const c = ensureCtx();
            try {
                const t0 = c.currentTime + (when || 0);
                const len = Math.max(1, Math.floor(c.sampleRate * dur));
                const buf = c.createBuffer(1, len, c.sampleRate);
                const data = buf.getChannelData(0);
                for (let i = 0; i < len; i++) data[i] = Math.random() * 2 - 1;
                const src = c.createBufferSource(); src.buffer = buf;
                const filt = c.createBiquadFilter(); filt.type = 'lowpass'; filt.frequency.value = filterFreq || 2000;
                const g = c.createGain();
                g.gain.setValueAtTime(0.0001, t0);
                g.gain.exponentialRampToValueAtTime(vol || 0.04, t0 + 0.01);
                g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
                src.connect(filt); filt.connect(g); g.connect(master);
                src.start(t0); src.stop(t0 + dur + 0.05);
            } catch (e) {}
        }

        /* Weicher Pad-Swell: Lowpass-Sweep filterStart -> filterPeak (bis Hälfte) -> filterStart, Gain-Attack/Release */
        function padSwell(freqs, dur, type, vol, filterStart, filterPeak) {
            if (!enabled) return;
            const c = ensureCtx();
            try {
                const t0 = c.currentTime;
                const attack = dur * 0.5;
                const filt = c.createBiquadFilter();
                filt.type = 'lowpass';
                filt.frequency.setValueAtTime(filterStart, t0);
                filt.frequency.linearRampToValueAtTime(filterPeak, t0 + attack);
                filt.frequency.linearRampToValueAtTime(filterStart, t0 + dur);
                const g = c.createGain();
                g.gain.setValueAtTime(0.0001, t0);
                g.gain.linearRampToValueAtTime(vol, t0 + dur * 0.5);
                g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
                filt.connect(g); g.connect(master);
                freqs.forEach(f => {
                    const osc = c.createOscillator();
                    osc.type = type || 'sine';
                    osc.frequency.setValueAtTime(f, t0);
                    osc.connect(filt);
                    osc.start(t0); osc.stop(t0 + dur + 0.05);
                });
            } catch (e) {}
        }

        let compressTimer = null;
        function compressPulse() { padSwell([98, 146.83], 1.45, 'sawtooth', 0.024, 130, 340); }
        function compressStop() {
            if (compressTimer) { clearInterval(compressTimer); compressTimer = null; }
        }

        return {
            setEnabled(v) { enabled = v; if (!v) compressStop(); },
            isEnabled() { return enabled; },
            setVolume(v) { volume = v; if (master) master.gain.value = v; },

            /* 1) Senden: Aufwärts-Gleitflug + Whoosh */
            send() { tone(520, 0.10, 'sine', 0.084, 0, 880); noise(0.12, 0.024, 0, 3000); },
            /* 2) Stop: Abwärts-Rutscher */
            stop() { tone(440, 0.14, 'triangle', 0.072, 0, 180); },
            /* 3) Autobot AN: aufsteigende Dur-Arpeggios */
            autoOn() { [523, 659, 784, 1046].forEach((f, i) => tone(f, 0.09, 'square', 0.048, i * 0.07)); },
            /* 4) Autobot AUS: absteigende Arpeggios */
            autoOff() { [1046, 784, 659, 523].forEach((f, i) => tone(f, 0.09, 'triangle', 0.048, i * 0.07)); },
            /* 5) Tool/CMD: mechanischer Doppel-Klick */
            tool() { tone(1200, 0.03, 'square', 0.042); tone(900, 0.03, 'square', 0.036, 0.06); },
            /* 6) Nachricht fertig: warmer Chime */
            msgDone() { tone(659, 0.12, 'sine', 0.072); tone(988, 0.22, 'sine', 0.06, 0.10); },
            /* Header-Lasche: Einrasten + Pling */
            headerToggle() {
                tone(520, 0.09, 'sine', 0.04, 0, 220);
                tone(783.99, 0.10, 'sine', 0.05, 0.09);
                tone(1174.66, 0.28, 'sine', 0.05, 0.17);
            },
            /* Color-Picker: einzelner, dezenter Pling */
            colorPick() { tone(1046.5, 0.18, 'sine', 0.042); },
            /* 7) Denken-Tick: sehr leiser Tiefton */
            thinkTick() { tone(220 + Math.random() * 40, 0.025, 'sine', 0.0166); },
            /* 8) Schreiben-Tick: deutlicher + höher */
            writeTick() { tone(440 + Math.random() * 80, 0.03, 'sine', 0.0336); },
            /* 9) Auftrag fertig: Glöckchen */
            taskDone() {
                tone(1046, 0.4, 'sine', 0.072);
                tone(1318, 0.5, 'sine', 0.06, 0.12);
                tone(1568, 0.8, 'sine', 0.054, 0.24);
                tone(3136, 0.3, 'sine', 0.0144, 0.24);
            },
            /* 10) Loop-Alarm */
            loopAlarm() {
                for (let p = 0; p < 2; p++) {
                    const base = 660 - p * 110;
                    tone(base, 0.06, 'square', 0.06, p * 0.28);
                    tone(base * 0.75, 0.06, 'square', 0.06, p * 0.28 + 0.09);
                }
                tone(165, 0.3, 'sawtooth', 0.048, 0.5, 110);
            },
            /* 11) Verbindung weg */
            connLost() {
                tone(880, 0.18, 'sawtooth', 0.072, 0, 220);
                tone(440, 0.22, 'sawtooth', 0.06, 0.16, 110);
                tone(110, 0.4, 'triangle', 0.06, 0.36, 55);
                noise(0.15, 0.024, 0.4, 800);
            },
            /* 12) Verbindung wieder da */
            connBack() { tone(392, 0.08, 'sine', 0.06); tone(587, 0.16, 'sine', 0.06, 0.09); },
            /* 13) Fehler */
            error() { tone(220, 0.15, 'sawtooth', 0.06); tone(165, 0.25, 'sawtooth', 0.06, 0.13); },
            /* 14) Hover-Blip */
            hover() { tone(880, 0.02, 'sine', 0.0168); },
            /* 16) Kamera-Auslöser: kurzer, dezenter mechanischer Klick */
            shutter() { noise(0.02, 0.35, 0, 6000); tone(2400, 0.015, 'square', 0.4); tone(1500, 0.02, 'square', 0.35, 0.045); noise(0.035, 0.25, 0.045, 3500); },
            /* 15) Fanfare */
            fanfare() { [523, 659, 784, 1046, 1318].forEach((f, i) => tone(f, 0.15, 'square', 0.048, i * 0.09)); tone(1568, 0.5, 'triangle', 0.048, 0.45); },
            /* 17) Chat leeren: kurzer Abwärts-Wusch */
            clear() { noise(0.14, 0.045, 0, 1400); tone(320, 0.14, 'triangle', 0.06, 0, 110); },
            /* 18) Komprimierung läuft: Sci-Fi-Quinte (Drone), synchron zur CSS-pulse-Animation (1.5 s) */
            compressStart() {
                if (compressTimer || !enabled) return;
                compressPulse();
                compressTimer = setInterval(compressPulse, 1500);
            },
            compressStop,
            /* 19) Komprimierung fertig: ultra-dezent */
            compressDone() { tone(659.25, 0.07, 'sine', 0.038, 0); tone(1318.51, 0.22, 'sine', 0.038, 0.065); }
        };
    })();

    
    let currentThoughtOpen = false;
    let streamingThoughtBox = null;
    const chat = document.getElementById('chat-container');
    const feed = document.getElementById('chat-feed');
    const taskInput = document.getElementById('task');
    const spinner = document.getElementById('loading-indicator');
    const sendBtn = document.getElementById('send-btn');
    const dropZone = document.getElementById('drop-zone');

    // --- Smarter Auto-Scroll ---
    const SCROLL_THRESHOLD = 60;
    const scrollBtn = document.getElementById('scroll-bottom-btn');
    // Merker: klebt der Chat unten? Löst sich erst bei echtem Hochscrollen.
    let stickToBottom = true;
    let lastScrollTop = 0;
    function isNearBottom() {
        return chat.scrollHeight - chat.scrollTop - chat.clientHeight < SCROLL_THRESHOLD;
    }
    function updateScrollBtn() {
        if (scrollBtn) scrollBtn.classList.toggle('visible', !stickToBottom);
    }
    function autoScroll(force) {
        if (force || stickToBottom) {
            stickToBottom = true;
            chat.scrollTo({ top: chat.scrollHeight, behavior: 'instant' });
            lastScrollTop = chat.scrollTop;
        }
        updateScrollBtn();
    }
    chat.addEventListener('scroll', () => {
        const currentTop = chat.scrollTop;
        if (isNearBottom()) {
            stickToBottom = true;
        } else if (currentTop < lastScrollTop - 2) {
            // Nur abschalten, wenn der Nutzer wirklich nach oben gescrollt hat
            stickToBottom = false;
        }
        lastScrollTop = currentTop;
        updateScrollBtn();
    });
    if (scrollBtn) scrollBtn.addEventListener('click', () => {
        autoScroll(true);
    });
    // Mitscrollen bei jeder Größenänderung (Avatar-Bilder, Stats, Tool-Aufrufe, Fehler)
    new ResizeObserver(() => {
        if (stickToBottom) autoScroll();
    }).observe(feed);

    // --- Auto-Grow Textfeld ---
    const TASK_MIN_H = 48;
    const TASK_MAX_H = 182;
    function updateTaskPlaceholder(name) {
        if (name) AVATAR_NAME = name;
        taskInput.placeholder = `Gib ${AVATAR_NAME} einen Auftrag... (Dateien per Drag & Drop oder Copy/Paste einfügen)`;
    }
    updateTaskPlaceholder();
    // Unsichtbarer Mess-Klon: Das echte Textfeld wird nie auf 0px gesetzt,
    // dadurch sackt das Layout (und der Chat-Verlauf) nie kurz zusammen.
    const taskMirror = document.createElement('textarea');
    taskMirror.setAttribute('aria-hidden', 'true');
    taskMirror.tabIndex = -1;
    taskMirror.readOnly = true;
    taskMirror.style.cssText = 'position:absolute;left:-9999px;top:0;visibility:hidden;pointer-events:none;height:0;max-height:none;min-height:0;margin:0;overflow:hidden;';
    document.body.appendChild(taskMirror);
    function measureTaskHeight() {
        const cs = getComputedStyle(taskInput);
        taskMirror.style.width = taskInput.offsetWidth + 'px';
        taskMirror.style.font = cs.font;
        taskMirror.style.lineHeight = cs.lineHeight;
        taskMirror.style.padding = cs.padding;
        taskMirror.style.letterSpacing = cs.letterSpacing;
        taskMirror.value = taskInput.value;
        return taskMirror.scrollHeight;
    }
    function setTaskHeight(h, overflow) {
        const hPx = h + 'px';
        const stick = stickToBottom;
        let changed = false;
        if (taskInput.style.height !== hPx) { taskInput.style.height = hPx; changed = true; }
        if (taskInput.style.overflowY !== overflow) taskInput.style.overflowY = overflow;
        // Chat-Höhe hat sich geändert: unten klebenden Chat unten halten
        if (changed && stick) autoScroll();
    }
    function autoGrowTask() {
        const needed = measureTaskHeight();
        const h = Math.max(TASK_MIN_H, Math.min(needed, TASK_MAX_H));
        setTaskHeight(h, needed > TASK_MAX_H ? 'auto' : 'hidden');
    }
    function resetTaskHeight() {
        setTaskHeight(TASK_MIN_H, 'hidden');
    }

    let currentController = null;
    let autoMode = false;
    let autoTimer = null;
    let autoCountdownInterval = null;
    let autoNextTriggerAt = 0;
    let autoDelay = TODO_DELAY_MS;
    let queuedMessages = [];
    let isGenerating = false;
    let attachedFiles = [];
    let currentModelSupportsThinking = false;
    let userWantsThinking = true;

    function getCurrentTimeHHMM() {
        const now = new Date();
        return String(now.getHours()).padStart(2, '0') + ':' + String(now.getMinutes()).padStart(2, '0');
    }

    function formatCountdown(ms) {
        const totalSec = Math.max(0, Math.ceil(ms / 1000));
        if (totalSec >= 60) {
            const m = Math.floor(totalSec / 60);
            const s = String(totalSec % 60).padStart(2, '0');
            return `${m}:${s}`;
        }
        return `${totalSec}s`;
    }

    function updateAutoCountdownUI() {
        const el = document.getElementById('auto-countdown');
        if (!el) return;
        if (!autoMode || !autoNextTriggerAt) {
            el.textContent = '';
            return;
        }
        const remaining = autoNextTriggerAt - Date.now();
        el.textContent = remaining > 0 ? formatCountdown(remaining) : '';
    }

    // --- Webcam Logik ---
    let stream = null;

    async function openWebcam() {
        const modal = document.getElementById('webcam-modal');
        const video = document.getElementById('webcam-video');
        try {
            stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "user" } });
            video.srcObject = stream;
            modal.style.display = 'flex';
        } catch (err) {
            alert("Fehler beim Zugriff auf die Webcam: " + err.message + "\n\nHinweis: Das funktioniert normalerweise nur über localhost oder HTTPS.");
        }
    }

    function closeWebcam() {
        const modal = document.getElementById('webcam-modal');
        modal.style.display = 'none';
        if (stream) {
            stream.getTracks().forEach(track => track.stop());
            stream = null;
        }
    }

    function takePicture() {
        const video = document.getElementById('webcam-video');
        const canvas = document.getElementById('webcam-canvas');
        if (!stream) return;

        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        const ctx = canvas.getContext('2d');

        ctx.translate(canvas.width, 0);
        ctx.scale(-1, 1);
        ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

        const dataUrl = canvas.toDataURL('image/jpeg', 0.9);
        const b64 = dataUrl.split(',')[1];

        const timestamp = new Date().toLocaleTimeString().replace(/:/g, '-');
        attachedFiles.push({
            id: Date.now() + Math.random(),
            name: `Webcam_${timestamp}.jpg`,
            isImage: true,
            data: b64,
            dataUrl: dataUrl
        });

        Sound.shutter();
        renderBadges();
        closeWebcam();
        taskInput.focus();
    }

    // --- Drag & Drop / Paste Logik ---
    ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, preventDefaults, false);
        document.body.addEventListener(eventName, preventDefaults, false);
    });

    function preventDefaults(e) { e.preventDefault(); e.stopPropagation(); }

    ['dragenter', 'dragover'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.add('drag-over'), false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropZone.addEventListener(eventName, () => dropZone.classList.remove('drag-over'), false);
    });

    dropZone.addEventListener('drop', (e) => processFiles(e.dataTransfer.files));
    document.addEventListener('paste', (e) => {
        if (e.clipboardData && e.clipboardData.files.length > 0) {
            processFiles(e.clipboardData.files);
        }
    });

    async function processFiles(files) {
        for (let file of files) {
            const isImg = file.type.startsWith('image/');
            const reader = new FileReader();
            reader.onload = () => {
                const b64 = reader.result.split(',')[1];
                attachedFiles.push({
                    id: Date.now() + Math.random(),
                    name: file.name,
                    isImage: isImg,
                    data: b64,
                    dataUrl: reader.result
                });
                renderBadges();
            };
            reader.readAsDataURL(file);
        }
    }

    function renderBadges() {
        const container = document.getElementById('file-badges');
        container.innerHTML = '';
        attachedFiles.forEach(f => {
            const badge = document.createElement('div');
            badge.className = 'file-badge';
            let icon = f.isImage ? '🖼️' : '📄';
            if (f.name.toLowerCase().endsWith('.pdf')) icon = '📕';
            const nameSpan = document.createElement('span');
            nameSpan.textContent = `${icon} ${f.name}`;
            const removeSpan = document.createElement('span');
            removeSpan.className = 'file-badge-remove';
            removeSpan.title = 'Entfernen';
            removeSpan.textContent = '✖';
            removeSpan.onclick = () => removeFile(f.id);
            badge.appendChild(nameSpan);
            badge.appendChild(removeSpan);
            container.appendChild(badge);
        });
    }

    window.removeFile = function(id) {
        attachedFiles = attachedFiles.filter(f => f.id !== id);
        renderBadges();
    };

    // --- Modelle & Stimmen laden ---
    async function loadModels() {
        const select = document.getElementById('model-select');
        try {
            const res = await fetch('/models');
            const data = await res.json();
            select.innerHTML = '';
            if (data.models && data.models.length > 0) {
                data.models.forEach(m => {
                    let opt = document.createElement('option');
                    opt.value = m.name;
                    opt.textContent = m.name;
                    if (m.name === uiConfig.model) opt.selected = true;
                    select.appendChild(opt);
                });
            }
        } catch (e) {}

        if (select.options.length === 0) {
            let opt = document.createElement('option');
            opt.value = DEFAULT_MODEL;
            opt.textContent = DEFAULT_MODEL;
            opt.selected = true;
            select.appendChild(opt);
        }
        resizeModelSelect();
        await checkThinkSupport();
    }

    // --- Modell-Dropdown: Breite an gewähltes Modell anpassen ---
    let modelMeasureCanvas = null;
    function resizeModelSelect() {
        const select = document.getElementById('model-select');
        if (!select) return;
        select.title = "Ollama-Modell: " + select.value;
        const opt = select.options[select.selectedIndex];
        const text = opt ? opt.textContent : '';
        if (!modelMeasureCanvas) modelMeasureCanvas = document.createElement('canvas');
        const ctx2d = modelMeasureCanvas.getContext('2d');
        const cs = getComputedStyle(select);
        ctx2d.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
        const textW = ctx2d.measureText(text).width;
        const extra = parseFloat(cs.paddingLeft) + parseFloat(cs.paddingRight) + parseFloat(cs.borderLeftWidth) + parseFloat(cs.borderRightWidth) + 28;
        const w = Math.max(110, Math.min(220, Math.ceil(textW + extra)));
        select.style.width = w + 'px';
        updateHeaderBreak();
    }

    // --- Header: Umbruch zwischen Gruppe 1 und 2 + Farbwahl/Mülltonne bei Bedarf ans Ende von Zeile 1 ---
    function updateHeaderBreak() {
        const container = document.querySelector('.header-bar');
        const brk = document.getElementById('header-break');
        const clearBtn = document.getElementById('btn-clear');
        const colorBtn = document.getElementById('btn-color-picker');
        if (!container || !brk) return;

        // Standardposition: ganz am Ende, Farbwahl links neben der Mülltonne
        if (colorBtn && clearBtn) {
            if (container.lastElementChild !== clearBtn || clearBtn.previousElementSibling !== colorBtn) {
                container.appendChild(colorBtn);
                container.appendChild(clearBtn);
            }
        }

        const pair = [colorBtn, clearBtn].filter(Boolean);
        const items = [];
        for (const el of container.children) {
            if (el === brk) break;
            if (el.offsetWidth > 0) items.push(el);
        }
        const gap = parseFloat(getComputedStyle(container).columnGap) || 0;
        const needed = items.reduce((sum, el) => sum + el.offsetWidth, 0) + Math.max(0, items.length - 1) * gap;
        brk.style.display = needed <= container.clientWidth ? 'block' : 'none';

        if (pair.length && clearBtn && clearBtn.offsetWidth > 0) {
            const visible = Array.from(container.children).filter(el => el !== brk && el.offsetWidth > 0);
            const firstTop = visible[0] ? visible[0].offsetTop : 0;
            const others = visible.filter(el => !pair.includes(el));
            const prev = others[others.length - 1];
            if (prev && clearBtn.offsetTop - prev.offsetTop > 10) {
                const row1 = visible.filter(el => !pair.includes(el) && Math.abs(el.offsetTop - firstTop) < 10);
                const pairWidth = pair.reduce((sum, el) => sum + el.offsetWidth, 0) + (pair.length - 1) * gap;
                const row1Width = row1.reduce((sum, el) => sum + el.offsetWidth, 0) + Math.max(0, row1.length - 1) * gap;
                if (row1.length && row1Width + gap + pairWidth <= container.clientWidth) {
                    let anchor = row1[row1.length - 1];
                    pair.forEach(el => { anchor.after(el); anchor = el; });
                }
            }
        }
    }

    // --- Akzentfarbe ---
    const DEFAULT_ACCENT = '#5373e4';
    const ACCENT_PRESETS = [
        {name: 'Standard-Blau', color: '#5373e4'},
        {name: 'Smaragdgrün', color: '#2e9e6b'},
        {name: 'Pink / Magenta', color: '#d63b8c'},
        {name: 'Kräftiges Orange', color: '#d97724'},
        {name: 'Violett', color: '#7c5ce6'},
        {name: 'Petrol / Teal', color: '#1f8a9c'}
    ];
    function hexToRgb(hex) {
        const m = /^#([0-9a-f]{6})$/i.exec(hex || '');
        if (!m) return null;
        const n = parseInt(m[1], 16);
        return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    }
    function rgbToHex(r, g, b) {
        return '#' + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join('');
    }
    function mixRgb(rgb, target, f) {
        return rgb.map((v, i) => v + (target[i] - v) * f);
    }
    function relLuminance(rgb) {
        const lin = rgb.map(v => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4); });
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
    }
    function applyAccentColor(hex) {
        let rgb = hexToRgb(hex);
        if (!rgb) { hex = DEFAULT_ACCENT; rgb = hexToRgb(hex); }
        hex = hex.toLowerCase();
        const root = document.documentElement.style;
        root.setProperty('--accent', hex);
        root.setProperty('--accent-rgb', rgb.join(', '));
        root.setProperty('--accent-border', rgbToHex(...mixRgb(rgb, [255, 255, 255], 0.25)));
        root.setProperty('--accent-hover', rgbToHex(...mixRgb(rgb, [0, 0, 0], 0.18)));
        // Kontrast-Schutz: bei sehr hellen Farben dunkle Schrift (Schwelle ~ Gleichgewicht Weiß/Dunkel)
        root.setProperty('--accent-text', relLuminance(rgb) > 0.4 ? '#1a1c1e' : '#ffffff');
        const input = document.getElementById('color-custom-input');
        if (input) input.value = hex;
        document.querySelectorAll('.color-swatch').forEach(b => b.classList.toggle('active', b.dataset.color === hex));
    }
    function setAccentColor(hex) {
        applyAccentColor(hex);
        saveUiConfig({accent_color: hex.toLowerCase()});
    }
    function positionColorPopover() {
        const pop = document.getElementById('color-popover');
        const btn = document.getElementById('btn-color-picker');
        if (!pop || !btn) return;
        const r = btn.getBoundingClientRect();
        const w = pop.offsetWidth || 212;
        pop.style.top = (r.bottom + 6) + 'px';
        pop.style.left = Math.max(8, Math.min(window.innerWidth - w - 8, r.right - w)) + 'px';
    }
    function setColorPopover(open) {
        const pop = document.getElementById('color-popover');
        const btn = document.getElementById('btn-color-picker');
        if (!pop || !btn) return;
        pop.classList.toggle('open', open);
        btn.classList.toggle('open', open);
        btn.setAttribute('aria-expanded', open ? 'true' : 'false');
        if (open) positionColorPopover();
    }
    function initColorPicker() {
        const presets = document.getElementById('color-presets');
        const pop = document.getElementById('color-popover');
        const btn = document.getElementById('btn-color-picker');
        if (!presets || !pop || !btn) return;
        ACCENT_PRESETS.forEach(p => {
            const b = document.createElement('button');
            b.type = 'button';
            b.className = 'color-swatch';
            b.style.background = p.color;
            b.dataset.color = p.color;
            b.title = p.name;
            b.setAttribute('aria-label', p.name);
            b.addEventListener('click', () => { setAccentColor(p.color); Sound.colorPick(); });
            presets.appendChild(b);
        });
        const input = document.getElementById('color-custom-input');
        if (input) {
            input.addEventListener('input', () => applyAccentColor(input.value));
            input.addEventListener('change', () => { setAccentColor(input.value); Sound.colorPick(); });
        }
        const reset = document.getElementById('color-reset');
        if (reset) reset.addEventListener('click', () => { setAccentColor(DEFAULT_ACCENT); Sound.colorPick(); });
        btn.addEventListener('click', (e) => { e.stopPropagation(); setColorPopover(!pop.classList.contains('open')); });
        document.addEventListener('click', (e) => {
            if (pop.classList.contains('open') && !pop.contains(e.target) && !btn.contains(e.target)) setColorPopover(false);
        });
        document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && pop.classList.contains('open')) setColorPopover(false); });
        window.addEventListener('resize', () => { if (pop.classList.contains('open')) positionColorPopover(); });
        applyAccentColor(uiConfig.accent_color || DEFAULT_ACCENT);
    }

    // --- Einklappbarer Header ---
    function applyHeaderCollapsed(collapsed) {
        document.body.classList.toggle('header-collapsed', collapsed);
        const tab = document.getElementById('header-toggle-tab');
        if (tab) {
            tab.textContent = collapsed ? '▼' : '▲';
            tab.setAttribute('aria-expanded', collapsed ? 'false' : 'true');
            tab.setAttribute('aria-label', collapsed ? 'Kopfleiste ausklappen' : 'Kopfleiste einklappen');
        }
        if (collapsed) setColorPopover(false);
        else updateHeaderBreak();
    }
    function toggleHeaderCollapsed() {
        const collapsed = !document.body.classList.contains('header-collapsed');
        applyHeaderCollapsed(collapsed);
        saveUiConfig({header_collapsed: collapsed});
    }

    async function checkThinkSupport() {
        const modelName = document.getElementById('model-select').value;
        const thinkToggle = document.getElementById('think-toggle');
        const thinkContainer = document.getElementById('think-toggle-container');
        let supports = false;
        let contextLength = null;

        try {
            const res = await fetch('/model_info?model=' + encodeURIComponent(modelName));
            if (res.ok) {
                const info = await res.json();
                supports = !!info.supports_thinking;
                contextLength = Number.isInteger(info.context_length) && info.context_length > 0 ? info.context_length : null;
            }
        } catch (e) {
            const low = modelName.toLowerCase();
            supports = low.includes('qwen') || low.includes('gemma') || low.includes('deepseek') || low.includes('think') || low.includes('reason');
        }

        const ctxSelect = document.getElementById('ctx-select');
        if (ctxSelect) {
            const steps = [4096, 8192, 16384, 32768, 65536, 131072, 262144, 524288, 1048576];
            let options;
            if (contextLength) {
                options = steps.filter(s => s <= contextLength);
                if (options.length === 0 || contextLength > options[options.length - 1]) {
                    options.push(contextLength);
                }
            } else {
                options = steps.filter(s => s <= 262144);
            }

            const previous = parseInt(savedContext, 10);
            ctxSelect.innerHTML = '';
            for (const val of options) {
                const opt = document.createElement('option');
                opt.value = String(val);
                opt.textContent = formatCtxLimit(val);
                ctxSelect.appendChild(opt);
            }

            let selected;
            if (options.includes(previous)) {
                selected = previous;
            } else {
                const smaller = options.filter(v => v < previous);
                if (smaller.length) selected = smaller[smaller.length - 1];
                else if (options.includes(32768)) selected = 32768;
                else selected = options[0];
            }
            ctxSelect.value = String(selected);
        }

        currentModelSupportsThinking = supports;
        if (supports) {
            Sound.fanfare();
            thinkToggle.disabled = false;
            thinkToggle.checked = userWantsThinking;
            thinkContainer.style.opacity = '1';
        } else {
            thinkToggle.disabled = true;
            thinkToggle.checked = false;
            thinkContainer.style.opacity = '0.5';
        }
        toggleThink(false);
    }

    // --- Zentrale UI-Konfiguration (config.json) ---
    function saveUiConfig(partial) {
        Object.assign(uiConfig, partial);
        fetch("/ui_config", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify(partial)
        }).catch(e => console.error("Config speichern fehlgeschlagen:", e));
    }

    function saveNumberSetting(id) {
        const v = parseFloat(document.getElementById(id).value);
        if (isNaN(v)) return;
        if (id === 'temp-input') saveUiConfig({temperature: v});
        else if (id === 'timeout-input') saveUiConfig({timeout: Math.round(v)});
    }

    function saveToggleSetting(id, key) {
        saveUiConfig({[key]: document.getElementById(id).checked});
    }

    function applyUiConfig(cfg) {
        const setVal = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.value = v; };
        const setChk = (id, v) => { const el = document.getElementById(id); if (el && v != null) el.checked = !!v; };
        setVal('temp-input', cfg.temperature);
        setVal('timeout-input', cfg.timeout);
        setVal('max-steps', cfg.max_steps);
        setChk('max-steps-toggle', cfg.max_steps_enabled);
        setChk('cmd-toggle', cfg.cmd_enabled);
        setChk('web-toggle', cfg.web_enabled);
        setChk('freizeit-toggle', cfg.freizeit_enabled);
        setChk('sound-toggle', cfg.sounds_enabled);
        setChk('sys-toggle', cfg.sys_enabled);
        userWantsThinking = cfg.think_enabled !== false;
        savedContext = cfg.context;
        Sound.setEnabled(document.getElementById('sound-toggle').checked);
        updateMaxStepsUI();
        toggleSys();
        applyAccentColor(cfg.accent_color || DEFAULT_ACCENT);
        applyHeaderCollapsed(!!cfg.header_collapsed);
    }

    window.onload = async () => {
        try {
            const res = await fetch("/ui_config");
            if (res.ok) uiConfig = {...uiConfig, ...(await res.json())};
        } catch (e) {}
        applyUiConfig(uiConfig);
        // Erst warten bis Modell-Dropdown & Thinking-Status bereit sind (verhindert Race Condition bei Auto-Resume)
        await loadModels();
        checkAutoResume();
        checkAutoStop();
    };

    // --- Auto-Reload: Server kann Frontend-Reload anfordern ---
    let reloadTimer = null;
    let allowProgrammaticReload = false;
    window.addEventListener('beforeunload', (e) => {
        if (allowProgrammaticReload) return;
        e.preventDefault();
        e.returnValue = '';
    });
    function checkServerReload() {
        fetch("/reload/check").then(r => r.json()).then(d => {
            if (d.reload > 0 && !reloadTimer) {
                Sound.connBack();
                appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🔄 Server-Update erkannt – Frontend lädt in ${d.reload} Sekunden neu.</div></div>`);
                reloadTimer = setTimeout(() => { allowProgrammaticReload = true; location.reload(); }, d.reload * 1000);
            }
        }).catch(() => {});
    }
    function checkAutoResume(poll) {
        fetch("/auto/resume/check" + (poll ? "?poll=1" : "")).then(r => r.json()).then(d => {
            if (d.automode_on) {
                const delayMs = (d.seconds || 0) * 1000;
                appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🤖 Auto-Modus-Wiederherstellung erkannt – aktiviere ${delayMs ? "in " + (delayMs/1000) + " Sekunden" : "sofort"}.</div></div>`);
                setTimeout(() => { if (!autoMode) toggleAutoMode(); }, delayMs);
            }
        }).catch(() => {});
    }
    function checkAutoStop() {
        fetch("/auto/stop/check").then(r => r.json()).then(d => {
            if (d.stop && autoMode) {
                disableAutoMode("🛑 Auto-Modus proaktiv beendet – kein Freizeit-Trigger mehr.");
            }
        }).catch(() => {});
    }
    setInterval(() => { checkServerReload(); checkAutoStop(); checkAutoResume(true); }, 30000);


    function initToolDetailToggle(node) {
        const detailEl = node.querySelector('.tool-detail');
        if (!detailEl || node.querySelector('.tool-detail-toggle')) return;
        if (detailEl.clientHeight === 0) return;
        if (detailEl.scrollHeight > detailEl.clientHeight + 1) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'tool-detail-toggle';
            const lh = parseFloat(getComputedStyle(detailEl).lineHeight) || 18;
            const extraLines = Math.max(1, Math.round(detailEl.scrollHeight / lh) - 4);
            const moreLabel = `▶\uFE0E Mehr anzeigen (+${extraLines} ${extraLines === 1 ? 'Zeile' : 'Zeilen'})`;
            btn.textContent = moreLabel;
            btn.addEventListener('click', () => {
                const expand = detailEl.classList.contains('clamped');
                detailEl.classList.toggle('clamped', !expand);
                detailEl.classList.toggle('expanded', expand);
                btn.textContent = expand ? '▲ Weniger anzeigen' : moreLabel;
            });
            detailEl.after(btn);
        } else {
            detailEl.classList.remove('clamped');
        }
    }

    function toggleSys() {
        const sysOn = document.getElementById('sys-toggle').checked;
        chat.classList.toggle('hide-sys', !sysOn);
        if (sysOn) {
            chat.querySelectorAll('.tool-msg').forEach(node => {
                if (node.querySelector('.tool-detail.clamped')) initToolDetailToggle(node);
            });
        }
        autoScroll();
    }

    function toggleThink(fromUser) {
        const checked = document.getElementById('think-toggle').checked;
        if (fromUser && currentModelSupportsThinking) {
            userWantsThinking = checked;
        }
        if (fromUser === true) saveUiConfig({think_enabled: checked});
        chat.classList.toggle('hide-think', !checked);
        autoScroll();
    }

    document.addEventListener('click', (e) => {
        if (e.target.tagName !== 'TEXTAREA' && e.target.tagName !== 'BUTTON' && e.target.tagName !== 'SELECT' && e.target.tagName !== 'INPUT' && !e.target.closest('button') && !e.target.closest('.tool-output-details') && !e.target.classList.contains('file-badge-remove') && !document.getElementById('webcam-modal').contains(e.target) && window.getSelection().toString() === '') {
            taskInput.focus();
        }
    });

    function setGeneratingState(generating) {
        isGenerating = generating;
        if (generating) {
            sendBtn.innerHTML = '⏹️';
            sendBtn.classList.add('stopping');
            sendBtn.title = 'Laufenden Vorgang abbrechen (stoppt auch Auto-Modus)';
            Sound.send();
        } else {
            sendBtn.innerHTML = '📨';
            sendBtn.classList.remove('stopping');
            sendBtn.title = 'Nachricht senden';
            currentController = null;
        }
    }

    // --- Auto-Modus & Timer-Logik ---
    function clearAutoTimer() {
        if (autoTimer) {
            clearTimeout(autoTimer);
            autoTimer = null;
        }
        if (autoCountdownInterval) {
            clearInterval(autoCountdownInterval);
            autoCountdownInterval = null;
        }
        autoNextTriggerAt = 0;
        updateAutoCountdownUI();
    }

    function scheduleAutoTimer() {
        clearAutoTimer();
        if (!autoMode) return;
        autoNextTriggerAt = Date.now() + autoDelay;
        updateAutoCountdownUI();
        autoCountdownInterval = setInterval(updateAutoCountdownUI, 1000);
        autoTimer = setTimeout(triggerAutoCheck, autoDelay);
    }

    function disableAutoMode(reasonText) {
        if (!autoMode) return;
        autoMode = false;
        Sound.autoOff();
        const btn = document.getElementById("auto-btn");

        btn.textContent = "🤖";
        btn.classList.remove("active");
        clearAutoTimer();

        fetch("/auto/config", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({active: false, max_steps: getMaxSteps()})
        }).catch(() => {});

        if (reasonText) {
            appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">${reasonText}</div></div>`);
        }
    }

    function toggleAutoMode() {
        if (autoMode) {
            disableAutoMode("🤖 Auto-Modus DEAKTIVIERT.");
            return;
        }
        autoMode = true;
        Sound.autoOn();
        autoDelay = TODO_DELAY_MS;
        const btn = document.getElementById("auto-btn");
        btn.textContent = "🤖⏳";
        btn.classList.add("active");

        fetch("/auto/config", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({active: true, max_steps: getMaxSteps()})
        }).catch(() => {});

        appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🤖 Auto-Modus AKTIVIERT – prüfe sofort offene Todos.</div></div>`);
        if (!isGenerating && queuedMessages.length === 0) {
            triggerAutoCheck();
        }
    }

    function triggerAutoCheck() {
        clearAutoTimer();
        if (!autoMode) return;
        if (isGenerating || queuedMessages.length > 0) {
            scheduleAutoTimer();
            return;
        }
        fetch("/auto/next", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({active: true, freizeit: document.getElementById('freizeit-toggle').checked})
        })
        .then(r => r.json())
        .then(d => {
            if (!autoMode) return;
            if (d.delay_ms) autoDelay = d.delay_ms;
            if (isGenerating || queuedMessages.length > 0) {
                scheduleAutoTimer();
                return;
            }
            if (d.status === "todo" && d.todo) {
                Sound.autoOn();
                runTask(true, d.prompt || d.todo, [], d.todo);
            } else if (d.status === "freizeit") {
                Sound.autoOn();
                runTask(true, d.prompt, [], null);
            } else if (d.status === "idle") {
                autoDelay = d.delay_ms || TODO_DELAY_MS;
                scheduleAutoTimer();
            } else {
                scheduleAutoTimer();
            }
        })
        .catch(e => {
            console.error("Auto-Check Fehler:", e);
            if (autoMode) scheduleAutoTimer();
        });
    }

    // --- Verbindungsabbruch-Recovery: 3 Versuche im 10-Sekunden-Takt gegen /models ---
    const CONN_RECOVERY_MAX_ATTEMPTS = 3;
    const CONN_RECOVERY_INTERVAL_MS = 10000;
    let connErrorRecoveryActive = false;
    function scheduleConnectionErrorRecovery() {
        if (connErrorRecoveryActive) return;
        Sound.connLost();
        connErrorRecoveryActive = true;
        appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🔌 Verbindung zum Server unterbrochen – prüfe alle ${CONN_RECOVERY_INTERVAL_MS / 1000} Sekunden (max. ${CONN_RECOVERY_MAX_ATTEMPTS} Versuche) …</div></div>`);
        setTimeout(() => pollAppRecovery(1), CONN_RECOVERY_INTERVAL_MS);
    }
    function pollAppRecovery(attempt) {
        attempt = attempt || 1;
        fetch("/models").then(r => {
            if (!r.ok) throw new Error("HTTP " + r.status);
            connErrorRecoveryActive = false;
            Sound.connBack();
            appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🔄 Verbindung wiederhergestellt (Versuch ${attempt}/${CONN_RECOVERY_MAX_ATTEMPTS}) – KI wird automatisch wieder angestoßen.</div></div>`);
            const msg = "AUTO-MODUS: Temporärer Verbindungsabbruch zum Server erkannt – dein letzter Schritt wurde unterbrochen. Die Verbindung steht wieder. Prüfe kurz den aktuellen Stand und mach genau an der letzten Stelle sauber weiter, ohne bereits erledigte Schritte unnötig zu wiederholen.";
            if (isGenerating) {
                queuedMessages.push({text: msg, files: [], auto: true});
            } else {
                runTask(true, msg, [], null);
            }
        }).catch(() => {
            if (attempt < CONN_RECOVERY_MAX_ATTEMPTS) {
                setTimeout(() => pollAppRecovery(attempt + 1), CONN_RECOVERY_INTERVAL_MS);
            } else {
                connErrorRecoveryActive = false;
                Sound.error();
                appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">❌ Server nach ${CONN_RECOVERY_MAX_ATTEMPTS} Versuchen nicht erreichbar – endgültiger Abbruch. Es erfolgt kein automatischer Weiterlauf; bitte Server prüfen und manuell neu starten.</div></div>`);
            }
        });
    }

    // --- Loop-Retry-Begrenzung (Tool-Loop & Denk-/Text-Loop): max. 3 Retrys pro Auftrag ---
    const MAX_LOOP_RETRIES = 3;
    let loopRetryCount = 0;
    function handleLoopRetry(systemHtml, buildMsg) {
        Sound.loopAlarm();
        if (loopRetryCount >= MAX_LOOP_RETRIES) {
            appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">❌ Endgültiger Abbruch: Auch nach ${MAX_LOOP_RETRIES} automatischen Neustart-Versuchen steckt die KI weiterhin in einer Schleife fest. Bitte prüfe den Auftrag und gib neue Anweisungen.</div></div>`);
            return;
        }
        loopRetryCount++;
        appendHTML(systemHtml);
        queuedMessages.push({text: buildMsg(loopRetryCount), files: [], auto: true});
    }

    function getMaxSteps() {
        const el = document.getElementById("max-steps");
        let v = parseInt(el.value, 10);
        if (isNaN(v)) v = 100;
        v = Math.max(1, v);
        el.value = v;
        return v;
    }

    function isMaxStepsEnabled() {
        const tg = document.getElementById("max-steps-toggle");
        return tg ? tg.checked : true;
    }

    function updateMaxStepsUI() {
        const enabled = isMaxStepsEnabled();
        const el = document.getElementById("max-steps-stepper");
        const inf = document.getElementById("max-steps-inf");
        if (el) el.style.display = enabled ? "" : "none";
        if (inf) inf.style.display = enabled ? "none" : "";
        updateHeaderBreak();
    }

    function saveMaxSteps() {
        const v = getMaxSteps();
        updateMaxStepsUI();
        fetch("/auto/config", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({active: autoMode, max_steps: v, max_steps_enabled: isMaxStepsEnabled()})
        }).catch(e => console.error("Max-Steps Speichern fehlgeschlagen:", e));
    }

    function stepNumberInput(id, delta) {
        const el = document.getElementById(id);
        if (!el || isNaN(delta)) return;
        const stepDec = (String(Math.abs(delta)).split('.')[1] || '').length;
        let v = parseFloat(el.value);
        if (isNaN(v)) v = parseFloat(el.min) || 0;
        v = parseFloat((v + delta).toFixed(stepDec));
        if (el.min !== '') v = Math.max(parseFloat(el.min), v);
        if (el.max !== '') v = Math.min(parseFloat(el.max), v);
        el.value = stepDec > 0 ? v.toFixed(stepDec) : String(v);
        if (id === 'max-steps') saveMaxSteps();
        else saveNumberSetting(id);
    }

    let currentStep = null;
    let currentMaxSteps = null;
    function stepLabel() {
        if (currentStep == null || currentStep < 2) return '';
        return `Step ${currentStep}/${currentMaxSteps != null ? currentMaxSteps : '∞'}`;
    }

    function saveSoundSetting() {
        const enabled = document.getElementById('sound-toggle').checked;
        Sound.setEnabled(enabled);
        saveUiConfig({sounds_enabled: enabled});
    }

    function renderQueueBadges() {
        const container = document.getElementById('queue-badges');
        if (!container) return;
        container.innerHTML = '';
        queuedMessages.forEach(m => {
            if (m.auto) return;
            const badge = document.createElement('div');
            badge.className = 'file-badge queue-badge';
            const raw = (m.text || '').replace(/\s+/g, ' ').trim();
            const preview = raw ? (raw.length > 40 ? raw.slice(0, 40) + '…' : raw) : '(Nur Datei)';
            const textSpan = document.createElement('span');
            textSpan.textContent = `📥 ${preview}`;
            textSpan.title = m.text || '';
            const removeSpan = document.createElement('span');
            removeSpan.className = 'file-badge-remove';
            removeSpan.title = 'Aus Queue entfernen';
            removeSpan.textContent = '✖';
            removeSpan.onclick = () => {
                const idx = queuedMessages.indexOf(m);
                if (idx !== -1) queuedMessages.splice(idx, 1);
                if (m.noticeEl) {
                    m.noticeEl.remove();
                    m.noticeEl = null;
                }
                renderQueueBadges();
            };
            badge.appendChild(textSpan);
            badge.appendChild(removeSpan);
            container.appendChild(badge);
        });
    }

    function enqueueCurrentInput() {
        const t = taskInput.value.trim();
        if (!t && attachedFiles.length === 0) return;
        const filesCopy = attachedFiles.slice();
        const entry = {text: t, files: filesCopy, auto: false, noticeEl: null};
        queuedMessages.push(entry);
        taskInput.value = '';
        resetTaskHeight();
        renderQueueBadges();
        attachedFiles = [];
        renderBadges();
        appendHTML('<div class="msg-wrapper system-wrapper"><div class="msg system">📥 Nachricht in Queue (' + queuedMessages.length + '), wird nach aktuellem Lauf gesendet.</div></div>');
        entry.noticeEl = feed.lastElementChild;
    }

    function handleButtonClick() {
        if (isGenerating) {
            Sound.stop();
            if (autoMode) {
                disableAutoMode("🛑 Vorgang abgebrochen – Auto-Modus wurde automatisch deaktiviert.");
            }
            currentController && currentController.abort();
        } else {
            Sound.send();
            replaceSmileys(true);
            runTask(false);
        }
    }

    // --- Emoji-Picker ---
    const EMOJI_CATEGORIES = {
        '😀 Smileys': ['😀','😃','😄','😁','😆','😅','🤣','😂','🙂','🙃','😉','😊','😇','🥰','😍','🤩','😘','😗','😚','😙','🥲','😋','😛','😜','🤪','😝','🤑','🤗','🤭','🤫','🤔','😐','😑','😶','😏','😒','🙄','😬','🤥','😌','😔','😪','🤤','😴','😷','🤒','🤕','🤢','🤮','🥴','😵','🤯','🤠','🥳','🥺','😢','😭','😤','😠','🤬','😈','👿','💀','💩','🤡'],
        '❤️ Herzen': ['❤️','🧡','💛','💚','💙','💜','🖤','🤍','🤎','💔','❣️','💕','💞','💓','💗','💖','💘','💝','💟'],
        '👍 Hände': ['👍','👎','👌','✌️','🤞','🤟','🤘','🤙','👈','👉','👆','👇','☝️','👋','🤚','🖐️','✋','🖖','👏','🙌','🤝','🙏','✍️','💪','🦾'],
        '✨ Symbole': ['✨','🌟','⭐','🔥','💫','🎉','🎊','🎈','🎁','🏆','🥇','🎯','🚀','💡','📌','✅','❌','⚠️','🔔','🔒','🔓','💻','📱','⌚','📷','🎵','🎶','🎧','📢','💬','👀','🧠','⚡','🌈','☀️','🌙','❄️','🍀','🌸','🌺','🌻','🍎','🍕','☕','🍺','🥂','🍾']
    };
    let emojiPickerBuilt = false;
    function buildEmojiPicker() {
        if (emojiPickerBuilt) return;
        const picker = document.getElementById('emoji-picker');
        const tabs = document.createElement('div');
        tabs.className = 'emoji-picker-tabs';
        const grid = document.createElement('div');
        grid.className = 'emoji-picker-grid';
        grid.id = 'emoji-picker-grid';
        const cats = Object.keys(EMOJI_CATEGORIES);
        cats.forEach((cat, i) => {
            const btn = document.createElement('button');
            btn.className = 'emoji-picker-tab' + (i === 0 ? ' active' : '');
            btn.textContent = cat;
            btn.onclick = (e) => { e.stopPropagation(); showEmojiCategory(cat); };
            tabs.appendChild(btn);
        });
        picker.appendChild(tabs);
        picker.appendChild(grid);
        emojiPickerBuilt = true;
        showEmojiCategory(cats[0]);
    }
    function showEmojiCategory(cat) {
        const grid = document.getElementById('emoji-picker-grid');
        grid.innerHTML = '';
        EMOJI_CATEGORIES[cat].forEach(em => {
            const b = document.createElement('button');
            b.textContent = em;
            b.onclick = (e) => { e.stopPropagation(); insertEmoji(em); };
            grid.appendChild(b);
        });
        document.querySelectorAll('.emoji-picker-tab').forEach(t => t.classList.toggle('active', t.textContent === cat));
    }
    function toggleEmojiPicker(e) {
        if (e) e.stopPropagation();
        buildEmojiPicker();
        document.getElementById('emoji-picker').classList.toggle('open');
    }
    function insertEmoji(em) {
        const ta = document.getElementById('task');
        const start = ta.selectionStart || 0;
        const end = ta.selectionEnd || 0;
        ta.value = ta.value.slice(0, start) + em + ta.value.slice(end);
        ta.focus();
        const pos = start + em.length;
        ta.setSelectionRange(pos, pos);
        autoGrowTask();
    }

    // --- Auto-Smiley-Ersatz: Text emoticons -> echte Emojis ---
    const SMILEY_MAP = [
        // Herzen & Symbole
        ['<//3', '💔'], ['</3', '💔'], ['<3', '❤️'],
        ['@};-', '🌹'],

        // Weinen & Rührung (mit : und ;)
        [":'-(", '😢'], [":'(", '😢'], [";'-(", '😢'], [";'(", '😢'],
        [":'-)", '🥲'], [":')", '🥲'], [";'-)", '🥲'], [";')", '🥲'],
        ['T_T', '😢'], ["'>'<", '😭'],

        // Lachen, Grinsen, Zwinkern
        [':-D', '😄'], [':D', '😄'], ['xD', '😆'], ['XD', '😆'],
        ['^_^', '😆'],
        [';-)', '😉'], [';)', '😉'],
        [':-)', '😊'], [':)', '😊'], ['(:', '😊'],
        ["':)", '😎'], ['B-)', '😎'], ['8-)', '🤓'],

        // Zunge, Kuss, Grimassen
        [';-P', '😜'], [';P', '😜'], [';-p', '😜'], [';p', '😜'],
        [':-P', '😛'], [':P', '😛'], [':-p', '😛'], [':p', '😛'],
        [':-*', '😘'],
        [':o)', '🤡'], [':O)', '🤡'],
        [':-O', '😱'], [':-o', '😧'], [':O', '😨'],
        ['x-o', '😵'], ['x-O', '😵'], ['X-O', '😵'],
        ['-_-', '😑'], [':-|', '😐'], [':|', '😐'],
        [':-(', '🙁'], [':(', '🙁'], [';(', '🥲'],

        // Gesten
        ['(y)', '👍'], ['(n)', '👎']
    ];

    const LATEX_ARROW_MAP = [
        ['$\\leftrightarrow$', '↔'], ['$\\Leftrightarrow$', '⇔'],
        ['$\\updownarrow$', '↕'],    ['$\\Updownarrow$', '⇕'],
        ['$\\rightarrow$', '→'],     ['$\\Rightarrow$', '⇒'],
        ['$\\leftarrow$', '←'],      ['$\\Leftarrow$', '⇐'],
        ['$\\uparrow$', '↑'],        ['$\\Uparrow$', '⇑'],
        ['$\\downarrow$', '↓'],      ['$\\Downarrow$', '⇓']
    ];

    function escapeRegex(str) {
        return str.replace(/[.*+?^${}()|[\]\\\/-]/g, '\\$&');
    }

    // Einmalig kompilierte Regex-Eintraege (Reihenfolge wie in SMILEY_MAP).
    // Lookbehind/Lookahead verbrauchen keine Zeichen, daher werden auch Smileys
    // erkannt, die nur durch ein einzelnes Leerzeichen getrennt sind (":) :)").
    // live:   Smiley nur zwischen (Zeilenanfang|Whitespace) und Whitespace
    // render: Smiley nur zwischen (Zeilenanfang|Whitespace) und (Zeilenende|Whitespace|Satzzeichen)
    const SMILEY_REGEXES = SMILEY_MAP.map(([ascii, emoji]) => {
        const esc = escapeRegex(ascii);
        return {
            emoji,
            live: new RegExp('(?<=^|\\s)' + esc + '(?=\\s)', 'g'),
            send: new RegExp('(?<=^|\\s)' + esc + '(?=\\s|$)', 'g'),
            render: new RegExp('(?<=^|\\s)' + esc + '(?=$|\\s|[.,!?;:])', 'g')
        };
    });

    // atEnd=true (beim Absenden): Smileys direkt am Textende werden ebenfalls ersetzt.
    function replaceSmileys(atEnd = false) {
        const ta = document.getElementById('task');
        if (!ta) return;
        let val = ta.value;
        let pos = ta.selectionStart;
        for (const entry of SMILEY_REGEXES) {
            val = val.replace(atEnd ? entry.send : entry.live, (match, offset) => {
                const start = offset;                          // Beginn des Smileys
                const end = offset + match.length;             // Ende des Smileys
                const delta = entry.emoji.length - match.length;
                if (pos >= end) {
                    pos += delta;
                } else if (pos > start) {
                    pos = start + entry.emoji.length;
                }
                return entry.emoji;
            });
        }
        if (val !== ta.value) {
            ta.value = val;
            ta.setSelectionRange(pos, pos);
        }
    }
    document.addEventListener('click', (e) => {
        const picker = document.getElementById('emoji-picker');
        if (picker && picker.classList.contains('open') && !picker.contains(e.target) && !e.target.closest('#emoji-btn')) {
            picker.classList.remove('open');
        }
    });
    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            const picker = document.getElementById('emoji-picker');
            if (picker) picker.classList.remove('open');
        }
    });

    function handleKeyPress(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            replaceSmileys(true);
            if (!isGenerating) {
                runTask(false);
            } else {
                enqueueCurrentInput();
            }
        }
    }

    // --- Formatierung für Token- & Kontext-Anzeige ---
    function formatTokenCount(n) {
        if (n == null) return '';
        if (n >= 1000) {
            return (n / 1000).toFixed(1).replace('.', ',') + 'K';
        }
        return String(n);
    }

    function formatCtxLimit(n) {
        if (!n) return '';
        if (n % 1024 === 0) return (n / 1024) + 'K';
        if (n >= 1000) return Math.round(n / 1000) + 'K';
        return String(n);
    }

    // --- Sicheres Markdown-Rendering (Code-Blöcke geschützt) ---
    function escapeHtml(s) {
        return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }

    function highlightCode(code) {
        let h = escapeHtml(code);
        const kwAlt = 'def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|pass|lambda|function|const|let|var|new|this|true|false|null|undefined|echo|sudo|apt|cd|ls|grep|cat|then|fi|do|done';
        const hlRe = new RegExp('(^|\\n)([ \\t]*)(#[^\\n]*|\\/\\/[^\\n]*)|("[^"\\n]*?"|\'[^\'\\n]*?\')|\\b(' + kwAlt + ')\\b|\\b(\\d+\\.?\\d*)\\b', 'g');
        h = h.replace(hlRe, (m, nl, indent, comment, str, k, num) => {
            if (comment !== undefined) return nl + indent + '<span class="tok-com">' + comment.slice(indent.length) + '</span>';
            if (str !== undefined) return '<span class="tok-str">' + str + '</span>';
            if (k !== undefined) return '<span class="tok-kw">' + k + '</span>';
            return '<span class="tok-num">' + num + '</span>';
        });
        return h;
    }

    function renderMarkdownTables(text) {
        const lines = text.split('\n');
        let out = [];
        let i = 0;
        while (i < lines.length) {
            const line = lines[i].trim();
            if (line.startsWith('|') && line.endsWith('|') && i + 1 < lines.length) {
                const sep = lines[i + 1].trim();
                if (/^\|?[\s\-:|]+\|?$/.test(sep) && sep.includes('-')) {
                    const parseRow = (l) => l.trim().replace(/^\||\|$/g, '').split('|').map(c => c.trim());
                    let tbl = '<table class="md-table"><thead><tr>';
                    parseRow(line).forEach(c => tbl += '<th>' + c + '</th>');
                    tbl += '</tr></thead><tbody>';
                    i += 2;
                    while (i < lines.length && lines[i].trim().startsWith('|')) {
                        tbl += '<tr>';
                        parseRow(lines[i]).forEach(c => tbl += '<td>' + c + '</td>');
                        tbl += '</tr>';
                        i++;
                    }
                    tbl += '</tbody></table>';
                    out.push(tbl);
                    continue;
                }
            }
            out.push(lines[i]);
            i++;
        }
        return out.join('\n');
    }

    function renderMarkdownLists(text) {
        const lines = text.split('\n');
        let out = [];
        let inList = false;
        for (const line of lines) {
            const m = line.match(/^\s*-\s+(.*)$/);
            if (m) {
                if (!inList) { out.push('<ul>'); inList = true; }
                const isEmoji = /^\p{Extended_Pictographic}/u.test(m[1]);
                out.push(isEmoji ? '<li class="emoji-li">' + m[1] + '</li>' : '<li>' + m[1] + '</li>');
            } else {
                if (inList) { out.push('</ul>'); inList = false; }
                out.push(line);
            }
        }
        if (inList) out.push('</ul>');
        return out.join('\n');
    }

    function renderMarkdownBlocks(text) {
        const lines = text.split('\n');
        let out = [];
        let quoteLines = [];
        const flushQuote = () => {
            if (quoteLines.length) {
                out.push('<blockquote class="md-quote">' + quoteLines.join('\n') + '</blockquote>');
                quoteLines = [];
            }
        };
        for (const line of lines) {
            const q = line.match(/^\s*&gt;\s?(.*)$/);
            if (q) {
                quoteLines.push(q[1]);
            } else {
                flushQuote();
                out.push(/^\s*---+\s*$/.test(line) ? '<hr class="md-hr">' : line);
            }
        }
        flushQuote();
        return out.join('\n');
    }

    function renderFormattedMessage(rawContent, rawThinking, thinkingDone) {
        let htmlPrefix = '';
        if (rawThinking) {
            htmlPrefix = '<div class="thought-box' + (thinkingDone ? ' done' : '') + '"><div class="thought-head" title="Klick zum Auf-/Zuklappen"><span class="thought-label">' + (thinkingDone ? '✅ Denken' : '🧠 Denken') + '</span><span class="thought-pole"></span></div><div class="thought-body">' + escapeHtml(rawThinking.trimStart()) + '</div></div>';
        }

        const placeholders = [];
        const lines = rawContent.split('\n');
        let stripped = [];
        let i = 0;
        while (i < lines.length) {
            const trimmed = lines[i].trim();
            if (trimmed.startsWith('```')) {
                const lang = trimmed.slice(3).trim();
                let codeLines = [];
                i++;
                while (i < lines.length && !lines[i].trim().startsWith('```')) {
                    codeLines.push(lines[i]);
                    i++;
                }
                if (i < lines.length) i++;
                const inner = highlightCode(codeLines.join('\n'));
                const label = lang ? '<div class="md-code-lang">' + escapeHtml(lang) + '</div>' : '';
                const blockHtml = '<div class="md-codeblock-wrap">' + label + '<pre class="md-codeblock">' + inner + '</pre></div>';
                const token = `@@CODEBLOCK_${placeholders.length}@@`;
                placeholders.push({token, html: blockHtml});
                stripped.push(token);
                continue;
            }
            stripped.push(lines[i]);
            i++;
        }

        // 1. Inline-Code auslagern (Inhalt direkt escapen), damit darin nichts ersetzt wird
        let safeText = stripped.join('\n').replace(/`([^`\n]+?)`/g, (_, code) => {
            const token = `@@INLINECODE_${placeholders.length}@@`;
            placeholders.push({token, html: '<code class="md-inline">' + escapeHtml(code) + '</code>'});
            return token;
        });

        // 2. LaTeX-Pfeile und Smileys ersetzen (VOR escapeHtml, damit z.B. <3 noch greift)
        for (const [ascii, replacement] of LATEX_ARROW_MAP) {
            if (safeText.includes(ascii)) {
                safeText = safeText.split(ascii).join(replacement);
            }
        }
        for (const entry of SMILEY_REGEXES) {
            safeText = safeText.replace(entry.render, entry.emoji);
        }

        // Punkt vor " Emoji" entfernen (Auslassungspunkte "..." bleiben erhalten)
        safeText = safeText.replace(/(?<!\.)\. (?=\p{Extended_Pictographic})/gu, ' ');

        // 3. Erst jetzt escapen
        safeText = escapeHtml(safeText);

        safeText = safeText
            .replace(/&lt;think&gt;\s*/g, '<div class="thought-box done"><div class="thought-head"><span class="thought-label">✅ Denken</span><span class="thought-pole"></span></div><div class="thought-body">')
            .replace(/&lt;\/think&gt;/g, '</div></div>');

        safeText = safeText.replace(/\*\*([^*\n]+?)\*\*/g, '<b>$1</b>');
        safeText = safeText.replace(/\*([^*\n]+?)\*/g, '<i>$1</i>');
        safeText = renderMarkdownLists(safeText);
        safeText = renderMarkdownTables(safeText);
        safeText = renderMarkdownBlocks(safeText);

        for (const p of placeholders) {
            safeText = safeText.split(p.token).join(p.html);
        }

        return htmlPrefix + safeText;
    }

    function appendHTML(htmlString) {
        feed.insertAdjacentHTML('beforeend', htmlString);
        autoScroll();
    }

    async function clearHistory() {
        Sound.clear();
        await fetch('/clear', { method: 'POST' });
        feed.innerHTML = '';
        appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">Der Chat-Verlauf wurde geleert. ${AVATAR_NAME} fängt frisch an.</div></div>`);
        taskInput.focus();
    }

    let compressSoundActive = false;
    async function runTask(autoMsg, explicitText = null, explicitFiles = null, displayLabel = null) {
        if (isGenerating) {
            if (!autoMsg) {
                enqueueCurrentInput();
            }
            return;
        }

        const task = explicitText !== null ? explicitText : taskInput.value.trim();
        const filesToSend = explicitFiles !== null ? explicitFiles : attachedFiles.slice();
        if (!task && filesToSend.length === 0) return;

        clearAutoTimer();
        // Bei manueller Nachricht Delay auf Todo-Intervall zurücksetzen (kein 5-Min.-Warten nach Freizeit-Modus)
        if (!autoMsg) {
            autoDelay = TODO_DELAY_MS;
            loopRetryCount = 0; // neuer manueller Auftrag -> Retry-Zähler zurücksetzen
        }

        const visibleText = displayLabel !== null ? displayLabel : task;
        let userMsgHtml = visibleText ? escapeHtml(visibleText) : "";
        let payloadFiles = [];

        filesToSend.forEach(f => {
            if (f.isImage) {
                userMsgHtml += `<div class="img-preview-container"><img src="${f.dataUrl}" class="mini-thumb"><img src="${f.dataUrl}" class="large-preview"></div>`;
            } else {
                userMsgHtml += `<div><i>📁 Datei angehängt: ${escapeHtml(f.name)}</i></div>`;
            }
            payloadFiles.push({
                name: f.name,
                data: f.data,
                isImage: f.isImage
            });
        });

        if (!userMsgHtml) userMsgHtml = "(Nur Datei gesendet)";

        const sentTime = getCurrentTimeHHMM();
        appendHTML(
            autoMsg
                ? `<div class="msg-wrapper user-wrapper"><div class="msg autobot"><div class="msg-head"><b>🤖 Autobot</b><span class="msg-time">${sentTime}</span></div>${userMsgHtml}</div></div>`
                : `<div class="msg-wrapper user-wrapper"><div class="msg user"><div class="msg-head"><b>${escapeHtml(USER_NAME)}</b><span class="msg-time">${sentTime}</span></div>${userMsgHtml}</div></div>`
        );

        if (explicitText === null) { taskInput.value = ''; resetTaskHeight(); }
        if (explicitFiles === null) {
            attachedFiles = [];
            renderBadges();
        }

        spinner.style.display = 'block';
        autoScroll(true);

        currentController = new AbortController();
        setGeneratingState(true);

        let currentMsgNode = null;
        let currentWrapperNode = null;
        let currentStatsNode = null;
        let currentAvatarImg = null;
        let aiBuffer = '';
        let aiThinking = '';
        let aiThinkingDone = false;
        let aiToolStatus = '';
        let aiToolStatusActive = false;
        let loopEventSeen = false;

        const stripAvatarTag = (s) => s.replace(/\[avatar:[a-zA-Z0-9_.-]+\]\s*/g, '');

        // Weiches Mitgleiten des zugeklappten Denk-Tickers (Lerp per requestAnimationFrame)
        const smoothScrollThoughtBody = (body) => {
            if (body._scrollAnimId) return;
            const box = body.closest('.thought-box');
            const step = () => {
                const target = body.scrollWidth - body.clientWidth;
                const diff = target - body.scrollLeft;
                if (box && !box.classList.contains('open') && Math.abs(diff) > 0.5) {
                    // Mindestschritt 1px, damit gerundete scrollLeft-Werte nicht hängen bleiben
                    const move = Math.sign(diff) * Math.min(Math.abs(diff), Math.max(1, Math.abs(diff) * 0.15));
                    body.scrollLeft += move;
                    body._scrollAnimId = requestAnimationFrame(step);
                } else {
                    if (box && !box.classList.contains('open')) body.scrollLeft = target;
                    body._scrollAnimId = null;
                }
            };
            body._scrollAnimId = requestAnimationFrame(step);
        };

        // Persistente Denken-Box: Element wird nur einmal erzeugt, damit die Barberpole-Animation nicht bei jedem Token neu startet
        const ensureThoughtBox = (msgNode, thinking, thinkingDone) => {
            let box = msgNode.querySelector('.thought-box');
            if (!thinking) return box;
            if (!box) {
                box = document.createElement('div');
                box.className = 'thought-box';
                box.innerHTML = '<div class="thought-head" title="Klick zum Auf-/Zuklappen"><span class="thought-label">🧠 Denken</span><span class="thought-pole"></span></div><div class="thought-body"></div>';
                msgNode.querySelector('.content').before(box);
            }
            const body = box.querySelector('.thought-body');
            body.textContent = thinking.trimStart();
            if (box.classList.contains('open')) {
                body.scrollLeft = 0;
            } else {
                box.scrollTop = 0;
                smoothScrollThoughtBody(body);
            }
            box.classList.toggle('done', thinkingDone);
            const lbl = box.querySelector('.thought-label');
            if (lbl) lbl.textContent = thinkingDone ? '✅ Denken' : '🧠 Denken';
            return box;
        };

        const updateCurrentNode = () => {
            if (!currentMsgNode) return;
            let textToRender = aiBuffer;
            const avatarMatch = textToRender.match(/\[avatar:([a-zA-Z0-9_.-]+)\]/);
            if (avatarMatch) {
                if (currentAvatarImg) {
                    let stateName = avatarMatch[1].replace('.png', '');
                    currentAvatarImg.src = avatarSrc(stateName);
                    currentAvatarImg.style.display = 'block';
                }
                textToRender = stripAvatarTag(textToRender);
            }
            let rendered = renderFormattedMessage(textToRender, '', aiThinkingDone);
            if (!textToRender.trim() && aiToolStatus) {
                const cls = aiToolStatusActive ? 'tool-status-note pulse' : 'tool-status-note';
                const escapedStatus = escapeHtml(aiToolStatus).replace(/^(\p{Extended_Pictographic}\uFE0F?\s*)/u, '<span class="status-emoji">$1</span>');
                const statusHtml = `<span class="${cls}">${escapedStatus}</span>`;
                rendered = rendered ? rendered + statusHtml : statusHtml;
            }
            currentMsgNode.querySelector('.content').innerHTML = rendered || '<span class="pulse">...</span>';
            streamingThoughtBox = ensureThoughtBox(currentMsgNode, aiThinking, aiThinkingDone);
            autoScroll();
        };

        try {
            const res = await fetch('/run', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    task: task,
                    auto: !!autoMsg,
                    files: payloadFiles,
                    model: document.getElementById('model-select').value || DEFAULT_MODEL,
                    think: document.getElementById('think-toggle').checked,
                    think_supported: currentModelSupportsThinking,
                    context: parseInt(document.getElementById('ctx-select').value, 10),
                    temperature: parseFloat(document.getElementById('temp-input').value),
                    timeout: parseInt(document.getElementById('timeout-input').value, 10),
                    use_cmd: document.getElementById('cmd-toggle').checked,
                    use_web: document.getElementById('web-toggle').checked,
                }),
                signal: currentController.signal
            });

            const reader = res.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';

            while (true) {
                const {done, value} = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, {stream: true});
                let lines = buffer.split('\n');
                buffer = lines.pop();

                for (let line of lines) {
                    if (!line.trim()) continue;
                    let data = JSON.parse(line);

                    // Denken-Box sofort als abgeschlossen markieren, sobald der Denk-Stream endet
                    if ((data.type === 'token' || data.type === 'msg_status' || data.type === 'done') && aiThinking && !aiThinkingDone) {
                        aiThinkingDone = true;
                        if (streamingThoughtBox) { streamingThoughtBox.classList.add('done'); const lbl = streamingThoughtBox.querySelector('.thought-label'); if (lbl) lbl.textContent = '✅ Denken'; }
                    }

                    if (data.type === 'start_msg') {
                        currentStep = data.step != null ? data.step : null;
                        currentMaxSteps = data.max_steps != null ? data.max_steps : null;
                        aiBuffer = '';
                        aiThinking = '';
                        aiThinkingDone = false;
                        currentThoughtOpen = false;
                        streamingThoughtBox = null;
                        aiToolStatus = '';
                        aiToolStatusActive = false;
                        currentWrapperNode = document.createElement('div');
                        currentWrapperNode.className = 'msg-wrapper ai-wrapper avatar-wrap';

                        currentAvatarImg = document.createElement('img');
                        currentAvatarImg.className = 'avatar-img';
                        currentAvatarImg.src = avatarSrc('neutral');
                        currentAvatarImg.onerror = function() {
                            this.onerror = null;
                            this.src = avatarSrc('neutral');
                            const wrap = this.parentElement;
                            if (wrap && !wrap.querySelector('.avatar-fallback-badge')) {
                                const badge = document.createElement('span');
                                badge.className = 'avatar-fallback-badge';
                                badge.textContent = '⚠️';
                                badge.title = 'Unbekannter Avatar-State – Fallback auf neutral';
                                wrap.style.position = 'relative';
                                wrap.appendChild(badge);
                            }
                        };

                        currentMsgNode = document.createElement('div');
                        currentMsgNode.className = 'msg ai';
                        const msgTime = getCurrentTimeHHMM();
                        currentMsgNode.innerHTML = `<div class="msg-head"><b>${escapeHtml(AVATAR_NAME)}</b><span class="msg-time">${msgTime}</span></div><div class="content"><span class="pulse">...</span></div><div class="msg-stats"></div>`;
                        currentStatsNode = currentMsgNode.querySelector('.msg-stats');
                        if (currentStatsNode) currentStatsNode.textContent = stepLabel();
                        currentWrapperNode.appendChild(currentAvatarImg);
                        currentWrapperNode.appendChild(currentMsgNode);
                        feed.appendChild(currentWrapperNode);
                        autoScroll();

                    } else if (data.type === 'thinking') {
                        aiThinking += data.text;
                        Sound.thinkTick();
                        updateCurrentNode();

                    } else if (data.type === 'token') {
                        aiBuffer += data.text;
                        aiThinkingDone = true;
                        Sound.writeTick();
                        updateCurrentNode();

                    } else if (data.type === 'stats') {
                        if (data.step != null) {
                            currentStep = data.step;
                            currentMaxSteps = data.max_steps != null ? data.max_steps : null;
                        }
                        if (currentStatsNode && data.tps != null) {
                            const tpsStr = Number(data.tps).toFixed(1).replace('.', ',');
                            if (data.final) {
                                const parts = [`${tpsStr} tok/s`];
                                if (data.tokens) parts.push(`${data.tokens} tok`);
                                if (data.duration_s != null) parts.push(`${Number(data.duration_s).toFixed(1).replace('.', ',')} s`);
                                if (data.prompt_tokens) {
                                    const usedTotal = data.prompt_tokens + (data.tokens || 0);
                                    const limitStr = data.context_limit ? ` / ${formatCtxLimit(data.context_limit)}` : '';
                                    parts.push(`Kontext: ${formatTokenCount(usedTotal)}${limitStr}`);
                                }
                                if (stepLabel()) parts.push(stepLabel());
                                currentStatsNode.textContent = parts.join(' · ');
                            } else {
                                currentStatsNode.textContent = stepLabel() ? `~${tpsStr} tok/s · ${stepLabel()}` : `~${tpsStr} tok/s`;
                            }
                        }

                    } else if (data.type === 'compress_status') {
                        const elId = `compress-${data.id}`;
                        let node = document.getElementById(elId);
                        if (!node) {
                            const wrapper = document.createElement('div');
                            wrapper.className = 'msg-wrapper compress-wrapper';
                            node = document.createElement('div');
                            node.id = elId;
                            node.className = 'msg compress';
                            wrapper.appendChild(node);
                            feed.appendChild(wrapper);
                        }
                        node.textContent = data.text || '';
                        node.classList.toggle('pulse', !!data.active);
                        if (data.active) {
                            compressSoundActive = true;
                            Sound.compressStart();
                        } else if (compressSoundActive) {
                            compressSoundActive = false;
                            Sound.compressStop();
                            Sound.compressDone();
                        }
                        autoScroll();

                    } else if (data.type === 'msg_status') {
                        aiToolStatus = data.text || '';
                        aiToolStatusActive = !!data.active;
                        updateCurrentNode();

                    } else if (data.type === 'loop_detected') {
                        loopEventSeen = true;
                        const count = data.count || 3;
                        const tools = data.tools || 'Tool';
                        handleLoopRetry(
                            `<div class="msg-wrapper system-wrapper"><div class="msg system">🔁 Loop-Detection: ${count}x identischer Tool-Call (${escapeHtml(tools)}) – Vorgang gestoppt, Autobot greift ein (Versuch ${loopRetryCount + 1}/${MAX_LOOP_RETRIES}).</div></div>`,
                            (attempt) => `AUTO-MODUS: Loop-Detection (Versuch ${attempt}/${MAX_LOOP_RETRIES}) – du hast ${count}x hintereinander denselben Tool-Call (${tools}) mit identischen Parametern ausgeführt. Dieser Weg funktioniert so nicht. Wiederhole diesen Aufruf NICHT noch einmal. Geh die gesamte Kette jetzt einmal schrittweise von vorne bis hinten durch, prüfe die Ursache, verwirf ggf. deine bisherige Annahme oder nutze ein anderes Tool – oder brich sauber ab und erkläre dem User kurz, woran du gerade hängst.`
                        );

                    } else if (data.type === 'repetition_loop') {
                        loopEventSeen = true;
                        const srcLabel = data.source === 'content' ? 'Text' : 'Denken';
                        handleLoopRetry(
                            `<div class="msg-wrapper system-wrapper"><div class="msg system">🔁 Endlosschleife im ${srcLabel} erkannt (Textblock mehrfach wörtlich wiederholt) – Vorgang abgebrochen, Versuch verworfen (Versuch ${loopRetryCount + 1}/${MAX_LOOP_RETRIES}).</div></div>`,
                            (attempt) => `AUTO-MODUS: Endlosschleife im Denken/Text erkannt und abgebrochen (Versuch ${attempt}/${MAX_LOOP_RETRIES}) – du hast dich im Kreis gedreht und denselben Gedankengang mehrfach wortwörtlich wiederholt. Dein abgebrochener Versuch wurde verworfen. Denke jetzt extrem kurz und direkt (maximal wenige Sätze), grübele nicht weiter über Widersprüche nach, sondern mach genau EINEN konkreten nächsten Schritt (Tool ausführen oder dem User ehrlich melden, was unklar ist).`
                        );

                    } else if (data.type === 'system') {
                        appendHTML(data.html);

                    } else if (data.type === 'tool_start') {
                        Sound.tool();
                        const wrapper = document.createElement('div');
                        wrapper.className = 'msg-wrapper system-wrapper';
                        const node = document.createElement('div');
                        node.id = `tool-${data.id}`;
                        node.className = 'msg system tool-msg';
                        const detailEl = document.createElement('div');
                        detailEl.className = 'tool-detail clamped';
                        detailEl.textContent = data.detail || '';
                        node.appendChild(detailEl);
                        wrapper.appendChild(node);
                        feed.appendChild(wrapper);
                        initToolDetailToggle(node);
                        autoScroll();

                    } else if (data.type === 'tool_output') {
                        const node = document.getElementById(`tool-${data.id}`);
                        const out = (data.output || '').trim();
                        if (node && out) {
                            const lineCount = out.split('\n').length;
                            const details = document.createElement('details');
                            details.className = 'tool-output-details';
                            const summary = document.createElement('summary');
                            const lineLabel = `${lineCount} ${lineCount === 1 ? 'Zeile' : 'Zeilen'}`;
                            summary.textContent = `▶\uFE0E Ausgabe anzeigen (${lineLabel})`;
                            details.addEventListener('toggle', () => {
                                summary.textContent = details.open
                                    ? `▼ Ausgabe ausblenden (${lineLabel})`
                                    : `▶\uFE0E Ausgabe anzeigen (${lineLabel})`;
                            });
                            const pre = document.createElement('pre');
                            pre.className = 'tool-output-pre';
                            pre.textContent = out;
                            details.appendChild(summary);
                            details.appendChild(pre);
                            node.appendChild(details);
                            autoScroll();
                        }

                    }
                }
            }
            if (!loopEventSeen) loopRetryCount = 0; // erfolgreicher Abschluss ohne Loop
        } catch (err) {
            if (err.name === 'AbortError') {
                if (currentMsgNode && !stripAvatarTag(aiBuffer).trim()) {
                    aiToolStatus = '🛑 Abgebrochen';
                    aiToolStatusActive = false;
                    updateCurrentNode();
                }
                appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">🛑 Vorgang durch User hart abgebrochen.</div></div>`);
                fetch('/stop', { method: 'POST' });
            } else {
                if (currentMsgNode && !stripAvatarTag(aiBuffer).trim()) {
                    aiToolStatus = '⚠️ Verbindungsfehler';
                    aiToolStatusActive = false;
                    updateCurrentNode();
                }
                appendHTML(`<div class="msg-wrapper system-wrapper"><div class="msg system">Verbindungsfehler.</div></div>`);
                scheduleConnectionErrorRecovery();
            }
        } finally {
            compressSoundActive = false;
            Sound.compressStop();
            setGeneratingState(false);
            Sound.msgDone();
            spinner.style.display = 'none';
            if (streamingThoughtBox) { streamingThoughtBox.classList.add('done'); const lbl = streamingThoughtBox.querySelector('.thought-label'); if (lbl) lbl.textContent = '✅ Denken'; }
            if (currentMsgNode) {
                if (aiToolStatusActive) {
                    aiToolStatusActive = false;
                } else if (!stripAvatarTag(aiBuffer).trim() && !aiToolStatus) {
                    aiToolStatus = aiThinking ? '💭 Nur Gedankengang' : '⚠️ Keine Antwort';
                    aiToolStatusActive = false;
                }
                updateCurrentNode();
            }
            if (queuedMessages.length > 0) {
                const next = queuedMessages.shift();
                if (next.noticeEl) {
                    next.noticeEl.remove();
                    next.noticeEl = null;
                }
                renderQueueBadges();
                setTimeout(() => runTask(next.auto, next.text, next.files), 300);
            } else if (autoMode) {
                scheduleAutoTimer();
            }
            taskInput.focus();
        }
    }

    // =========================================
    // Event-Listener (Inline-Handler entfernt)
    // =========================================
    document.addEventListener('DOMContentLoaded', function() {
        const bind = (id, event, fn) => {
            const el = document.getElementById(id);
            if (el) el.addEventListener(event, fn);
        };
        bind('model-select', 'change', async () => {
            resizeModelSelect();
            saveUiConfig({model: document.getElementById('model-select').value});
            await checkThinkSupport();
        });
        bind('ctx-select', 'change', () => {
            const v = parseInt(document.getElementById('ctx-select').value, 10);
            if (!Number.isNaN(v)) { savedContext = v; saveUiConfig({context: v}); }
        });
        bind('temp-input', 'change', () => saveNumberSetting('temp-input'));
        bind('timeout-input', 'change', () => saveNumberSetting('timeout-input'));
        bind('cmd-toggle', 'change', () => saveToggleSetting('cmd-toggle', 'cmd_enabled'));
        bind('web-toggle', 'change', () => saveToggleSetting('web-toggle', 'web_enabled'));
        const headerBar = document.querySelector('.header-bar');
        if (headerBar && window.ResizeObserver) new ResizeObserver(() => updateHeaderBreak()).observe(headerBar);
        window.addEventListener('resize', updateHeaderBreak);
        updateHeaderBreak();
        bind('think-toggle', 'change', () => toggleThink(true));
        feed.addEventListener('click', (e) => {
            const link = e.target.closest('a[href]');
            if (link) { link.target = '_blank'; link.rel = 'noopener noreferrer'; }
            const box = e.target.closest('.thought-box');
            if (box) {
                box.classList.toggle('open');
                const body = box.querySelector('.thought-body');
                box.scrollTop = 0;
                if (body) {
                    if (body._scrollAnimId) { cancelAnimationFrame(body._scrollAnimId); body._scrollAnimId = null; }
                    body.scrollLeft = box.classList.contains('open') ? 0 : body.scrollWidth;
                }
                if (box === streamingThoughtBox) currentThoughtOpen = box.classList.contains('open');
            }
        });
        bind('sound-toggle', 'change', () => saveSoundSetting());
        bind('sys-toggle', 'change', () => { toggleSys(); saveToggleSetting('sys-toggle', 'sys_enabled'); });
        bind('btn-clear', 'click', () => clearHistory());
        bind('btn-cam', 'click', () => openWebcam());
        bind('header-toggle-tab', 'click', () => { toggleHeaderCollapsed(); Sound.headerToggle(); });
        initColorPicker();
        bind('task', 'input', () => { replaceSmileys(); autoGrowTask(); });
        bind('task', 'keydown', (e) => handleKeyPress(e));
        bind('emoji-btn', 'click', (e) => toggleEmojiPicker(e));
        bind('send-btn', 'click', () => handleButtonClick());
        bind('auto-btn', 'click', () => toggleAutoMode());
        bind('max-steps', 'change', () => saveMaxSteps());
        document.querySelectorAll('.stepper-btn').forEach(btn => {
            btn.addEventListener('click', () => stepNumberInput(btn.dataset.target, parseFloat(btn.dataset.step)));
        });
        bind('max-steps-toggle', 'change', () => saveMaxSteps());
        bind('freizeit-toggle', 'change', () => saveToggleSetting('freizeit-toggle', 'freizeit_enabled'));
        bind('close-webcam-btn', 'click', () => closeWebcam());
        bind('btn-capture', 'click', () => takePicture());
    });

// Hover-Blip für alle Buttons
document.addEventListener('mouseover', (e) => {
    if (e.target.closest('button') || e.target.closest('.toggle-container')) Sound.hover();
});

