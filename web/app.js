'use strict';
const $ = id => document.getElementById(id);
const WORK_ID = 'ben-kia-canh-cua';
const LOCAL_KEY = 'audioverse-demo-run-id-v1';
const HEADERS = {'Content-Type': 'application/json', 'X-Demo-Actor': 'demo-local'};
let current = null;
let busy = false;
let pendingChoice = null;
let isFollowed = false;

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
  node.textContent = text;
  if (cls) node.className = cls;
  return node;
}

async function emitTelemetry(eventType, extra = {}) {
  try {
    await api('/api/v1/telemetry/events', {
      method: 'POST',
      body: JSON.stringify({
        event_type: eventType,
        platform: 'web',
        app_version: '0.1.0',
        work_id: WORK_ID,
        ...extra,
      }),
    });
  } catch (_) {
    // Non-fatal telemetry ping
  }
}

async function loadMetadataAndLibrary() {
  try {
    const works = await api('/api/v1/catalog');
    if (works && works.length > 0) {
      const w = works[0];
      $('attribution').textContent = `${w.attribution} · Ấn bản ${w.edition_id} · Bản thử kỹ thuật localhost.`;
      $('voice-label').textContent = w.voice_label === 'synthetic_tts'
        ? 'Giọng đọc AI (tổng hợp nội bộ · eSpeak)'
        : 'Giọng người kể bản quyền';
    }
  } catch (_) {}
  try {
    const lib = await api('/api/v1/me/library');
    isFollowed = Array.isArray(lib) && lib.some(item => item.work_id === WORK_ID && item.followed);
    $('follow-btn').textContent = isFollowed ? 'Đang theo dõi ✓' : 'Theo dõi';
  } catch (_) {}
  emitTelemetry('app_open');
}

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
        work_id: WORK_ID,
        edition_id: current ? current.edition_id : null,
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
  const rid = localStorage.getItem(LOCAL_KEY);
  if (!rid) return;
  try {
    render(await api(`/api/v1/runs/${encodeURIComponent(rid)}`));
  } catch (_) {
    localStorage.removeItem(LOCAL_KEY);
  }
})();
