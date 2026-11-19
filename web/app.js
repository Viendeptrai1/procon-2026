// Procon 2026 HEXUDON Visualizer App

class HexudonApp {
  constructor() {
    this.canvas = document.getElementById("hexCanvas");
    this.ctx = this.canvas.getContext("2d");
    this.wrapper = document.getElementById("canvasWrapper");
    this.tooltip = document.getElementById("cellTooltip");

    // State
    this.currentMapData = null;
    this.simulationResult = null;
    this.selectedDayIndex = 0;
    this.currentStep = 0;
    this.isPlaying = false;
    this.playTimer = null;
    this.playbackSpeed = 2;

    // Viewport transform (pan & zoom)
    this.scale = 1.0;
    this.offsetX = 60;
    this.offsetY = 60;
    this.isDragging = false;
    this.dragStartX = 0;
    this.dragStartY = 0;
    this.hoveredPos = null;

    // Colors
    this.colors = {
      plain: "#1b382b",
      roadSmooth: "#334155",
      roadCongested: "#78350f",
      roadJammed: "#7f1d1d",
      mountain: "#44403c",
      pond: "#0c2847",
      border: "#1e293b",
      borderHover: "#38bdf8",
      patrol: "#06b6d4",
      refuel: "#f59e0b",
      spotText: "#fef08a",
    };

    this.initDOM();
    this.initCanvasEvents();
    this.loadMaps();
    this.loadSolvers();
  }

  initDOM() {
    this.mapSelect = document.getElementById("mapSelect");
    this.solverSelect = document.getElementById("solverSelect");
    this.modeSelect = document.getElementById("modeSelect");
    this.btnRun = document.getElementById("btnRun");
    this.mapBadge = document.getElementById("mapBadge");
    this.dayTabs = document.getElementById("dayTabs");
    this.stepSlider = document.getElementById("stepSlider");
    this.lblCurrentStep = document.getElementById("lblCurrentStep");
    this.lblTotalSteps = document.getElementById("lblTotalSteps");
    this.btnPlayPause = document.getElementById("btnPlayPause");
    this.speedSelect = document.getElementById("speedSelect");

    // Score elements
    this.valDistinctBrands = document.getElementById("valDistinctBrands");
    this.valCumulativeBrands = document.getElementById("valCumulativeBrands");
    this.valTotalServings = document.getElementById("valTotalServings");
    this.valRuntime = document.getElementById("valRuntime");
    this.statusBadge = document.getElementById("statusBadge");
    this.agentsList = document.getElementById("agentsList");

    // Events
    this.mapSelect.addEventListener("change", () => this.onMapChanged());
    this.btnRun.addEventListener("click", () => this.runAlgorithm());
    this.btnPlayPause.addEventListener("click", () => this.togglePlay());
    this.stepSlider.addEventListener("input", (e) => this.onStepScrubbed(parseInt(e.target.value)));
    this.speedSelect.addEventListener("change", (e) => {
      this.playbackSpeed = parseInt(e.target.value);
      if (this.isPlaying) {
        this.pause();
        this.play();
      }
    });

    document.getElementById("btnZoomIn").addEventListener("click", () => this.zoom(1.2));
    document.getElementById("btnZoomOut").addEventListener("click", () => this.zoom(0.8));
    document.getElementById("btnResetView").addEventListener("click", () => this.resetView());

    window.addEventListener("resize", () => this.resizeCanvas());
  }

  initCanvasEvents() {
    this.wrapper.addEventListener("mousedown", (e) => {
      this.isDragging = true;
      this.dragStartX = e.clientX - this.offsetX;
      this.dragStartY = e.clientY - this.offsetY;
    });

    window.addEventListener("mousemove", (e) => {
      if (this.isDragging) {
        this.offsetX = e.clientX - this.dragStartX;
        this.offsetY = e.clientY - this.dragStartY;
        this.render();
      }
      this.handleMouseMove(e);
    });

    window.addEventListener("mouseup", () => {
      this.isDragging = false;
    });

    this.wrapper.addEventListener("wheel", (e) => {
      e.preventDefault();
      const zoomFactor = e.deltaY < 0 ? 1.1 : 0.9;
      this.zoom(zoomFactor, e.clientX, e.clientY);
    });
  }

  resizeCanvas() {
    const rect = this.wrapper.getBoundingClientRect();
    this.canvas.width = rect.width * window.devicePixelRatio;
    this.canvas.height = rect.height * window.devicePixelRatio;
    this.ctx.scale(window.devicePixelRatio, window.devicePixelRatio);
    this.render();
  }

  zoom(factor, clientX = null, clientY = null) {
    const rect = this.wrapper.getBoundingClientRect();
    const cx = clientX !== null ? clientX - rect.left : rect.width / 2;
    const cy = clientY !== null ? clientY - rect.top : rect.height / 2;

    const newScale = Math.max(0.3, Math.min(4.0, this.scale * factor));
    this.offsetX = cx - (cx - this.offsetX) * (newScale / this.scale);
    this.offsetY = cy - (cy - this.offsetY) * (newScale / this.scale);
    this.scale = newScale;
    this.render();
  }

  resetView() {
    if (!this.currentMapData) return;
    const rect = this.wrapper.getBoundingClientRect();
    const mapW = this.currentMapData.width;
    const mapH = this.currentMapData.height;
    const hexRadius = 24;
    const hexW = Math.sqrt(3) * hexRadius;
    const totalPixelW = mapW * hexW;
    const totalPixelH = mapH * 1.5 * hexRadius;

    this.scale = Math.min((rect.width - 80) / totalPixelW, (rect.height - 80) / totalPixelH, 1.2);
    this.offsetX = (rect.width - totalPixelW * this.scale) / 2;
    this.offsetY = (rect.height - totalPixelH * this.scale) / 2;
    this.render();
  }

  async loadSolvers() {
    try {
      const res = await fetch("/api/solvers");
      const solvers = await res.json();
      this.solverSelect.innerHTML = "";
      solvers.forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s.key;
        opt.textContent = s.name;
        this.solverSelect.appendChild(opt);
      });
    } catch (err) {
      console.error("Failed to load solvers:", err);
    }
  }

  async loadMaps() {
    try {
      const res = await fetch("/api/maps");
      const maps = await res.json();
      this.mapSelect.innerHTML = "";
      const groups = {};
      maps.forEach((m) => {
        const opt = document.createElement("option");
        opt.value = m.name;
        opt.textContent = `${m.name} (${m.width}x${m.height} • ${m.players} Đội)`;
        let parent = this.mapSelect;
        if (m.group) {
          if (!groups[m.group]) {
            groups[m.group] = document.createElement("optgroup");
            groups[m.group].label = `Lô case ${m.group} (mô phỏng)`;
            this.mapSelect.appendChild(groups[m.group]);
          }
          parent = groups[m.group];
        }
        parent.appendChild(opt);
      });
      if (maps.length > 0) {
        this.onMapChanged();
      }
    } catch (err) {
      console.error("Failed to load maps:", err);
    }
  }

  async onMapChanged() {
    const mapName = this.mapSelect.value;
    try {
      const res = await fetch(`/api/maps/${mapName}`);
      this.currentMapData = await res.json();
      this.mapBadge.textContent = `${mapName} • ${this.currentMapData.width}x${this.currentMapData.height} • ${this.currentMapData.spots.length} Spots • Fuel: ${this.currentMapData.fuel_limits}`;
      this.simulationResult = null;
      this.resetScoreboard();
      this.buildDayTabs(this.currentMapData.day_steps.length);
      this.resizeCanvas();
      this.resetView();
    } catch (err) {
      console.error("Failed to load map detail:", err);
    }
  }

  resetScoreboard() {
    this.valDistinctBrands.textContent = "--";
    this.valCumulativeBrands.textContent = "--";
    this.valTotalServings.textContent = "--";
    this.valRuntime.textContent = "--";
    this.statusBadge.classList.add("hidden");
    this.agentsList.innerHTML = '<div class="empty-state">Chưa chạy thuật toán</div>';
    this.stepSlider.max = 0;
    this.stepSlider.value = 0;
    this.lblCurrentStep.textContent = "0";
    this.lblTotalSteps.textContent = "0";
  }

  buildDayTabs(dayCount) {
    this.dayTabs.innerHTML = "";
    for (let d = 0; d < dayCount; d++) {
      const tab = document.createElement("div");
      tab.className = `day-tab ${d === 0 ? "active" : ""}`;
      tab.textContent = `Ngày ${d + 1}`;
      tab.addEventListener("click", () => this.selectDay(d));
      this.dayTabs.appendChild(tab);
    }
    this.selectedDayIndex = 0;
  }

  selectDay(d) {
    this.selectedDayIndex = d;
    Array.from(this.dayTabs.children).forEach((tab, idx) => {
      tab.classList.toggle("active", idx === d);
    });
    this.pause();
    this.updateTimelineForDay();
    this.render();
  }

  updateTimelineForDay() {
    if (!this.simulationResult || !this.simulationResult.days[this.selectedDayIndex]) {
      this.stepSlider.max = 0;
      this.stepSlider.value = 0;
      this.lblTotalSteps.textContent = "0";
      this.lblCurrentStep.textContent = "0";
      return;
    }
    const dayData = this.simulationResult.days[this.selectedDayIndex];
    const trace = dayData.timeline_trace || [];
    const maxSteps = trace.length > 0 ? trace.length - 1 : 0;
    this.stepSlider.max = maxSteps;
    this.stepSlider.value = 0;
    this.lblTotalSteps.textContent = maxSteps;
    this.lblCurrentStep.textContent = "0";
    this.currentStep = 0;
    this.updateAgentsTelemetry();
  }

  async runAlgorithm() {
    const qName = this.mapSelect.value;
    const solverName = this.solverSelect.value;
    const mode = this.modeSelect.value;

    this.btnRun.disabled = true;
    this.btnRun.innerHTML = '<span class="btn-icon">⏳</span> Đang tính toán...';

    try {
      const endpoint = mode === "online" ? "/api/submit-live" : "/api/simulate";
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question_id: qName, solver: solverName }),
      });
      const data = await res.json();
      if (data.error) {
        alert("Không chạy được: " + data.error);
        return;
      }

      if (mode === "online") {
        alert(`Đã nộp lên Live Server BTC thành công!\nKết quả: ${JSON.stringify(data.score_data)}`);
        // Also run offline to get visualization traces
        const simRes = await fetch("/api/simulate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question_id: qName, solver: solverName }),
        });
        this.simulationResult = await simRes.json();
      } else {
        this.simulationResult = data;
      }

      this.updateScoreboard();
      this.selectDay(0);
      this.play();
    } catch (err) {
      alert("Lỗi khi chạy thuật toán: " + err);
    } finally {
      this.btnRun.disabled = false;
      this.btnRun.innerHTML = '<span class="btn-icon">▶</span> Chạy & Chấm Điểm';
    }
  }

  updateScoreboard() {
    if (!this.simulationResult) return;
    const sc = this.simulationResult.score;
    this.valDistinctBrands.textContent = `${sc.distinct_types}`;
    this.valCumulativeBrands.textContent = `${sc.cumulative_daily_types}`;
    this.valTotalServings.textContent = `${sc.total_servings}`;
    this.valRuntime.textContent = `${sc.cumulative_response_time}s`;

    this.statusBadge.classList.remove("hidden");
    if (this.simulationResult.valid) {
      this.statusBadge.textContent = "Hợp lệ (100% VALID)";
      this.statusBadge.className = "status-badge success";
    } else {
      this.statusBadge.textContent = "Thất bại: " + (this.simulationResult.error_message || "Lỗi di chuyển");
      this.statusBadge.className = "status-badge error";
    }

    this.updateAgentsTelemetry();
  }

  updateAgentsTelemetry() {
    if (!this.currentMapData) return;
    const dayData = this.simulationResult?.days[this.selectedDayIndex];
    const trace = dayData?.timeline_trace || [];
    const stepSnapshot = trace[this.currentStep] || null;

    const agentTypes = this.simulationResult?.agent_types || [];
    const agentCount = this.currentMapData.agents.length;

    let html = "";
    for (let i = 0; i < agentCount; i++) {
      const isRefuel = agentTypes[i] === 1;
      const typeLabel = isRefuel ? "Refuel" : "Patrol";
      const badgeClass = isRefuel ? "badge-refuel" : "badge-patrol";

      let pos = this.currentMapData.agents[i];
      let fuel = isRefuel ? 0 : this.currentMapData.fuel_limits;
      let fuelPct = 100;

      if (stepSnapshot && stepSnapshot.agents[i]) {
        pos = stepSnapshot.agents[i].pos;
        fuel = stepSnapshot.agents[i].fuel;
        fuelPct = isRefuel ? 100 : Math.max(0, (fuel / this.currentMapData.fuel_limits) * 100);
      }

      html += `
        <div class="agent-row">
          <div class="agent-header">
            <span>#${i} Xe ${typeLabel}</span>
            <span class="agent-badge ${badgeClass}">Ô ${pos}</span>
          </div>
          ${
            isRefuel
              ? '<div class="fuel-label" style="text-align:left; color:#f59e0b">Nhiên liệu vô hạn (Cấp xăng)</div>'
              : `
              <div class="fuel-bar-container">
                <div class="fuel-bar-fill" style="width: ${fuelPct}%"></div>
              </div>
              <div class="fuel-label">${fuel} / ${this.currentMapData.fuel_limits} fuel</div>
            `
          }
        </div>
      `;
    }
    this.agentsList.innerHTML = html;
  }

  togglePlay() {
    if (this.isPlaying) {
      this.pause();
    } else {
      this.play();
    }
  }

  play() {
    if (!this.simulationResult) return;
    this.isPlaying = true;
    this.btnPlayPause.textContent = "⏸";

    const dayData = this.simulationResult.days[this.selectedDayIndex];
    const maxSteps = (dayData?.timeline_trace?.length || 1) - 1;

    const intervalMs = Math.max(20, Math.floor(100 / this.playbackSpeed));

    this.playTimer = setInterval(() => {
      if (this.currentStep < maxSteps) {
        this.currentStep++;
        this.stepSlider.value = this.currentStep;
        this.lblCurrentStep.textContent = this.currentStep;
        this.updateAgentsTelemetry();
        this.render();
      } else {
        // Next day or loop
        if (this.selectedDayIndex < this.simulationResult.days.length - 1) {
          this.selectDay(this.selectedDayIndex + 1);
          this.play();
        } else {
          this.pause();
        }
      }
    }, intervalMs);
  }

  pause() {
    this.isPlaying = false;
    this.btnPlayPause.textContent = "▶";
    if (this.playTimer) {
      clearInterval(this.playTimer);
      this.playTimer = null;
    }
  }

  onStepScrubbed(val) {
    this.currentStep = val;
    this.lblCurrentStep.textContent = val;
    this.updateAgentsTelemetry();
    this.render();
  }

  // Hexagon coordinate math
  getHexPixelCoords(row, col, radius) {
    const hexW = Math.sqrt(3) * radius;
    // Row 0 has offset hexW / 2, Row 1 has offset 0
    const xOffset = row % 2 === 0 ? hexW / 2 : 0;
    const x = col * hexW + xOffset;
    const y = row * (1.5 * radius);
    return { x, y };
  }

  drawHexagon(ctx, x, y, radius, fillColor, strokeColor = "#1e293b", lineWidth = 1) {
    ctx.beginPath();
    for (let i = 0; i < 6; i++) {
      const angle = (Math.PI / 3) * i - Math.PI / 6;
      const hx = x + radius * Math.cos(angle);
      const hy = y + radius * Math.sin(angle);
      if (i === 0) ctx.moveTo(hx, hy);
      else ctx.lineTo(hx, hy);
    }
    ctx.closePath();
    ctx.fillStyle = fillColor;
    ctx.fill();
    ctx.strokeStyle = strokeColor;
    ctx.lineWidth = lineWidth;
    ctx.stroke();
  }

  handleMouseMove(e) {
    if (!this.currentMapData) return;
    const rect = this.wrapper.getBoundingClientRect();
    const mouseX = (e.clientX - rect.left - this.offsetX) / this.scale;
    const mouseY = (e.clientY - rect.top - this.offsetY) / this.scale;

    const radius = 24;
    const hexW = Math.sqrt(3) * radius;
    let closestPos = null;
    let minDist = 999999;

    const W = this.currentMapData.width;
    const H = this.currentMapData.height;

    for (let r = 0; r < H; r++) {
      for (let c = 0; c < W; c++) {
        const coords = this.getHexPixelCoords(r, c, radius);
        const d = Math.hypot(mouseX - coords.x, mouseY - coords.y);
        if (d < radius && d < minDist) {
          minDist = d;
          closestPos = r * W + c;
        }
      }
    }

    if (closestPos !== this.hoveredPos) {
      this.hoveredPos = closestPos;
      this.render();
      this.updateTooltip(e, closestPos);
    } else if (closestPos !== null) {
      this.positionTooltip(e);
    }
  }

  updateTooltip(e, pos) {
    if (pos === null) {
      this.tooltip.classList.add("hidden");
      return;
    }
    const W = this.currentMapData.width;
    const r = Math.floor(pos / W);
    const c = pos % W;
    const terrainVal = this.currentMapData.cells[r][c];
    const terrainLabels = ["Đồng bằng (Plain)", "Đường bộ (Road)", "Núi (Mountain)", "Ao (Pond)"];
    const spot = this.currentMapData.spots.find((s) => s.pos === pos);

    let html = `<strong>Ô ${pos} (${r}, ${c})</strong><br>`;
    html += `Địa hình: ${terrainLabels[terrainVal]}<br>`;
    if (spot) {
      html += `<span style="color:#fef08a">🍜 Udon Brand #${spot.brand} (Kho: ${spot.stocks}/${spot.max_stocks})</span><br>`;
    }
    this.tooltip.innerHTML = html;
    this.tooltip.classList.remove("hidden");
    this.positionTooltip(e);
  }

  positionTooltip(e) {
    const rect = this.wrapper.getBoundingClientRect();
    this.tooltip.style.left = `${e.clientX - rect.left + 15}px`;
    this.tooltip.style.top = `${e.clientY - rect.top + 15}px`;
  }

  render() {
    const width = this.wrapper.clientWidth;
    const height = this.wrapper.clientHeight;
    this.ctx.clearRect(0, 0, width, height);

    if (!this.currentMapData) return;

    this.ctx.save();
    this.ctx.translate(this.offsetX, this.offsetY);
    this.ctx.scale(this.scale, this.scale);

    const radius = 24;
    const W = this.currentMapData.width;
    const H = this.currentMapData.height;

    // Spot map lookup
    const spotMap = new Map();
    this.currentMapData.spots.forEach((s) => spotMap.set(s.pos, s));

    // Traffic map lookup for selected day
    const dayData = this.simulationResult?.days[this.selectedDayIndex];
    const traffics = dayData?.traffics || {};

    // 1. Draw all Hexagon Cells
    for (let r = 0; r < H; r++) {
      for (let c = 0; c < W; c++) {
        const pos = r * W + c;
        const coords = this.getHexPixelCoords(r, c, radius);
        const terrain = this.currentMapData.cells[r][c];

        let fillColor = this.colors.plain;
        if (terrain === 1) {
          const status = traffics[pos] || 0;
          fillColor = status === 2 ? this.colors.roadJammed : status === 1 ? this.colors.roadCongested : this.colors.roadSmooth;
        } else if (terrain === 2) {
          fillColor = this.colors.mountain;
        } else if (terrain === 3) {
          fillColor = this.colors.pond;
        }

        const isHovered = pos === this.hoveredPos;
        const strokeColor = isHovered ? this.colors.borderHover : this.colors.border;
        const strokeWidth = isHovered ? 2 : 1;

        this.drawHexagon(this.ctx, coords.x, coords.y, radius, fillColor, strokeColor, strokeWidth);

        // Spot marker
        if (spotMap.has(pos)) {
          const spot = spotMap.get(pos);
          this.ctx.fillStyle = this.colors.spotText;
          this.ctx.font = "bold 11px Outfit, sans-serif";
          this.ctx.textAlign = "center";
          this.ctx.textBaseline = "middle";
          this.ctx.fillText(`🍜#${spot.brand}`, coords.x, coords.y - 2);

          this.ctx.fillStyle = "#94a3b8";
          this.ctx.font = "9px JetBrains Mono, monospace";
          this.ctx.fillText(`x${spot.stocks}`, coords.x, coords.y + 9);
        }
      }
    }

    // 2. Draw Agents
    const trace = dayData?.timeline_trace || [];
    const stepSnapshot = trace[this.currentStep] || null;
    const agentTypes = this.simulationResult?.agent_types || [];

    const agentPositions = stepSnapshot
      ? stepSnapshot.agents.map((a) => a.pos)
      : this.currentMapData.agents;

    agentPositions.forEach((pos, idx) => {
      const r = Math.floor(pos / W);
      const c = pos % W;
      const coords = this.getHexPixelCoords(r, c, radius);
      const isRefuel = agentTypes[idx] === 1;

      // Glow effect
      this.ctx.beginPath();
      this.ctx.arc(coords.x, coords.y, radius * 0.7, 0, Math.PI * 2);
      this.ctx.fillStyle = isRefuel ? "rgba(245, 158, 11, 0.4)" : "rgba(6, 182, 212, 0.4)";
      this.ctx.fill();

      // Icon & badge
      this.ctx.fillStyle = isRefuel ? this.colors.refuel : this.colors.patrol;
      this.ctx.beginPath();
      this.ctx.arc(coords.x, coords.y, radius * 0.5, 0, Math.PI * 2);
      this.ctx.fill();
      this.ctx.strokeStyle = "#fff";
      this.ctx.lineWidth = 1.5;
      this.ctx.stroke();

      this.ctx.fillStyle = "#fff";
      this.ctx.font = "bold 10px JetBrains Mono, monospace";
      this.ctx.textAlign = "center";
      this.ctx.textBaseline = "middle";
      this.ctx.fillText(isRefuel ? `⛽${idx}` : `🚙${idx}`, coords.x, coords.y);
    });

    this.ctx.restore();
  }
}

// Initialize on page load
window.addEventListener("DOMContentLoaded", () => {
  window.app = new HexudonApp();
});
