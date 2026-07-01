// === Video Transcriber - Frontend ===
const API = {
    transcribe: '/api/transcribe',
    status: id => `/api/status/${id}`,
    translate: '/api/translate',
    summarize: '/api/summarize',
    download: (id, fmt) => `/api/download/${id}.${fmt}`,
    languages: '/api/languages',
    translateLanguages: '/api/translate-languages',
    history: '/api/history',
    load: id => `/api/load/${id}`,
    cookiesStatus: '/api/cookies-status',
    uploadCookies: '/api/upload-cookies',
    refreshCookies: '/api/refresh-cookies',
    testYtDlp: '/api/test-yt-dlp',
    saveTranscription: id => `/api/save-transcription/${id}`
};

// === Stato ===
const state = {
    currentJob: null,
    pollInterval: null,
    transcriptId: null,
    fullText: '',
    segments: [],
    language: 'auto',
    duration: 0,
    summary: null,
    translation: null,
    searchMatches: [],
    uploadedFile: null,
    activeTab: 'url'
};

// === Elementi DOM ===
const $ = id => document.getElementById(id);
const form = $('transcribeForm');
const urlInput = $('urlInput');
const fileInput = $('fileInput');
const uploadZone = $('uploadZone');
const fileInfo = $('fileInfo');
const fileName = $('fileName');
const fileSize = $('fileSize');
const clearFileBtn = $('clearFileBtn');
const modelSelect = $('modelSelect');
const languageSelect = $('languageSelect');
const submitBtn = $('submitBtn');
const progressCard = $('progressCard');
const progressFill = $('progressFill');
const progressPercent = $('progressPercent');
const progressMessage = $('progressMessage');
const progressTitle = $('progressTitle');
const spinner = $('spinner');
const resultCard = $('resultCard');
const transcriptBox = $('transcriptBox');
const segmentsList = $('segmentsList');
const summaryText = $('summaryText');
const keywordsList = $('keywordsList');
const summaryBox = $('summaryBox');
const translateTarget = $('translateTarget');
const translateBtn = $('translateBtn');
const translateResult = $('translateResult');
const translateText = $('translateText');
const saveEditedBtn = $('saveEditedBtn');

// === Init ===
document.addEventListener('DOMContentLoaded', async () => {
    await loadLanguages();
    await loadTranslateLanguages();
    await checkCookiesStatus();
    setupListeners();
    setupUploadListeners();
    setupTabsListeners();
    setupDiagnosisListeners();
    setupDownloadListeners();
    setupSaveEditedListener();
});

async function checkCookiesStatus() {
    // Banner is already green by default for Chrome
}

async function loadLanguages() {
    try {
        const res = await fetch(API.languages);
        const data = await res.json();
        data.transcription
            .filter(l => l.code !== 'auto')
            .forEach(l => {
                const opt = document.createElement('option');
                opt.value = l.code;
                opt.textContent = l.name;
                languageSelect.appendChild(opt);
            });
    } catch (e) {
        console.error('Errore caricamento lingue:', e);
    }
}

async function loadTranslateLanguages() {
    try {
        const res = await fetch(API.translateLanguages);
        const langs = await res.json();
        langs.forEach(l => {
            const opt = document.createElement('option');
            opt.value = l.code;
            opt.textContent = l.name;
            if (l.code === 'it') opt.selected = true;
            translateTarget.appendChild(opt);
        });
    } catch (e) {
        console.error('Errore caricamento lingue traduzione:', e);
    }
}

function setupTabsListeners() {
    // Form tabs (url vs upload)
    document.querySelectorAll('[data-tab].tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;
            state.activeTab = tabId;
            
            // Update active button
            document.querySelectorAll('[data-tab].tab-btn').forEach(b => {
                b.classList.remove('active');
            });
            btn.classList.add('active');
            
            // Show active content
            document.querySelectorAll('.tab-content[id^="tab-"]').forEach(c => {
                c.classList.remove('active');
            });
            $(`tab-${tabId}`).classList.add('active');
        });
    });
}

function setupUploadListeners() {
    uploadZone.addEventListener('click', () => fileInput.click());
    
    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
    });
    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('drag-over');
    });
    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        if (e.dataTransfer.files.length > 0) {
            handleFileSelect(e.dataTransfer.files[0]);
        }
    });
    
    fileInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleFileSelect(e.target.files[0]);
        }
    });
    
    clearFileBtn.addEventListener('click', () => {
        state.uploadedFile = null;
        fileInfo.classList.add('hidden');
        fileInput.value = '';
    });
}

function handleFileSelect(file) {
    state.uploadedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    fileInfo.classList.remove('hidden');
}

function formatFileSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function setupSaveEditedListener() {
    saveEditedBtn.addEventListener('click', async () => {
        try {
            await fetch(API.saveTranscription(state.transcriptId), {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    text: transcriptBox.value
                })
            });
            state.fullText = transcriptBox.value;
            showToast('Salvato!', 'success');
        } catch (e) {
            showToast('Errore salvataggio', 'error');
        }
    });
}

function setupDownloadListeners() {
    document.querySelectorAll('.download-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const fmt = btn.dataset.fmt;
            window.location.href = API.download(state.transcriptId, fmt);
        });
    });
}

function setupDiagnosisListeners() {
    $('showDiagnose').addEventListener('click', (e) => {
        e.preventDefault();
        openDiagnose();
    });
    $('closeDiagnose').addEventListener('click', () =>
        $('diagnoseModal').classList.add('hidden'));
    document.querySelectorAll('#diagnoseModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => $('diagnoseModal').classList.add('hidden'));
    });
    
    $('showTest').addEventListener('click', (e) => {
        e.preventDefault();
        $('testModal').classList.remove('hidden');
        $('testUrlInput').value = urlInput.value || '';
    });
    $('closeTest').addEventListener('click', () =>
        $('testModal').classList.add('hidden'));
    document.querySelectorAll('#testModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => $('testModal').classList.add('hidden'));
    });
    $('runTestBtn').addEventListener('click', runYtDlpTest);
}

function setupListeners() {
    // Submit form
    form.addEventListener('submit', handleSubmit);

    // Esempi URL
    document.querySelectorAll('.example-chip').forEach(chip => {
        chip.addEventListener('click', () => {
            urlInput.value = chip.dataset.url;
            urlInput.focus();
        });
    });

    // Tab
    document.querySelectorAll('.tab').forEach(tab => {
        tab.addEventListener('click', () => switchTab(tab.dataset.tab));
    });

    // Copy
    $('copyBtn').addEventListener('click', () => copyToClipboard(state.fullText, 'Testo copiato!'));

    // Search
    $('searchBtn').addEventListener('click', () => {
        const bar = $('searchBar');
        bar.classList.toggle('hidden');
        if (!bar.classList.contains('hidden')) $('searchInput').focus();
    });
    $('searchInput').addEventListener('input', handleSearch);

    // Riassunto
    $('generateSummaryBtn').addEventListener('click', generateSummary);

    // Traduzione
    $('translateBtn').addEventListener('click', handleTranslate);
    $('copyTranslationBtn').addEventListener('click', () =>
        copyToClipboard(state.translation, 'Traduzione copiata!'));

    // History modal
    $('historyBtn').addEventListener('click', openHistory);
    $('closeHistory').addEventListener('click', () =>
        $('historyModal').classList.add('hidden'));
    document.querySelectorAll('#historyModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => $('historyModal').classList.add('hidden'));
    });

    // Cookies upload
    $('cookiesFile').addEventListener('change', uploadCookies);
    $('refreshCookiesBtn').addEventListener('click', refreshCookiesFromChrome);

    // Help modal
    $('showCookiesHelp').addEventListener('click', (e) => {
        e.preventDefault();
        $('helpModal').classList.remove('hidden');
    });
    $('closeHelp').addEventListener('click', () =>
        $('helpModal').classList.add('hidden'));
    document.querySelectorAll('#helpModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => $('helpModal').classList.add('hidden'));
    });

    // Diagnose modal
    $('showDiagnose').addEventListener('click', (e) => {
        e.preventDefault();
        openDiagnose();
    });
    $('closeDiagnose').addEventListener('click', () =>
        $('diagnoseModal').classList.add('hidden'));
    document.querySelectorAll('#diagnoseModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => $('diagnoseModal').classList.add('hidden'));
    });

    // Test modal listeners
    setupTestModalListeners();
}

async function openDiagnose() {
    $('diagnoseModal').classList.remove('hidden');
    const content = $('diagnoseContent');
    content.innerHTML = '<p class="empty-state">Caricamento diagnostica...</p>';

    try {
        const res = await fetch('/api/diagnose');
        const diag = await res.json();

        let html = '<div style="font-family: monospace; font-size: 13px; line-height: 1.8;">';
        html += `<div><strong>yt-dlp:</strong> ${diag.yt_dlp_exists ? '✓' : '✗'} ${diag.yt_dlp_path}<br>`;
        html += `&nbsp;&nbsp;&nbsp;Versione: <code>${diag.yt_dlp_version || '?'}</code></div>`;
        html += `<div><strong>ffmpeg:</strong> ${diag.ffmpeg_available ? '✓ disponibile' : '✗ NON installato'}</div>`;
        html += `<div><strong>cookies.txt:</strong> ${diag.cookies_file_exists ? '✓ presente' : '✗ assente'} `;
        html += `(${diag.cookies_file_size} bytes)</div>`;
        html += `<div><strong>Cookies usati:</strong> <code>${(diag.cookies_args_used || []).join(' ') || 'NESSUNO'}</code></div>`;

        if (diag.test_url_provided) {
            const result = diag.test_result || '';
            const ok = result === 'OK';
            html += `<div style="margin-top:12px;padding:10px;background:${ok ? 'rgba(16,185,129,0.1)' : 'rgba(239,68,68,0.1)'};border-radius:6px;">`;
            html += `<strong>Test URL:</strong> ${ok ? '✓ ' + (diag.test_title || '') : '✗ ' + escapeHtml(result)}`;
            html += `</div>`;
        }
        html += '</div>';

        if (!diag.ffmpeg_available || !diag.cookies_file_exists) {
            html += '<p style="margin-top:16px;color:var(--warning);">';
            if (!diag.ffmpeg_available) html += '⚠ Installa ffmpeg: <code>sudo apt install ffmpeg</code><br>';
            if (!diag.cookies_file_exists) html += '⚠ Per TikTok: carica un cookies.txt valido';
            html += '</p>';
        }

        content.innerHTML = html;
    } catch (e) {
        content.innerHTML = `<p style="color:var(--error);">Errore: ${escapeHtml(e.message)}</p>`;
    }
}

function setupTestModalListeners() {
    // Show test modal
    const showTestLink = document.getElementById('showTest');
    if (showTestLink) {
        showTestLink.addEventListener('click', (e) => {
            e.preventDefault();
            document.getElementById('testModal').classList.remove('hidden');
            document.getElementById('testUrlInput').value = document.getElementById('urlInput').value || '';
        });
    }
    // Close test modal
    document.getElementById('closeTest')?.addEventListener('click', () =>
        document.getElementById('testModal').classList.add('hidden'));
    document.querySelectorAll('#testModal .modal-overlay').forEach(el => {
        el.addEventListener('click', () => document.getElementById('testModal').classList.add('hidden'));
    });
    // Run test button
    document.getElementById('runTestBtn')?.addEventListener('click', runYtDlpTest);
}

async function runYtDlpTest() {
    const btn = document.getElementById('runTestBtn');
    const content = document.getElementById('testContent');
    const testUrl = document.getElementById('testUrlInput').value.trim();
    const originalText = btn.innerHTML;

    if (!testUrl) {
        showToast('Inserisci un URL', 'error');
        return;
    }

    btn.disabled = true;
    btn.innerHTML = 'Test in corso...';
    content.innerHTML = '<p class="empty-state">Eseguendo test...</p>';

    try {
        const res = await fetch('/api/test-yt-dlp', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ url: testUrl })
        });
        const data = await res.json();

        const lines = [];
        lines.push(`<strong style="color:${data.success ? 'var(--success)' : 'var(--error)'}">${data.success ? '✓ TEST RIUSCITO!' : '✗ TEST FALLITO!'}</strong>`);
        lines.push(`<br>Codice ritorno: ${data.return_code}`);
        if (data.cmd) {
            lines.push('<br><strong>Comando:</strong><br><pre style="padding:8px; background:var(--bg); margin:8px 0; border-radius:4px; overflow:auto;">' + escapeHtml(data.cmd.join(' ')) + '</pre>');
        }
        if (data.stdout) {
            lines.push('<br><strong>STDOUT:</strong><br><pre style="padding:8px; background:var(--bg); margin:8px 0; border-radius:4px; overflow:auto; white-space:pre-wrap;">' + escapeHtml(data.stdout) + '</pre>');
        }
        if (data.stderr) {
            lines.push('<br><strong>STDERR:</strong><br><pre style="padding:8px; background:var(--bg); margin:8px 0; border-radius:4px; overflow:auto; white-space:pre-wrap; color:var(--error);">' + escapeHtml(data.stderr) + '</pre>');
        }
        content.innerHTML = lines.join('');
    } catch (err) {
        content.innerHTML = `<p style="color:var(--error);">Errore: ${escapeHtml(err.message)}</p>`;
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

async function uploadCookies(e) {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('cookies_file', file);

    const status = $('cookiesStatus');
    status.textContent = 'Caricamento...';
    status.style.color = 'var(--warning)';

    try {
        const res = await fetch(API.uploadCookies, {
            method: 'POST',
            body: formData
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        status.textContent = '✓ Cookies caricati';
        status.style.color = 'var(--success)';
        const banner = $('authBanner');
        banner.classList.add('success');
        banner.querySelector('.auth-info strong').textContent =
            'Cookies configurati. Funziona anche per TikTok e video privati.';
        showToast('Cookies caricati con successo!');
    } catch (err) {
        status.textContent = '✗ Errore';
        status.style.color = 'var(--error)';
        showToast('Errore: ' + err.message, 'error');
    }
}

async function refreshCookiesFromChrome() {
    const btn = $('refreshCookiesBtn');
    const status = $('cookiesStatus');
    btn.disabled = true;
    const originalText = btn.innerHTML;
    btn.innerHTML = 'Lettura...';
    status.textContent = 'Lettura Chrome...';
    status.style.color = 'var(--warning)';

    try {
        const res = await fetch(API.refreshCookies, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({})
        });
        const data = await res.json();
        if (!data.success) throw new Error(data.error || 'Errore sconosciuto');

        status.textContent = `✓ ${data.count} cookies (${data.source})`;
        status.style.color = 'var(--success)';
        const banner = $('authBanner');
        banner.classList.add('success');
        banner.querySelector('.auth-info strong').textContent =
            `Cookies aggiornati da Chrome (${data.count} cookies). Funziona anche per TikTok.`;
        showToast(`✓ ${data.message}`);
    } catch (err) {
        status.textContent = '✗ Chrome non accessibile';
        status.style.color = 'var(--error)';
        showToast('Errore: ' + err.message + '. Assicurati di aver fatto login su TikTok nel browser.', 'error');
    } finally {
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

// === Submit & polling ===
async function handleSubmit(e) {
    e.preventDefault();
    
    if (state.activeTab === 'upload' && !state.uploadedFile) {
        showToast('Seleziona un file!', 'error');
        return;
    }
    if (state.activeTab === 'url' && !urlInput.value.trim()) {
        showToast('Inserisci un URL!', 'error');
        return;
    }

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<div class="spinner" style="position:static;width:18px;height:18px;border-width:2px;"></div> Elaborazione...';
    progressCard.classList.remove('hidden');
    resultCard.classList.add('hidden');
    resetProgress();

    try {
        let data;
        if (state.activeTab === 'upload') {
            const formData = new FormData();
            formData.append('file', state.uploadedFile);
            formData.append('model_size', modelSelect.value);
            formData.append('language', languageSelect.value);
            
            const res = await fetch(API.transcribe, {
                method: 'POST',
                body: formData
            });
            data = await res.json();
        } else {
            const res = await fetch(API.transcribe, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    url: urlInput.value.trim(),
                    model_size: modelSelect.value,
                    language: languageSelect.value
                })
            });
            data = await res.json();
        }
        
        if (data.error) throw new Error(data.error);

        state.currentJob = data.job_id;
        startPolling(data.job_id);
    } catch (err) {
        showError(err.message);
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg><span>Trascrivi</span>';
    }
}

function startPolling(jobId) {
    if (state.pollInterval) clearInterval(state.pollInterval);
    state.pollInterval = setInterval(async () => {
        try {
            const res = await fetch(API.status(jobId));
            const job = await res.json();

            updateProgress(job);

            if (job.status === 'completed') {
                clearInterval(state.pollInterval);
                showResult(job);
            } else if (job.status === 'error') {
                clearInterval(state.pollInterval);
                showError(job.message);
            }
        } catch (e) {
            console.error('Polling error:', e);
        }
    }, 1500);
}

function updateProgress(job) {
    progressFill.style.width = job.progress + '%';
    progressPercent.textContent = job.progress + '%';
    progressMessage.textContent = job.message;

    const labels = {
        queued: 'In coda',
        fetching_info: 'Recupero informazioni',
        downloading: 'Download audio',
        transcribing: 'Trascrizione in corso',
        completed: 'Completato!'
    };
    progressTitle.textContent = labels[job.status] || 'Elaborazione';
}

function resetProgress() {
    progressFill.style.width = '0%';
    progressPercent.textContent = '0%';
    progressMessage.textContent = 'Avvio...';
    progressTitle.textContent = 'Elaborazione in corso...';
}

function showResult(job) {
    submitBtn.disabled = false;
    submitBtn.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg><span>Trascrivi</span>';

    progressCard.classList.add('hidden');
    resultCard.classList.remove('hidden');

    state.transcriptId = job.transcript_id;
    state.fullText = job.text;
    state.segments = job.segments || [];
    state.language = job.language;
    state.duration = job.duration;

    // Header
    $('resultTitle').textContent = job.title || 'Trascrizione';
    $('resultLang').textContent = `Lingua: ${languageName(job.language)}`;
    $('resultDuration').textContent = `Durata: ${formatDuration(job.duration)}`;
    const words = (job.text || '').split(/\s+/).filter(Boolean).length;
    $('resultWords').textContent = `Parole: ${words}`;

    // Testo (editor)
    transcriptBox.value = job.text;

    // Segmenti
    renderSegments(job.segments || []);

    // Reset tab secondari
    summaryBox.classList.add('hidden');
    translateResult.classList.add('hidden');

    // Scroll al risultato
    resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function showError(msg) {
    progressCard.classList.add('hidden');
    submitBtn.disabled = false;
    submitBtn.innerHTML = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polygon points="5 3 19 12 5 21 5 3"/></svg><span>Trascrivi Video</span>';
    showToast(msg, 'error');
}

function renderSegments(segments) {
    if (!segments || segments.length === 0) {
        segmentsList.innerHTML = '<p class="empty-state">Nessun segmento con timestamp disponibile.</p>';
        return;
    }
    segmentsList.innerHTML = segments.map(seg => `
        <div class="segment-item">
            <span class="segment-time">${formatTimestamp(seg.start)} → ${formatTimestamp(seg.end)}</span>
            <div class="segment-text">${escapeHtml(seg.text)}</div>
        </div>
    `).join('');
}

// === Tabs ===
function switchTab(tabName) {
    document.querySelectorAll('.tab').forEach(t => {
        t.classList.toggle('active', t.dataset.tab === tabName);
    });
    document.querySelectorAll('.tab-content').forEach(c => {
        c.classList.toggle('active', c.dataset.tab === tabName);
    });
}

// === Search ===
function handleSearch(e) {
    const q = e.target.value.trim();
    const countEl = $('searchCount');

    if (!q) {
        transcriptBox.innerHTML = escapeHtml(state.fullText);
        countEl.textContent = '';
        return;
    }

    const regex = new RegExp(`(${escapeRegex(q)})`, 'gi');
    const matches = (state.fullText.match(regex) || []).length;
    countEl.textContent = matches > 0 ? `${matches} occorrenze` : 'Nessuna corrispondenza';
    transcriptBox.innerHTML = escapeHtml(state.fullText).replace(regex, '<mark>$1</mark>');
}

// === Summary ===
async function generateSummary() {
    const maxSentences = parseInt($('summarySentences').value) || 5;
    const btn = $('generateSummaryBtn');
    btn.disabled = true;
    btn.textContent = 'Generazione...';

    try {
        const res = await fetch(API.summarize, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: state.fullText, max_sentences: maxSentences })
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        summaryText.textContent = data.summary;
        keywordsList.innerHTML = data.keywords.map(k =>
            `<span class="keyword">${escapeHtml(k.word)}<span class="keyword-count">${k.count}</span></span>`
        ).join('');
        summaryBox.classList.remove('hidden');
    } catch (err) {
        showToast('Errore: ' + err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Genera riassunto';
    }
}

// === Translate ===
async function handleTranslate() {
    const targetLang = $('translateTarget').value;
    const btn = $('translateBtn');
    btn.disabled = true;
    btn.textContent = 'Traduzione...';

    try {
        const res = await fetch(API.translate, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: transcriptBox.value, target_lang: targetLang })
        });
        const data = await res.json();
        if (data.error) throw new Error(data.error);

        state.translation = data.translated_text;
        translateText.textContent = data.translated_text;
        translateResult.classList.remove('hidden');
    } catch (err) {
        showToast('Errore traduzione: ' + err.message, 'error');
    } finally {
        btn.disabled = false;
        btn.textContent = 'Traduci';
    }
}

// === History ===
async function openHistory() {
    $('historyModal').classList.remove('hidden');
    const list = $('historyList');
    list.innerHTML = '<p class="empty-state">Caricamento...</p>';

    try {
        const res = await fetch(API.history);
        const items = await res.json();

        if (items.length === 0) {
            list.innerHTML = '<p class="empty-state">Nessuna trascrizione salvata.</p>';
            return;
        }

        list.innerHTML = items.map(item => `
            <div class="history-item" data-id="${item.id}">
                <div class="history-title">${escapeHtml(item.title)}</div>
                <div class="history-meta">
                    <span>🌐 ${languageName(item.language)}</span>
                    <span>⏱️ ${formatDuration(item.duration)}</span>
                    <span>📅 ${new Date(item.created_at).toLocaleDateString('it-IT')}</span>
                </div>
            </div>
        `).join('');

        list.querySelectorAll('.history-item').forEach(el => {
            el.addEventListener('click', () => loadHistoryItem(el.dataset.id));
        });
    } catch (e) {
        list.innerHTML = '<p class="empty-state">Errore caricamento.</p>';
    }
}

async function loadHistoryItem(id) {
    try {
        const res = await fetch(API.load(id));
        const data = await res.json();

        $('historyModal').classList.add('hidden');
        progressCard.classList.add('hidden');
        resultCard.classList.remove('hidden');

        state.transcriptId = id;
        state.fullText = data.text;
        state.segments = data.segments || [];
        state.language = data.language;
        state.duration = data.duration;

        $('resultTitle').textContent = data.title || 'Trascrizione';
        $('resultLang').textContent = `Lingua: ${languageName(data.language)}`;
        $('resultDuration').textContent = `Durata: ${formatDuration(data.duration)}`;
        const words = data.text.split(/\s+/).filter(Boolean).length;
        $('resultWords').textContent = `Parole: ${words}`;

        transcriptBox.textContent = data.text;
        renderSegments(data.segments || []);

        downloadTxt.href = API.download(id, 'txt');
        downloadSrt.href = API.download(id, 'srt');
        downloadJson.href = API.download(id, 'json');

        summaryBox.classList.add('hidden');
        translateResult.classList.add('hidden');

        switchTab('text');
        resultCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
    } catch (e) {
        showToast('Errore caricamento trascrizione', 'error');
    }
}

// === Utilities ===
function formatTimestamp(seconds) {
    if (!seconds || isNaN(seconds)) return '00:00';
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    return h > 0
        ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
        : `${m}:${String(s).padStart(2, '0')}`;
}

function formatDuration(seconds) {
    if (!seconds) return '0:00';
    const h = Math.floor(seconds / 3600);
    const m = Math.floor((seconds % 3600) / 60);
    const s = Math.floor(seconds % 60);
    if (h > 0) return `${h}h ${m}m ${s}s`;
    return `${m}m ${s}s`;
}

function languageName(code) {
    const map = {
        it: 'Italiano', en: 'Inglese', es: 'Spagnolo', fr: 'Francese',
        de: 'Tedesco', pt: 'Portoghese', ru: 'Russo', ja: 'Giapponese',
        zh: 'Cinese', ko: 'Coreano', ar: 'Arabo', hi: 'Hindi'
    };
    return map[code] || (code || 'sconosciuta').toUpperCase();
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function escapeRegex(str) {
    return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

function copyToClipboard(text, msg = 'Copiato!') {
    if (!text) return;
    navigator.clipboard.writeText(text).then(
        () => showToast(msg),
        () => showToast('Errore copia', 'error')
    );
}

function showToast(msg, type = 'info') {
    const toast = document.createElement('div');
    toast.className = 'toast';
    if (type === 'error') toast.style.borderColor = 'var(--error)';
    toast.textContent = msg;
    document.body.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}