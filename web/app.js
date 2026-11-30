'use strict';
const $ = id => document.getElementById(id);
const WORK_ID = 'ben-kia-canh-cua';
const AUDIOBOOK_ID = 'ba-chang-linh-ngu-lam';
const LOCAL_KEY = 'audioverse-demo-run-id-v1';
const HEADERS = {'Content-Type': 'application/json', 'X-Demo-Actor': 'demo-local'};

let current = null;
let busy = false;
let pendingChoice = null;
let isFollowed = false;
let activeMode = 'interactive';

// Audiobook & Pause-and-Diverge state
let audiobookData = null;
let abChapterIndex = 0;
let abBusy = false;
let abFollowed = false;
let abPausedMs = 0;
let abParentDivergence = null;
let abActiveBranch = null;
let abSavedBranches = [];

async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {...HEADERS, ...(options.headers || {})}});
  const data = await response.json();
  if (!response.ok) {
    const msg = typeof data.detail === 'string'
      ? data.detail
      : (data.detail && data.detail.message ? data.detail.message : `HTTP ${response.status}`);
    const err = new Error(msg);
    err.status = response.status;
    throw err;
  }
  return data;
}

function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

function formatMs(ms) {
  const totalSec = Math.max(0, Math.floor((ms || 0) / 1000));
  const m = String(Math.floor(totalSec / 60)).padStart(2, '0');
  const s = String(totalSec % 60).padStart(2, '0');
  return `${m}:${s}`;
}

async function emitTelemetry(eventType, extra = {}) {
  try {
    await api('/api/v1/telemetry/events', {
      method: 'POST',
      body: JSON.stringify({
        event_type: eventType,
        platform: 'web',
        app_version: '0.1.0',
        work_id: activeMode === 'audiobook' ? AUDIOBOOK_ID : WORK_ID,
        ...extra,
      }),
    });
  } catch (_) {
    // Non-fatal telemetry ping
  }
}

function switchMode(mode) {
  activeMode = mode === 'audiobook' ? 'audiobook' : 'interactive';
  const isAb = activeMode === 'audiobook';
  $('interactive-section').hidden = isAb;
  $('audiobook-section').hidden = !isAb;
  $('tab-interactive').classList.toggle('active', !isAb);
  $('tab-interactive').setAttribute('aria-selected', String(!isAb));
  $('tab-audiobook').classList.toggle('active', isAb);
  $('tab-audiobook').setAttribute('aria-selected', String(isAb));

  if (isAb) {
    $('player').pause();
    if (!audiobookData) {
      loadAudiobook();
    }
  } else {
    $('ab-player').pause();
    $('ab-branch-player').pause();
    if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  }
}

async function loadMetadataAndLibrary() {
  try {
    const works = await api('/api/v1/catalog');
    if (works && works.length > 0) {
      const w = works[0];
      $('attribution').textContent = `${w.attribution} · Ấn bản ${w.edition_id} · Bản thử kỹ thuật localhost (${works.length} tác phẩm).`;
      $('voice-label').textContent = w.voice_label === 'synthetic_tts'
        ? 'Giọng đọc AI (tổng hợp nội bộ · eSpeak)'
        : 'Giọng người kể bản quyền';
    }
  } catch (_) {}
  try {
    const lib = await api('/api/v1/me/library');
    isFollowed = Array.isArray(lib) && lib.some(item => item.work_id === WORK_ID && item.followed);
    abFollowed = Array.isArray(lib) && lib.some(item => item.work_id === AUDIOBOOK_ID && item.followed);
    $('follow-btn').textContent = isFollowed ? 'Đang theo dõi ✓' : 'Theo dõi';
    $('ab-follow-btn').textContent = abFollowed ? 'Đang theo dõi ✓' : 'Theo dõi';
  } catch (_) {}
  emitTelemetry('app_open');
}

// ============================================================
// Interactive Story (Bên Kia Cánh Cửa)
// ============================================================

async function updateHistory() {
  if (!current) return;
  try {
    const events = await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}/events`);
    $('timeline').replaceChildren(
      ...events.map(e => el('li', `${e.from_scene} → ${e.to_scene} (${e.choice_id})`))
    );
  } catch (error) {
    $('status').textContent = error.message;
  }
}

function render(state, preserveStatus = false) {
  current = state;
  const forkTag = state.parent_run_id ? ` · WHAT-IF TỪ V${state.forked_from_version}` : '';
  $('hint').textContent = `CẢNH ${state.scene.id.toUpperCase()} · ẤN BẢN ${state.edition_id} · PHIÊN BẢN ${state.version}${forkTag}`;
  $('scene-title').textContent = state.scene.title;
  $('scene-text').textContent = state.scene.text;
  $('notes').replaceChildren(...state.scene.memory_notes.map(note => el('li', note)));
  const nodes = state.scene.choices.map(choice => {
    const button = el('button', choice.label, 'choice');
    button.type = 'button';
    button.disabled = false;
    button.addEventListener('click', () => choose(choice.id));
    return button;
  });
  $('choices').replaceChildren(...nodes);
  const player = $('player');
  player.pause();
  player.src = `/api/v1/audio/${encodeURIComponent(state.scene.id)}.mp3`;
  player.load();
  const savedSpeed = Number(state.playback_speed || 1.0);
  $('speed').value = String(savedSpeed);
  player.playbackRate = savedSpeed;

  $('start').hidden = true;
  $('reset').hidden = false;
  $('passive-next').hidden = Boolean(state.scene.ending);
  $('fork-btn').hidden = Number(state.version || 0) <= 0;
  if (!preserveStatus) {
    $('status').textContent = state.scene.ending
      ? 'Bạn đã đến một kết cục. Chọn “Chơi lại” hoặc “Thử nhánh khác (What-If)” để khám phá nhánh khác.'
      : 'Nghe truyện, chọn cách hành động hoặc dùng “Nghe thụ động (Mặc định)”.';
  }
  updateHistory();
}

async function syncProgress() {
  if (!current) return;
  const player = $('player');
  const posMs = Math.max(0, Math.round((player.currentTime || 0) * 1000));
  const speed = Number($('speed').value || 1.0);
  try {
    await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}/progress`, {
      method: 'POST',
      body: JSON.stringify({
        scene_id: current.scene.id,
        position_ms: posMs,
        playback_speed: speed,
      }),
    });
  } catch (_) {}
}

async function newRun() {
  if (busy) return;
  busy = true;
  pendingChoice = null;
  $('status').textContent = 'Đang bắt đầu...';
  try {
    const state = await api('/api/v1/runs', {
      method: 'POST',
      body: JSON.stringify({story_id: WORK_ID}),
    });
    localStorage.setItem(LOCAL_KEY, state.run_id);
    render(state);
    emitTelemetry('play_started', {edition_id: state.edition_id, scene_id: state.scene.id});
  } catch (error) {
    $('status').textContent = `Lỗi: ${error.message}`;
  } finally {
    busy = false;
  }
}

async function choose(choiceId) {
  if (!current || busy) return;
  busy = true;
  $('choices').querySelectorAll('button').forEach(b => (b.disabled = true));
  $('status').textContent = 'Đang xác nhận lựa chọn...';
  const key = (pendingChoice && pendingChoice.choiceId === choiceId && pendingChoice.version === current.version)
    ? pendingChoice.key
    : crypto.randomUUID().replaceAll('-', '');
  pendingChoice = {choiceId, version: current.version, key};
  try {
    const next = await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}/choices`, {
      method: 'POST',
      body: JSON.stringify({choice_id: choiceId, expected_version: current.version, idempotency_key: key}),
    });
    pendingChoice = null;
    render(next);
    emitTelemetry('choice_committed', {edition_id: next.edition_id, scene_id: next.scene.id});
  } catch (error) {
    if (error.status) pendingChoice = null;
    if (error.status === 409 && current) {
      try {
        const refreshed = await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}`);
        render(refreshed, true);
        $('status').textContent = 'Phiên truyện đã thay đổi (409); đã đồng bộ trạng thái mới nhất.';
        return;
      } catch (_) {}
    }
    if (current) render(current, true);
    $('status').textContent = `Lỗi: ${error.message}. Tải lại trang nếu phiên đã thay đổi.`;
  } finally {
    busy = false;
  }
}

async function passiveNext() {
  if (!current || busy || current.scene.ending) return;
  busy = true;
  $('status').textContent = 'Đang chuyển tuyến nghe thụ động mặc định...';
  const key = crypto.randomUUID().replaceAll('-', '');
  try {
    const next = await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}/passive-next`, {
      method: 'POST',
      body: JSON.stringify({expected_version: current.version, idempotency_key: key}),
    });
    render(next, true);
    $('status').textContent = `Đã chuyển sang cảnh ${next.scene.id.toUpperCase()} theo tuyến mặc định.`;
  } catch (error) {
    $('status').textContent = `Lỗi tuyến mặc định: ${error.message}`;
  } finally {
    busy = false;
  }
}

async function forkPreviousVersion() {
  if (!current || busy || current.version <= 0) return;
  busy = true;
  const targetVersion = current.version - 1;
  $('status').textContent = `Đang tách nhánh What-If từ phiên bản ${targetVersion}...`;
  try {
    const forked = await api(`/api/v1/runs/${encodeURIComponent(current.run_id)}/fork`, {
      method: 'POST',
      body: JSON.stringify({target_version: targetVersion}),
    });
    localStorage.setItem(LOCAL_KEY, forked.run_id);
    render(forked, true);
    $('status').textContent = `Đã tạo nhánh What-If (${forked.run_id.slice(0, 8)}) từ phiên bản ${targetVersion}; phiên gốc vẫn được bảo toàn.`;
  } catch (error) {
    $('status').textContent = `Lỗi tách nhánh: ${error.message}`;
  } finally {
    busy = false;
  }
}

async function toggleFollow() {
  try {
    const res = await api(`/api/v1/me/library/${WORK_ID}`, {
      method: 'POST',
      body: JSON.stringify({followed: !isFollowed}),
    });
    isFollowed = Boolean(res.followed);
    $('follow-btn').textContent = isFollowed ? 'Đang theo dõi ✓' : 'Theo dõi';
    $('status').textContent = isFollowed ? 'Đã thêm tác phẩm vào thư viện theo dõi.' : 'Đã bỏ theo dõi tác phẩm.';
  } catch (error) {
    $('status').textContent = `Lỗi cập nhật thư viện: ${error.message}`;
  }
}

// ============================================================
// Audiobook + Pause & Diverge AI (Ba Chàng Lính Ngự Lâm)
// ============================================================

function activeChapter() {
  if (!audiobookData || !audiobookData.chapters.length) return null;
  return audiobookData.chapters[abChapterIndex] || audiobookData.chapters[0];
}

function updatePauseIndicator() {
  const ch = activeChapter();
  if (!ch) return;
  if (abParentDivergence) {
    $('ab-pause-info').textContent = `Đang rẽ nhánh tiếp từ: “${abParentDivergence.scene_title}” (${ch.id.toUpperCase()} · ${formatMs(abPausedMs)})`;
  } else {
    $('ab-pause-info').textContent = `Mốc rẽ nhánh: ${ch.title} · ${formatMs(abPausedMs)} (từ bản gốc)`;
  }
}

function highlightTranscriptAt(ms) {
  const lines = $('ab-transcript').querySelectorAll('.transcript-line');
  let activeIdx = 0;
  lines.forEach((line, idx) => {
    const start = Number(line.dataset.startMs || 0);
    const end = Number(line.dataset.endMs || 0);
    const isHit = ms >= start && (ms < end || idx === lines.length - 1);
    if (isHit) activeIdx = idx;
  });
  lines.forEach((line, idx) => {
    line.classList.toggle('active', idx === activeIdx);
  });
}

function renderChapterList() {
  if (!audiobookData) return;
  const nodes = audiobookData.chapters.map((ch, idx) => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = `chapter-btn${idx === abChapterIndex ? ' active' : ''}`;
    btn.appendChild(el('span', ch.title, 'chapter-btn-title'));
    btn.appendChild(el('span', `Thời lượng ${formatMs(ch.duration_ms)} · ${ch.transcript_segments.length} phân đoạn`, 'chapter-btn-meta'));
    btn.addEventListener('click', () => selectAudiobookChapter(idx, false));
    return btn;
  });
  $('ab-chapters').replaceChildren(...nodes);
}

function selectAudiobookChapter(index, autoPlay = false) {
  if (!audiobookData || index < 0 || index >= audiobookData.chapters.length) return;
  abChapterIndex = index;
  abPausedMs = 0;
  abParentDivergence = null;
  const ch = audiobookData.chapters[index];

  $('ab-hint').textContent = `AUDIOBOOK · CHƯƠNG ${ch.index} / ${audiobookData.chapters.length} · ${audiobookData.edition_id}`;
  $('ab-chapter-title').textContent = ch.title;
  $('ab-chapter-summary').textContent = ch.summary;
  $('ab-time-badge').textContent = `00:00 / ${formatMs(ch.duration_ms)}`;

  const segNodes = ch.transcript_segments.map(seg => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'transcript-line';
    btn.dataset.startMs = String(seg.start_ms);
    btn.dataset.endMs = String(seg.end_ms);
    btn.appendChild(el('span', formatMs(seg.start_ms), 'seg-time'));
    btn.appendChild(el('span', seg.text, 'seg-text'));
    btn.addEventListener('click', () => {
      const player = $('ab-player');
      const sec = (seg.start_ms || 0) / 1000;
      try {
        player.currentTime = sec;
      } catch (_) {}
      abPausedMs = seg.start_ms || 0;
      $('ab-time-badge').textContent = `${formatMs(abPausedMs)} / ${formatMs(ch.duration_ms)}`;
      highlightTranscriptAt(abPausedMs);
      updatePauseIndicator();
      $('ab-status').textContent = `Đã nhảy tới mốc ${formatMs(abPausedMs)}. Bạn có thể nghe tiếp hoặc nhập giả thuyết rẽ nhánh ngay tại đây.`;
    });
    return btn;
  });
  $('ab-transcript').replaceChildren(...segNodes);
  highlightTranscriptAt(0);
  renderChapterList();
  updatePauseIndicator();

  const player = $('ab-player');
  player.pause();
  player.src = ch.audio_url;
  player.load();
  player.playbackRate = Number($('ab-speed').value || 1.0);
  if (autoPlay) {
    player.play().catch(() => {});
  }
  emitTelemetry('audiobook_chapter_started', {edition_id: audiobookData.edition_id, scene_id: ch.id});
}

function renderBranchCard(branch, autoPlay = false) {
  abActiveBranch = branch;
  $('ab-branch-card').hidden = false;
  $('ab-return-canon-btn').hidden = false;
  $('ab-branch-title').textContent = branch.scene_title;
  $('ab-branch-meta').textContent = `${branch.provider} · ${branch.model_version}`;
  $('ab-branch-anchor').textContent = `Điểm rẽ nhánh: ${branch.canon_anchor} · Giả thuyết: “${branch.user_prompt}”`;
  const cs = branch.canon_summary || {};
  $('ab-branch-canon-badge').textContent =
    `Tri thức chống spoiler: đã nạp ${cs.heard_segments_count || 0} đoạn đã nghe + ${cs.known_facts_count || 0} sự kiện quá khứ · đã ẩn ${cs.unheard_segments_withheld || 0} đoạn tương lai.`;
  $('ab-branch-text').textContent = branch.narration_text;

  const isSpoken = branch.voice_mode === 'local_win_vi_tts';
  $('ab-branch-voice').textContent = isSpoken
    ? 'Giọng đọc AI tiếng Việt (Windows Microsoft An vi-VN · tạo tức thời)'
    : 'Âm thanh nền nhánh AI (dùng thêm nút đọc trình duyệt nếu cần)';
  $('ab-branch-speak-btn').hidden = !('speechSynthesis' in window);

  const bPlayer = $('ab-branch-player');
  bPlayer.pause();
  bPlayer.src = branch.audio_url;
  bPlayer.load();
  bPlayer.playbackRate = Number($('ab-speed').value || 1.0);
  if (autoPlay) {
    bPlayer.play().catch(() => {});
  }

  const followupNodes = (branch.suggested_followups || []).map(promptText => {
    const chip = el('button', `↳ ${promptText}`, 'chip-btn');
    chip.type = 'button';
    chip.addEventListener('click', () => {
      abParentDivergence = branch;
      $('ab-prompt').value = promptText;
      updatePauseIndicator();
      $('ab-prompt').focus();
    });
    return chip;
  });
  $('ab-branch-followups').replaceChildren(...followupNodes);
}

function renderSavedBranches() {
  if (!abSavedBranches.length) {
    $('ab-branches-list').replaceChildren(
      el('p', 'Chưa có nhánh song song nào. Hãy tạm dừng ở bất kỳ mốc nào và nhập giả thuyết của bạn!', 'small')
    );
    return;
  }
  const nodes = abSavedBranches.map(b => {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'branch-item-btn';
    btn.appendChild(el('strong', `${b.scene_title} (${b.chapter_id.toUpperCase()} · ${b.pause_timestamp})`));
    btn.appendChild(el('span', `Giả thuyết: “${b.user_prompt}” · ${b.provider}`, 'small'));
    btn.addEventListener('click', () => {
      $('ab-player').pause();
      renderBranchCard(b, false);
      $('ab-status').textContent = `Đang xem lại nhánh song song “${b.scene_title}”.`;
    });
    return btn;
  });
  $('ab-branches-list').replaceChildren(...nodes);
}

async function loadAudiobook() {
  $('ab-status').textContent = 'Đang tải audiobook và tri thức truyện...';
  try {
    audiobookData = await api(`/api/v1/audiobooks/${AUDIOBOOK_ID}`);
    $('ab-attribution').textContent = audiobookData.attribution;
    $('ab-engine-status').textContent = audiobookData.ai_capabilities.live_gemini_ready
      ? `⚡ ${audiobookData.ai_capabilities.engine_label}`
      : `🧠 ${audiobookData.ai_capabilities.engine_label}`;
    $('ab-world-setting').textContent = audiobookData.world_bible.setting || '';
    const charItems = (audiobookData.world_bible.characters || [])
      .filter(c => c.id !== 'narrator')
      .map(c => el('li', `${c.name}: ${c.role}`));
    $('ab-world-chars').replaceChildren(...charItems);

    const chips = (audiobookData.suggested_prompts || []).map(text => {
      const btn = el('button', text, 'chip-btn');
      btn.type = 'button';
      btn.addEventListener('click', () => {
        $('ab-player').pause();
        const ch = activeChapter();
        const curMs = Math.round(($('ab-player').currentTime || 0) * 1000);
        abPausedMs = curMs || abPausedMs;
        abParentDivergence = null;
        $('ab-prompt').value = text;
        updatePauseIndicator();
        $('ab-prompt').focus();
        if (ch) {
          $('ab-status').textContent = `Đã chọn gợi ý tại ${ch.title} (${formatMs(abPausedMs)}). Nhấn “Tạo nhánh AI & Đọc tiếp” để trải nghiệm.`;
        }
      });
      return btn;
    });
    $('ab-suggestions').replaceChildren(...chips);

    selectAudiobookChapter(0, false);
    abSavedBranches = await api(`/api/v1/audiobooks/${AUDIOBOOK_ID}/divergences`);
    renderSavedBranches();
    $('ab-status').textContent = 'Sẵn sàng! Nhấn Play để nghe truyện có giọng tiếng Việt, hoặc nhảy tới Chương 2 rồi bấm “Dừng & Đổi kịch bản”.';
  } catch (error) {
    $('ab-status').textContent = `Không tải được audiobook: ${error.message}`;
  }
}

async function submitDivergence() {
  if (abBusy || !audiobookData) return;
  const ch = activeChapter();
  if (!ch) return;
  const promptText = $('ab-prompt').value.trim();
  if (promptText.length < 3) {
    $('ab-status').textContent = 'Hãy nhập giả thuyết rẽ nhánh (tối thiểu 3 ký tự).';
    $('ab-prompt').focus();
    return;
  }

  abBusy = true;
  $('ab-player').pause();
  const curMs = Math.round(($('ab-player').currentTime || 0) * 1000);
  if (curMs > 0) abPausedMs = curMs;
  $('ab-diverge-btn').disabled = true;
  $('ab-status').textContent = 'AI đang tổng hợp tri thức truyện tới mốc tạm dừng, viết kịch bản và tổng hợp giọng đọc tiếng Việt...';

  try {
    const key = crypto.randomUUID().replaceAll('-', '');
    const branch = await api(`/api/v1/audiobooks/${AUDIOBOOK_ID}/diverge`, {
      method: 'POST',
      body: JSON.stringify({
        chapter_id: ch.id,
        position_ms: abPausedMs,
        user_prompt: promptText,
        idempotency_key: key,
        parent_divergence_id: abParentDivergence ? abParentDivergence.divergence_id : null,
        use_live_llm: true,
      }),
    });
    abParentDivergence = null;
    abSavedBranches = [branch, ...abSavedBranches.filter(b => b.divergence_id !== branch.divergence_id)];
    renderBranchCard(branch, true);
    renderSavedBranches();
    updatePauseIndicator();
    $('ab-status').textContent = `Đã tạo nhánh song song “${branch.scene_title}” (${branch.provider}). Bản gốc vẫn được giữ nguyên vẹn.`;
    emitTelemetry('audiobook_diverged', {edition_id: branch.edition_id, scene_id: branch.chapter_id});
  } catch (error) {
    $('ab-status').textContent = `Không tạo được nhánh AI: ${error.message}`;
  } finally {
    abBusy = false;
    $('ab-diverge-btn').disabled = false;
  }
}

function returnToCanonAudiobook() {
  $('ab-branch-player').pause();
  if ('speechSynthesis' in window) window.speechSynthesis.cancel();
  $('ab-branch-card').hidden = true;
  $('ab-return-canon-btn').hidden = true;
  abParentDivergence = null;
  updatePauseIndicator();
  const ch = activeChapter();
  if (ch) {
    $('ab-status').textContent = `Đã quay lại bản gốc ${ch.title} tại mốc ${formatMs(abPausedMs)}.`;
  }
}

async function toggleAudiobookFollow() {
  try {
    const res = await api(`/api/v1/me/library/${AUDIOBOOK_ID}`, {
      method: 'POST',
      body: JSON.stringify({followed: !abFollowed}),
    });
    abFollowed = Boolean(res.followed);
    $('ab-follow-btn').textContent = abFollowed ? 'Đang theo dõi ✓' : 'Theo dõi';
    $('ab-status').textContent = abFollowed ? 'Đã thêm audiobook vào thư viện theo dõi.' : 'Đã bỏ theo dõi audiobook.';
  } catch (error) {
    $('ab-status').textContent = `Lỗi cập nhật thư viện: ${error.message}`;
  }
}

// Event wiring
$('tab-interactive').addEventListener('click', () => switchMode('interactive'));
$('tab-audiobook').addEventListener('click', () => switchMode('audiobook'));

$('start').addEventListener('click', newRun);
$('reset').addEventListener('click', newRun);
$('passive-next').addEventListener('click', passiveNext);
$('fork-btn').addEventListener('click', forkPreviousVersion);
$('follow-btn').addEventListener('click', toggleFollow);
$('speed').addEventListener('change', () => {
  $('player').playbackRate = Number($('speed').value || 1.0);
  syncProgress();
});
$('player').addEventListener('pause', syncProgress);

$('ab-follow-btn').addEventListener('click', toggleAudiobookFollow);
$('ab-speed').addEventListener('change', () => {
  const rate = Number($('ab-speed').value || 1.0);
  $('ab-player').playbackRate = rate;
  $('ab-branch-player').playbackRate = rate;
});
$('ab-player').addEventListener('timeupdate', () => {
  const ch = activeChapter();
  if (!ch) return;
  const ms = Math.max(0, Math.round(($('ab-player').currentTime || 0) * 1000));
  abPausedMs = ms;
  $('ab-time-badge').textContent = `${formatMs(ms)} / ${formatMs(ch.duration_ms)}`;
  highlightTranscriptAt(ms);
});
$('ab-player').addEventListener('pause', () => {
  const ms = Math.max(0, Math.round(($('ab-player').currentTime || 0) * 1000));
  abPausedMs = ms;
  updatePauseIndicator();
});
$('ab-player').addEventListener('ended', () => {
  if ($('ab-autonext').checked && audiobookData && abChapterIndex + 1 < audiobookData.chapters.length) {
    selectAudiobookChapter(abChapterIndex + 1, true);
    $('ab-status').textContent = `Tự động chuyển sang ${audiobookData.chapters[abChapterIndex].title}.`;
  }
});
$('ab-pause-capture').addEventListener('click', () => {
  $('ab-player').pause();
  abPausedMs = Math.max(0, Math.round(($('ab-player').currentTime || 0) * 1000));
  abParentDivergence = null;
  updatePauseIndicator();
  $('ab-prompt').focus();
  $('ab-status').textContent = `Đã dừng tại mốc ${formatMs(abPausedMs)}. Hãy nhập giả thuyết rẽ nhánh bên dưới.`;
});
$('ab-diverge-btn').addEventListener('click', submitDivergence);
$('ab-return-canon-btn').addEventListener('click', returnToCanonAudiobook);
$('ab-branch-speak-btn').addEventListener('click', () => {
  if (!abActiveBranch || !('speechSynthesis' in window)) return;
  window.speechSynthesis.cancel();
  const utter = new SpeechSynthesisUtterance(abActiveBranch.narration_text);
  utter.lang = 'vi-VN';
  utter.rate = Number($('ab-speed').value || 1.0);
  window.speechSynthesis.speak(utter);
});

$('opt-out').addEventListener('change', async () => {
  const checked = Boolean($('opt-out').checked);
  try {
    const res = await api('/api/v1/me/privacy/analytics', {
      method: 'PUT',
      body: JSON.stringify({analytics_opt_out: checked}),
    });
    $('privacy-status').textContent = res.analytics_opt_out
      ? 'Đã bật chế độ từ chối thu thập phân tích (Analytics Opt-Out).'
      : 'Phân tích ẩn danh đang bật; không lưu văn bản truyện hoặc PII.';
  } catch (error) {
    $('privacy-status').textContent = `Lỗi lưu cài đặt: ${error.message}`;
  }
});
$('report-form').addEventListener('submit', async ev => {
  ev.preventDefault();
  const category = $('report-category').value;
  const reason = $('report-reason').value.trim();
  if (reason.length < 5) return;
  try {
    const receipt = await api('/api/v1/reports', {
      method: 'POST',
      body: JSON.stringify({
        work_id: activeMode === 'audiobook' ? AUDIOBOOK_ID : WORK_ID,
        edition_id: activeMode === 'audiobook'
          ? (audiobookData ? audiobookData.edition_id : null)
          : (current ? current.edition_id : null),
        category,
        reason,
      }),
    });
    $('report-status').textContent = `Đã ghi nhận báo cáo (${receipt.report_id}).`;
    $('report-reason').value = '';
  } catch (error) {
    $('report-status').textContent = `Không gửi được báo cáo: ${error.message}`;
  }
});

(async () => {
  await loadMetadataAndLibrary();
  const params = new URLSearchParams(window.location.search);
  if (params.get('mode') === 'audiobook') {
    switchMode('audiobook');
  }
  const rid = localStorage.getItem(LOCAL_KEY);
  if (!rid) return;
  try {
    render(await api(`/api/v1/runs/${encodeURIComponent(rid)}`));
  } catch (_) {
    localStorage.removeItem(LOCAL_KEY);
  }
})();
