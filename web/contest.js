const byId = (id) => document.getElementById(id);
const idInput = byId('contest-id');
const startButton = byId('contest-start');
const stopButton = byId('contest-stop');
const feedback = byId('contest-feedback');
const states = { idle: 'Sẵn sàng', running: 'Đang theo dõi', stopping: 'Đang dừng', stopped: 'Đã dừng', finished: 'Đã xong', failed: 'Lỗi runner' };
const gameStates = { pending: 'Chưa mở', selecting_agents: 'Đang chọn xe', in_progress: 'Đang thi', finished: 'Đã kết thúc' };
const formatNumber = new Intl.NumberFormat('vi-VN', { maximumFractionDigits: 3 });
const progressPrefix = '@@HEXUDON_PROGRESS ';
let match;
let lastRun;
let busy = false;
let requestPending = false;
let pollTimer;

function message(text, error = false) {
  feedback.textContent = text;
  feedback.className = error ? 'error' : 'hint';
}

async function api(path, payload) {
  const response = await fetch(`/api/contest/${path}`, payload == null ? undefined : {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function updateControls() {
  idInput.disabled = busy || requestPending;
  byId('contest-check').disabled = busy || requestPending;
  startButton.disabled = busy || requestPending || !match?.questions.length || match.status === 'finished'
    || String(match.id) !== idInput.value.trim().toLowerCase();
  stopButton.disabled = !busy || requestPending;
}

function renderResults() {
  const target = match?.id ?? idInput.value.trim().toLowerCase();
  const run = !target || String(lastRun?.target_id) === String(target) ? lastRun : null;
  const results = new Map((run?.results ?? []).map((result) => [result.id, result]));
  if (match?.result && (run?.restored || !results.get(match.result.id)?.ceilings)) {
    results.set(match.result.id, match.result);
  }

  const number = (value) => value == null ? '—' : formatNumber.format(value);
  const rows = Array.from(results.values(), ({ id, name, score, ceilings }) => {
    const withCeiling = (key) => ceilings?.[key] == null || score[key] == null
      ? number(score[key]) : `${number(score[key])}/${number(ceilings[key])}`;
    const row = document.createElement('tr');
    const question = document.createElement('th');
    question.scope = 'row';
    question.textContent = name;
    question.title = id;
    row.append(question);
    const values = [
      score.rank == null ? '—' : `${score.rank}/${score.teams}`,
      withCeiling('distinct_types'),
      withCeiling('cumulative_daily_types'),
      withCeiling('total_servings'),
      score.cumulative_response_time == null ? '—' : `${number(score.cumulative_response_time)} giây`,
      score.missed_selection == null ? '—' : (score.missed_selection ? 'Có' : 'Không'),
    ];
    for (const value of values) {
      const cell = document.createElement('td');
      cell.textContent = value;
      row.append(cell);
    }
    return row;
  });
  const pending = !rows.length && (match?.status === 'finished' || run?.status === 'finished');
  const notice = byId('contest-result-message');
  notice.hidden = !pending;
  notice.textContent = pending ? 'Chưa đọc được điểm từ server BTC. Bấm Kiểm tra trận để tải lại.' : '';
  byId('contest-results').hidden = !rows.length && !pending;
  byId('contest-result-table').hidden = !rows.length;
  byId('contest-result-ceilings').hidden = !Array.from(results.values()).some((result) => result.ceilings);
  byId('contest-result-restored').hidden = !run?.restored || Boolean(match?.result);
  byId('contest-result-rows').replaceChildren(...rows);
}

idInput.addEventListener('input', () => {
  match = null;
  byId('contest-details').hidden = true;
  renderResults();
  updateControls();
});

byId('contest-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (busy || requestPending) return;
  const id = idInput.value.trim();
  if (!id) {
    message('Nhập ID trận hoặc UUID của câu.', true);
    return;
  }
  requestPending = true;
  match = null;
  byId('contest-details').hidden = true;
  renderResults();
  message('Đang kiểm tra với server BTC…');
  updateControls();
  try {
    match = await api(`match?id=${encodeURIComponent(id)}`);
    idInput.value = String(match.id);
    byId('contest-name').textContent = typeof match.id === 'number' ? `${match.name} · #${match.id}` : match.name;
    byId('contest-server').textContent = match.server;
    byId('contest-questions').replaceChildren(...match.questions.map((q) => {
      const li = document.createElement('li');
      li.textContent = q.name;
      return li;
    }));
    byId('contest-details').hidden = false;
    if (match.status) {
      message(gameStates[match.status] || match.status);
    } else {
      message(match.questions.length ? `Đã xác nhận ${match.questions.length} câu.` : 'Trận này chưa có câu hỏi.');
    }
  } catch (error) {
    message(error.message, true);
  } finally {
    requestPending = false;
    renderResults();
    updateControls();
  }
});

function progressFromLog(lines) {
  const games = new Map();
  for (const line of lines) {
    if (!line.startsWith(progressPrefix)) continue;
    try {
      const event = JSON.parse(line.slice(progressPrefix.length));
      if (!event?.id) continue;
      if (event.phase === 'finished') games.delete(event.id);
      else games.set(event.id, event);
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
  }
  return [...games.values()];
}

function renderProgress(state) {
  const progress = state.status === 'running' ? (state.progress ?? progressFromLog(state.lines)) : [];
  const now = Date.now() / 1000;
  const rows = progress.map(({ name, day, total_days: total, phase, deadline, final, solver_seconds: solverSeconds }) => {
    const row = document.createElement('li');
    const remaining = Math.max(0, Math.ceil(deadline - now));
    const parts = [`Ngày ${day}/${total}`];
    if (typeof state.target_id === 'number') parts.unshift(name);
    if (phase === 'solving') {
      parts.push(remaining ? `Đang tính và nộp bài · Còn ${remaining} giây` : 'Đã tới hạn nộp · Đang kiểm tra phản hồi');
    } else {
      parts.push(final ? 'BTC đã nhận bài' : 'Chưa xác nhận nộp thành công');
      if (solverSeconds != null) parts.push(`Tính phương án chính ${formatNumber.format(solverSeconds)} giây`);
      parts.push(day === total ? 'Chờ BTC chốt kết quả' : 'Chờ BTC mở ngày tiếp theo');
      if (remaining) parts.push(`Còn ${remaining} giây tới hạn`);
    }
    row.textContent = parts.join(' · ');
    return row;
  });
  byId('contest-progress').hidden = rows.length === 0;
  byId('contest-progress-rows').replaceChildren(...rows);
}

function render(state) {
  lastRun = state;
  busy = state.status === 'running' || state.status === 'stopping';
  const status = byId('contest-status');
  status.dataset.state = state.status;
  status.textContent = [states[state.status], state.target_id].filter(Boolean).join(' · ');
  const log = byId('contest-log');
  const text = state.lines.filter((line) => !line.startsWith(progressPrefix)).join('\n')
    || (busy ? 'Đang mở runner…' : 'Nhật ký sẽ xuất hiện sau khi bắt đầu.');
  if (log.textContent !== text) {
    const nearBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 24;
    log.textContent = text;
    if (nearBottom) log.scrollTop = log.scrollHeight;
  }
  renderProgress(state);
  renderResults();
  updateControls();
}

async function poll() {
  try {
    render(await api('run'));
  } catch (error) {
    message(error.message, true);
  }
  if (busy) pollTimer = setTimeout(poll, 1000);
}

async function send(path, payload) {
  requestPending = true;
  clearTimeout(pollTimer);
  updateControls();
  try {
    render(await api(path, payload));
  } catch (error) {
    message(error.message, true);
  } finally {
    requestPending = false;
    updateControls();
    poll();
  }
}

startButton.addEventListener('click', () => {
  if (!startButton.disabled) send('run', { id: match.id, live: true });
});
stopButton.addEventListener('click', () => {
  if (!stopButton.disabled) send('stop', {});
});
poll();
