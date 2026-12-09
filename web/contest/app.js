"use strict";

const $ = (id) => document.getElementById(id);
const fmtTime = new Intl.DateTimeFormat("vi-VN", {
  hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false
});
const statusNames = {
  unknown: "Chưa có trạng thái",
  pending: "Chờ mở",
  selecting_agents: "Đang chọn xe",
  in_progress: "Đang thi",
  finished: "Đã kết thúc"
};
const stageNames = {
  observing: "Chỉ theo dõi",
  selecting: "Đang chọn đội hình",
  running: "Đang khởi chạy",
  solving_safe: "Đang tính bài dự phòng",
  solving_main: "Đang tính bài chính",
  submitted_main: "Đã gửi bài chính",
  waiting: "Chờ chuyển ngày",
  finished: "Đã kết thúc",
  error: "Có lỗi"
};
const planNames = { safe: "Dự phòng", main: "Bài chính", wait: "Đứng chờ" };
const terrainLabels = ["Đồng bằng", "Đường bộ", "Núi", "Ao (không đi qua)"];
const trafficLabels = ["Thông thoáng", "Đông (2 bước)", "Tắc (4 bước)"];
const agentPalette = ["#1d6b4f", "#2563eb", "#9333ea", "#0891b2", "#be123c", "#4d7c0f", "#c2410c", "#4338ca"];
const refuelColor = "#b45309";

const modeName = (mode) => mode === "fake" ? "Diễn tập" : "Thi đấu";
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, c =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
);
const timeOf = (value) => Number.isFinite(value) ? fmtTime.format(new Date(value * 1000)) : "—";
const display = (value) => value === null || value === undefined || value === "" ? "—" : String(value);
const empty = (message) => '<div class="empty">' + escapeHtml(message) + "</div>";
const byId = (a, b) => a != null && b != null && String(a) === String(b);

function table(headers, rows, cssClass = "") {
  return '<div class="table-wrap ' + cssClass + '"><table><thead><tr>' +
    headers.map(h => '<th scope="col">' + escapeHtml(h) + "</th>").join("") +
    "</tr></thead><tbody>" + rows.join("") + "</tbody></table></div>";
}

function formatDuration(sec) {
  const s = Math.max(0, Math.ceil(sec));
  const m = Math.floor(s / 60);
  return m + ":" + String(s % 60).padStart(2, "0");
}

function formatFormation(types) {
  if (!Array.isArray(types) || !types.length) return "";
  const refuel = types.filter(t => t === 1).length;
  const patrol = types.length - refuel;
  return patrol + " Tuần tra" + (refuel ? " · " + refuel + " Tiếp xăng" : "");
}

function formatFormationShort(types) {
  if (!Array.isArray(types) || !types.length) return "";
  const refuel = types.filter(t => t === 1).length;
  const patrol = types.length - refuel;
  return patrol + "P" + (refuel ? "+" + refuel + "R" : "");
}

function scoreTupleText(s) {
  if (!Array.isArray(s) || s.length < 3) return "—";
  return s[0] + " / " + s[1] + " / " + s[2];
}

// App state
let state = { games: [], history: [], demos: [], demo_catalog: [], matches: [], cpu_count: 4, margin: 3.0, max_threads: 4 };
let view = "overview";
let cameFrom = "overview";
let selectedRun = "";
let selectedGame = "";
let run = null;
let selectedDay = null;
let followDay = true;
let replay = null;
let step = 0;
let replayKey = "";
let playTimer = null;
let armed = null;
let working = false;
let pageVersion = 0;
let refreshVersion = 0;
let localError = "";
let lastSyncAt = null;
let lastNotice = "";
let noticeTimer;
let runSignature = "";
let refreshing = false;
let historyModeFilter = "all";
let historyQuery = "";
let eventFilterMode = "all";
let hoveredCell = null;
let mapGeometry = null;

// Offline Web Audio alerts
let soundEnabled = false;
let audioCtx = null;
const lastBeepAt = { urgent: 0, open: 0, error: 0 };
const seenSelectionGames = new Set();

function beep(freq = 880, duration = 0.12, type = "sine", repeat = 1) {
  if (!soundEnabled) return;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume();
    const now = audioCtx.currentTime;
    for (let i = 0; i < repeat; i++) {
      const osc = audioCtx.createOscillator();
      const gain = audioCtx.createGain();
      osc.type = type;
      osc.frequency.value = freq;
      gain.gain.setValueAtTime(0.001, now + i * (duration + 0.08));
      gain.gain.exponentialRampToValueAtTime(0.08, now + i * (duration + 0.08) + 0.015);
      gain.gain.exponentialRampToValueAtTime(0.001, now + i * (duration + 0.08) + duration);
      osc.connect(gain);
      gain.connect(audioCtx.destination);
      osc.start(now + i * (duration + 0.08));
      osc.stop(now + i * (duration + 0.08) + duration + 0.02);
    }
  } catch { /* Audio unavailable */ }
}

function toggleSound() {
  soundEnabled = !soundEnabled;
  const btn = $("soundToggle");
  btn.textContent = soundEnabled ? "Âm báo: Bật" : "Âm báo: Tắt";
  btn.classList.toggle("ok", soundEnabled);
  btn.setAttribute("aria-pressed", String(soundEnabled));
  if (soundEnabled) beep(660, 0.09, "sine", 1);
}

async function api(path, payload) {
  const options = payload === undefined ? { cache: "no-store" } : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
    cache: "no-store"
  };
  const response = await fetch("/api/" + path, options);
  let data;
  try { data = await response.json(); }
  catch { throw new Error("Ứng dụng localhost trả phản hồi không đọc được."); }
  if (!response.ok) throw new Error(data.error || "Yêu cầu thất bại (HTTP " + response.status + ").");
  return data;
}

function renderNotice() {
  const msg = state.error || lastNotice;
  $("notice").textContent = msg || "";
  $("notice").hidden = !msg;
  if (state.error) $("notice").classList.remove("success");
}

function notify(message, good = false) {
  clearTimeout(noticeTimer);
  lastNotice = message;
  $("notice").classList.toggle("success", good && !localError && !state.error);
  renderNotice();
  noticeTimer = setTimeout(() => { lastNotice = ""; renderNotice(); }, 10000);
}

function changeHtml(id, html) {
  const node = $(id);
  if (node && node._rendered !== html) {
    node.innerHTML = html;
    node._rendered = html;
  }
}

function renderSelect(id, choices, value, placeholder) {
  const node = $(id);
  if (!node) return;
  const key = JSON.stringify(choices) + "|" + (placeholder || "");
  if (node.dataset.choices === key) return;
  const previous = node.value;
  node.dataset.choices = key;
  node.replaceChildren();
  if (!choices.length || placeholder) {
    const option = new Option(placeholder || "Chưa có dữ liệu", "");
    option.disabled = true;
    node.add(option);
  }
  for (const item of choices) node.add(new Option(item.label, String(item.value)));
  const proposed = [value, previous].find(v => choices.some(item => byId(item.value, v)));
  node.value = proposed == null ? (placeholder ? "" : String(choices[0]?.value ?? "")) : String(proposed);
}

function selectedMatch() {
  return state.matches.find(m => byId(m.id, state.match_id));
}

function realMatch() {
  const m = selectedMatch();
  return !!m && (m.is_practice === false || m.is_practice === 0);
}

function gameHasAck(g) {
  if (g.status === "selecting_agents") return !!g.types_selected;
  if (g.status === "in_progress") {
    if (g.ack) return true;
    if (g.days_submitted != null && g.day != null && Number(g.days_submitted) > Number(g.day)) return true;
  }
  return false;
}

function gameUrgency(g, nowSec = Date.now() / 1000) {
  if (g.status === "finished" || g.status === "pending" || g.status === "unknown") return "none";
  const left = Number.isFinite(g.deadline) ? g.deadline - nowSec : null;
  if (g.error) return "danger";
  if (g.status === "selecting_agents") {
    if (g.types_selected) return "main";
    if (left != null && left <= 10) return "danger";
    return "warn";
  }
  if (g.status === "in_progress") {
    if (g.ack === "main") return "main";
    if (g.ack === "safe" || g.ack === "wait") return "safe";
    if (g.days_submitted != null && g.day != null && Number(g.days_submitted) > Number(g.day)) return "main";
    if (left != null && left <= 10) return "danger";
    return "warn";
  }
  return "none";
}

function renderAckCell(g, urgency) {
  if (g.status === "finished") {
    const res = g.result;
    const tid = g.is_demo ? 58 : state.team_id;
    if (res?.detail && tid != null && res.detail[String(tid)]) {
      const d = res.detail[String(tid)];
      const rankIdx = Array.isArray(res.ranking) ? res.ranking.findIndex(x => byId(x, tid)) : -1;
      const rankStr = rankIdx >= 0 ? "Hạng #" + (rankIdx + 1) + " · " : "";
      return '<span class="badge badge-main">' + escapeHtml(rankStr + display(d.distinct_types) + " loại") +
        '</span><small class="cell-note">Lũy kế ' + escapeHtml(display(d.cumulative_daily_types)) +
        " · " + escapeHtml(display(d.total_servings)) + " phần</small>";
    }
    return '<span class="badge badge-muted">Đã kết thúc</span>';
  }
  if (g.status === "pending") {
    return '<span class="badge badge-muted">Chưa mở</span>';
  }
  if (g.status === "selecting_agents") {
    if (g.types_selected) {
      const f = formatFormationShort(g.types);
      return '<span class="badge badge-main">Đã chọn xe' + (f ? " · " + escapeHtml(f) : "") + "</span>";
    }
    const cls = urgency === "danger" ? "badge-danger" : "badge-warn";
    return '<span class="badge ' + cls + '">Chờ xác nhận xe</span>';
  }
  if (g.status === "in_progress") {
    if (g.ack === "main") {
      return '<span class="badge badge-main">Bài chính</span>' +
        (g.ack_at ? '<small class="cell-note ok">Nhận lúc ' + timeOf(g.ack_at) + "</small>" : "");
    }
    if (g.ack === "safe" || g.ack === "wait") {
      const label = planNames[g.ack] || g.ack;
      const extra = g.stage === "solving_main" ? "Đang tính bài chính…" : "Đang giữ bài " + label.toLowerCase();
      return '<span class="badge badge-safe">Đã nhận ' + escapeHtml(label) + "</span>" +
        '<small class="cell-note">' + (g.ack_at ? timeOf(g.ack_at) + " · " : "") + escapeHtml(extra) + "</small>";
    }
    if (g.days_submitted != null && g.day != null && Number(g.days_submitted) > Number(g.day)) {
      return '<span class="badge badge-main">BTC đã nhận</span><small class="cell-note">Từ phiên ngoài / đã lưu</small>';
    }
    const cls = urgency === "danger" ? "badge-danger" : "badge-warn";
    return '<span class="badge ' + cls + '">Chưa xác nhận</span>' +
      (g.error ? '<small class="cell-note err">' + escapeHtml(g.error) + "</small>" : "");
  }
  return '<span class="badge badge-muted">—</span>';
}

function renderBtcCell(g) {
  const status = statusNames[g.status] || g.status || statusNames.unknown;
  let head = status;
  if (g.status === "in_progress" && g.day != null && g.day >= 0) {
    head = "Ngày " + (Number(g.day) + 1) + (g.total_days ? "/" + g.total_days : "");
  }
  let clockHtml = "";
  if (Number.isFinite(g.deadline) && g.status !== "finished") {
    const prefix = g.status === "pending" ? "mở sau " : "còn ";
    clockHtml = ' · <span class="countdown-cell" data-deadline="' + g.deadline +
      '" data-status="' + escapeHtml(g.status) + '" data-ack="' + (gameHasAck(g) ? "1" : "0") +
      '" data-prefix="' + escapeHtml(prefix) + '">—</span>';
  }
  const extra = g.live_distinct != null && g.status === "in_progress"
    ? '<small class="cell-note">Đã thu: ' + g.live_distinct + " loại" +
      (g.live_servings != null ? " · " + g.live_servings + " phần" : "") + "</small>"
    : "";
  return "<strong>" + escapeHtml(head) + "</strong>" + clockHtml + extra;
}

function renderTeamStageCell(g) {
  let label = stageNames[g.stage] || "Theo dõi";
  if (g.playing && g.stage === "observing") label = "Đang điều hành";
  else if (g.armed && !g.playing && g.stage === "observing") label = "Đã bật · chờ cửa sổ mở";
  const notes = [];
  if (g.error) notes.push('<small class="cell-note err">' + escapeHtml(g.error) + "</small>");
  else if (g.last_note) notes.push('<small class="cell-note">' + escapeHtml(g.last_note) + "</small>");
  else if (g.missed_selection && g.status !== "pending") notes.push('<small class="cell-note err">Lỡ chọn xe (mặc định tuần tra)</small>');
  return escapeHtml(label) + notes.join("");
}

function renderHistoryRow(item) {
  const id = String(item.id);
  const match = id.match(/^(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_(.*)$/);
  const name = item.name && item.name !== id ? item.name : (match?.[7] || id);
  const date = match ? match[3] + "/" + match[2] + "/" + match[1] + " · " + match.slice(4, 7).join(":") : id;
  const days = item.total_days ? (item.days_done || 0) + "/" + item.total_days + " ngày" :
    item.days_done ? item.days_done + " ngày" : "";
  const badges = [];
  if (item.rank != null) badges.push('<span class="badge badge-main">Hạng #' + escapeHtml(item.rank) + "</span>");
  if (item.score) {
    badges.push('<span class="list-score">' + escapeHtml(item.score.distinct_types) + " loại · " +
      escapeHtml(item.score.cumulative_daily_types) + " · " + escapeHtml(item.score.total_servings) + " phần</span>");
  }
  if (days) badges.push('<span class="badge badge-muted">' + escapeHtml(days) + "</span>");
  badges.push('<span class="badge ' + (item.mode === "fake" ? "badge-info" : "badge-safe") + '">' + modeName(item.mode) + "</span>");
  return '<a class="list-row" href="#run=' + escapeHtml(encodeURIComponent(id)) + '"><span><strong>' +
    escapeHtml(name) + "</strong><small>" + escapeHtml(date) +
    (item.team_id != null ? " · Đội #" + escapeHtml(item.team_id) : "") +
    '</small></span><span class="list-row-end">' + badges.join("") + '<span class="arrow" aria-hidden="true">›</span></span></a>';
}

function renderHistoryList(list, emptyMsg) {
  if (!list.length) return empty(emptyMsg);
  return list.map(renderHistoryRow).join("");
}

function renderMasthead() {
  const eng = $("mastEngine");
  if (state.engine === "ready") {
    eng.textContent = "C++17: Sẵn sàng";
    eng.className = "mast-pill ok";
  } else if (state.engine === "error") {
    eng.textContent = "C++17: Lỗi";
    eng.className = "mast-pill danger";
  } else {
    eng.textContent = "C++17: Chưa kiểm";
    eng.className = "mast-pill warn";
  }

  const btc = $("mastBtc");
  if (localError) {
    btc.textContent = "Localhost: Mất kết nối";
    btc.className = "mast-pill danger";
  } else if (state.connected) {
    btc.textContent = "BTC: Đội #" + display(state.team_id);
    btc.className = "mast-pill ok";
  } else {
    btc.textContent = "BTC: Chưa kết nối";
    btc.className = "mast-pill";
  }

  $("railParams").textContent = "Margin " + display(state.margin) + "s · " + display(state.max_threads) + " luồng";
  const champ = state.champion || {};
  $("railSolver").textContent = championName();
  $("railSolver").style.color = champ.is_champion === false ? "#d9480f" : "";
  $("railSolver").title = champ.is_champion === false ? "Đang dùng solver thử, không phải Champion" : "";
  $("railCommit").textContent = "commit " + display(champ.commit) + (champ.dirty ? " · ⚠️ chưa commit" : "");
  $("railCommit").style.color = champ.dirty ? "#d9480f" : "";
}

function championName() {
  return (state && state.champion && state.champion.label) || "cpp_planner";
}

function renderTriage() {
  const banner = $("triageBanner");
  const nowSec = Date.now() / 1000;
  if (localError) {
    const syncText = lastSyncAt ? "Lần cập nhật cuối: " + timeOf(lastSyncAt) + " (" + Math.max(0, Math.round(nowSec - lastSyncAt)) + " giây trước)." : "";
    banner.innerHTML = "<span><strong>Mất kết nối ứng dụng localhost.</strong> Dữ liệu đang hiển thị là bản chụp gần nhất. " +
      escapeHtml(syncText) + " Kiểm tra tiến trình Python.</span>";
    banner.hidden = false;
    return;
  }
  const urgentGames = state.games.filter(g => gameUrgency(g, nowSec) === "danger");
  if (urgentGames.length) {
    const g = urgentGames[0];
    const href = g.run ? "#run=" + encodeURIComponent(g.run) : "#game=" + encodeURIComponent(g.id);
    const reason = g.error ? g.error :
      g.status === "selecting_agents" ? "Sắp hết giờ chọn xe và chưa có xác nhận." :
      "Sắp hết giờ ngày " + (Number(g.day || 0) + 1) + " mà BTC chưa xác nhận bài!";
    banner.innerHTML = "<span><strong>Cần chú ý · " + escapeHtml(g.name) + ":</strong> " + escapeHtml(reason) +
      (urgentGames.length > 1 ? " (và " + (urgentGames.length - 1) + " câu khác)" : "") +
      '</span><a class="button secondary btn-sm" href="' + escapeHtml(href) + '">Mở câu này</a>';
    banner.hidden = false;
    if (nowSec - lastBeepAt.urgent > 6) {
      lastBeepAt.urgent = nowSec;
      beep(920, 0.14, "triangle", 2);
    }
    return;
  }
  banner.hidden = true;
}

function checkAudioTriggers() {
  const nowSec = Date.now() / 1000;
  for (const g of state.games) {
    if (g.status === "selecting_agents" && !seenSelectionGames.has(g.id)) {
      seenSelectionGames.add(g.id);
      if (nowSec - lastBeepAt.open > 2) {
        lastBeepAt.open = nowSec;
        beep(740, 0.12, "sine", 2);
      }
    }
  }
}

function renderPreflightAndSetup() {
  const match = selectedMatch();
  const s1 = state.engine === "ready";
  const s2 = !!state.connected;
  const s3 = !!match;
  const s4 = !!state.auto || state.games.some(g => !g.is_demo && (g.armed || g.playing));

  const bar = $("preflightBar");
  if (!s1 || !s2 || !s3) {
    bar.innerHTML =
      "<strong>Chuẩn bị trước trận:</strong>" +
      '<a class="preflight-step ' + (s1 ? "done" : "todo") + '" href="#setup">' + (s1 ? "✓" : "1.") + " Kiểm tra C++17</a>" +
      '<a class="preflight-step ' + (s2 ? "done" : "todo") + '" href="#setup">' + (s2 ? "✓" : "2.") + " Kết nối BTC</a>" +
      '<a class="preflight-step ' + (s3 ? "done" : "todo") + '" href="#setup">' + (s3 ? "✓" : "3.") + " Chọn trận</a>" +
      '<span class="preflight-step ' + (s4 ? "done" : "") + '">' + (s4 ? "✓" : "4.") + " Bật tự động thi</span>";
    bar.hidden = false;
  } else {
    bar.hidden = true;
  }

  changeHtml("setupChecklist",
    '<div class="check-card ' + (s1 ? "ok" : "warn") + '"><span class="check-dot">' + (s1 ? "✓" : "1") +
    "</span><div><strong>Engine C++17</strong><small>" +
    (s1 ? "Sẵn sàng (" + display(state.engine_info?.load_ms) + " ms · " + display(state.cpu_count) + " nhân CPU)" : "Chưa nạp thử trên máy này") +
    "</small></div></div>" +
    '<div class="check-card ' + (s2 ? "ok" : "warn") + '"><span class="check-dot">' + (s2 ? "✓" : "2") +
    "</span><div><strong>Kết nối BTC</strong><small>" +
    (s2 ? "Đội #" + display(state.team_id) + " · " + escapeHtml(state.base_url) : "Chưa đăng nhập máy chủ BTC") +
    "</small></div></div>" +
    '<div class="check-card ' + (s3 ? "ok" : "warn") + '"><span class="check-dot">' + (s3 ? "✓" : "3") +
    "</span><div><strong>Trận theo dõi</strong><small>" +
    (s3 ? "#" + escapeHtml(match.id) + " · " + escapeHtml(match.name) + (match.is_practice ? " (Practice)" : " (Thi đấu)") : "Chưa chọn trận") +
    "</small></div></div>"
  );

  // Env summary (safe preview without secrets)
  if (state.env) {
    const e = state.env;
    const parts = ["Server .env: <code>" + escapeHtml(e.base_url) + "</code>"];
    if (e.account) parts.push("Tài khoản: <code>" + escapeHtml(e.account) + "</code>");
    if (e.has_password) parts.push("đã có mật khẩu");
    else if (e.has_token) parts.push("đã có token");
    else parts.push("chưa cấu hình mật khẩu/token");
    changeHtml("envSummary", parts.join(" · ") + ". Mật khẩu và token chỉ do backend xử lý.");
  }

  if (state.base_url && !$("baseUrl").dataset.initialized && document.activeElement !== $("baseUrl")) {
    $("baseUrl").value = state.base_url;
    $("baseUrl").dataset.initialized = "1";
  }
  if (state.env && !$("noProxy").dataset.initialized) {
    $("noProxy").checked = !!state.env.no_proxy;
    $("skipSsl").checked = state.env.verify_ssl === false;
    $("noProxy").dataset.initialized = "1";
  }
  const sel = $("solverSelect");
  const choices = state.solver_choices || [];
  if (sel.options.length !== choices.length) {
    sel.innerHTML = "";
    for (const c of choices) {
      const o = document.createElement("option");
      o.value = c.key;
      o.textContent = c.label;
      sel.appendChild(o);
    }
    sel.dataset.initialized = "";
  }
  if (!sel.dataset.initialized && document.activeElement !== sel && state.solver_key) {
    sel.value = state.solver_key;
    sel.dataset.initialized = "1";
  }
  if (!$("marginInput").dataset.initialized && document.activeElement !== $("marginInput")) {
    $("marginInput").value = state.margin ?? 3.0;
    $("threadsInput").value = state.max_threads ?? state.cpu_count ?? 8;
    $("marginInput").dataset.initialized = "1";
  }
  $("disconnectBtn").hidden = !state.connected;
  $("disconnectBtn").disabled = working;
  $("connectEnv").disabled = working;
  $("refreshMatches").disabled = working || !state.connected;
  $("setupConnection").textContent = state.connected ? "Đã kết nối · Đội #" + display(state.team_id) : "Chưa kết nối";
  const champ = state.champion || {};
  $("engine").textContent = ({
    unchecked: "Chưa kiểm tra trên máy này. Bấm nút bên dưới để biên dịch/nạp sẵn thư viện trước giờ thi.",
    ready: "Đã nạp và kiểm tra thành công engine C++17 (" + championName() + ").",
    error: "Không nạp được engine C++. Kiểm tra clang++/g++ và thử lại."
  }[state.engine] || "Chưa kiểm tra trên máy này.") +
    (champ.dirty ? " ⚠️ Code trong src/ hoặc scripts/ chưa commit: commit trước giờ thi." : "");
  $("engineMeta").textContent = state.engine_info
    ? "Nạp trong " + state.engine_info.load_ms + " ms · " + state.engine_info.cpu_count + " nhân"
    : "";
}

function renderState() {
  renderMasthead();
  renderPreflightAndSetup();
  checkAudioTriggers();

  const match = selectedMatch();
  const realGames = state.games.filter(g => !g.is_demo);
  const demoGames = state.games.filter(g => g.is_demo);
  const armedCount = realGames.filter(g => g.armed && !g.playing).length;
  const playingCount = state.games.filter(g => g.playing).length;
  const finishedDemoCount = demoGames.filter(g => !g.playing).length;
  const nowSec = Date.now() / 1000;

  $("connection").textContent = localError ? "Mất kết nối localhost" : state.connected ? "Đã kết nối BTC" : "Chưa kết nối BTC";
  $("connection").className = "status " + (localError ? "danger" : state.connected ? "ok" : "");

  $("team").textContent = state.team_id != null ? "Đội #" + state.team_id : "Chưa kết nối";
  $("teamSub").textContent = state.account ? state.account : (state.connected ? state.base_url : "Vào Thiết lập để kết nối");
  $("matchLabel").textContent = match ? "#" + match.id + " · " + match.name : "Chưa chọn trận";
  $("matchSub").textContent = match ? (match.is_practice ? "Practice (chỉ theo dõi)" : "Thi đấu theo đồng hồ") : "Có thể diễn tập ngay bên dưới";
  $("autoLabel").textContent = state.auto ? "Tự động cả trận" : armedCount ? armedCount + " câu đã bật" : playingCount ? playingCount + " câu đang chạy" : "Chỉ theo dõi";
  $("autoSub").textContent = state.auto ? "Tự vào mọi câu khi mở" : "Không tự nộp nếu chưa bật";
  $("cpuLabel").textContent = playingCount + " đang chạy · " + display(state.threads_per_game) + " luồng/câu";
  $("cpuSub").textContent = "Máy " + display(state.cpu_count) + " nhân · giới hạn " + display(state.max_threads) + " · margin " + display(state.margin) + "s";

  const activeCount = state.games.filter(g => g.status === "in_progress" || g.status === "selecting_agents").length;
  const unackedCount = state.games.filter(g => (g.status === "in_progress" || g.status === "selecting_agents") && !gameHasAck(g)).length;
  const finishedCount = state.games.filter(g => g.status === "finished").length;
  $("gameCount").textContent = state.games.length
    ? state.games.length + " câu · " + activeCount + " đang mở" +
      (unackedCount ? " · " + unackedCount + " chưa xác nhận" : "") +
      (finishedCount ? " · " + finishedCount + " đã xong" : "")
    : "Chưa có câu nào đang hiển thị.";

  $("refreshQuestions").hidden = !state.connected || state.match_id == null;
  $("refreshQuestions").disabled = working;
  $("practiceHint").hidden = !(match && match.is_practice);

  $("startAuto").disabled = working || !realMatch() || state.auto || !state.connected || !!localError;
  $("stopNew").disabled = working || (!state.auto && !armedCount);
  $("startAuto").textContent = state.auto ? "Đã bật tự động cả trận" : "Bật tự động cho cả trận";
  $("clearDemos").hidden = finishedDemoCount === 0;
  $("clearDemos").disabled = working;
  $("actionsNote").textContent = playingCount
    ? "Đang chạy " + playingCount + " runner trong tiến trình Python (an toàn khi F5 hoặc đóng tab)."
    : "";

  const gRows = state.games.map(g => {
    const real = !g.is_demo;
    const urgency = gameUrgency(g, nowSec);
    const rowClass = urgency !== "none" ? ' class="row-' + urgency + '"' : "";
    const href = g.run ? "#run=" + encodeURIComponent(g.run) : "#game=" + encodeURIComponent(g.id);
    const canArm = !working && !localError && real && realMatch() && !state.auto && !g.armed && !g.playing && g.status !== "finished";
    const canDisarm = !working && !localError && real && g.armed && !g.playing;
    const stale = Number.isFinite(g.updated) && (nowSec - g.updated) > 12 && g.status !== "finished";
    const metaParts = [];
    if (g.map_size) metaParts.push(g.map_size);
    if (g.agent_count) metaParts.push(g.agent_count + " xe");
    if (g.playing) metaParts.push("runner đang chạy");

    let ctrl = '<div class="row-actions">';
    if (canArm) ctrl += '<button type="button" class="secondary btn-sm" data-arm="' + escapeHtml(g.id) + '">Chơi câu</button>';
    else if (canDisarm) ctrl += '<button type="button" class="secondary btn-sm" data-disarm="' + escapeHtml(g.id) + '">Hủy chờ</button>';
    else if (g.playing) ctrl += '<span class="badge badge-info">Đang chạy</span>';
    ctrl += '<a class="text-link" href="' + escapeHtml(href) + '">Chi tiết</a></div>';

    return "<tr" + rowClass + '><td class="long"><a class="text-link" href="' + escapeHtml(href) + '">' +
      escapeHtml(g.name) + "</a>" +
      (metaParts.length ? '<small class="cell-note">' + escapeHtml(metaParts.join(" · ")) + "</small>" : "") +
      '</td><td class="long">' + renderBtcCell(g) +
      '</td><td class="long">' + renderTeamStageCell(g) +
      '</td><td class="long">' + renderAckCell(g, urgency) +
      '</td><td class="num' + (stale ? " stale-time" : "") + '">' + timeOf(g.updated) +
      (stale ? '<small class="cell-note err">cũ ' + Math.round(nowSec - g.updated) + "s</small>" : "") +
      "</td><td>" + ctrl + "</td></tr>";
  });

  changeHtml("games", gRows.length
    ? table(["Câu", "BTC đang ở đâu?", "Đội mình đang làm gì?", "Bài nào BTC đã nhận?", "Cập nhật", "Điều khiển"], gRows)
    : empty(state.connected
      ? (match ? "Đang chờ BTC công bố danh sách câu của trận này." : "Vào Thiết lập để chọn trận cần theo dõi.")
      : "Kết nối với BTC để theo dõi trận thật, hoặc chạy Diễn tập ngay bên dưới để kiểm tra máy."));

  // Demo catalog select
  const catalog = state.demo_catalog?.length ? state.demo_catalog : state.demos.map(v => ({ key: v, label: v }));
  const demoChoices = catalog.map(m => ({
    value: m.key,
    label: m.label + (m.width ? " · " + m.width + "×" + m.height + " · " + m.days + " ngày" : "")
  }));
  renderSelect("demoSelect", demoChoices, null, "");
  $("demoForm").querySelector("button[type=submit]").disabled = working || !demoChoices.length;
  $("demoLoad2").disabled = working || demoChoices.length < 2;
  $("demoLoad3").disabled = working || demoChoices.length < 3;

  $("check").disabled = working;
  $("connectForm").querySelector("button[type=submit]").disabled = working;
  const options = state.matches.map(m => ({
    value: m.id,
    label: "#" + m.id + " · " + m.name + (m.is_practice ? " · Practice" : " · Thi đấu") + (m.is_active ? "" : " (đóng)")
  }));
  renderSelect("matchSelect", options, state.match_id, options.length ? "Chọn trận…" : "Chưa có trận");
  $("matchForm").querySelector("button[type=submit]").disabled = working || !state.connected || !options.length;

  changeHtml("recent", renderHistoryList(state.history.slice(0, 5), "Các lượt diễn tập và thi đấu sẽ xuất hiện ở đây."));
  renderFilteredHistory();
  renderTriage();
  renderNotice();
  updateClocks();
}

function renderFilteredHistory() {
  const q = historyQuery.trim().toLowerCase();
  const filtered = state.history.filter(item => {
    if (historyModeFilter !== "all" && item.mode !== historyModeFilter) return false;
    if (q && !(String(item.name || "").toLowerCase().includes(q) || String(item.id || "").toLowerCase().includes(q))) return false;
    return true;
  });
  $("historyCount").textContent = filtered.length === state.history.length
    ? state.history.length + " lượt chạy"
    : filtered.length + " / " + state.history.length + " lượt chạy";
  changeHtml("historyList", renderHistoryList(filtered, q ? "Không có lượt chạy nào khớp từ khóa." : "Chưa có lịch sử chạy."));
}

function updateClocks() {
  const nowMs = Date.now();
  const nowSec = nowMs / 1000;
  $("clock").textContent = fmtTime.format(new Date(nowMs));
  const syncEl = $("mastSync");
  if (localError) {
    syncEl.textContent = lastSyncAt ? "mất kết nối · cuối " + timeOf(lastSyncAt) : "mất kết nối";
    syncEl.className = "local stale";
  } else if (lastSyncAt) {
    const age = Math.max(0, Math.round(nowSec - lastSyncAt));
    syncEl.textContent = age > 5 ? "cũ " + age + "s" : "localhost";
    syncEl.className = age > 5 ? "local stale" : "local";
  }

  for (const node of document.querySelectorAll("[data-deadline]")) {
    const deadline = Number(node.dataset.deadline);
    const status = node.dataset.status || "";
    const hasAck = node.dataset.ack === "1";
    const prefix = node.dataset.prefix || "";
    const rawLeft = deadline - nowSec;
    if (rawLeft <= 0) {
      node.classList.remove("urgent");
      node.classList.add("waiting-zero");
      if (status === "pending") node.textContent = "chờ BTC mở chọn xe";
      else if (status === "selecting_agents") node.textContent = "chờ BTC mở ngày 1";
      else node.textContent = "chờ BTC mở ngày mới";
    } else {
      node.classList.remove("waiting-zero");
      node.classList.toggle("urgent", !hasAck && status !== "pending" && rawLeft <= 10);
      node.textContent = prefix + formatDuration(rawLeft);
    }
  }

  // Update detail live countdown if visible
  if (view === "detail") {
    const game = selectedRow();
    const cd = $("detailCountdown");
    if (game && Number.isFinite(game.deadline) && game.status !== "finished") {
      const rawLeft = game.deadline - nowSec;
      const hasAck = gameHasAck(game);
      if (rawLeft <= 0) {
        cd.textContent = game.status === "selecting_agents" ? "Chờ BTC mở ngày 1" : "Chờ BTC mở ngày mới";
        cd.classList.remove("urgent");
      } else {
        const label = game.status === "selecting_agents" ? "Chọn xe · " :
          game.status === "pending" ? "Mở sau · " :
          "Ngày " + (Number(game.day || 0) + 1) + (game.total_days ? "/" + game.total_days : "") + " · ";
        cd.textContent = label + formatDuration(rawLeft);
        cd.classList.toggle("urgent", !hasAck && game.status !== "pending" && rawLeft <= 10);
      }
    }
  }
}

async function refresh() {
  const seq = ++refreshVersion;
  try {
    const next = await api("state");
    if (seq !== refreshVersion) return;
    state = next;
    localError = "";
    lastSyncAt = Date.now() / 1000;
    renderState();
    if (view === "detail") await refreshDetail();
  } catch {
    if (seq !== refreshVersion) return;
    localError = "Mất kết nối ứng dụng localhost.";
    renderState();
  }
}

async function mutate(route, payload, success, then) {
  if (working) return;
  working = true;
  renderState();
  try {
    const result = await api(route, payload);
    if (then) then(result);
    if (success) notify(success, true);
  } catch (err) {
    notify(err.message);
  } finally {
    working = false;
    await refresh();
    renderState();
  }
}

function askArm(gameId) {
  const match = selectedMatch();
  if (!match || !realMatch() || working || localError) return;
  const game = state.games.find(g => byId(g.id, gameId));
  armed = { match_id: match.id, team_id: state.team_id, game_id: gameId || null };
  $("armTitle").textContent = game ? "Bật nộp bài cho " + game.name + "?" : "Bật tự động nộp bài cho cả trận?";
  $("armText").textContent = "Đội #" + display(armed.team_id) + " · Trận #" + match.id + " · " + match.name +
    ". Runner sẽ dùng " + championName() + " + dự phòng greedy_sf để chọn xe và nộp bài lên BTC cho " +
    (game ? "câu " + game.name : "mọi câu khi cửa sổ mở") +
    ". Chỉ một máy được điều hành tài khoản này: hai máy cùng nộp sẽ ghi đè bài của nhau.";
  $("armDialog").showModal();
}

function stopPlayback() {
  if (playTimer) {
    clearInterval(playTimer);
    playTimer = null;
  }
  const btn = $("playReplay");
  if (btn) btn.textContent = "▶ Phát";
}

function route() {
  stopPlayback();
  const hash = location.hash.slice(1);
  let id = "";
  try { id = decodeURIComponent(hash.slice(hash.indexOf("=") + 1)); } catch { /* Invalid link */ }
  const nextRun = hash.startsWith("run=") ? id : "";
  const nextGame = hash.startsWith("game=") ? id : "";
  const nextView = nextRun || nextGame ? "detail" : ["setup", "history"].includes(hash) ? hash : "overview";
  if (view !== "detail" && nextView === "detail") cameFrom = view;

  selectedRun = nextRun;
  selectedGame = nextGame;
  view = nextView;
  pageVersion++;
  run = null;
  runSignature = "";
  selectedDay = null;
  followDay = true;
  replay = null;
  replayKey = "";
  step = 0;
  hoveredCell = null;

  for (const section of document.querySelectorAll(".view")) section.hidden = section.id !== view;
  for (const link of document.querySelectorAll(".nav-item")) {
    const activeTarget = view === "detail" ? (cameFrom === "history" ? "history" : "overview") : view;
    const current = link.hash === "#" + activeTarget;
    link.classList.toggle("active", current);
    if (current) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (view === "detail") {
    const back = $("detailBack");
    back.href = "#" + (cameFrom === "history" ? "history" : "overview");
    back.textContent = cameFrom === "history" ? "‹ Lịch sử chạy" : "‹ Tổng quan";
    $("runBody").hidden = true;
    $("runError").hidden = true;
    $("detailLiveControls").hidden = true;
    $("runTitle").textContent = "Chi tiết lượt chạy";
    $("runName").textContent = "";
    $("runMode").textContent = "Đang tải";
    refreshDetail();
  }
  window.scrollTo(0, 0);
}

function selectedRow() {
  return state.games.find(g => (selectedGame && byId(g.id, selectedGame)) || (selectedRun && byId(g.run, selectedRun)));
}

async function refreshDetail() {
  const version = pageVersion;
  const game = selectedRow();
  if (selectedGame && game?.run) {
    location.replace("#run=" + encodeURIComponent(game.run));
    return;
  }
  try {
    const data = selectedRun
      ? await api("run?id=" + encodeURIComponent(selectedRun))
      : game
        ? { id: game.id, name: game.name, team_id: state.team_id, mode: game.is_demo ? "fake" : "live", config: null, events: [] }
        : null;
    if (version !== pageVersion) return;
    if (!data) throw new Error("Câu chưa có trong danh sách đang theo dõi.");
    const signature = JSON.stringify([data, game?.stage, game?.ack, game?.ack_at, game?.status, game?.result, game?.error, game?.armed, game?.playing, game?.types_selected, game?.days_submitted]);
    if (signature !== runSignature) {
      runSignature = signature;
      run = data;
      renderDetail();
    }
    $("runBody").hidden = false;
    $("runError").hidden = !game?.error;
    if (game?.error) $("runError").textContent = game.error;
  } catch (error) {
    if (version !== pageVersion) return;
    $("runError").textContent = error.message;
    $("runError").hidden = false;
  }
}

function last(list, predicate) {
  for (let i = list.length - 1; i >= 0; --i) if (predicate(list[i])) return list[i];
  return null;
}

function currentOpening() {
  return last(run?.events || [], e => e.kind === "day_open" && e.day === selectedDay);
}

function lastAck(day = selectedDay) {
  return last(run?.events || [], e => e.kind === "submit" && e.day === day && e.ok === true);
}

function selectedReplayKey() {
  const ack = lastAck(selectedDay);
  return ack ? JSON.stringify([run.id, selectedDay, ack.t, ack.label]) : "";
}

function describeEvent(e) {
  const day = e.day == null ? "" : "Ngày " + (e.day + 1) + " · ";
  switch (e.kind) {
    case "day_open":
      return day + "Mở ngày, còn " + display(e.deadline_in) + "s (đã thu " + (e.seen?.length || 0) + " loại)";
    case "submit":
      return day + (e.ok ? "BTC đã nhận" : "Chưa xác nhận") + " · " + (planNames[e.label] || e.label) + " · HTTP " + display(e.status);
    case "day_done":
      return day + "Chốt ngày · " + (planNames[e.final] || "Chưa có bài") +
        (e.score ? " · điểm +" + e.score[0] + " mới / " + e.score[1] + " loại / " + e.score[2] + " phần" : "") +
        (e.main?.secs != null ? " (bài chính " + e.main.secs + "s)" : "");
    case "finished":
      return "Trận đấu kết thúc · đã ghi kết quả BTC";
    case "select_types":
      return "Chọn đội hình " + (formatFormationShort(e.types) || "") + " · " + (e.ok ? "BTC đã nhận" : "Chưa xác nhận") + " · HTTP " + display(e.status);
    case "selection_kept":
      return "Giữ đội hình xe đã được BTC xác nhận trước đó" + (e.types ? " (" + formatFormationShort(e.types) + ")" : "");
    case "selection_missed":
      return "Đã qua cửa sổ chọn xe (" + display(e.state_status) + ") · dùng đội hình mặc định của BTC";
    case "network_error":
      return "Gián đoạn kết nối mạng (lần thử " + (Number(e.attempt || 0) + 1) + ")";
    case "transient_http":
      return "Máy chủ bận · đang thử lại (HTTP " + display(e.status) + ")";
    case "config_not_ready":
      return "Đang chờ BTC mở cấu hình bản đồ";
    case "main_late":
      return day + "Bài chính tính xong sau hạn (" + display(e.secs) + "s) · giữ bài dự phòng";
    case "main_failed":
      return day + "Bài chính không hợp lệ · giữ bài dự phòng";
    case "safe_invalid":
      return day + "Bài dự phòng không hợp lệ · chuyển sang đứng chờ";
    default:
      return day + e.kind;
  }
}

function dayKeepReason(e, events) {
  const dayEvents = events.filter(ev => ev.day === e.day);
  const hasLate = dayEvents.some(ev => ev.kind === "main_late");
  const hasFail = dayEvents.some(ev => ev.kind === "main_failed");
  if (e.final === "main") {
    if (e.safe?.score && e.score) {
      const d1 = e.score[0] - e.safe.score[0];
      const d2 = e.score[1] - e.safe.score[1];
      const d3 = e.score[2] - e.safe.score[2];
      const gains = [];
      if (d1 > 0) gains.push("+" + d1 + " loại mới");
      if (d2 > 0) gains.push("+" + d2 + " loại ngày");
      if (d3 > 0) gains.push("+" + d3 + " phần");
      return gains.length ? "Nâng cấp (" + gains.join(", ") + ")" : "Cập nhật bài chính";
    }
    return "Đã nhận bài chính";
  }
  if (e.final === "safe" || e.final === "wait") {
    if (hasLate) return "Giữ dự phòng: bài chính xong sau hạn";
    if (hasFail || e.main?.has_error) return "Giữ dự phòng: bài chính lỗi/không hợp lệ";
    if (e.main?.score && e.safe?.score) {
      if (JSON.stringify(e.main.score) === JSON.stringify(e.safe.score)) return "Giữ dự phòng: bằng điểm bài chính";
      return "Giữ dự phòng: bài chính không tốt hơn";
    }
    return "Giữ bài " + (planNames[e.final] || e.final).toLowerCase();
  }
  return "Chưa có bài được xác nhận";
}

function renderRanking(result, teamId, liveStandings, liveTeamCount) {
  if (result?.detail) {
    const order = Array.isArray(result.ranking) ? result.ranking : [];
    const ids = [...new Set([...order.map(String), ...Object.keys(result.detail)])];
    const rows = ids.map(id => {
      const score = result.detail[id] || {};
      const ix = order.findIndex(item => byId(item, id));
      const resp = Number.isFinite(score.cumulative_response_time) ? Number(score.cumulative_response_time).toFixed(2) : "—";
      const vals = [
        ix >= 0 ? ix + 1 : "—",
        "#" + id + (byId(id, teamId) ? " · Đội mình" : ""),
        display(score.distinct_types),
        display(score.cumulative_daily_types),
        display(score.total_servings),
        resp,
        score.days_submitted != null ? String(score.days_submitted) : "—"
      ];
      return "<tr" + (byId(id, teamId) ? ' class="own"' : "") + ">" +
        vals.map((v, i) => '<td' + (i !== 1 ? ' class="num"' : "") + ">" + escapeHtml(v) + "</td>").join("") + "</tr>";
    });
    return rows.length
      ? table(["Hạng", "Đội", "Loại toàn trận", "Loại lũy kế", "Số phần", "Phản hồi (s)", "Ngày nộp"], rows, "ranking-wrap")
      : empty("Chưa có đội được xếp hạng.");
  }
  if (Array.isArray(liveStandings) && liveStandings.length) {
    const rows = liveStandings.map((item, idx) => {
      const mine = byId(item.team_id, teamId);
      const sel = item.types_selected ? "Đã chọn" : item.missed_selection ? "Lỡ chọn" : "Chưa";
      return "<tr" + (mine ? ' class="own"' : "") + '><td class="num">' + (idx + 1) +
        "</td><td>#" + escapeHtml(item.team_id) + (mine ? " · Đội mình" : "") +
        '</td><td class="num">' + escapeHtml(item.distinct_types) +
        '</td><td class="num">' + escapeHtml(item.total_servings) +
        '</td><td class="num">' + escapeHtml(item.days_submitted) +
        "</td><td>" + escapeHtml(sel) + "</td></tr>";
    });
    return table(["Tạm xếp", "Đội (" + display(liveTeamCount || liveStandings.length) + ")", "Loại đã thu", "Số phần", "Ngày nộp", "Chọn xe"], rows, "ranking-wrap");
  }
  return empty("Chưa có bảng xếp hạng từ BTC.");
}

function renderDetail() {
  if (!run) return;
  const events = run.events || [];
  const game = selectedRow();
  const done = new Map();
  for (const e of events) if (e.kind === "day_done") done.set(e.day, e);
  const opens = [...new Set(events.filter(e => e.kind === "day_open").map(e => e.day))].sort((a, b) => a - b);
  const finished = last(events, e => e.kind === "finished");
  const recentAck = last(events, e => e.kind === "submit" && e.ok);
  const selection = last(events, e => (e.kind === "select_types" && e.ok) || e.kind === "selection_kept");
  const types = selection?.types || game?.types || null;

  $("runTitle").textContent = run.name === run.id ? "Chi tiết lượt chạy" : run.name;
  $("runName").textContent = run.id;
  $("runMode").textContent = modeName(run.mode) + (run.team_id != null ? " · Đội #" + run.team_id : "");
  $("runMode").className = "status " + (finished ? "ok" : game?.playing ? "warn" : "");

  // Live action controls in detail topbar
  const liveBox = $("detailLiveControls");
  if (game && game.status !== "finished") {
    liveBox.hidden = false;
    const urgency = gameUrgency(game);
    const ackBadge = $("detailAckBadge");
    if (game.status === "selecting_agents") {
      ackBadge.textContent = game.types_selected ? "Đã chọn xe" : "Chờ xác nhận xe";
      ackBadge.className = "badge " + (game.types_selected ? "badge-main" : urgency === "danger" ? "badge-danger" : "badge-warn");
    } else if (game.ack === "main") {
      ackBadge.textContent = "Đã nhận bài chính";
      ackBadge.className = "badge badge-main";
    } else if (game.ack === "safe" || game.ack === "wait") {
      ackBadge.textContent = "Đang giữ " + (planNames[game.ack] || game.ack);
      ackBadge.className = "badge badge-safe";
    } else if (game.status === "in_progress") {
      ackBadge.textContent = "Chưa xác nhận bài";
      ackBadge.className = "badge " + (urgency === "danger" ? "badge-danger" : "badge-warn");
    } else {
      ackBadge.textContent = statusNames[game.status] || "Chờ mở";
      ackBadge.className = "badge badge-muted";
    }
    const real = !game.is_demo;
    $("detailArmBtn").hidden = !(real && realMatch() && !state.auto && !game.armed && !game.playing);
    $("detailArmBtn").disabled = working || !!localError;
    $("detailDisarmBtn").hidden = !(real && game.armed && !game.playing);
    $("detailDisarmBtn").disabled = working || !!localError;
  } else {
    liveBox.hidden = true;
  }

  // Metrics
  const totalDays = run.config?.daySteps?.length || game?.total_days || null;
  $("daysDone").textContent = done.size + (totalDays ? " / " + totalDays : "");
  $("daysMeta").textContent = opens.length ? "Đang xem ngày " + ((selectedDay ?? opens.at(-1)) + 1) : "Chưa mở ngày đầu";
  $("lastPlan").textContent = recentAck
    ? (planNames[recentAck.label] || recentAck.label) + " · ngày " + (recentAck.day + 1)
    : (game?.types_selected ? "Đã chọn đội hình" : "Chưa ghi nhận");
  $("lastPlanTime").textContent = recentAck ? "BTC nhận lúc " + timeOf(recentAck.t) : "";

  // Cumulative / Final score
  const finalRes = finished?.result || game?.result;
  const tid = run.team_id ?? (run.mode === "fake" ? 58 : state.team_id);
  const myFinal = finalRes?.detail && tid != null ? finalRes.detail[String(tid)] : null;
  if (myFinal) {
    const rIdx = Array.isArray(finalRes.ranking) ? finalRes.ranking.findIndex(x => byId(x, tid)) : -1;
    $("detailScore").textContent = display(myFinal.distinct_types) + " / " + display(myFinal.cumulative_daily_types) + " / " + display(myFinal.total_servings);
    $("detailScoreSub").textContent = (rIdx >= 0 ? "Hạng #" + (rIdx + 1) + " · " : "") + "Loại trận / Lũy kế / Phần";
  } else if (done.size) {
    let c1 = 0, c2 = 0, c3 = 0;
    for (const d of done.values()) {
      if (Array.isArray(d.score)) { c1 += d.score[0]; c2 += d.score[1]; c3 += d.score[2]; }
    }
    $("detailScore").textContent = c1 + " / " + c2 + " / " + c3;
    $("detailScoreSub").textContent = "Tích lũy tạm (C1 / C2 / C3)";
  } else {
    $("detailScore").textContent = "—";
    $("detailScoreSub").textContent = "Loại mới / Loại ngày / Phần";
  }

  $("solverPhase").textContent = (finished ? "Đã kết thúc" : stageNames[game?.stage]) || "Theo nhật ký";
  $("formationMeta").textContent = formatFormation(types) || (run.config?.agents ? run.config.agents.length + " xe" : "");

  if (followDay || !opens.includes(selectedDay)) selectedDay = opens.at(-1) ?? null;
  renderSelect("daySelect", opens.map(d => ({ value: d, label: "Ngày " + (d + 1) })), selectedDay, opens.length ? "" : "Trước ngày đầu");
  if (selectedDay != null) $("daySelect").value = String(selectedDay);
  $("daySelect").disabled = !opens.length;

  // Daily breakdown table
  const dailyRows = [...done.values()].sort((a, b) => b.day - a.day).map(e => {
    const s = e.score || [];
    const ackEv = lastAck(e.day);
    const ackBadgeCls = e.final === "main" ? "badge-main" : (e.final === "safe" || e.final === "wait") ? "badge-safe" : "badge-danger";
    const safeTxt = e.safe?.score ? scoreTupleText(e.safe.score) + (e.safe.at != null ? " (" + e.safe.at + "s)" : "") : "—";
    const mainTxt = e.main?.score
      ? scoreTupleText(e.main.score) + (e.main.secs != null ? " (" + e.main.secs + "s)" : "")
      : (e.main?.secs != null ? "— (" + e.main.secs + "s)" : "—");
    const reason = dayKeepReason(e, events);
    const selectedCls = e.day === selectedDay ? " selected-day-row" : "";
    return '<tr class="clickable-row' + selectedCls + '" data-day="' + e.day + '">' +
      '<td class="num"><strong>Ngày ' + (e.day + 1) + "</strong></td>" +
      '<td><span class="badge ' + ackBadgeCls + '">' + escapeHtml(planNames[e.final] || display(e.final)) + "</span></td>" +
      '<td class="num">' + escapeHtml(display(s[0])) + "</td>" +
      '<td class="num">' + escapeHtml(display(s[1])) + "</td>" +
      '<td class="num">' + escapeHtml(display(s[2])) + "</td>" +
      '<td class="num">' + escapeHtml(safeTxt) + "</td>" +
      '<td class="num">' + escapeHtml(mainTxt) + "</td>" +
      '<td class="num">' + (ackEv ? timeOf(ackEv.t) : display(e.submitted_at != null ? e.submitted_at + "s" : null)) + "</td>" +
      '<td class="long">' + escapeHtml(reason) + "</td></tr>";
  });
  changeHtml("daily", dailyRows.length
    ? table(["Ngày", "Bài nhận", "Loại mới", "Loại ngày", "Số phần", "Dự phòng", "Bài chính", "Giờ nhận", "Lý do / Ghi chú"], dailyRows)
    : empty("Chưa có ngày hoàn tất."));

  // Official ranking or live standings
  const hasFinal = !!finalRes?.detail;
  $("resultTitle").textContent = hasFinal
    ? (run.mode === "fake" ? "Kết quả diễn tập" : "Kết quả chính thức BTC")
    : "Tiến độ các đội trực tiếp từ BTC";
  $("resultSub").textContent = hasFinal
    ? "Xếp hạng theo 4 tiêu chí BTC: Loại toàn trận → Loại lũy kế → Số phần → Thời gian phản hồi."
    : (run.live_standings?.length ? "Dữ liệu đọc từ /api/game/state đang theo dõi." : "");
  $("officialReplay").hidden = !(run.mode === "live" && finished && run.can_download_official);
  if (!$("officialReplay").hidden) $("officialReplay").href = "/api/official-replay?id=" + encodeURIComponent(run.id);
  changeHtml("ranking", renderRanking(finalRes, tid, run.live_standings, run.live_team_count));

  // Event log
  const keyKinds = new Set(["select_types", "selection_kept", "selection_missed", "submit", "day_done", "main_late", "main_failed", "safe_invalid", "network_error", "transient_http", "finished"]);
  const shownEvents = eventFilterMode === "key" ? events.filter(e => keyKinds.has(e.kind)) : events;
  changeHtml("events", shownEvents.length
    ? '<ol class="events">' + shownEvents.slice().reverse().map(e => {
      const isWarn = e.ok === false || ["network_error", "transient_http", "main_late", "main_failed", "safe_invalid", "selection_missed"].includes(e.kind);
      const isOk = (e.kind === "submit" && e.ok) || (e.kind === "select_types" && e.ok) || e.kind === "finished";
      const cls = isWarn ? ' class="warn"' : isOk ? ' class="ok-ev"' : "";
      return "<li" + cls + "><time>" + timeOf(e.t) + "</time><span>" + escapeHtml(describeEvent(e)) + "</span></li>";
    }).join("") + "</ol>"
    : empty("Chưa ghi nhận sự kiện của runner."));

  if (replayKey !== selectedReplayKey()) {
    stopPlayback();
    replay = null;
    replayKey = "";
    step = 0;
  }
  renderMap();
  updateClocks();
}

// Map & Replay Canvas
const terrainColors = ["#dce2cc", "#b3bdc0", "#a5a58d", "#9dc8d6"];

function agentColor(index, kind) {
  if (kind === 1) return refuelColor;
  return agentPalette[index % agentPalette.length];
}

function renderMap() {
  const config = run?.config;
  const map = config?.map;
  const opening = currentOpening();
  const agents = opening?.agents || (config?.agents || []).map((pos, i) => {
    const selection = last(run?.events || [], e => (e.kind === "select_types" && e.ok) || e.kind === "selection_kept");
    return [selection?.types?.[i] ?? null, pos, config?.fuelLimits ?? null];
  });
  const haveReplay = !!replay?.positions?.length;
  const positions = haveReplay ? (replay.positions[step] || agents.map(a => a[1])) : agents.map(a => a[1]);
  const fuels = haveReplay && replay.fuels?.[step] ? replay.fuels[step] : agents.map(a => a[2]);
  const stepInfo = haveReplay && replay.steps?.[step] ? replay.steps[step] : null;
  const seenBrands = new Set(opening?.seen || []);

  // Collected spots up to current step during replay
  const collectedToday = new Set();
  if (haveReplay && replay.steps) {
    for (let s = 0; s <= step && s < replay.steps.length; s++) {
      for (const p of replay.steps[s].collected || []) collectedToday.add(p);
    }
  }

  $("openReplay").disabled = !selectedRun || !lastAck(selectedDay) || haveReplay || working;
  $("openReplay").textContent = haveReplay ? "Đã tải mô phỏng" : "Xem mô phỏng";
  $("playReplay").disabled = !haveReplay;
  $("prevStep").disabled = !haveReplay || step <= 0;
  $("nextStep").disabled = !haveReplay || step >= (replay?.positions?.length || 1) - 1;
  $("replaySpeed").disabled = !haveReplay;
  $("step").disabled = !haveReplay;
  $("step").max = Math.max(0, (replay?.positions?.length || 1) - 1);
  $("step").value = step;
  $("stepLabel").textContent = haveReplay ? "Bước " + step + "/" + $("step").max : "Đầu ngày";

  const statsEl = $("replayStats");
  if (haveReplay && stepInfo) {
    statsEl.hidden = false;
    statsEl.innerHTML =
      "<span>Phương án: <strong>" + escapeHtml(planNames[replay.plan_label] || display(replay.plan_label)) + "</strong></span>" +
      "<span>Loại hôm nay: <strong>" + escapeHtml(stepInfo.types) + "</strong></span>" +
      "<span>Số phần: <strong>" + escapeHtml(stepInfo.servings) + "</strong></span>" +
      "<span>Lần tiếp xăng: <strong>" + escapeHtml(stepInfo.refuel_events) + "</strong></span>" +
      (replay.score ? "<span>Cả ngày: <strong>+" + replay.score[0] + " mới · " + replay.score[1] + " loại · " + replay.score[2] + " phần</strong></span>" : "");
  } else {
    statsEl.hidden = true;
  }

  // Fleet sidebar
  $("agentCaption").textContent = haveReplay ? "Vị trí & xăng tại bước " + step : "Vị trí và xăng đầu ngày";
  const maxFuel = Number(config?.fuelLimits || 0);
  changeHtml("agents", agents.length ? agents.map((a, i) => {
    const isRefuel = a[0] === 1;
    const kind = isRefuel ? "Tiếp xăng" : a[0] === 0 ? "Tuần tra" : "Chưa chọn loại";
    const pos = positions[i];
    const coord = map && pos != null ? " (" + Math.floor(pos / map.width) + "," + (pos % map.width) + ")" : "";
    const curFuel = fuels[i];
    const fuelText = isRefuel ? "∞" : curFuel != null ? curFuel + (maxFuel ? "/" + maxFuel : "") : "—";
    const pct = !isRefuel && maxFuel > 0 && curFuel != null ? Math.max(0, Math.min(100, Math.round(curFuel * 100 / maxFuel))) : 100;
    const barCls = !isRefuel && pct <= 20 ? " low" : !isRefuel && pct <= 45 ? " mid" : "";
    return '<div class="agent-row">' +
      '<span class="agent-id" style="background:' + agentColor(i, a[0]) + '">' + (i + 1) + "</span>" +
      '<div class="agent-meta"><strong>' + kind + "</strong><br><small>Ô " + escapeHtml(display(pos)) + escapeHtml(coord) + "</small></div>" +
      '<div class="agent-fuel-col"><span class="agent-stat">Xăng ' + escapeHtml(fuelText) + "</span>" +
      (!isRefuel && maxFuel > 0 && curFuel != null
        ? '<div class="fuel-bar' + barCls + '"><i style="width:' + pct + '%"></i></div>'
        : "") +
      "</div></div>";
  }).join("") : empty("Chưa có trạng thái xe."));

  const uniqueBrands = config?.spots ? new Set(config.spots.map(s => s.brand)).size : 0;
  $("mapMeta").textContent = map
    ? map.width + "×" + map.height + " ô · " + (config.spots?.length || 0) + " quán (" + uniqueBrands + " loại)" +
      (config.busyThreshold != null ? " · ngưỡng " + config.busyThreshold + "/" + config.jammedThreshold : "")
    : "";
  $("mapEmpty").hidden = !!map?.cells?.length;
  $("board").hidden = !map?.cells?.length;
  if (!map?.cells?.length) { mapGeometry = null; return; }

  const canvas = $("board");
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const scale = window.devicePixelRatio || 1;
  canvas.width = Math.round(w * scale);
  canvas.height = Math.round(h * scale);
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);

  const radius = Math.min((w - 14) / (Math.sqrt(3) * (map.width + 0.5)), (h - 14) / (1.5 * (map.height - 1) + 2));
  const hexW = Math.sqrt(3) * radius;
  const x0 = (w - hexW * (map.width + 0.5)) / 2 + hexW / 2;
  const y0 = (h - radius * (1.5 * (map.height - 1) + 2)) / 2 + radius;
  function xy(pos) {
    const r = Math.floor(pos / map.width);
    return [x0 + hexW * (pos % map.width + (r % 2 === 0 ? 0.5 : 0)), y0 + r * radius * 1.5];
  }
  mapGeometry = { width: map.width, height: map.height, radius, hexW, x0, y0, xy, agents, positions, fuels, opening, config };

  // 1. Hex terrain & traffic
  for (let r = 0; r < map.height; r++) {
    for (let c = 0; c < map.width; c++) {
      const pos = r * map.width + c;
      const cell = map.cells[r]?.[c];
      const traffic = opening?.traffics?.[pos];
      const [x, y] = xy(pos);
      ctx.beginPath();
      for (let k = 0; k < 6; k++) {
        const a = Math.PI / 3 * k - Math.PI / 6;
        const hx = x + radius * Math.cos(a), hy = y + radius * Math.sin(a);
        if (k === 0) ctx.moveTo(hx, hy); else ctx.lineTo(hx, hy);
      }
      ctx.closePath();
      ctx.fillStyle = cell === 1 && traffic === 2 ? "#cd6459" : cell === 1 && traffic === 1 ? "#e8b657" : terrainColors[cell] || "#dae0d9";
      ctx.fill();
      ctx.strokeStyle = pos === hoveredCell ? "#132925" : "#eef2e8";
      ctx.lineWidth = pos === hoveredCell ? 1.8 : 0.45;
      ctx.stroke();
    }
  }

  // 2. Udon spots (brand numbers + new vs seen distinction)
  for (const spot of config.spots || []) {
    const [x, y] = xy(spot.pos);
    const isCollectedNow = collectedToday.has(spot.pos);
    const isSeen = seenBrands.has(spot.brand);
    const dotR = Math.max(2.5, radius * 0.56);
    ctx.beginPath();
    ctx.arc(x, y, dotR, 0, Math.PI * 2);
    if (isCollectedNow) {
      ctx.fillStyle = "#156648";
      ctx.fill();
      ctx.lineWidth = 1.4;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
    } else if (isSeen) {
      ctx.fillStyle = "#8a9992";
      ctx.fill();
    } else {
      ctx.fillStyle = "#7c3aed";
      ctx.fill();
      ctx.lineWidth = 1;
      ctx.strokeStyle = "#fde68a";
      ctx.stroke();
    }
    if (radius >= 9) {
      ctx.fillStyle = "#fff";
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.font = "700 " + Math.max(7, Math.min(11, radius * 0.62)) + "px ui-monospace,monospace";
      ctx.fillText(String(spot.brand), x, y + 0.5);
    }
  }

  // 3. Route trails (during replay)
  if (haveReplay && $("showTrails").checked) {
    const upto = step > 0 ? step : replay.positions.length - 1;
    const totalAgents = agents.length;
    for (let i = 0; i < totalAgents; i++) {
      ctx.beginPath();
      let started = false;
      for (let s = 0; s <= upto; s++) {
        const p = replay.positions[s]?.[i];
        if (p == null) continue;
        const [x, y] = xy(p);
        if (!started) { ctx.moveTo(x, y); started = true; }
        else ctx.lineTo(x, y);
      }
      ctx.strokeStyle = agentColor(i, agents[i]?.[0]);
      ctx.globalAlpha = step > 0 ? 0.72 : 0.42;
      ctx.lineWidth = Math.max(1.5, radius * 0.22);
      ctx.lineCap = "round";
      ctx.lineJoin = "round";
      ctx.stroke();
      ctx.globalAlpha = 1;
    }
  }

  // 4. Agents
  const groups = new Map();
  positions.forEach((p, i) => {
    if (!groups.has(p)) groups.set(p, []);
    groups.get(p).push(i);
  });
  for (const [p, group] of groups) {
    const [x, y] = xy(p);
    group.forEach((i, j) => {
      const size = Math.max(5, radius * (group.length > 1 ? 0.62 : 0.84));
      const angle = 2 * Math.PI * j / group.length;
      const dx = group.length > 1 ? Math.cos(angle) * radius * 0.62 : 0;
      const dy = group.length > 1 ? Math.sin(angle) * radius * 0.62 : 0;
      ctx.beginPath();
      ctx.arc(x + dx, y + dy, size, 0, 2 * Math.PI);
      ctx.fillStyle = agentColor(i, agents[i]?.[0]);
      ctx.fill();
      ctx.lineWidth = 1.4;
      ctx.strokeStyle = "#fff";
      ctx.stroke();
      ctx.textAlign = "center";
      ctx.textBaseline = "middle";
      ctx.fillStyle = "#fff";
      ctx.font = "700 " + Math.max(7, size * 1.25) + "px system-ui";
      ctx.fillText(String(i + 1), x + dx, y + dy + 0.5);
    });
  }
}

function handleMapHover(e) {
  const tip = $("mapTooltip");
  if (!mapGeometry) { tip.hidden = true; return; }
  const canvas = $("board");
  const rect = canvas.getBoundingClientRect();
  const mx = e.clientX - rect.left;
  const my = e.clientY - rect.top;
  const { width, height, radius, xy, agents, positions, fuels, opening, config } = mapGeometry;
  let best = null, bestDist = radius * 1.05;
  for (let r = 0; r < height; r++) {
    for (let c = 0; c < width; c++) {
      const pos = r * width + c;
      const [x, y] = xy(pos);
      const d = Math.hypot(mx - x, my - y);
      if (d < bestDist) { bestDist = d; best = pos; }
    }
  }
  if (best !== hoveredCell) {
    hoveredCell = best;
    renderMap();
  }
  if (best === null) {
    tip.hidden = true;
    return;
  }
  const r = Math.floor(best / width), c = best % width;
  const cell = config.map.cells[r]?.[c] ?? 0;
  const lines = ["<strong>Ô " + best + " (" + r + ", " + c + ")</strong>", "Địa hình: " + (terrainLabels[cell] || cell)];
  if (cell === 1) {
    const tr = opening?.traffics?.[best] ?? 0;
    lines.push("Giao thông: " + (trafficLabels[tr] || tr));
  }
  const spot = (config.spots || []).find(s => s.pos === best);
  if (spot) {
    const seen = (opening?.seen || []).includes(spot.brand);
    lines.push("Quán udon: Loại #" + spot.brand + " (kho " + spot.stocks + ")" + (seen ? " · đã thu" : " · MỚI"));
  }
  const here = [];
  positions.forEach((p, i) => {
    if (p === best) {
      const role = agents[i]?.[0] === 1 ? "Tiếp xăng" : "Tuần tra";
      const fuel = agents[i]?.[0] === 1 ? "∞" : display(fuels[i]);
      here.push("Xe #" + (i + 1) + " (" + role + ", xăng " + fuel + ")");
    }
  });
  if (here.length) lines.push(here.join("<br>"));
  tip.innerHTML = lines.join("<br>");
  tip.hidden = false;
  const left = Math.min(rect.width - tip.offsetWidth - 8, Math.max(8, mx + 14));
  const top = Math.min(rect.height - tip.offsetHeight - 8, Math.max(8, my + 14));
  tip.style.left = left + "px";
  tip.style.top = top + "px";
}

async function loadReplay() {
  const key = selectedReplayKey();
  if (!key) return;
  const version = pageVersion;
  $("openReplay").disabled = true;
  try {
    const data = await api("replay?id=" + encodeURIComponent(run.id) + "&day=" + selectedDay);
    if (version !== pageVersion || key !== selectedReplayKey()) return;
    if (!data.positions?.length) throw new Error("Chưa có hành trình của ngày này.");
    replayKey = key;
    replay = data;
    step = 0;
  } catch (error) {
    if (version === pageVersion) notify(error.message);
  } finally {
    if (version === pageVersion) renderMap();
  }
}

function togglePlayback() {
  if (!replay?.positions?.length) return;
  if (playTimer) {
    stopPlayback();
    return;
  }
  if (step >= replay.positions.length - 1) step = 0;
  const delay = Number($("replaySpeed").value) || 110;
  $("playReplay").textContent = "⏸ Dừng";
  playTimer = setInterval(() => {
    if (!replay?.positions?.length || step >= replay.positions.length - 1) {
      stopPlayback();
      return;
    }
    step++;
    renderMap();
  }, delay);
}

// Event Listeners
$("soundToggle").addEventListener("click", toggleSound);

$("connectEnv").addEventListener("click", () => {
  mutate("connect", {
    no_proxy: $("noProxy").checked,
    verify_ssl: !$("skipSsl").checked
  }, "Đã kết nối với máy chủ BTC theo cấu hình .env.");
});

$("disconnectBtn").addEventListener("click", () => {
  mutate("disconnect", {}, "Đã ngắt kết nối máy chủ BTC.");
});

$("connectForm").addEventListener("submit", e => {
  e.preventDefault();
  const payload = {
    base_url: $("baseUrl").value.trim(),
    account: $("account").value.trim(),
    password: $("password").value,
    no_proxy: $("noProxy").checked,
    verify_ssl: !$("skipSsl").checked
  };
  mutate("connect", payload, "Đã kết nối với máy chủ BTC.", () => { $("password").value = ""; });
});

$("matchForm").addEventListener("submit", e => {
  e.preventDefault();
  mutate("match", { match_id: $("matchSelect").value }, "Đã mở trận ở chế độ theo dõi.", () => { location.hash = "overview"; });
});

$("refreshMatches").addEventListener("click", () => mutate("refresh-matches", {}, "Đã cập nhật danh sách trận từ BTC."));
$("refreshQuestions").addEventListener("click", () => mutate("refresh-questions", {}, "Đã làm mới danh sách câu thi."));

$("settingsForm").addEventListener("submit", e => {
  e.preventDefault();
  mutate("settings", {
    margin: Number($("marginInput").value),
    max_threads: Number($("threadsInput").value),
    solver: $("solverSelect").value
  }, "Đã lưu cấu hình solver, margin và số luồng C++.", () => { $("solverSelect").dataset.initialized = ""; });
});

$("demoForm").addEventListener("submit", e => {
  e.preventDefault();
  const payload = {
    question: $("demoSelect").value,
    day_seconds: Number($("demoSpeed").value),
    flaky: $("demoFlaky").checked
  };
  mutate("demo", payload, "Đã bắt đầu lượt diễn tập.", data => {
    if (data.run) location.hash = "run=" + encodeURIComponent(data.run);
  });
});

function startBatchDemo(count) {
  const catalog = state.demo_catalog?.length ? state.demo_catalog : state.demos.map(k => ({ key: k }));
  const picked = catalog.slice(0, count).map(m => m.key);
  if (!picked.length) return;
  mutate("demo", {
    questions: picked,
    day_seconds: Number($("demoSpeed").value) || 10,
    flaky: $("demoFlaky").checked,
    stagger_seconds: 1.5
  }, "Đã bật diễn tập tải " + picked.length + " câu song song.");
}

$("demoLoad2").addEventListener("click", () => startBatchDemo(2));
$("demoLoad3").addEventListener("click", () => startBatchDemo(3));
$("clearDemos").addEventListener("click", () => mutate("clear-demos", {}, "Đã dọn các phiên diễn tập đã hoàn tất khỏi bảng tổng quan."));

$("check").addEventListener("click", () => mutate("check", {}, "Engine C++17 sẵn sàng."));
$("startAuto").addEventListener("click", () => askArm(null));
$("games").addEventListener("click", e => {
  const armEl = e.target.closest("button[data-arm]");
  if (armEl) { askArm(armEl.dataset.arm); return; }
  const disarmEl = e.target.closest("button[data-disarm]");
  if (disarmEl && state.match_id != null) {
    mutate("disarm", { match_id: state.match_id, game_id: disarmEl.dataset.disarm }, "Đã hủy chế độ chờ cho câu này.");
  }
});

$("detailArmBtn").addEventListener("click", () => {
  const g = selectedRow();
  if (g) askArm(g.id);
});
$("detailDisarmBtn").addEventListener("click", () => {
  const g = selectedRow();
  if (g && state.match_id != null) {
    mutate("disarm", { match_id: state.match_id, game_id: g.id }, "Đã hủy chế độ chờ cho câu này.");
  }
});

$("cancelArm").addEventListener("click", () => $("armDialog").close());
$("confirmArm").addEventListener("click", () => {
  $("armDialog").close();
  const intent = armed;
  if (!intent || !byId(intent.team_id, state.team_id) || !byId(intent.match_id, state.match_id)) {
    notify("Trận hoặc đội vừa thay đổi. Mở lại thao tác trên trận hiện tại.");
    return;
  }
  mutate(intent.game_id ? "one" : "auto", intent, "Đã bật tự động nộp bài.");
});
$("stopNew").addEventListener("click", () => mutate("stop", {}, "Đã dừng nhận câu mới. Các câu đang chơi sẽ chạy đến hết."));

$("historySearch").addEventListener("input", e => {
  historyQuery = e.target.value;
  renderFilteredHistory();
});
$("historyFilter").addEventListener("click", e => {
  const btn = e.target.closest("button[data-filter]");
  if (!btn) return;
  historyModeFilter = btn.dataset.filter;
  for (const el of $("historyFilter").querySelectorAll(".pill")) el.classList.toggle("active", el === btn);
  renderFilteredHistory();
});

$("eventFilter").addEventListener("click", e => {
  const btn = e.target.closest("button[data-efilter]");
  if (!btn) return;
  eventFilterMode = btn.dataset.efilter;
  for (const el of $("eventFilter").querySelectorAll(".pill")) el.classList.toggle("active", el === btn);
  renderDetail();
});

$("daySelect").addEventListener("change", () => {
  stopPlayback();
  selectedDay = Number($("daySelect").value);
  followDay = false;
  renderDetail();
});
$("daily").addEventListener("click", e => {
  const tr = e.target.closest("tr[data-day]");
  if (!tr) return;
  stopPlayback();
  selectedDay = Number(tr.dataset.day);
  followDay = false;
  renderDetail();
});
$("openReplay").addEventListener("click", loadReplay);
$("playReplay").addEventListener("click", togglePlayback);
$("prevStep").addEventListener("click", () => {
  if (!replay?.positions?.length || step <= 0) return;
  stopPlayback();
  step--;
  renderMap();
});
$("nextStep").addEventListener("click", () => {
  if (!replay?.positions?.length || step >= replay.positions.length - 1) return;
  stopPlayback();
  step++;
  renderMap();
});
$("replaySpeed").addEventListener("change", () => {
  if (playTimer) { stopPlayback(); togglePlayback(); }
});
$("showTrails").addEventListener("change", () => renderMap());
$("step").addEventListener("input", () => {
  stopPlayback();
  step = Number($("step").value);
  renderMap();
});

$("board").addEventListener("mousemove", handleMapHover);
$("board").addEventListener("mouseleave", () => {
  hoveredCell = null;
  $("mapTooltip").hidden = true;
  if (view === "detail" && run) renderMap();
});

document.addEventListener("keydown", e => {
  if (view !== "detail" || !replay?.positions?.length) return;
  if (["INPUT", "SELECT", "TEXTAREA"].includes(document.activeElement?.tagName)) return;
  if (e.code === "Space") { e.preventDefault(); togglePlayback(); }
  else if (e.code === "ArrowLeft" && step > 0) { e.preventDefault(); stopPlayback(); step--; renderMap(); }
  else if (e.code === "ArrowRight" && step < replay.positions.length - 1) { e.preventDefault(); stopPlayback(); step++; renderMap(); }
});

new ResizeObserver(() => { if (view === "detail" && run) renderMap(); }).observe($("board").parentElement);
window.addEventListener("hashchange", route);
setInterval(updateClocks, 500);

async function poll() {
  if (!refreshing) {
    refreshing = true;
    try { await refresh(); } finally { refreshing = false; }
  }
  setTimeout(poll, document.hidden ? 3000 : 1200);
}
route();
poll();
