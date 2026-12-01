const PRESET_WH_5 = ["AUS", "CAN", "JPN", "DEU", "GBR"];

const state = {
  countries: [],
  selectedCodes: new Set(PRESET_WH_5),
  lastLogSeq: 0,
  charts: {
    compareRates: null,
    compareWage: null,
    rankingBar: null,
    recommend: null,
  },
};

function appendUiLog(message, source = "front", level = "INFO") {
  const stream = document.getElementById("logStream");
  if (!stream) return;

  const line = document.createElement("div");
  let cls = "log-line ";
  if (level === "ERROR" || message.includes("[ERROR]")) {
    cls += "log-error";
  } else if (message.includes("[DATA]")) {
    cls += "log-data";
  } else if (message.includes("[CALC]")) {
    cls += "log-calc";
  } else if (source === "backend") {
    cls += "log-backend";
  } else {
    cls += "log-front";
  }

  line.className = cls;
  const prefix = source === "backend" ? "[BACKEND] " : "[FRONT] ";
  line.textContent = source === "backend" ? message : `${prefix}${message}`;
  stream.appendChild(line);
  stream.scrollTop = stream.scrollHeight;
}

async function syncBackendLogs() {
  try {
    const res = await fetch(`/api/logs?since=${state.lastLogSeq}`);
    if (!res.ok) return;
    const data = await res.json();
    state.lastLogSeq = data.latest_seq || state.lastLogSeq;
    (data.logs || []).forEach((item) => {
      appendUiLog(item.message, "backend", item.level);
    });
  } catch (err) {
    console.error("[ERROR] 백엔드 로그 조회 실패:", err);
  }
}

function logFront(message, isError = false) {
  if (isError) {
    console.error(message);
  } else {
    console.log(message);
  }
  appendUiLog(message, "front", isError ? "ERROR" : "INFO");
}

function setupTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  const panels = document.querySelectorAll(".tab-panel");

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("active"));
      panels.forEach((p) => p.classList.remove("active"));

      btn.classList.add("active");
      const targetPanel = document.getElementById(targetId);
      if (targetPanel) {
        targetPanel.classList.add("active");
      }
      logFront(`[PAGE] 탭 전환 -> ${btn.textContent.trim()}`);
    });
  });
}

function renderCountrySelector() {
  const container = document.getElementById("countrySelector");
  if (!container) return;

  const completeOnly = document.getElementById("filterCompleteCompare")?.checked || false;
  const nonKorea = state.countries.filter((c) => {
    if (c.is_korea) return false;
    if (completeOnly && !c.has_all_metrics) return false;
    return true;
  });

  if (completeOnly) {
    const validSet = new Set(nonKorea.map((c) => c.code));
    for (const code of Array.from(state.selectedCodes)) {
      if (!validSet.has(code)) {
        state.selectedCodes.delete(code);
      }
    }
  }

  container.innerHTML = nonKorea
    .map((c) => {
      const checked = state.selectedCodes.has(c.code);
      const classes = [
        "country-chip",
        checked ? "selected" : "",
        c.is_wh_target ? "wh-target" : "",
      ]
        .filter(Boolean)
        .join(" ");
      const missingMark = c.has_all_metrics ? "" : " *";

      return `
        <label class="${classes}" data-code="${c.code}" title="${c.has_all_metrics ? "4대 지표 모두 보유" : "일부 지표 데이터 없음"}">
          <input type="checkbox" value="${c.code}" ${checked ? "checked" : ""} />
          <span>${c.name_ko} (${c.code})${missingMark}</span>
        </label>
      `;
    })
    .join("");

  container.querySelectorAll('input[type="checkbox"]').forEach((checkbox) => {
    checkbox.addEventListener("change", (e) => {
      const code = e.target.value;
      const chip = e.target.closest(".country-chip");
      if (e.target.checked) {
        state.selectedCodes.add(code);
        chip.classList.add("selected");
      } else {
        state.selectedCodes.delete(code);
        chip.classList.remove("selected");
      }
    });
  });
}

function setupControls() {
  const btnPreset = document.getElementById("btnPresetWH");
  if (btnPreset) {
    btnPreset.addEventListener("click", () => {
      state.selectedCodes = new Set(PRESET_WH_5);
      renderCountrySelector();
      runCompare();
    });
  }

  const btnRunCompare = document.getElementById("btnRunCompare");
  if (btnRunCompare) {
    btnRunCompare.addEventListener("click", runCompare);
  }

  const filterCompleteCompare = document.getElementById("filterCompleteCompare");
  if (filterCompleteCompare) {
    filterCompleteCompare.addEventListener("change", () => {
      renderCountrySelector();
      if (state.selectedCodes.size > 0) {
        runCompare();
      }
    });
  }

  const metricSelect = document.getElementById("rankingMetricSelect");
  if (metricSelect) {
    metricSelect.addEventListener("change", loadRankings);
  }

  const filterWh = document.getElementById("filterWhOnly");
  if (filterWh) {
    filterWh.addEventListener("change", loadRankings);
  }

  const filterCompleteRankings = document.getElementById("filterCompleteRankings");
  if (filterCompleteRankings) {
    filterCompleteRankings.addEventListener("change", loadRankings);
  }

  const btnRecommend = document.getElementById("btnRunRecommend");
  if (btnRecommend) {
    btnRecommend.addEventListener("click", runRecommend);
  }

  const btnToggleLog = document.getElementById("btnToggleLog");
  const btnCloseLogs = document.getElementById("btnCloseLogs");
  const btnClearLogs = document.getElementById("btnClearLogs");
  const btnRefreshLogs = document.getElementById("btnRefreshLogs");
  const logDrawer = document.getElementById("logDrawer");

  if (btnToggleLog && logDrawer) {
    btnToggleLog.addEventListener("click", () => {
      logDrawer.classList.toggle("collapsed");
    });
  }
  if (btnCloseLogs && logDrawer) {
    btnCloseLogs.addEventListener("click", () => {
      logDrawer.classList.add("collapsed");
    });
  }
  if (btnClearLogs) {
    btnClearLogs.addEventListener("click", () => {
      const stream = document.getElementById("logStream");
      if (stream) stream.innerHTML = "";
    });
  }
  if (btnRefreshLogs) {
    btnRefreshLogs.addEventListener("click", syncBackendLogs);
  }

  let recommendTimer = null;
  const sliderPairs = [
    ["weightJobs", "valWeightJobs"],
    ["weightWage", "valWeightWage"],
    ["weightStability", "valWeightStability"],
  ];
  sliderPairs.forEach(([inputId, labelId]) => {
    const input = document.getElementById(inputId);
    const label = document.getElementById(labelId);
    if (input && label) {
      input.addEventListener("input", () => {
        label.textContent = input.value;
        clearTimeout(recommendTimer);
        recommendTimer = setTimeout(runRecommend, 150);
      });
    }
  });
}

function formatDiff(diff, unit, goodWhenPositive = true) {
  if (diff === null || diff === undefined) return "";
  if (diff === 0) return `<span class="muted">(한국과 동일)</span>`;
  const sign = diff > 0 ? "+" : "";
  const isGood = goodWhenPositive ? diff > 0 : diff < 0;
  const cls = isGood ? "diff-good" : "diff-bad";
  return `<span class="${cls}">(${sign}${diff.toLocaleString()}${unit})</span>`;
}

function formatVal(val, suffix = "") {
  if (val === null || val === undefined) return `<span class="muted">데이터 없음</span>`;
  return `${Number(val).toLocaleString()}${suffix}`;
}

function renderProcessSteps(containerId, steps) {
  const box = document.getElementById(containerId);
  if (!box) return;
  if (!steps || steps.length === 0) {
    box.innerHTML = "";
    return;
  }

  box.innerHTML = `
    <details open>
      <summary>🧭 자료 탐색 및 결론 도출 과정 (${steps.length}단계)</summary>
      <div class="process-steps-list">
        ${steps
          .map(
            (s) => `
            <div class="process-step-item">
              <div class="process-step-title">${s.step}</div>
              <div>${s.detail}</div>
            </div>
          `
          )
          .join("")}
      </div>
    </details>
  `;
}

function renderCompareCards(korea, comparisons) {
  const container = document.getElementById("compareSummaryCards");
  if (!container) return;

  const allItems = [korea, ...comparisons];
  container.innerHTML = allItems
    .map((item) => {
      const isKor = item.is_korea;
      const diff = item.diff_vs_korea || {};
      const badge = isKor
        ? `<span class="tag tag-kor">기준국</span>`
        : item.is_wh_target
        ? `<span class="tag tag-wh">워홀 주요국</span>`
        : "";

      return `
        <div class="summary-card ${isKor ? "is-kor" : ""}">
          <div class="summary-card-head">
            <strong class="clickable-evidence" data-evidence-code="${item.code}" title="클릭해서 CSV 원자료 출처 확인">${item.name_ko} (${item.code})</strong>
            ${badge}
          </div>
          <div class="metric-row">
            <span>청년 취업 비중</span>
            <span>${formatVal(item.employment_rate, "%")} ${isKor ? "" : formatDiff(diff.employment_rate, "%p", true)}</span>
          </div>
          <div class="metric-row">
            <span>청년 실업률</span>
            <span>${formatVal(item.unemployment_rate, "%")} ${isKor ? "" : formatDiff(diff.unemployment_rate, "%p", false)}</span>
          </div>
          <div class="metric-row">
            <span>PPP 실질 최저임금</span>
            <span>${formatVal(item.real_wage_ppp, " $")} ${isKor ? "" : formatDiff(diff.real_wage_ppp, "$", true)}</span>
          </div>
          <div class="metric-row">
            <span>청년 임시직 비중</span>
            <span>${formatVal(item.temp_employment_rate, "%")} ${isKor ? "" : formatDiff(diff.temp_employment_rate, "%p", false)}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

function renderCompareCharts(korea, comparisons) {
  const items = [korea, ...comparisons];
  const labels = items.map((c) => `${c.name_ko}(${c.code})`);

  const ratesCtx = document.getElementById("compareRatesChart");
  if (ratesCtx) {
    if (state.charts.compareRates) state.charts.compareRates.destroy();
    state.charts.compareRates = new Chart(ratesCtx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "청년 취업 비중 (%)",
            data: items.map((c) => c.employment_rate),
            backgroundColor: "rgba(37, 99, 235, 0.78)",
          },
          {
            label: "청년 실업률 (%)",
            data: items.map((c) => c.unemployment_rate),
            backgroundColor: "rgba(220, 38, 38, 0.78)",
          },
          {
            label: "청년 임시직 비중 (%)",
            data: items.map((c) => c.temp_employment_rate),
            backgroundColor: "rgba(245, 158, 11, 0.8)",
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { y: { beginAtZero: true, max: 100 } },
      },
    });
  }

  const wageCtx = document.getElementById("compareWageChart");
  if (wageCtx) {
    if (state.charts.compareWage) state.charts.compareWage.destroy();
    state.charts.compareWage = new Chart(wageCtx, {
      type: "bar",
      data: {
        labels,
        datasets: [
          {
            label: "PPP 기준 연간 실질 최저임금 (USD)",
            data: items.map((c) => c.real_wage_ppp),
            backgroundColor: items.map((c) =>
              c.is_korea ? "rgba(29, 78, 216, 0.9)" : "rgba(16, 185, 129, 0.8)"
            ),
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { position: "bottom" } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }
}

async function runCompare() {
  const codes = Array.from(state.selectedCodes);
  if (codes.length === 0) {
    alert("비교할 국가를 1개 이상 선택해 주세요.");
    return;
  }

  try {
    const res = await fetch("/api/compare", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ codes }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    renderProcessSteps("compareProcessBox", data.process_steps);
    renderCompareCards(data.korea, data.comparisons);
    renderCompareCharts(data.korea, data.comparisons);
    logFront(
      `[COMPARE] 탭 1 한국 vs 선택 국가 비교 요청 및 차트 렌더링 완료 (선택 국가=${codes.join(",")})`
    );
    await syncBackendLogs();
  } catch (err) {
    logFront(`[ERROR] 탭 1 비교 요청 실패: ${err.message}`, true);
  }
}

function renderRankingChart(data) {
  const ctx = document.getElementById("rankingBarChart");
  if (!ctx) return;

  const validRows = data.rankings.filter((r) => r[data.metric] !== null && r[data.metric] !== undefined);
  const labels = validRows.map((r) => `${r.rank}. ${r.name_ko} (${r.code})`);
  const values = validRows.map((r) => r[data.metric]);
  const colors = validRows.map((r) => {
    if (r.is_korea) return "rgba(29, 78, 216, 0.9)";
    if (r.is_wh_target) return "rgba(217, 119, 6, 0.85)";
    return "rgba(148, 163, 184, 0.7)";
  });

  if (state.charts.rankingBar) state.charts.rankingBar.destroy();
  state.charts.rankingBar = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: data.metric_label,
          data: values,
          backgroundColor: colors,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { display: false },
      },
      scales: {
        x: { beginAtZero: true },
      },
    },
  });
}

function renderRankingTable(data) {
  const tbody = document.getElementById("rankingTableBody");
  if (!tbody) return;

  tbody.innerHTML = data.rankings
    .map((r) => {
      const rowCls = r.is_korea ? "row-kor" : r.is_wh_target ? "row-wh" : "";
      const tags = [];
      if (r.is_korea) tags.push(`<span class="tag tag-kor">기준국</span>`);
      if (r.is_wh_target) tags.push(`<span class="tag tag-wh">워홀 주요국</span>`);

      return `
        <tr class="${rowCls}">
          <td>${r.rank ?? "-"}</td>
          <td><span class="clickable-evidence" data-evidence-code="${r.code}" title="클릭해서 CSV 원자료 출처 확인">${r.name_ko} (${r.code})</span> ${tags.join("")}</td>
          <td>${formatVal(r.employment_rate, "%")}</td>
          <td>${formatVal(r.unemployment_rate, "%")}</td>
          <td>${formatVal(r.real_wage_ppp, " $")}</td>
          <td>${formatVal(r.temp_employment_rate, "%")}</td>
        </tr>
      `;
    })
    .join("");
}

async function loadRankings() {
  const metricEl = document.getElementById("rankingMetricSelect");
  const whEl = document.getElementById("filterWhOnly");
  const completeEl = document.getElementById("filterCompleteRankings");
  const metric = metricEl ? metricEl.value : "real_wage_ppp";
  const whOnly = whEl ? whEl.checked : false;
  const completeOnly = completeEl ? completeEl.checked : false;

  try {
    const res = await fetch(
      `/api/rankings?metric=${encodeURIComponent(metric)}&wh_only=${whOnly}&complete_only=${completeOnly}`
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    renderProcessSteps("rankingProcessBox", data.process_steps);
    renderRankingChart(data);
    renderRankingTable(data);
    logFront(
      `[RANK] 탭 2 지표별 OECD 순위 데이터 로드 및 정렬 완료 (기준 지표=${metric}, wh_only=${whOnly}, complete_only=${completeOnly})`
    );
    await syncBackendLogs();
  } catch (err) {
    logFront(`[ERROR] 탭 2 순위 로드 실패: ${err.message}`, true);
  }
}

function renderRecommendCards(data) {
  const container = document.getElementById("recommendTop5Cards");
  if (!container) return;

  const cardsHtml = data.top_countries
    .map((c) => {
      const rank1Cls = c.recommend_rank === 1 ? "rank-1" : "";
      const whTag = c.is_wh_target ? `<span class="tag tag-wh">워홀 주요국</span>` : "";
      return `
        <div class="top5-card ${rank1Cls}">
          <span class="rank-badge">TOP ${c.recommend_rank}</span>
          <div><strong class="clickable-evidence" data-evidence-code="${c.code}" title="클릭해서 CSV 원자료 출처 확인">${c.name_ko} (${c.code})</strong> ${whTag}</div>
          <div class="score-big">${c.scores.total}점</div>
          <div class="metric-row"><span>취업 여건</span><span>${c.scores.jobs}점</span></div>
          <div class="metric-row"><span>실질 임금</span><span>${c.scores.wage}점</span></div>
          <div class="metric-row"><span>고용 안정성</span><span>${c.scores.stability}점</span></div>
        </div>
      `;
    })
    .join("");

  const korHtml = data.korea
    ? `
      <div class="top5-card" style="border: 2px dashed #1d4ed8; background: #eff6ff;">
        <span class="rank-badge" style="background:#1d4ed8;">한국 기준 (${data.korea.recommend_rank}위 / ${data.evaluated_count}개국)</span>
        <div><strong class="clickable-evidence" data-evidence-code="KOR" title="클릭해서 CSV 원자료 출처 확인">${data.korea.name_ko} (KOR)</strong></div>
        <div class="score-big">${data.korea.scores.total}점</div>
        <div class="metric-row"><span>취업 여건</span><span>${data.korea.scores.jobs}점</span></div>
        <div class="metric-row"><span>실질 임금</span><span>${data.korea.scores.wage}점</span></div>
        <div class="metric-row"><span>고용 안정성</span><span>${data.korea.scores.stability}점</span></div>
      </div>
    `
    : "";

  container.innerHTML = cardsHtml + korHtml;
}

function renderRecommendChart(data) {
  const ctx = document.getElementById("recommendChart");
  if (!ctx) return;

  const items = [...data.top_countries];
  if (data.korea && !items.some((c) => c.code === "KOR")) {
    items.push(data.korea);
  }

  const labels = items.map((c) => `${c.recommend_rank}위 ${c.name_ko}(${c.code})`);
  if (state.charts.recommend) state.charts.recommend.destroy();
  state.charts.recommend = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "종합 점수 (100점 만점)",
          data: items.map((c) => c.scores.total),
          backgroundColor: items.map((c) =>
            c.is_korea
              ? "rgba(29, 78, 216, 0.85)"
              : c.recommend_rank === 1
              ? "rgba(234, 179, 8, 0.9)"
              : "rgba(37, 99, 235, 0.65)"
          ),
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
      scales: { y: { beginAtZero: true, max: 100 } },
    },
  });
}

async function runRecommend() {
  const jobs = Number(document.getElementById("weightJobs")?.value ?? 40);
  const wage = Number(document.getElementById("weightWage")?.value ?? 40);
  const stability = Number(document.getElementById("weightStability")?.value ?? 20);

  if (jobs + wage + stability <= 0) {
    alert("최소 하나 이상의 가중치를 0보다 크게 설정해 주세요.");
    return;
  }

  try {
    const res = await fetch("/api/recommend", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ weights: { jobs, wage, stability } }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    renderProcessSteps("recommendProcessBox", data.process_steps);
    renderRecommendCards(data);
    renderRecommendChart(data);
    const top1 = data.top_countries[0] ? `${data.top_countries[0].name_ko}(${data.top_countries[0].code})` : "-";
    logFront(
      `[RECOMMEND] 탭 3 가중치 기반 맞춤 국가 계산 완료 (가중치=${jobs}/${wage}/${stability} / 1위 국가=${top1})`
    );
    await syncBackendLogs();
  } catch (err) {
    logFront(`[ERROR] 탭 3 추천 계산 실패: ${err.message}`, true);
  }
}

async function initApp() {
  logFront("[PAGE] 페이지 로드 시작 (Global Career Compass)");
  setupTabs();
  setupControls();

  const badge = document.getElementById("statusBadge");
  try {
    const res = await fetch("/api/countries");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    state.countries = data.countries || [];
    if (badge) {
      badge.textContent = `OECD ${data.total}개국 로드 완료`;
    }
    renderCountrySelector();
    logFront(`[INIT] 초기 OECD 국가 목록 로드 완료 (총 ${data.total}개국)`);
    await syncBackendLogs();
    await runCompare();
    await loadRankings();
    await runRecommend();
  } catch (err) {
    logFront(`[ERROR] 초기 국가 목록 로드 실패: ${err.message}`, true);
    if (badge) {
      badge.textContent = "데이터 로드 실패";
    }
  }
}

document.addEventListener("DOMContentLoaded", initApp);

async function openRawEvidenceModal(code) {
  const modal = document.getElementById("rawModal");
  const titleEl = document.getElementById("rawModalTitle");
  const subEl = document.getElementById("rawModalSubtitle");
  const bodyEl = document.getElementById("rawModalBody");
  if (!modal || !bodyEl) return;

  modal.classList.remove("hidden");
  titleEl.textContent = `${code} 원자료 출처 확인 중...`;
  bodyEl.innerHTML = "<p class='muted'>CSV 원자료에서 실제 행을 불러오고 있습니다...</p>";

  try {
    const res = await fetch(`/api/raw-evidence/${encodeURIComponent(code)}`);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const s = data.summary;

    titleEl.textContent = `${s.name_ko} (${s.code} / ${s.name_en}) — 원자료 출처`;
    subEl.textContent = "아래 표는 data/ 폴더의 원본 CSV 파일에서 수정 없이 직접 읽어온 실제 행과 줄 번호입니다.";

    bodyEl.innerHTML = data.sources
      .map((src) => {
        if (!src.rows || src.rows.length === 0) {
          return `
            <div class="evidence-block">
              <h4>${src.title} — <code>data/${src.filename}</code></h4>
              <div class="evidence-meta">계산식: ${src.formula}</div>
              <p class="muted">해당 원자료 파일에 ${s.code} 데이터가 존재하지 않습니다 (결측치).</p>
            </div>
          `;
        }

        const cols = Object.keys(src.rows[0]);
        const headHtml = cols
          .map((col) => `<th>${col === "csv_line" ? "CSV 줄번호" : col}</th>`)
          .join("");
        const rowsHtml = src.rows
          .map(
            (r) =>
              `<tr>${cols
                .map((col) => `<td>${r[col] ?? ""}</td>`)
                .join("")}</tr>`
          )
          .join("");

        return `
          <div class="evidence-block">
            <h4>${src.title} — <code>data/${src.filename}</code></h4>
            <div class="evidence-meta">계산식: ${src.formula}</div>
            <div class="calc-proof">실제 계산 결과: ${src.calculation_detail || "-"}</div>
            <div class="table-responsive">
              <table class="raw-evidence-table">
                <thead><tr>${headHtml}</tr></thead>
                <tbody>${rowsHtml}</tbody>
              </table>
            </div>
          </div>
        `;
      })
      .join("");

    logFront(`[EVIDENCE] ${s.name_ko}(${s.code}) CSV 원자료 출처 조회 완료`);
    await syncBackendLogs();
  } catch (err) {
    bodyEl.innerHTML = `<p style="color:#dc2626;">원자료 조회 오류: ${err.message}</p>`;
    logFront(`[ERROR] 원자료 출처 조회 실패(${code}): ${err.message}`, true);
  }
}

document.addEventListener("click", (e) => {
  const target = e.target.closest("[data-evidence-code]");
  if (target) {
    openRawEvidenceModal(target.dataset.evidenceCode);
    return;
  }

  const modal = document.getElementById("rawModal");
  if (!modal) return;
  if (e.target.id === "btnCloseRawModal" || e.target === modal) {
    modal.classList.add("hidden");
  }
});
