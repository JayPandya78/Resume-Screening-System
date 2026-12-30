/* app.js — Resume Screening AI frontend logic */

'use strict';

// ─────────────────────────────────────────────
// NAV
// ─────────────────────────────────────────────
const navBtns   = document.querySelectorAll('.nav-btn');
const views     = document.querySelectorAll('.view');
const pageTitle = document.getElementById('pageTitle');
const pageSub   = document.getElementById('pageSubtitle');

const viewMeta = {
  dashboard: { title: 'Dashboard',        sub: 'All candidates ranked by AI score' },
  upload:    { title: 'Upload Resumes',   sub: 'Add new resume images to the pool' },
  filter:    { title: 'Filter by Skill',  sub: 'Find candidates with specific skills' },
  ai:        { title: 'AI Assistant',     sub: 'Ask Llama 3 anything about the candidates' },
};

navBtns.forEach(btn => {
  btn.addEventListener('click', () => {
    const view = btn.dataset.view;
    navBtns.forEach(b => b.classList.remove('active'));
    views.forEach(v => v.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(`view-${view}`).classList.add('active');
    pageTitle.textContent = viewMeta[view].title;
    pageSub.textContent   = viewMeta[view].sub;
  });
});

// ─────────────────────────────────────────────
// TOAST
// ─────────────────────────────────────────────
const toastEl = document.getElementById('toast');
let toastTimer;
function showToast(msg, type = 'ok') {
  clearTimeout(toastTimer);
  toastEl.textContent = msg;
  toastEl.className   = `toast show ${type}`;
  toastTimer = setTimeout(() => toastEl.classList.remove('show'), 3000);
}

// ─────────────────────────────────────────────
// DASHBOARD
// ─────────────────────────────────────────────
const dashLoader = document.getElementById('dashLoader');
const podiumRow  = document.getElementById('podiumRow');
const tableCard  = document.getElementById('tableCard');
const candTbody  = document.getElementById('candTbody');
const statsPill  = document.getElementById('statsPill');
const searchInput= document.getElementById('searchInput');

let allRanked = [];
let maxScore  = 1;

async function loadResumes() {
  dashLoader.style.display = 'flex';
  podiumRow.style.display  = 'none';
  tableCard.style.display  = 'none';
  try {
    const res  = await fetch('/api/resumes');
    const data = await res.json();
    if (data.ok) renderDashboard(data.ranked);
    else showToast('Failed to load resumes', 'err');
  } catch(e) {
    showToast('Server error: ' + e.message, 'err');
  } finally {
    dashLoader.style.display = 'none';
  }
}

function renderDashboard(ranked) {
  allRanked = ranked;
  maxScore  = Math.max(...ranked.map(r => r.score), 1);
  statsPill.textContent = `${ranked.length} candidate${ranked.length !== 1 ? 's' : ''}`;

  // Podium (top 3)
  const podiumClasses = ['gold','silver','bronze'];
  const podiumEmoji   = ['🥇','🥈','🥉'];
  podiumRow.innerHTML = '';
  ranked.slice(0, 3).forEach((r, i) => {
    const card = document.createElement('div');
    card.className = `podium-card ${podiumClasses[i]}`;
    card.innerHTML = `
      <div class="podium-rank">${podiumEmoji[i]}</div>
      <div class="podium-name">${r.name}</div>
      <span class="podium-score">Score: ${r.score}</span>
      <div class="podium-exp">🕐 ${r.experience} yrs experience</div>
      <div class="podium-skills">
        ${(r.skills || []).slice(0,4).map(s => `<span class="skill-tag">${s}</span>`).join('')}
      </div>`;
    podiumRow.appendChild(card);
  });
  podiumRow.style.display = 'flex';

  renderTable(ranked);
  tableCard.style.display = 'block';
}

function renderTable(ranked) {
  candTbody.innerHTML = '';
  ranked.forEach((r, i) => {
    const pct = Math.round((r.score / maxScore) * 100);
    const rankClass = i < 3 ? `rank-${i+1}` : '';
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td><span class="rank-badge ${rankClass}">${i+1}</span></td>
      <td><strong>${r.name}</strong></td>
      <td style="color:var(--text-dim);font-size:0.8rem">${r.email}</td>
      <td>${r.experience} yrs</td>
      <td>
        <div class="score-bar-wrap">
          <div class="score-bar"><div class="score-fill" style="width:${pct}%"></div></div>
          <span class="score-val">${r.score}</span>
        </div>
      </td>
      <td>${(r.skills || []).slice(0,3).map((s,j) => {
        const cls = j===0 ? 'green' : j===1 ? 'orange' : '';
        return `<span class="skill-tag ${cls}">${s}</span>`;
      }).join('')}
      ${r.skills.length > 3 ? `<span class="skill-tag">+${r.skills.length-3}</span>` : ''}
      </td>`;
    candTbody.appendChild(tr);
  });
}

// Search filter
searchInput.addEventListener('input', () => {
  const q = searchInput.value.toLowerCase();
  const filtered = allRanked.filter(r => r.name.toLowerCase().includes(q));
  renderTable(filtered);
});

// Scan button
const scanBtn = document.getElementById('scanBtn');
scanBtn.addEventListener('click', async () => {
  scanBtn.classList.add('spinning');
  scanBtn.disabled = true;
  dashLoader.style.display = 'flex';
  podiumRow.style.display  = 'none';
  tableCard.style.display  = 'none';
  try {
    const res  = await fetch('/api/scan', { method: 'POST' });
    const data = await res.json();
    if (data.ok) {
      renderDashboard(data.ranked);
      showToast(`✅ Scanned ${data.count} resumes`, 'ok');
    } else {
      showToast('Scan failed', 'err');
    }
  } catch(e) {
    showToast('Server error', 'err');
  } finally {
    scanBtn.classList.remove('spinning');
    scanBtn.disabled = false;
    dashLoader.style.display = 'none';
  }
});

// ─────────────────────────────────────────────
// UPLOAD
// ─────────────────────────────────────────────
const dropZone   = document.getElementById('dropZone');
const fileInput  = document.getElementById('fileInput');
const uploadList = document.getElementById('uploadList');
const uploadBtn  = document.getElementById('uploadBtn');

let filesToUpload = [];

function renderUploadList() {
  uploadList.innerHTML = '';
  filesToUpload.forEach(f => {
    const item = document.createElement('div');
    item.className = 'upload-item';
    item.innerHTML = `
      <span class="upload-item-icon">🖼️</span>
      <span class="upload-item-name">${f.name}</span>
      <span class="upload-item-size">${(f.size/1024).toFixed(1)} KB</span>`;
    uploadList.appendChild(item);
  });
  uploadBtn.disabled = filesToUpload.length === 0;
}

fileInput.addEventListener('change', () => {
  filesToUpload = Array.from(fileInput.files);
  renderUploadList();
});

dropZone.addEventListener('dragover', e => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => dropZone.classList.remove('drag-over'));
dropZone.addEventListener('drop', e => {
  e.preventDefault();
  dropZone.classList.remove('drag-over');
  filesToUpload = Array.from(e.dataTransfer.files).filter(f => /\.(png|jpe?g)$/i.test(f.name));
  renderUploadList();
});

uploadBtn.addEventListener('click', async () => {
  if (!filesToUpload.length) return;
  const fd = new FormData();
  filesToUpload.forEach(f => fd.append('files', f));

  uploadBtn.disabled    = true;
  uploadBtn.textContent = 'Uploading…';

  try {
    const res  = await fetch('/api/upload', { method: 'POST', body: fd });
    const data = await res.json();

    if (!data.ok) {
      showToast(data.error || 'Upload failed', 'err');
      return;
    }

    showToast(`✅ Saved ${data.saved.length} file(s). Scanning now…`, 'ok');
    uploadBtn.textContent = 'Scanning…';
    filesToUpload = [];
    renderUploadList();

    // Poll until background OCR scan is complete
    await pollScanStatus();

  } catch(e) {
    showToast('Upload error: ' + e.message, 'err');
  } finally {
    uploadBtn.disabled    = false;
    uploadBtn.textContent = 'Upload & Scan';
  }
});

async function pollScanStatus() {
  return new Promise((resolve) => {
    const interval = setInterval(async () => {
      try {
        const res  = await fetch('/api/scan_status');
        const data = await res.json();

        if (data.error) {
          clearInterval(interval);
          showToast('Scan error: ' + data.error, 'err');
          resolve();
          return;
        }

        uploadBtn.textContent = `Scanning… (${data.count} found)`;

        if (!data.scanning) {
          clearInterval(interval);
          showToast(`🎉 Scan complete — ${data.count} resumes processed!`, 'ok');
          await loadResumes();   // refresh dashboard
          resolve();
        }
      } catch(e) {
        clearInterval(interval);
        resolve();
      }
    }, 2000);   // poll every 2 seconds
  });
}

// ─────────────────────────────────────────────
// FILTER
// ─────────────────────────────────────────────
const filterInput   = document.getElementById('filterInput');
const filterBtn     = document.getElementById('filterBtn');
const chipRow       = document.getElementById('chipRow');
const filterResults = document.getElementById('filterResults');

const QUICK_CHIPS = [
  'python','machine learning','agile','leadership','sql','react',
  'cybersecurity','project management','data analysis','excel',
];

QUICK_CHIPS.forEach(skill => {
  const chip = document.createElement('div');
  chip.className = 'chip';
  chip.textContent = skill;
  chip.addEventListener('click', () => {
    filterInput.value = skill;
    doFilter();
  });
  chipRow.appendChild(chip);
});

filterBtn.addEventListener('click', doFilter);
filterInput.addEventListener('keydown', e => { if (e.key === 'Enter') doFilter(); });

async function doFilter() {
  const skill = filterInput.value.trim();
  if (!skill) return;
  filterResults.innerHTML = '<div class="loader-wrap"><div class="spinner"></div></div>';
  try {
    const res  = await fetch(`/api/filter?skill=${encodeURIComponent(skill)}`);
    const data = await res.json();
    filterResults.innerHTML = '';
    if (!data.ok) { filterResults.innerHTML = `<div class="no-results">${data.error}</div>`; return; }
    if (!data.results.length) {
      filterResults.innerHTML = `<div class="no-results">No candidates found with skill: <strong>${skill}</strong></div>`;
      return;
    }
    data.results.forEach(r => {
      const card = document.createElement('div');
      card.className = 'filter-result-card';
      card.innerHTML = `
        <div class="filter-result-name">${r.name}</div>
        <div class="filter-result-email">${r.email}</div>
        <div class="filter-result-score">Score: ${r.score}  •  ${r.experience} yrs exp</div>
        <div>${(r.skills || []).map(s => {
          const cls = s === skill.toLowerCase() ? 'green' : '';
          return `<span class="skill-tag ${cls}">${s}</span>`;
        }).join('')}</div>`;
      filterResults.appendChild(card);
    });
    showToast(`🎯 ${data.count} match(es) for "${skill}"`, 'ok');
  } catch(e) {
    filterResults.innerHTML = `<div class="no-results">Error: ${e.message}</div>`;
  }
}

// ─────────────────────────────────────────────
// AI CHAT
// ─────────────────────────────────────────────
const chatMessages = document.getElementById('chatMessages');
const chatInput    = document.getElementById('chatInput');
const sendBtn      = document.getElementById('sendBtn');

function addMsg(text, role) {
  const msg = document.createElement('div');
  msg.className = `msg ${role === 'user' ? 'user-msg' : 'bot-msg'}`;
  msg.innerHTML = `
    <div class="msg-avatar">${role === 'user' ? '👤' : '🤖'}</div>
    <div class="msg-bubble">${text}</div>`;
  chatMessages.appendChild(msg);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function addTyping() {
  const msg = document.createElement('div');
  msg.className = 'msg bot-msg';
  msg.id = 'typingIndicator';
  msg.innerHTML = `
    <div class="msg-avatar">🤖</div>
    <div class="msg-bubble"><div class="typing-dots">
      <span></span><span></span><span></span>
    </div></div>`;
  chatMessages.appendChild(msg);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function removeTyping() {
  const el = document.getElementById('typingIndicator');
  if (el) el.remove();
}

// ── Ollama health check ───────────────────────────────────
async function checkOllama() {
  try {
    const res = await fetch('/api/ollama_status');
    if (!res.ok) throw new Error('unreachable');
    return true;
  } catch {
    return false;
  }
}

// ── Streaming send ────────────────────────────────────────
async function sendMessage() {
  const query = chatInput.value.trim();
  if (!query) return;
  chatInput.value  = '';
  sendBtn.disabled = true;

  addMsg(query, 'user');

  // Create an empty bot bubble we'll stream into
  const botDiv = document.createElement('div');
  botDiv.className = 'msg bot-msg';
  botDiv.innerHTML = `
    <div class="msg-avatar">🤖</div>
    <div class="msg-bubble" id="streamBubble"><span class="cursor-blink">▌</span></div>`;
  chatMessages.appendChild(botDiv);
  chatMessages.scrollTop = chatMessages.scrollHeight;

  const bubble = document.getElementById('streamBubble');
  let text = '';

  try {
    const res = await fetch('/api/ask_stream', {
      method:  'POST',
      headers: { 'Content-Type': 'application/json' },
      body:    JSON.stringify({ query }),
    });

    if (!res.ok) throw new Error(`HTTP ${res.status}`);

    const reader  = res.body.getReader();
    const decoder = new TextDecoder();
    let   buffer  = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split('\n');
      buffer = lines.pop();               // keep incomplete last chunk

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue;
        const payload = line.slice(6).trim();
        if (payload === '[DONE]') break;
        try {
          const parsed = JSON.parse(payload);
          if (parsed.error) {
            text += `\n⚠️ ${parsed.error}`;
          } else if (parsed.token) {
            text += parsed.token;
          }
          // Render with auto-scroll
          bubble.innerHTML = text.replace(/\n/g, '<br/>') + '<span class="cursor-blink">▌</span>';
          chatMessages.scrollTop = chatMessages.scrollHeight;
        } catch { /* skip malformed chunk */ }
      }
    }
    // Final render — remove cursor
    bubble.innerHTML = text.replace(/\n/g, '<br/>') || '(no response)';

  } catch (e) {
    bubble.innerHTML = `⚠️ ${e.message} — is Ollama running?`;
  } finally {
    sendBtn.disabled = false;
    chatInput.focus();
    chatMessages.scrollTop = chatMessages.scrollHeight;
  }
}

sendBtn.addEventListener('click', sendMessage);
chatInput.addEventListener('keydown', e => { if (e.key === 'Enter') sendMessage(); });

// ─────────────────────────────────────────────
// INIT
// ─────────────────────────────────────────────
loadResumes();
