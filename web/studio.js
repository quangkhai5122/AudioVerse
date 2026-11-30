'use strict';
const $ = id => document.getElementById(id);

const VALID_SAMPLE = {
  id: 'studio-sample-ok',
  start_scene: 's0',
  scenes: {
    s0: {
      title: 'Khởi đầu',
      text: 'Nhân vật đứng trước cánh cửa gỗ cũ.',
      choices: [
        {id: 'open', label: 'Mở cửa', target: 's1', set_flags: ['opened']},
        {id: 'leave', label: 'Quay về', target: 's2'},
      ],
    },
    s1: {title: 'Kết cục 1', text: 'Khám phá căn phòng bí mật.', choices: []},
    s2: {title: 'Kết cục 2', text: 'Rời khỏi căn nhà an toàn.', choices: []},
  },
};

const CYCLIC_SAMPLE = {
  id: 'studio-sample-cycle',
  start_scene: 's0',
  scenes: {
    s0: {
      title: 'Vòng A',
      text: 'Đi sang B.',
      choices: [{id: 'to-b', label: 'Sang B', target: 's1'}],
    },
    s1: {
      title: 'Vòng B',
      text: 'Quay lại A mãi mãi.',
      choices: [{id: 'to-a', label: 'Về A', target: 's0'}],
    },
  },
};

async function runGraphCheck(story) {
  $('graph-output').textContent = 'Đang kiểm tra đồ thị...';
  try {
    const resp = await fetch('/api/v1/studio/validate-graph', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({story}),
    });
    const data = await resp.json();
    $('graph-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    $('graph-output').textContent = `Lỗi: ${err.message}`;
  }
}

async function runTtsBench() {
  $('tts-output').textContent = 'Đang chạy benchmark TTS tiếng Việt...';
  try {
    const resp = await fetch('/api/v1/tts/benchmark');
    const data = await resp.json();
    $('tts-output').textContent = JSON.stringify(data, null, 2);
  } catch (err) {
    $('tts-output').textContent = `Lỗi: ${err.message}`;
  }
}

$('validate-valid-btn').addEventListener('click', () => runGraphCheck(VALID_SAMPLE));
$('validate-cycle-btn').addEventListener('click', () => runGraphCheck(CYCLIC_SAMPLE));
$('run-tts-bench-btn').addEventListener('click', runTtsBench);
