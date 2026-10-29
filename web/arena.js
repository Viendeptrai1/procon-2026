// Xem lại trận đấu trường (src/arena) trên giao diện HEXUDON Lab.
// Gắn thêm vào HexudonApp (app.js) — chế độ cũ giữ nguyên.
// Dữ liệu: GET /api/arena/runs | /api/arena/match | /api/arena/replay (scripts/web_server.py)

(function () {
  const P = HexudonApp.prototype;
  const orig = {
    initDOM: P.initDOM,
    runAlgorithm: P.runAlgorithm,
    render: P.render,
    updateAgentsTelemetry: P.updateAgentsTelemetry,
    updateScoreboard: P.updateScoreboard,
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const TRAIL = 40; // số step vẽ vệt đường đi phía sau mỗi xe

  P.isArena = function () {
    return this.modeSelect.value === "arena";
  };

  P.initDOM = function () {
    orig.initDOM.call(this);
    this.arenaBar = $("arenaBar");
    this.arenaRun = $("arenaRunSelect");
    this.arenaMatch = $("arenaMatchSelect");
    this.arenaTeam = $("arenaTeamSelect");
    this.arenaCompare = $("arenaCompareSelect");
    this.arenaInfo = $("arenaInfo");
    this.diagCard = $("diagCard");
    this.diagBody = $("diagBody");
    this.showTrail = $("arenaTrail");

    this.modeSelect.addEventListener("change", () => this.onModeChanged());
    this.arenaRun.addEventListener("change", () => this.onArenaRunChanged());
    this.arenaMatch.addEventListener("change", () => this.onArenaMatchChanged());
    this.showTrail.addEventListener("change", () => this.render());
  };

  P.onModeChanged = function () {
    const arena = this.isArena();
    this.arenaBar.classList.toggle("ui-hidden", !arena);
    this.diagCard.classList.toggle("ui-hidden", !arena);
    this.solverSelect.closest(".control-group").classList.toggle("ui-hidden", arena);
    this.mapSelect.closest(".control-group").classList.toggle("ui-hidden", arena);
    this.btnRun.innerHTML = arena
      ? '<span class="btn-icon">▶</span> Xem lại trận'
      : '<span class="btn-icon">▶</span> Chạy & Chấm Điểm';
    this.simulationResult = null;
    this.resetScoreboard();
    this.render();
    if (arena) this.loadArenaRuns();
    else this.onMapChanged();
  };

  P.loadArenaRuns = async function () {
    const res = await fetch("/api/arena/runs");
    this.arenaRuns = await res.json();
    this.arenaRun.innerHTML = "";
    if (!this.arenaRuns.length) {
      this.arenaInfo.textContent = "Chưa có kết quả. Chạy: python scripts/run_arena.py tournament";
      return;
    }
    this.arenaRuns.forEach((r) => {
      const o = document.createElement("option");
      o.value = r.name;
      o.textContent = `${r.name} (${r.matches.length} trận)`;
      this.arenaRun.appendChild(o);
    });
    this.onArenaRunChanged();
  };

  P.onArenaRunChanged = function () {
    const run = this.arenaRuns.find((r) => r.name === this.arenaRun.value);
    this.arenaMatch.innerHTML = "";
    (run?.matches || []).forEach((m) => {
      const o = document.createElement("option");
      o.value = m.id;
      o.textContent = m.id.replace("_r", " • lượt ");
      this.arenaMatch.appendChild(o);
    });
    this.onArenaMatchChanged();
  };

  P.onArenaMatchChanged = async function () {
    if (!this.arenaMatch.value) return;
    const url = `/api/arena/match?run=${encodeURIComponent(this.arenaRun.value)}&match=${encodeURIComponent(this.arenaMatch.value)}`;
    const res = await fetch(url);
    const m = await res.json();
    if (m.error) {
      this.arenaInfo.textContent = m.error;
      return;
    }
    this.arenaMatchInfo = m;
    this.arenaTeam.innerHTML = "";
    this.arenaCompare.innerHTML = '<option value="">— Không so sánh —</option>';
    m.teams.forEach((t) => {
      const k = t.kinds.reduce((a, b) => a + b, 0);
      const label = `#${t.rank} ${t.name} (${t.kinds.length - k}+${k} • ${t.cumulative_daily_types} loại • ${t.total_servings} phần)`;
      for (const sel of [this.arenaTeam, this.arenaCompare]) {
        const o = document.createElement("option");
        o.value = t.name;
        o.textContent = label;
        sel.appendChild(o);
      }
    });
    if (m.teams.length > 1) this.arenaCompare.value = m.teams[1].name;
    this.arenaInfo.textContent = m.has_plans
      ? `${m.question} • ${m.num_teams} đội • chia lưu lượng cho ${m.divisor}`
      : "Trận này chưa lưu kế hoạch — chạy lại giải đấu để xem lại được";
  };

  P.runAlgorithm = async function () {
    if (!this.isArena()) return orig.runAlgorithm.call(this);
    const m = this.arenaMatchInfo;
    if (!m) return;
    this.btnRun.disabled = true;
    this.btnRun.innerHTML = '<span class="btn-icon">⏳</span> Đang tải...';
    try {
      this.pause();
      this.mapSelect.value = m.question;
      await this.onMapChanged();
      this.baseStocks = this.currentMapData.spots.map((s) => s.stocks);
      const q = new URLSearchParams({
        run: this.arenaRun.value, match: this.arenaMatch.value,
        team: this.arenaTeam.value, compare: this.arenaCompare.value,
      });
      const res = await fetch(`/api/arena/replay?${q}`);
      const data = await res.json();
      if (data.error) throw new Error(data.error);
      this.simulationResult = data;
      this.updateScoreboard();
      this.selectDay(0);
    } catch (err) {
      alert("Không tải được trận: " + err.message);
    } finally {
      this.btnRun.disabled = false;
      this.btnRun.innerHTML = '<span class="btn-icon">▶</span> Xem lại trận';
    }
  };

  P.updateScoreboard = function () {
    orig.updateScoreboard.call(this);
    const r = this.simulationResult;
    if (!this.isArena() || !r) return;
    this.valRuntime.textContent = `${Number(r.score.cumulative_response_time).toFixed(2)}s`;
    this.statusBadge.className = `status-badge ${r.valid ? "success" : "error"}`;
    let txt = `Hạng ${r.rank}/${r.num_teams} • ${r.solver}`;
    if (!r.valid) txt += ` • có ngày nộp sai: ${r.error_message || ""}`;
    if (r.compare) {
      const c = r.compare;
      txt += `\nSo với #${c.rank} ${c.name}: ${c.score.cumulative_daily_types} loại • ${c.score.total_servings} phần`;
    }
    this.statusBadge.textContent = txt;
    this.statusBadge.style.whiteSpace = "pre-line";
  };

  // --- Bảng xe + chẩn đoán ngày
  P.updateAgentsTelemetry = function () {
    if (!this.isArena() || !this.simulationResult) return orig.updateAgentsTelemetry.call(this);
    const r = this.simulationResult;
    const day = r.days[this.selectedDayIndex];
    if (!day) return;
    const snap = day.timeline_trace[this.currentStep] || day.timeline_trace[0];
    const fuelMax = this.currentMapData.fuel_limits;
    const ad = day.agents_diag || [];
    let html = "";
    snap.agents.forEach((a, i) => {
      const isRefuel = r.agent_types[i] === 1;
      const d = ad[i] || {};
      const tags = [];
      if (snap.refueled?.includes(i)) tags.push('<span class="tag tag-fuel">vừa đổ xăng</span>');
      if (snap.collected?.length && !isRefuel) {
        // ô vừa lấy udon trùng vị trí xe này
        if (snap.collected.includes(a.pos)) tags.push('<span class="tag tag-udon">vừa lấy udon</span>');
      }
      const pct = isRefuel ? 100 : Math.max(0, (a.fuel / fuelMax) * 100);
      const dayLine = d.move_steps !== undefined
        ? `Cả ngày: đi ${d.move_steps} • tắc +${d.jam_extra_steps} • chờ ${d.mid_wait_steps} • đứng cuối ${d.tail_idle_steps}` +
          (d.tail_reason === "het_xang" ? ' <b class="warn">(hết xăng)</b>' : "") +
          (isRefuel ? "" : ` • ${d.servings ?? 0} phần`)
        : "";
      html += `
        <div class="agent-row">
          <div class="agent-header">
            <span>#${i} ${isRefuel ? "Xe tiếp NL" : "Xe tuần tra"} ${tags.join(" ")}</span>
            <span class="agent-badge ${isRefuel ? "badge-refuel" : "badge-patrol"}">Ô ${a.pos}</span>
          </div>
          ${isRefuel
            ? '<div class="fuel-label" style="text-align:left;color:#f59e0b">Nhiên liệu vô hạn</div>'
            : `<div class="fuel-bar-container"><div class="fuel-bar-fill" style="width:${pct}%;${pct < 15 ? "background:#f43f5e" : ""}"></div></div>
               <div class="fuel-label">${a.fuel} / ${fuelMax} xăng</div>`}
          <div class="agent-day">${dayLine}</div>
        </div>`;
    });
    this.agentsList.innerHTML = html;
    this.updateDiag(day, snap);
  };

  P.updateDiag = function (day, snap) {
    const g = day.diag || {};
    const r = this.simulationResult;
    const cmp = r.compare?.days?.[this.selectedDayIndex];
    const row = (k, v, cls = "") => `<div class="diag-row ${cls}"><span>${k}</span><b>${v}</b></div>`;
    let h = "";
    h += row("Tới step này", `${snap.types} loại • ${snap.servings} phần`);
    if (cmp) {
      const s = Math.min(this.currentStep, cmp.servings.length - 1);
      h += row(`Đội so sánh tới step này`, `${cmp.types[s]} loại • ${cmp.servings[s]} phần`, "cmp");
    }
    h += '<div class="diag-sep"></div>';
    h += row("Loại cả ngày", `${g.types ?? "--"} / ${g.types_max ?? "--"}`);
    h += row("Loại mới của trận", g.new_types ?? "--");
    h += row("Loại bỏ lỡ dù tới kịp", g.missed_reachable
      ? `${g.missed_reachable} (#${(g.missed_brands || []).join(", #")})` : "0", g.missed_reachable ? "warn" : "");
    h += row("Phần / mức trần", `${g.servings ?? "--"} / ${g.serving_cap ?? "--"}`);
    h += row("Lần đổ xăng", g.refuels ?? "--");
    h += row("Xe tuần tra hết xăng cuối ngày", g.patrols_out_of_fuel ?? "--", g.patrols_out_of_fuel ? "warn" : "");
    h += row("Xăng cuối ngày (min / TB)", `${g.patrol_fuel_min ?? "--"} / ${g.patrol_fuel_avg ?? "--"}`);
    h += row("% step đi / mất vì tắc", `${g.pct_move ?? "--"}% / ${g.pct_jam ?? "--"}%`);
    h += row("% chờ giữa ngày / đứng cuối", `${g.pct_mid_wait ?? "--"}% / ${g.pct_tail_idle ?? "--"}%`,
      (g.pct_tail_idle || 0) >= 15 ? "warn" : "");
    if (g.refueler_pct_idle !== null && g.refueler_pct_idle !== undefined)
      h += row("Xe tiếp NL rảnh", `${g.refueler_pct_idle}%`);
    if (g.anneal) {
      h += '<div class="diag-sep"></div>';
      h += row("Luyện kim: số vòng", g.anneal.iters);
      h += row("Hơn tham lam", `${g.anneal.gain_servings >= 0 ? "+" : ""}${g.anneal.gain_servings} phần, ${g.anneal.gain_types >= 0 ? "+" : ""}${g.anneal.gain_types} loại`);
      h += row("Tìm ra tốt nhất lúc", `${Math.round((g.anneal.best_at_frac || 0) * 100)}% thời gian`);
    }
    h += row("Thời gian lập kế hoạch", `${g.time ?? "--"}s`);
    if (!day.valid) h += row("Kế hoạch sai", esc(day.error_message || ""), "warn");
    this.diagBody.innerHTML = h;
  };

  // --- Vẽ thêm: kho còn lại, vệt đường đi, ô vừa lấy udon, xe đội so sánh
  P.render = function () {
    const arena = this.isArena() && this.simulationResult && this.currentMapData;
    const day = arena ? this.simulationResult.days[this.selectedDayIndex] : null;
    const snap = day ? (day.timeline_trace[this.currentStep] || day.timeline_trace[0]) : null;
    if (snap && snap.stocks) {
      this.currentMapData.spots.forEach((s, i) => (s.stocks = snap.stocks[i]));
    }
    orig.render.call(this);
    if (!snap) return;

    const ctx = this.ctx, R = 24, W = this.currentMapData.width;
    const xy = (pos) => this.getHexPixelCoords(Math.floor(pos / W), pos % W, R);
    ctx.save();
    ctx.translate(this.offsetX, this.offsetY);
    ctx.scale(this.scale, this.scale);

    // Vệt đường đi TRAIL step gần nhất của đội chính
    if (this.showTrail.checked) {
      const t0 = Math.max(0, this.currentStep - TRAIL);
      snap.agents.forEach((_, i) => {
        const isRefuel = this.simulationResult.agent_types[i] === 1;
        ctx.beginPath();
        for (let t = t0; t <= this.currentStep; t++) {
          const p = xy(day.timeline_trace[t].agents[i].pos);
          if (t === t0) ctx.moveTo(p.x, p.y); else ctx.lineTo(p.x, p.y);
        }
        ctx.strokeStyle = isRefuel ? "rgba(245,158,11,0.55)" : "rgba(6,182,212,0.55)";
        ctx.lineWidth = 3;
        ctx.stroke();
      });
    }

    // Điểm udon hết kho: gạch chéo mờ
    this.currentMapData.spots.forEach((s, i) => {
      if (snap.stocks[i] === 0) {
        const p = xy(s.pos);
        ctx.fillStyle = "rgba(15,23,42,0.55)";
        ctx.beginPath();
        ctx.arc(p.x, p.y, R * 0.75, 0, Math.PI * 2);
        ctx.fill();
      }
    });

    // Ô vừa lấy udon ở step này
    (snap.collected || []).forEach((pos) => {
      const p = xy(pos);
      ctx.strokeStyle = "#fde047";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(p.x, p.y, R * 0.85, 0, Math.PI * 2);
      ctx.stroke();
    });

    // Xe vừa được đổ xăng
    (snap.refueled || []).forEach((i) => {
      const p = xy(snap.agents[i].pos);
      ctx.strokeStyle = "#22c55e";
      ctx.lineWidth = 3;
      ctx.beginPath();
      ctx.arc(p.x, p.y, R * 0.62, 0, Math.PI * 2);
      ctx.stroke();
    });

    // Xe đội so sánh: hình thoi tím
    const cmp = this.simulationResult.compare?.days?.[this.selectedDayIndex];
    if (cmp) {
      const s = Math.min(this.currentStep, cmp.positions.length - 1);
      cmp.positions[s].forEach((pos, i) => {
        const p = xy(pos);
        const isRefuel = this.simulationResult.compare.agent_types[i] === 1;
        const k = R * 0.42;
        ctx.beginPath();
        ctx.moveTo(p.x + R * 0.35, p.y - k);
        ctx.lineTo(p.x + R * 0.35 + k, p.y);
        ctx.lineTo(p.x + R * 0.35, p.y + k);
        ctx.lineTo(p.x + R * 0.35 - k, p.y);
        ctx.closePath();
        ctx.fillStyle = isRefuel ? "#c084fc" : "#a855f7";
        ctx.fill();
        ctx.strokeStyle = "#fff";
        ctx.lineWidth = 1;
        ctx.stroke();
        ctx.fillStyle = "#fff";
        ctx.font = "bold 9px JetBrains Mono, monospace";
        ctx.textAlign = "center";
        ctx.textBaseline = "middle";
        ctx.fillText(`${i}`, p.x + R * 0.35, p.y);
      });
    }
    ctx.restore();
  };
})();
