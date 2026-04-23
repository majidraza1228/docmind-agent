/* DocMind — document upload + SSE summary client */

const dropZone     = document.getElementById('drop-zone');
const fileInput    = document.getElementById('file-input');
const fileInfo     = document.getElementById('file-info');
const fileName     = document.getElementById('file-name');
const fileSize     = document.getElementById('file-size');
const removeBtn    = document.getElementById('remove-file');
const summarizeBtn = document.getElementById('summarize-btn');
const progressWrap = document.getElementById('progress-bar-wrap');
const progressBar  = document.getElementById('progress-bar');
const resultCard   = document.getElementById('result-card');
const output       = document.getElementById('output');
const statusLine   = document.getElementById('status-line');
const copyBtn      = document.getElementById('copy-btn');
const usageLine    = document.getElementById('usage-line');

const API = '';   // same origin via nginx proxy
let selectedFile = null;
let activeSource = null;

// --- file selection ---

dropZone.addEventListener('click', () => fileInput.click());
dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  const f = e.dataTransfer.files[0];
  if (f) setFile(f);
});
fileInput.addEventListener('change', () => { if (fileInput.files[0]) setFile(fileInput.files[0]); });
removeBtn.addEventListener('click', clearFile);

function setFile(f) {
  selectedFile = f;
  fileName.textContent = f.name;
  fileSize.textContent = formatBytes(f.size);
  fileInfo.classList.add('visible');
  summarizeBtn.disabled = false;
  clearResult();
}

function clearFile() {
  selectedFile = null;
  fileInput.value = '';
  fileInfo.classList.remove('visible');
  summarizeBtn.disabled = true;
}

function formatBytes(n) {
  if (n < 1024) return n + ' B';
  if (n < 1024 * 1024) return (n / 1024).toFixed(1) + ' KB';
  return (n / (1024 * 1024)).toFixed(1) + ' MB';
}

// --- summarize ---

summarizeBtn.addEventListener('click', async () => {
  if (!selectedFile) return;
  if (activeSource) { activeSource.close(); activeSource = null; }

  summarizeBtn.disabled = true;
  setStatus('Uploading…');
  showProgress(30);
  clearResult();

  try {
    const form = new FormData();
    form.append('file', selectedFile);
    const uploadRes = await fetch(`${API}/api/upload`, { method: 'POST', body: form });

    if (!uploadRes.ok) {
      const err = await uploadRes.json().catch(() => ({}));
      throw new Error(err.detail || err.error || `Upload failed (${uploadRes.status})`);
    }

    const { job_id } = await uploadRes.json();
    showProgress(60);
    setStatus('Starting summarization…');

    // open SSE stream
    resultCard.classList.add('visible');
    output.textContent = '';
    usageLine.classList.remove('visible');

    const es = new EventSource(`${API}/api/summarize/${job_id}`);
    activeSource = es;

    es.onmessage = (e) => {
      const msg = JSON.parse(e.data);

      if (msg.type === 'status') {
        setStatus(msg.text);
        showProgress(75);

      } else if (msg.type === 'chunk') {
        output.textContent += msg.text;
        showProgress(90);
        setStatus('');

      } else if (msg.type === 'done') {
        showProgress(100);
        setStatus('');
        if (msg.usage) {
          const u = msg.usage;
          usageLine.textContent =
            `Tokens — input: ${u.input_tokens}, output: ${u.output_tokens}` +
            (u.cache_read_input_tokens ? `, cached: ${u.cache_read_input_tokens}` : '');
          usageLine.classList.add('visible');
        }
        es.close();
        activeSource = null;
        summarizeBtn.disabled = false;
        setTimeout(() => hideProgress(), 600);

      } else if (msg.type === 'error') {
        setStatus(msg.message, true);
        es.close();
        activeSource = null;
        summarizeBtn.disabled = false;
        hideProgress();
      }
    };

    es.onerror = () => {
      if (es.readyState === EventSource.CLOSED) return;
      setStatus('Stream connection lost.', true);
      es.close();
      activeSource = null;
      summarizeBtn.disabled = false;
      hideProgress();
    };

  } catch (err) {
    setStatus(err.message, true);
    summarizeBtn.disabled = false;
    hideProgress();
  }
});

// --- copy ---

copyBtn.addEventListener('click', async () => {
  await navigator.clipboard.writeText(output.textContent);
  copyBtn.textContent = 'Copied!';
  setTimeout(() => { copyBtn.textContent = 'Copy'; }, 1500);
});

// --- helpers ---

function setStatus(text, isError = false) {
  statusLine.textContent = text;
  statusLine.className = isError ? 'error' : '';
}

function clearResult() {
  output.textContent = '';
  resultCard.classList.remove('visible');
  usageLine.classList.remove('visible');
  setStatus('');
}

function showProgress(pct) {
  progressWrap.classList.add('visible');
  progressBar.style.width = pct + '%';
}

function hideProgress() {
  progressBar.style.width = '0%';
  progressWrap.classList.remove('visible');
}
