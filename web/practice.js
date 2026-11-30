const byId = (id) => document.getElementById(id);
const match = byId('match');
const question = byId('question');
const solver = byId('solver');
const connect = byId('connect');
const run = byId('run');
const formError = byId('form-error');
const connection = byId('connection');
const seconds = new Intl.NumberFormat('vi', { maximumFractionDigits: 2 });
let connecting = false;
let loadingQuestions = false;
let starting = false;
let running = false;
let pollTimer;
let configRequest = 0;
let selectedConfig;
let latestRun;

const scoreFields = [
  ['distinct_types', 'Loại cả trận'], ['cumulative_daily_types', 'Tổng loại theo ngày'], ['total_servings', 'Số phần'],
];

const phases = {
  connecting: 'Đang xác nhận đề trên server luyện tập…',
  preparing: 'Đang nạp thuật toán…',
  reset: 'Đang đặt lại bàn tập…',
  selecting: 'Đang chọn loại xe…',
  types_selected: 'Đã chọn loại xe.',
  reading_day: 'Đang lấy trạng thái ngày',
  solving: 'Đang tính tuyến ngày',
  submitting: 'Đang nộp ngày',
  accepted: 'Server đã nhận ngày',
  reading_score: 'Đã nộp xong. Đang lấy điểm…',
  reading_replay: 'Đang đọc điểm từng ngày từ server…',
};

async function api(path, options) {
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function showError(message = '') {
  formError.textContent = message;
  formError.hidden = !message;
}

function updateControls() {
  const busy = running || starting;
  connect.disabled = connecting || busy;
  match.disabled = busy || connecting || match.options.length <= 1;
  question.disabled = busy || loadingQuestions || connecting || question.options.length <= 1;
  solver.disabled = busy || !solver.value;
  run.disabled = busy || connecting || loadingQuestions || !match.value || !question.value || !solver.value;
}

function options(select, entries, label) {
  select.replaceChildren(new Option(label, ''));
  for (const item of entries) select.add(new Option(item.name, item.id));
}

async function loadQuestions() {
  const id = match.value;
  showError();
  options(question, [], id ? 'Đang tải đề…' : 'Chọn đề');
  loadConfig();
  loadingQuestions = Boolean(id);
  updateControls();
  if (!id) return;
  try {
    const { questions } = await api(`/api/practice/questions?match_id=${encodeURIComponent(id)}`);
    if (match.value !== id) return;
    options(question, questions, questions.length ? 'Chọn đề' : 'Trận này chưa có đề');
    if (questions.length) question.selectedIndex = 1;
    loadConfig();
  } catch (error) {
    if (match.value !== id) return;
    options(question, [], 'Chọn đề');
    loadConfig();
    showError(error.message);
  } finally {
    if (match.value === id) loadingQuestions = false;
    updateControls();
  }
}

connect.addEventListener('click', async () => {
  connecting = true;
  showError();
  updateControls();
  connection.textContent = 'Đang kết nối…';
  try {
    const { matches, server } = await api('/api/practice/matches');
    options(match, matches, matches.length ? 'Chọn trận luyện tập' : 'Chưa có trận luyện tập');
    connection.textContent = `Đã kết nối ${server}`;
    if (matches.length) match.selectedIndex = 1;
    await loadQuestions();
  } catch (error) {
    options(match, [], 'Chọn trận luyện tập');
    options(question, [], 'Chọn đề');
    connection.textContent = 'Chưa kết nối được server.';
    showError(error.message);
  } finally {
    connecting = false;
    updateControls();
  }
});

match.addEventListener('change', loadQuestions);
question.addEventListener('change', () => {
  updateControls();
  loadConfig();
});
solver.addEventListener('change', updateControls);

function addMetric(grid, label, number, ceiling) {
  const cell = document.createElement('div');
  const title = document.createElement('dt');
  const value = document.createElement('dd');
  title.textContent = label;
  value.textContent = number;
  if (ceiling != null) {
    const limit = document.createElement('small');
    limit.textContent = ` / ${ceiling}`;
    value.append(limit);
  }
  cell.append(title, value);
  grid.append(cell);
}

function formatSeconds(value) {
  return value == null ? '—' : `${seconds.format(value)} giây`;
}

function tableRow(values) {
  const row = document.createElement('tr');
  for (const value of values) row.insertCell().textContent = value;
  return row;
}

function renderPatrolCap(config) {
  const runPatrols = latestRun?.question_id === question.value ? latestRun.patrols : null;
  const actual = runPatrols ?? config.patrols;
  const patrols = actual ?? config.agents;
  const cap = config.servings_by_patrols?.[patrols];
  byId('patrol-cap-value').textContent = cap == null ? '—' : new Intl.NumberFormat('vi-VN').format(cap);
  byId('patrol-cap-basis').textContent = actual == null
    ? `Giả sử cả ${patrols} xe đều tuần tra.`
    : `Theo đội hình đã chọn: ${patrols}/${config.agents} xe tuần tra.`;
}

function renderConfig(config, message) {
  byId('config-status').textContent = config?.question || message;
  byId('config-body').hidden = !config;
  if (!config) return;
  const facts = byId('config-facts');
  facts.replaceChildren();
  for (const [label, value] of [
    ['Kích thước map', `${config.width} × ${config.height}`], ['Số ngày', config.total_days],
    ['Số xe', config.agents], ['Xăng mỗi xe tuần tra', config.fuel], ['Điểm bán', config.spots],
    ['Tồn kho mỗi ngày', `${config.stock_per_day} phần`], ['Hạn chọn xe', formatSeconds(config.selection_seconds)],
    ['Ngưỡng đông / tắc', `${config.busy_threshold} / ${config.jammed_threshold}`],
  ]) addMetric(facts, label, value);
  const ceilings = byId('ceilings');
  ceilings.replaceChildren();
  for (const [key, label] of scoreFields) addMetric(ceilings, label, config.ceilings[key]);
  renderPatrolCap(config);
  byId('config-days').replaceChildren(...config.day_steps.map((steps, index) => (
    tableRow([index + 1, steps, formatSeconds(config.day_seconds[index])])
  )));
}

async function loadConfig() {
  const request = ++configRequest;
  selectedConfig = null;
  refreshScore();
  if (!match.value || !question.value) {
    renderConfig(null, 'Chọn đề để xem cấu hình và điểm trần.');
    return;
  }
  renderConfig(null, 'Đang đọc cấu hình từ server…');
  const query = new URLSearchParams({ match_id: match.value, question_id: question.value });
  try {
    const config = await api(`/api/practice/config?${query}`);
    if (request !== configRequest) return;
    selectedConfig = config;
    renderConfig(config);
    refreshScore();
  } catch (error) {
    if (request === configRequest) renderConfig(null, error.message);
  }
}

function renderScore(data, ceilings, teamId, title) {
  const result = byId('result');
  result.hidden = !data;
  if (!data) return;
  byId('result-title').textContent = title;
  const scoreError = byId('score-error');
  scoreError.hidden = !data.error;
  scoreError.textContent = data.error ? 'Đã nộp đủ các ngày, nhưng chưa lấy được điểm từ server.' : '';
  const score = data.detail?.[teamId] || data.score || data;
  const grid = byId('score-metrics');
  grid.replaceChildren();
  for (const [key, name] of scoreFields) {
    if (score[key] == null) continue;
    addMetric(grid, name, score[key], ceilings?.[key]);
  }
  grid.hidden = !grid.children.length;
  byId('raw-score').hidden = Boolean(data.error);
  byId('score-json').textContent = data.error ? '' : JSON.stringify(data, null, 2);
}

function refreshScore() {
  if (running || starting || (latestRun?.status === 'failed' && latestRun.question_id === question.value)) {
    renderScore(null);
  } else if (latestRun?.score && (!question.value || latestRun.question_id === question.value)) {
    renderScore(latestRun.score, latestRun.ceilings, latestRun.team_id, 'Điểm lượt vừa chạy');
  } else if (selectedConfig) {
    renderScore(selectedConfig.score, selectedConfig.ceilings, selectedConfig.team_id, `Điểm đã lưu · ${selectedConfig.question}`);
  } else {
    renderScore(null);
  }
  renderDaily();
}

function renderDaily() {
  const showRun = latestRun?.question_id && (running || !question.value || latestRun.question_id === question.value);
  const config = showRun ? latestRun : selectedConfig;
  const rows = showRun ? latestRun.days : (selectedConfig?.day_results || []);
  byId('days-wrap').hidden = !rows.length || starting;
  byId('days').replaceChildren(...rows.map(({ day, types, servings, elapsed }) => (
    tableRow([day, types ?? '—', servings ?? '—', formatSeconds(elapsed),
      formatSeconds(config?.day_seconds?.[day - 1]), 'Đã nhận'])
  )));
  const total = (field) => rows.every((row) => Number.isFinite(row[field]))
    ? rows.reduce((sum, row) => sum + row[field], 0)
    : '—';
  byId('day-total-types').textContent = total('types');
  byId('day-total-servings').textContent = total('servings');
  byId('day-total-count').textContent = `${rows.length} ngày đã nhận`;
  byId('daily-score-source').textContent = rows.every((row) => row.official)
    ? 'Số loại và số phần lấy từ replay của server.'
    : 'Nếu server chưa có replay, số loại và số phần được tạm tính từ tuyến đã nộp.';
}

function render(state) {
  latestRun = state;
  running = state.status === 'running';
  updateControls();
  if (selectedConfig) renderPatrolCap(selectedConfig);
  const badge = byId('status');
  badge.dataset.state = state.status;
  badge.textContent = { idle: 'Sẵn sàng', running: 'Đang chạy', finished: 'Đã nộp xong', failed: 'Dừng do lỗi' }[state.status];
  const title = state.question ? `${state.question} · ${state.solver}` : '';
  const phase = state.error || (state.status === 'finished' ? `Đã nộp ${state.days.length} ngày.` : phases[state.phase]);
  const day = running && ['reading_day', 'solving', 'submitting', 'accepted'].includes(state.phase) ? ` ${state.day}/${state.total_days}` : '';
  byId('phase').textContent = [title, phase ? `${phase}${day}` : 'Tiến độ sẽ hiện khi bạn bắt đầu lượt chạy.'].filter(Boolean).join(' — ');
  byId('board-details').hidden = !state.width;
  byId('board-details').textContent = state.width ? `Bản đồ ${state.width} × ${state.height} · ${state.agents} xe · ${state.total_days} ngày` : '';
  byId('progress-wrap').hidden = !state.total_days;
  byId('progress').max = state.total_days || 1;
  byId('progress').value = state.days.length;
  byId('progress-label').textContent = `${state.days.length}/${state.total_days} ngày đã nhận`;
  refreshScore();
}

async function poll() {
  try {
    const state = await api('/api/practice/run');
    render(state);
    if (running) pollTimer = setTimeout(poll, 750);
  } catch (error) {
    if (running) pollTimer = setTimeout(poll, 2000);
    byId('phase').textContent = 'Mất kết nối với web local. Tải lại trang để kiểm tra lượt đang chạy.';
  }
}

byId('practice-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  if (run.disabled) return;
  starting = true;
  showError();
  updateControls();
  refreshScore();
  clearTimeout(pollTimer);
  try {
    const state = await api('/api/practice/run', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ match_id: Number(match.value), question_id: question.value, solver: solver.value, reset: true }),
    });
    render(state);
  } catch (error) {
    showError(error.message);
  } finally {
    starting = false;
    updateControls();
    await poll();
  }
});

api('/api/practice/solvers').then((solvers) => {
  options(solver, solvers.map(({ key, name }) => ({ id: key, name })), 'Chọn thuật toán');
  solver.value = solvers.some(({ key }) => key === 'greedy') ? 'greedy' : solvers[0]?.key || '';
  updateControls();
}).catch((error) => showError(error.message));

poll();
