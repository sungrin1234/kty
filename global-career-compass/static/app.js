const PRESET_WH_5 = ["AUS", "CAN", "JPN", "DEU", "GBR"];

const ISO3_TO_ISO2 = {
  AUS: "au", AUT: "at", BEL: "be", BGR: "bg", BRA: "br", CAN: "ca",
  CHE: "ch", CHL: "cl", COL: "co", CRI: "cr", CZE: "cz", DEU: "de",
  DNK: "dk", ESP: "es", EST: "ee", FIN: "fi", FRA: "fr", GBR: "gb",
  GRC: "gr", HRV: "hr", HUN: "hu", IRL: "ie", ISL: "is", ISR: "il",
  ITA: "it", JPN: "jp", KOR: "kr", LTU: "lt", LUX: "lu", LVA: "lv",
  MEX: "mx", NLD: "nl", NOR: "no", NZL: "nz", POL: "pl", PRT: "pt",
  ROU: "ro", SVK: "sk", SVN: "si", SWE: "se", TUR: "tr", USA: "us",
  ZAF: "za",
};

function flagHtml(code) {
  const iso2 = ISO3_TO_ISO2[String(code || "").toUpperCase()];
  if (!iso2) return "";
  return `<img class="country-flag" src="https://flagcdn.com/w40/${iso2}.png" alt="${code}" loading="lazy" onerror="this.style.display='none'" />`;
}

const state = {
  countries: [],
  selectedCodes: new Set(PRESET_WH_5),
  lastLogSeq: 0,
  lastTrends: null,
  charts: {
    compareRates: null,
    compareWage: null,
    compareTrend: null,
    rankingBar: null,
    recommend: null,
    sectorBar: null,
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

function setupDynamicCompassAndGlow() {
  const compass = document.getElementById("heroCompass");
  const needle = document.getElementById("compassNeedle");
  let idleTimer = null;

  if (needle) {
    needle.classList.add("auto-seek");

    document.addEventListener("mousemove", (e) => {
      if (!compass) return;
      const rect = compass.getBoundingClientRect();
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const angle = Math.atan2(e.clientY - cy, e.clientX - cx) * (180 / Math.PI) + 90;

      needle.classList.remove("auto-seek");
      needle.style.transform = `rotate(${angle.toFixed(1)}deg)`;

      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => {
        needle.style.transform = "";
        needle.classList.add("auto-seek");
      }, 2500);
    });

    if (compass) {
      compass.addEventListener("click", () => {
        needle.classList.remove("auto-seek");
        const spinAngle = Math.floor(Math.random() * 360) + 720;
        needle.style.transform = `rotate(${spinAngle}deg)`;
        setTimeout(() => {
          needle.style.transform = "";
          needle.classList.add("auto-seek");
        }, 1200);
      });
    }
  }
}

function spinCompassOnAction() {
  const needle = document.getElementById("compassNeedle");
  if (!needle) return;
  needle.classList.remove("auto-seek");
  const deg = 360 + Math.floor(Math.random() * 90 - 45);
  needle.style.transform = `rotate(${deg}deg)`;
  setTimeout(() => {
    needle.style.transform = "";
    needle.classList.add("auto-seek");
  }, 900);
}

function moveTabGlider(activeBtn) {
  const glider = document.getElementById("tabGlider");
  if (!glider || !activeBtn) return;
  glider.style.width = `${activeBtn.offsetWidth}px`;
  glider.style.transform = `translateX(${activeBtn.offsetLeft}px)`;
}

function setupTabs() {
  const buttons = document.querySelectorAll(".tab-btn");
  const panels = document.querySelectorAll(".tab-panel");

  const initialActive = document.querySelector(".tab-btn.active");
  if (initialActive) {
    requestAnimationFrame(() => moveTabGlider(initialActive));
  }
  window.addEventListener("resize", () => {
    const current = document.querySelector(".tab-btn.active");
    if (current) moveTabGlider(current);
  });

  const brandHomeLink = document.getElementById("brandHomeLink");
  if (brandHomeLink) {
    brandHomeLink.addEventListener("click", (e) => {
      e.preventDefault();
      const firstTabBtn = document.querySelector('.tab-btn[data-tab="tab-compare"]');
      if (firstTabBtn) {
        firstTabBtn.click();
      }
      window.scrollTo({ top: 0, behavior: "smooth" });
      logFront("[PAGE] 제목 클릭 -> 홈 화면(탭 1)으로 이동");
    });
  }

  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetId = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("active"));
      panels.forEach((p) => p.classList.remove("active"));

      btn.classList.add("active");
      moveTabGlider(btn);
      spinCompassOnAction();
      const targetPanel = document.getElementById(targetId);
      if (targetPanel) {
        targetPanel.classList.add("active");
      }
      logFront(`[PAGE] 탭 전환 -> ${btn.textContent.trim()}`);
    });
  });
}

function updateSelectedCountBadge() {
  const badge = document.getElementById("selectedCountBadge");
  if (badge) {
    badge.textContent = `${state.selectedCodes.size}개국 선택됨`;
  }
}

function renderCountryGroupHtml(title, list) {
  if (!list.length) return "";
  const cards = list
    .map((c) => {
      const checked = state.selectedCodes.has(c.code);
      const classes = ["country-chip", checked ? "selected" : ""].filter(Boolean).join(" ");
      const missingMark = c.has_all_metrics ? "" : " *";
      return `
        <label class="${classes}" data-code="${c.code}" title="${c.name_ko} (${c.name_en}) · ${c.has_all_metrics ? "4대 지표 모두 보유" : "일부 지표 데이터 없음"}">
          <span class="country-chip-left">
            <input type="checkbox" value="${c.code}" ${checked ? "checked" : ""} />
            ${flagHtml(c.code)}<span class="country-chip-name">${c.name_ko}${missingMark}</span>
          </span>
          <span class="country-chip-code">${c.code}</span>
        </label>
      `;
    })
    .join("");

  return `
    <div>
      <div class="country-group-title">${title} (${list.length})</div>
      <div class="country-grid">${cards}</div>
    </div>
  `;
}

function renderCountrySelector() {
  const container = document.getElementById("countrySelector");
  if (!container) return;

  const completeOnly = document.getElementById("filterCompleteCompare")?.checked || false;
  const keyword = (document.getElementById("countrySearchInput")?.value || "").trim().toLowerCase();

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

  const filtered = keyword
    ? nonKorea.filter(
        (c) =>
          c.name_ko.toLowerCase().includes(keyword) ||
          c.name_en.toLowerCase().includes(keyword) ||
          c.code.toLowerCase().includes(keyword)
      )
    : nonKorea;

  const sortKo = (a, b) => a.name_ko.localeCompare(b.name_ko, "ko");
  const whList = filtered.filter((c) => c.is_wh_target).sort(sortKo);
  const otherList = filtered.filter((c) => !c.is_wh_target).sort(sortKo);

  if (!whList.length && !otherList.length) {
    container.innerHTML = `<p class="muted" style="padding:12px;">검색 조건에 맞는 국가가 없습니다.</p>`;
  } else {
    container.innerHTML =
      renderCountryGroupHtml("🌟 워홀 · 해외취업 주요국", whList) +
      renderCountryGroupHtml("🌍 기타 OECD 회원국 (가나다순)", otherList);
  }

  updateSelectedCountBadge();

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
      updateSelectedCountBadge();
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
    btnRunCompare.addEventListener("click", () => runCompare(true));
  }

  const searchInput = document.getElementById("countrySearchInput");
  if (searchInput) {
    searchInput.addEventListener("input", renderCountrySelector);
  }

  const btnClearCountries = document.getElementById("btnClearCountries");
  if (btnClearCountries) {
    btnClearCountries.addEventListener("click", () => {
      state.selectedCodes.clear();
      renderCountrySelector();
    });
  }

  const trendSelect = document.getElementById("trendMetricSelect");
  if (trendSelect) {
    trendSelect.addEventListener("change", () => {
      if (state.lastTrends) {
        renderTrendChart(state.lastTrends);
      }
    });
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

  ["sectorSelect", "sectorAgeSelect", "sectorSexSelect", "sectorWhOnly"].forEach((id) => {
    const el = document.getElementById(id);
    if (el) {
      el.addEventListener("change", loadSectors);
    }
  });

  const btnRecommend = document.getElementById("btnRunRecommend");
  if (btnRecommend) {
    btnRecommend.addEventListener("click", runRecommend);
  }

  const btnScoreFormula = document.getElementById("btnScoreFormula");
  if (btnScoreFormula) {
    btnScoreFormula.addEventListener("click", openScoreFormulaModal);
  }

  const btnToggleMode = document.getElementById("btnToggleRecommendMode");
  if (btnToggleMode) {
    btnToggleMode.addEventListener("click", toggleRecommendMode);
  }

  const btnSurveyPrev = document.getElementById("btnSurveyPrev");
  if (btnSurveyPrev) {
    btnSurveyPrev.addEventListener("click", () => {
      if (surveyState.step > 0) {
        surveyState.step -= 1;
        renderSurveyStep();
      }
    });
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

function animateCountUp(container) {
  if (!container) return;
  container.querySelectorAll("[data-count-target]").forEach((el) => {
    const target = Number(el.dataset.countTarget);
    if (Number.isNaN(target)) return;
    const suffix = el.dataset.countSuffix || "";
    const decimals = Number(el.dataset.countDecimals ?? 1);
    const duration = 520;
    const start = performance.now();

    function tick(now) {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = target * eased;
      el.textContent = `${current.toLocaleString(undefined, {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      })}${suffix}`;
      if (progress < 1) {
        requestAnimationFrame(tick);
      } else {
        el.textContent = `${target.toLocaleString()}${suffix}`;
      }
    }
    requestAnimationFrame(tick);
  });
}

function renderCompareCards(korea, comparisons) {
  const container = document.getElementById("compareSummaryCards");
  if (!container) return;

  const allItems = [korea, ...comparisons];
  container.innerHTML = allItems
    .map((item, idx) => {
      const isKor = item.is_korea;
      const diff = item.diff_vs_korea || {};
      const badge = isKor
        ? `<span class="tag tag-kor">기준국</span>`
        : item.is_wh_target
        ? `<span class="tag tag-wh">워홀 주요국</span>`
        : "";

      return `
        <div class="summary-card ${isKor ? "is-kor" : ""}" style="--stagger: ${idx}">
          <div class="summary-card-head">
            <strong class="clickable-evidence" data-evidence-code="${item.code}" title="클릭해서 CSV 원자료 출처 확인">${flagHtml(item.code)}${item.name_ko} (${item.code})</strong>
            ${badge}
          </div>
          <div class="metric-row">
            <span class="clickable-term" data-glossary-key="employment_rate">청년 취업 비중</span>
            <span>${formatVal(item.employment_rate, "%")} ${isKor ? "" : formatDiff(diff.employment_rate, "%p", true)}</span>
          </div>
          <div class="metric-row">
            <span class="clickable-term" data-glossary-key="unemployment_rate">청년 실업률</span>
            <span>${formatVal(item.unemployment_rate, "%")} ${isKor ? "" : formatDiff(diff.unemployment_rate, "%p", false)}</span>
          </div>
          <div class="metric-row">
            <span class="clickable-term" data-glossary-key="real_wage_ppp">PPP 실질 최저임금</span>
            <span>${formatVal(item.real_wage_ppp, " $")} ${isKor ? "" : formatDiff(diff.real_wage_ppp, "$", true)}</span>
          </div>
          <div class="metric-row">
            <span class="clickable-term" data-glossary-key="temp_employment_rate">청년 임시직 비중</span>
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
            backgroundColor: "rgba(22, 101, 52, 0.84)",
            borderRadius: 6,
          },
          {
            label: "청년 실업률 (%)",
            data: items.map((c) => c.unemployment_rate),
            backgroundColor: "rgba(185, 28, 28, 0.8)",
            borderRadius: 6,
          },
          {
            label: "청년 임시직 비중 (%)",
            data: items.map((c) => c.temp_employment_rate),
            backgroundColor: "rgba(217, 119, 6, 0.84)",
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
          duration: 750,
          easing: "easeOutQuart",
          delay: (ctx) => ctx.dataIndex * 55 + ctx.datasetIndex * 35,
        },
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
              c.is_korea ? "rgba(22, 101, 52, 0.9)" : "rgba(15, 118, 110, 0.8)"
            ),
            borderRadius: 8,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        animation: {
          duration: 750,
          easing: "easeOutQuart",
          delay: (ctx) => ctx.dataIndex * 70,
        },
        plugins: { legend: { position: "bottom" } },
        scales: { y: { beginAtZero: true } },
      },
    });
  }
}

async function runCompare(shouldScroll = false) {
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

    renderCompareCards(data.korea, data.comparisons);
    renderCompareCharts(data.korea, data.comparisons);
    await loadTrends(codes);
    if (shouldScroll) {
      document.getElementById("compareSummaryCards")?.scrollIntoView({
        behavior: "smooth",
        block: "start",
      });
    }
    logFront(
      `[COMPARE] 탭 1 한국 vs 선택 국가 비교 요청 및 차트 렌더링 완료 (선택 국가=${codes.join(",")})`
    );
    await syncBackendLogs();
  } catch (err) {
    logFront(`[ERROR] 탭 1 비교 요청 실패: ${err.message}`, true);
  }
}

const TREND_PALETTE = [
  "#d97706",
  "#0f766e",
  "#b91c1c",
  "#7c3aed",
  "#0284c7",
  "#be185d",
  "#65a30d",
];

function renderTrendChart(trendData) {
  const ctx = document.getElementById("compareTrendChart");
  if (!ctx || !trendData) return;

  const metric = document.getElementById("trendMetricSelect")?.value || "real_wage_ppp";
  let colorIdx = 0;
  const datasets = trendData.series.map((s) => {
    const color = s.is_korea ? "#166534" : TREND_PALETTE[colorIdx++ % TREND_PALETTE.length];
    return {
      label: `${s.name_ko}(${s.code})`,
      data: s[metric],
      borderColor: color,
      backgroundColor: color,
      borderWidth: s.is_korea ? 3.5 : 2,
      pointRadius: s.is_korea ? 4 : 3,
      pointHoverRadius: 6,
      tension: 0.28,
      spanGaps: true,
    };
  });

  if (state.charts.compareTrend) state.charts.compareTrend.destroy();
  state.charts.compareTrend = new Chart(ctx, {
    type: "line",
    data: {
      labels: trendData.years,
      datasets,
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { position: "bottom" } },
      scales: {
        y: { beginAtZero: false },
      },
    },
  });
}

async function loadTrends(codes) {
  try {
    const res = await fetch("/api/trends", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ codes }),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    state.lastTrends = data;
    renderTrendChart(data);
    logFront(`[TREND] 2015~2025 10년 추이 차트 렌더링 완료 (${data.series.length}개국)`);
  } catch (err) {
    logFront(`[ERROR] 10년 추이 로드 실패: ${err.message}`, true);
  }
}

const SURVEY_QUESTIONS = [
  {
    key: "goal",
    title: "Q1. 이번 해외 도전에서 가장 중요한 목표는 무엇인가요?",
    options: [
      { value: "wage", title: "💰 돈·저축 우선", desc: "현지 물가 대비 넉넉하게 벌고 저축하고 싶어요" },
      { value: "jobs", title: "🚪 빠른 취업 우선", desc: "일자리 구하기 쉽고 경쟁이 덜한 곳이 좋아요" },
      { value: "stability", title: "🛡️ 안정성 우선", desc: "단기직보다 정규직 비율이 높은 탄탄한 곳이 좋아요" },
      { value: "balance", title: "⚖️ 균형 잡힌 밸런스", desc: "임금·취업·안정성이 고루 좋은 나라가 좋아요" },
    ],
  },
  {
    key: "sector",
    title: "Q2. 어떤 분야의 일자리를 주로 찾고 계신가요?",
    options: [
      { value: "hospitality", title: "🍽️ 카페·호텔·리테일", desc: "워킹홀리데이 인기 서비스·음식·도소매 업종" },
      { value: "tech", title: "💻 IT·전문기술직", desc: "정보통신(IT), 엔지니어링, 전문·과학·기술 분야" },
      { value: "industry", title: "🏭 제조·건설·현장직", desc: "제조업, 건설, 기술 현장 일자리" },
      { value: "agri", title: "🌾 농림어업·자연", desc: "농장·자연 환경 (워홀 세컨드 비자 등)" },
      { value: "any", title: "🌐 분야 상관없음", desc: "특정 업종 없이 전반적인 국가 조건으로 비교" },
    ],
  },
  {
    key: "age",
    title: "Q3. 현재 본인의 연령대는 어디에 해당하나요?",
    options: [
      { value: "20-24", title: "🌱 20 ~ 24세", desc: "워킹홀리데이 · 사회초년생 기준 산업 데이터 반영" },
      { value: "25-29", title: "🚀 25 ~ 29세", desc: "경력직 · 본격 해외취업 기준 산업 데이터 반영" },
    ],
  },
  {
    key: "temp_pref",
    title: "Q4. 단기 계약직·아르바이트 비중이 높은 환경은 어떤가요?",
    options: [
      { value: "flexible", title: "⚡ 단기라도 빠른 취업 OK", desc: "계약직·단기 일자리라도 쉽게 구할 수 있으면 좋아요" },
      { value: "stable", title: "🏢 정규직 위주의 안정적 환경", desc: "장기 정착을 위해 정규직 비율이 높은 곳을 원해요" },
    ],
  },
  {
    key: "scope",
    title: "Q5. 어떤 범위의 국가들 중에서 추천받을까요?",
    options: [
      { value: "wh", title: "🌏 워홀·해외취업 주요국 위주", desc: "호주·캐나다·일본·독일·영국·미국 등 주요 9개국(+한국)" },
      { value: "all", title: "🗺️ 전체 OECD 회원국 (28개국)", desc: "유럽·미주·아시아 전체 OECD 국가에서 숨은 1위 찾기" },
    ],
  },
];

const surveyState = {
  step: 0,
  mode: "survey", // "survey" | "slider"
  answers: {},
};

function setRecommendResultVisible(visible) {
  const cards = document.getElementById("recommendTop5Cards");
  const chartCard = document.getElementById("recommendChartCard");
  if (cards) cards.classList.toggle("hidden", !visible);
  if (chartCard) chartCard.classList.toggle("hidden", !visible);
}

function renderSurveyStep() {
  const wizard = document.getElementById("surveyWizard");
  const resultBox = document.getElementById("surveyResultBox");
  const titleEl = document.getElementById("surveyQuestionTitle");
  const gridEl = document.getElementById("surveyOptionsGrid");
  const labelEl = document.getElementById("surveyStepLabel");
  const pctEl = document.getElementById("surveyStepPercent");
  const fillEl = document.getElementById("surveyProgressFill");
  const prevBtn = document.getElementById("btnSurveyPrev");
  if (!wizard || !titleEl || !gridEl) return;

  wizard.classList.remove("hidden");
  if (resultBox) resultBox.classList.add("hidden");
  setRecommendResultVisible(false);

  const q = SURVEY_QUESTIONS[surveyState.step];
  const total = SURVEY_QUESTIONS.length;
  const pct = Math.round(((surveyState.step + 1) / total) * 100);

  if (labelEl) labelEl.textContent = `질문 ${surveyState.step + 1} / ${total}`;
  if (pctEl) pctEl.textContent = `${pct}%`;
  if (fillEl) fillEl.style.width = `${pct}%`;
  if (prevBtn) prevBtn.disabled = surveyState.step === 0;

  titleEl.textContent = q.title;
  const currentVal = surveyState.answers[q.key];
  const isOdd = q.options.length % 2 === 1;

  gridEl.innerHTML = q.options
    .map(
      (opt, idx) => {
        const spanCls = isOdd && idx === q.options.length - 1 ? "span-full" : "";
        return `
      <button type="button" class="survey-option-card ${spanCls} ${currentVal === opt.value ? "selected" : ""}" style="--stagger:${idx}" data-survey-val="${opt.value}">
        <span class="survey-opt-title">${opt.title}</span>
        <span class="survey-opt-desc">${opt.desc}</span>
      </button>
    `;
      }
    )
    .join("");

  gridEl.querySelectorAll(".survey-option-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      surveyState.answers[q.key] = btn.dataset.surveyVal;
      if (surveyState.step < total - 1) {
        surveyState.step += 1;
        renderSurveyStep();
      } else {
        submitSurveyRecommend();
      }
    });
  });
}

function launchResultConfetti() {
  const colors = ["#166534", "#0f766e", "#eab308", "#d97706", "#10b981"];
  const cx = window.innerWidth / 2;
  const cy = window.innerHeight * 0.36;

  for (let i = 0; i < 42; i++) {
    const piece = document.createElement("span");
    piece.className = "confetti-piece";
    const angle = (Math.PI * 2 * i) / 42 + (Math.random() - 0.5) * 0.4;
    const dist = 120 + Math.random() * 240;
    piece.style.left = `${cx}px`;
    piece.style.top = `${cy}px`;
    piece.style.background = colors[i % colors.length];
    piece.style.setProperty("--tx", `${Math.cos(angle) * dist}px`);
    piece.style.setProperty("--ty", `${Math.sin(angle) * dist + 80}px`);
    piece.style.setProperty("--rot", `${Math.floor(Math.random() * 540 - 270)}deg`);
    document.body.appendChild(piece);
    setTimeout(() => piece.remove(), 1200);
  }
}

async function submitSurveyRecommend() {
  const wizard = document.getElementById("surveyWizard");
  const analyzing = document.getElementById("surveyAnalyzingBox");
  const resultBox = document.getElementById("surveyResultBox");

  if (wizard) wizard.classList.add("hidden");
  if (resultBox) resultBox.classList.add("hidden");
  if (analyzing) analyzing.classList.remove("hidden");

  try {
    const [res] = await Promise.all([
      fetch("/api/recommend-survey", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ answers: surveyState.answers }),
      }),
      new Promise((resolve) => setTimeout(resolve, 650)),
    ]);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    const bannerEl = document.getElementById("surveyPersonaBanner");
    const spotEl = document.getElementById("surveyTop1Spotlight");

    if (analyzing) analyzing.classList.add("hidden");
    if (resultBox) resultBox.classList.remove("hidden");

    if (bannerEl && data.persona) {
      bannerEl.innerHTML = `
        <div>
          <span class="tag tag-kor">나의 커리어 성향</span>
          <div class="persona-title">${data.persona.title}</div>
          <div class="muted">${data.persona.description} (${data.persona.age_band}세 · ${data.persona.sector_label})</div>
        </div>
        <button type="button" id="btnSurveyRestart" class="btn-secondary">↺ 다시 진단하기</button>
      `;
      document.getElementById("btnSurveyRestart")?.addEventListener("click", () => {
        surveyState.step = 0;
        surveyState.answers = {};
        renderSurveyStep();
      });
    }

    const top1 = data.top_countries[0];
    if (spotEl && top1) {
      spotEl.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;">
          <div>
            <span class="rank-badge" style="background:#ca8a04; margin-bottom:4px;">🏆 맞춤 1위 추천 국가</span>
            <h3 class="spotlight-country-name">
              <span class="clickable-evidence" data-evidence-code="${top1.code}" title="클릭해서 CSV 원자료 출처 확인">
                ${flagHtml(top1.code)}${top1.name_ko} (${top1.code})
              </span>
            </h3>
          </div>
          <div class="spotlight-score-big">${top1.scores.total}점</div>
        </div>
        <ul class="spotlight-reasons">
          ${top1.reasons.map((r) => `<li>${r}</li>`).join("")}
        </ul>
      `;
    }

    renderRecommendCards(data);
    renderRecommendChart(data);
    setRecommendResultVisible(true);
    spinCompassOnAction();
    launchResultConfetti();
    logFront(`[RECOMMEND] 5단계 성향 진단 추천 완료 (1위=${top1 ? top1.code : "-"}, ${data.evaluated_count}개국 평가)`);
    await syncBackendLogs();
  } catch (err) {
    if (analyzing) analyzing.classList.add("hidden");
    if (wizard) wizard.classList.remove("hidden");
    logFront(`[ERROR] 성향 진단 추천 실패: ${err.message}`, true);
  }
}

function toggleRecommendMode() {
  const surveyBox = document.getElementById("surveyModeBox");
  const sliderBox = document.getElementById("sliderModeBox");
  const btn = document.getElementById("btnToggleRecommendMode");
  if (!surveyBox || !sliderBox || !btn) return;

  if (surveyState.mode === "survey") {
    surveyState.mode = "slider";
    surveyBox.classList.add("hidden");
    sliderBox.classList.remove("hidden");
    setRecommendResultVisible(true);
    btn.textContent = "5단계 성향 진단으로 돌아가기";
    runRecommend();
  } else {
    surveyState.mode = "survey";
    sliderBox.classList.add("hidden");
    surveyBox.classList.remove("hidden");
    btn.textContent = "직접 가중치 조절 (고급)";
    renderSurveyStep();
  }
}

function renderRankingChart(data) {
  const ctx = document.getElementById("rankingBarChart");
  if (!ctx) return;

  const validRows = data.rankings.filter((r) => r[data.metric] !== null && r[data.metric] !== undefined);
  let chartRows = validRows.slice(0, 15);
  const korRow = validRows.find((r) => r.is_korea);
  if (korRow && !chartRows.some((r) => r.is_korea)) {
    chartRows.push(korRow);
  }

  const labels = chartRows.map((r) => `${r.rank}. ${r.name_ko} (${r.code})`);
  const values = chartRows.map((r) => r[data.metric]);
  const colors = chartRows.map((r) => {
    if (r.is_korea) return "rgba(22, 101, 52, 0.9)";
    if (r.is_wh_target) return "rgba(217, 119, 6, 0.85)";
    return "rgba(120, 113, 108, 0.65)";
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
          borderRadius: 6,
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
        y: {
          ticks: {
            autoSkip: false,
            font: { size: 12 },
          },
        },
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
          <td><span class="clickable-evidence" data-evidence-code="${r.code}" title="클릭해서 CSV 원자료 출처 확인">${flagHtml(r.code)}${r.name_ko} (${r.code})</span> ${tags.join("")}</td>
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
    .map((c, idx) => {
      const rank1Cls = c.recommend_rank === 1 ? "rank-1" : "";
      const whTag = c.is_wh_target ? `<span class="tag tag-wh">워홀 주요국</span>` : "";
      return `
        <div class="top5-card ${rank1Cls}" style="--stagger: ${idx}">
          <span class="rank-badge">TOP ${c.recommend_rank}</span>
          <div><strong class="clickable-evidence" data-evidence-code="${c.code}" title="클릭해서 CSV 원자료 출처 확인">${flagHtml(c.code)}${c.name_ko} (${c.code})</strong> ${whTag}</div>
          <div class="score-big" data-count-target="${c.scores.total}" data-count-suffix="점" data-count-decimals="2">${c.scores.total}점</div>
          <div class="metric-row"><span>취업 여건</span><span>${c.scores.jobs}점</span></div>
          <div class="metric-row"><span>실질 임금</span><span>${c.scores.wage}점</span></div>
          <div class="metric-row"><span>고용 안정성</span><span>${c.scores.stability}점</span></div>
        </div>
      `;
    })
    .join("");

  const korHtml = data.korea
    ? `
      <div class="top5-card" style="--stagger: 5; border: 2px dashed #166534; background: #ecfdf5;">
        <span class="rank-badge" style="background:#166534;">한국 기준 (${data.korea.recommend_rank}위 / ${data.evaluated_count}개국)</span>
        <div><strong class="clickable-evidence" data-evidence-code="KOR" title="클릭해서 CSV 원자료 출처 확인">${flagHtml("KOR")}${data.korea.name_ko} (KOR)</strong></div>
        <div class="score-big" data-count-target="${data.korea.scores.total}" data-count-suffix="점" data-count-decimals="2">${data.korea.scores.total}점</div>
        <div class="metric-row"><span>취업 여건</span><span>${data.korea.scores.jobs}점</span></div>
        <div class="metric-row"><span>실질 임금</span><span>${data.korea.scores.wage}점</span></div>
        <div class="metric-row"><span>고용 안정성</span><span>${data.korea.scores.stability}점</span></div>
      </div>
    `
    : "";

  container.innerHTML = cardsHtml + korHtml;
  animateCountUp(container);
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
              ? "rgba(22, 101, 52, 0.9)"
              : c.recommend_rank === 1
              ? "rgba(217, 119, 6, 0.9)"
              : "rgba(15, 118, 110, 0.72)"
          ),
          borderRadius: 8,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: {
        duration: 750,
        easing: "easeOutQuart",
        delay: (ctx) => ctx.dataIndex * 70,
      },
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

function setupAuthGate() {
  const gate = document.getElementById("authGate");
  const form = document.getElementById("authForm");
  const input = document.getElementById("authPasswordInput");
  const errorEl = document.getElementById("authErrorMsg");
  const card = gate?.querySelector(".auth-card");
  if (!gate || !form || !input) return;

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const val = input.value.trim();
    if (val === "8520") {
      if (errorEl) errorEl.textContent = "";
      input.classList.remove("error");
      gate.classList.add("unlocked");
      spinCompassOnAction();
      logFront("[PAGE] 접속 비밀번호 인증 완료");
      setTimeout(() => {
        gate.style.display = "none";
      }, 700);
    } else {
      input.classList.add("error");
      if (errorEl) errorEl.textContent = "비밀번호가 올바르지 않습니다. 다시 입력해 주세요.";
      if (card) {
        card.classList.remove("shake");
        void card.offsetWidth;
        card.classList.add("shake");
      }
      input.value = "";
      input.focus();
    }
  });
}

function updateHeaderKpis(countries) {
  const wageEl = document.getElementById("kpiTopWage");
  const uneEl = document.getElementById("kpiLowUne");
  if (!countries || countries.length === 0) return;

  const topWage = [...countries]
    .filter((c) => c.real_wage_ppp !== null && c.real_wage_ppp !== undefined)
    .sort((a, b) => b.real_wage_ppp - a.real_wage_ppp)[0];
  if (wageEl && topWage) {
    wageEl.textContent = `${topWage.name_ko} $${Math.round(topWage.real_wage_ppp).toLocaleString()}`;
  }

  const lowUne = [...countries]
    .filter((c) => c.unemployment_rate !== null && c.unemployment_rate !== undefined)
    .sort((a, b) => a.unemployment_rate - b.unemployment_rate)[0];
  if (uneEl && lowUne) {
    uneEl.textContent = `${lowUne.name_ko} ${lowUne.unemployment_rate}%`;
  }
}

async function initApp() {
  setupAuthGate();
  logFront("[PAGE] 페이지 로드 시작 (Global Career Compass)");
  setupTabs();
  setupControls();
  setupDynamicCompassAndGlow();

  const badge = document.getElementById("statusBadge");
  try {
    const res = await fetch("/api/countries");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    state.countries = data.countries || [];
    if (badge) {
      badge.textContent = `OECD ${data.total}개국 로드 완료`;
    }
    updateHeaderKpis(state.countries);
    renderCountrySelector();
    logFront(`[INIT] 초기 OECD 국가 목록 로드 완료 (총 ${data.total}개국)`);
    await syncBackendLogs();
    await runCompare();
    await loadRankings();
    renderSurveyStep();
    await loadSectors();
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

    titleEl.innerHTML = `${flagHtml(s.code)}${s.name_ko} (${s.code} / ${s.name_en}) — 원자료 출처`;
    subEl.textContent = "아래 표는 data/ 폴더의 원본 CSV 파일에서 수정 없이 직접 읽어온 실제 행과 줄 번호입니다.";

    const topSectorsHtml =
      data.top_sectors && data.top_sectors.length > 0
        ? `
          <div class="top-sectors-box">
            <h4>🏭 이 국가 청년(15~29세) 주요 취업 산업 TOP 3 (${data.top_sectors[0].year}년)</h4>
            <div class="top-sectors-pills">
              ${data.top_sectors
                .map(
                  (sec, i) => `
                  <div class="sector-pill-card">
                    <strong>${i + 1}위 · ${sec.label_ko}</strong>
                    <span class="muted">비중 ${sec.share_pct}% (${sec.employed_thousands.toLocaleString()}천 명)</span>
                  </div>
                `
                )
                .join("")}
            </div>
          </div>
        `
        : "";

    bodyEl.innerHTML =
      topSectorsHtml +
      data.sources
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

const GLOSSARY_DATA = {
  real_wage_ppp: {
    title: "PPP 기준 연간 실질 최저임금 (USD)",
    summary: "환율이 아니라 '현지 실제 물가'를 반영해 비교한 진짜 구매력 기준 최저연봉입니다.",
    detail:
      "예를 들어 월급이 300만 원이라도 물가가 한국보다 2배 비싼 나라에서는 체감 생활 수준이 절반으로 줄어듭니다. PPP(구매력평가, Purchasing Power Parity)는 각 나라에서 같은 장바구니(생필품·식비 등)를 살 수 있는 구매력을 기준으로 달러 환산한 값입니다. 또한 '실질(Real)'은 물가 상승(인플레이션) 거품을 뺀 2025년 불변가격 기준을 뜻합니다.",
    tip: "한국($28,581)보다 높은 나라는 최저임금을 받더라도 현지 물가 대비 실제로 더 여유로운 소비·저축이 가능하다는 의미입니다.",
  },
  employment_rate: {
    title: "청년 취업 비중 (%)",
    summary: "일할 의사가 있는 청년(경제활동인구, 15~29세) 중에서 실제로 일하고 있는 사람의 비율입니다.",
    detail:
      "OECD 원자료의 15~29세 취업자 수(EMP)를 경제활동인구(LF = 취업자 + 실업자)로 나눈 비율입니다. 구직 시장에 나온 청년 중 얼마나 많은 비율이 일자리를 잡았는지를 보여줍니다.",
    tip: "수치가 높을수록 구직에 성공할 확률이 높고 노동 시장이 활발하다는 뜻입니다.",
  },
  unemployment_rate: {
    title: "청년 실업률 (%)",
    summary: "일자리를 구하려고 노력 중인 청년(15~29세) 중 아직 취업하지 못한 사람의 비율입니다.",
    detail:
      "OECD 원자료의 실업자 수(UNE)를 경제활동인구(LF)로 나눈 공식 실업률입니다. 아르바이트나 단기 일자리 없이 구직 활동 중인 청년 비율을 나타냅니다.",
    tip: "수치가 낮을수록 청년 구직 경쟁이 덜 치열하고 취업 문턱이 낮습니다.",
  },
  temp_employment_rate: {
    title: "청년 임시직 비중 (%)",
    summary: "취업한 청년(15~24세) 중 계약직·단기직·비정규직 형태로 일하는 사람의 비율입니다.",
    detail:
      "근로 기간이 정해져 있거나 단기 계약(Temporary employment)으로 고용된 청년 임금근로자의 비율입니다. 워킹홀리데이처럼 단기 일자리를 구할 때는 오히려 진입 장벽이 낮을 수 있지만, 장기 정착·정규직 커리어를 원할 때는 고용 안정성을 보는 핵심 지표입니다.",
    tip: "수치가 낮을수록 정규직 비중이 높고 고용 안정성이 탄탄한 나라입니다.",
  },
};

function openGlossaryModal(key) {
  const item = GLOSSARY_DATA[key];
  const modal = document.getElementById("glossaryModal");
  const titleEl = document.getElementById("glossaryTitle");
  const bodyEl = document.getElementById("glossaryBody");
  if (!item || !modal || !bodyEl) return;

  titleEl.textContent = item.title;
  bodyEl.innerHTML = `
    <div class="glossary-summary">${item.summary}</div>
    <div class="glossary-section">
      <strong>쉽게 풀어서 설명하면?</strong>
      <div>${item.detail}</div>
    </div>
    <div class="glossary-section">
      <strong>구직자 해석 팁</strong>
      <div>${item.tip}</div>
    </div>
  `;
  modal.classList.remove("hidden");
  logFront(`[GLOSSARY] 지표 해설 보기 -> ${item.title}`);
}

function openScoreFormulaModal() {
  const modal = document.getElementById("glossaryModal");
  const titleEl = document.getElementById("glossaryTitle");
  const bodyEl = document.getElementById("glossaryBody");
  if (!modal || !bodyEl) return;

  if (surveyState.mode === "survey") {
    titleEl.textContent = "5단계 성향 진단 점수 산정 방식";
    bodyEl.innerHTML = `
      <div class="glossary-summary">
        OECD 28개국의 4대 거시 지표를 0~100점으로 정규화한 뒤, 5가지 질문 응답에 맞춰 가중치와 희망 산업 비중(25%)을 합산합니다.
      </div>
      <div class="glossary-section">
        <strong>Q1. 도전 목표 → 기본 가중치 배분</strong>
        <div style="font-size:0.86rem; color:var(--text-secondary); line-height:1.7;">
          • <b>💰 돈·저축 우선</b>: 취업 20% + <b>실질임금 60%</b> + 안정성 20%<br/>
          • <b>🚪 빠른 취업 우선</b>: <b>취업 60%</b> + 실질임금 25% + 안정성 15%<br/>
          • <b>🛡️ 안정성 우선</b>: 취업 20% + 실질임금 20% + <b>안정성 60%</b><br/>
          • <b>⚖️ 균형 잡힌 밸런스</b>: 취업 35% + 실질임금 40% + 안정성 25%
        </div>
      </div>
      <div class="glossary-section">
        <strong>Q2 &amp; Q3. 희망 산업 + 연령대 → 산업 일자리 점수(25%) 반영</strong>
        <div style="font-size:0.86rem; color:var(--text-secondary); line-height:1.65;">
          선택한 연령대(20~24세 / 25~29세)에서 희망 산업군(서비스·IT·제조·농업)이 차지하는 고용 비중(%)을 0~100점으로 환산합니다.<br/>
          • 특정 산업 선택 시: <b>거시 지표 75% + 희망 산업 비중 25%</b><br/>
          • 분야 상관없음 선택 시: <b>거시 지표 100%</b>
        </div>
      </div>
      <div class="glossary-section">
        <strong>Q4. 단기 계약직 선호도 → 임시직 패널티 보정</strong>
        <div style="font-size:0.86rem; color:var(--text-secondary); line-height:1.65;">
          • <b>⚡ 단기라도 빠른 취업 OK</b>: 고용 안정성(임시직 낮음) 가중치의 <b>60%</b>를 취업 여건으로 이동해 단기직 비중이 높은 국가도 불이익 없이 평가합니다.<br/>
          • <b>🏢 정규직 위주 안정 환경</b>: Q1의 고용 안정성 가중치를 그대로 유지합니다.
        </div>
      </div>
      <div class="glossary-section">
        <strong>Q5. 탐색 범위</strong>
        <div style="font-size:0.86rem; color:var(--text-secondary);">
          • <b>주요국 위주</b>: 워홀/해외취업 주요 9개국 + 한국(총 10개국) | <b>전체 OECD</b>: 완전 데이터 보유 28개국
        </div>
      </div>
    `;
    modal.classList.remove("hidden");
    logFront("[GLOSSARY] 탭 3 5단계 성향 진단 산정 방식 안내 열기");
    return;
  }

  const jobs = Number(document.getElementById("weightJobs")?.value ?? 40);
  const wage = Number(document.getElementById("weightWage")?.value ?? 40);
  const stability = Number(document.getElementById("weightStability")?.value ?? 20);
  const sum = jobs + wage + stability || 1;
  const pJobs = ((jobs / sum) * 100).toFixed(1);
  const pWage = ((wage / sum) * 100).toFixed(1);
  const pStab = ((stability / sum) * 100).toFixed(1);

  titleEl.textContent = "맞춤 추천 점수 산정 방식 (100점 만점)";
  bodyEl.innerHTML = `
    <div class="glossary-summary">
      단위가 다른 지표(% · USD)를 모두 0~100점으로 정규화한 뒤, 내가 정한 가중치 비율을 곱해 합산합니다.
    </div>
    <div class="glossary-section">
      <strong>1단계 · 평가 대상 국가 선별 (28개국)</strong>
      <div>4대 지표(청년 취업 비중, 실업률, PPP 실질 최저임금, 임시직 비중)가 모두 존재하는 OECD 국가만 공정하게 비교합니다.</div>
    </div>
    <div class="glossary-section">
      <strong>2단계 · Min-Max 정규화 (0 ~ 100점 변환)</strong>
      <div>각 지표에서 28개국 중 가장 불리한 나라를 <b>0점</b>, 가장 유리한 나라를 <b>100점</b>으로 환산합니다.</div>
      <div style="margin-top:6px; font-size:0.86rem; color:var(--muted);">
        • <b>취업 여건 점수</b> = (취업 비중↑ 점수 + 실업률↓ 역방향 점수) ÷ 2<br/>
        • <b>실질 임금 점수</b> = PPP 실질 최저임금↑ 점수<br/>
        • <b>고용 안정성 점수</b> = 청년 임시직 비중↓ 역방향 점수
      </div>
    </div>
    <div class="glossary-section">
      <strong>3단계 · 현재 내 가중치 적용 산식</strong>
      <div class="calc-proof" style="margin-top:6px;">
        종합 점수 = (${pJobs}% × 취업 여건) + (${pWage}% × 실질 임금) + (${pStab}% × 고용 안정성)
      </div>
    </div>
  `;
  modal.classList.remove("hidden");
  logFront(`[GLOSSARY] 탭 3 점수 산정 방식 안내 열기 (현재 비율=${pJobs}%/${pWage}%/${pStab}%)`);
}

document.addEventListener("click", (e) => {
  const termTarget = e.target.closest("[data-glossary-key]");
  if (termTarget) {
    e.stopPropagation();
    openGlossaryModal(termTarget.dataset.glossaryKey);
    return;
  }

  const glossaryModal = document.getElementById("glossaryModal");
  if (glossaryModal && (e.target.id === "btnCloseGlossaryModal" || e.target === glossaryModal)) {
    glossaryModal.classList.add("hidden");
    return;
  }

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

function renderSectorHighlights(data) {
  const container = document.getElementById("sectorHighlights");
  if (!container) return;

  const top1 = data.rankings[0];
  const kor = data.rankings.find((r) => r.is_korea);
  const fastest = [...data.rankings]
    .filter((r) => r.trend_pct !== null)
    .sort((a, b) => b.trend_pct - a.trend_pct)[0];

  container.innerHTML = `
    <div class="summary-card" style="--stagger:0">
      <div class="summary-card-head">
        <strong>🏆 해당 산업 비중 1위</strong>
        <span class="tag tag-wh">${data.age_band}세</span>
      </div>
      <div style="font-size:1.15rem; font-weight:800; color:var(--primary);">
        ${top1 ? `${top1.name_ko} (${top1.code}) · ${top1.share_pct}%` : "데이터 없음"}
      </div>
      <div class="muted" style="margin-top:4px;">${data.sector_label_ko}</div>
    </div>
    <div class="summary-card is-kor" style="--stagger:1">
      <div class="summary-card-head">
        <strong>🇰🇷 한국(KOR) 현황</strong>
        <span class="tag tag-kor">${kor ? `${kor.rank}위 / ${data.total}개국` : "-"}</span>
      </div>
      <div style="font-size:1.15rem; font-weight:800;">
        ${kor ? `${kor.share_pct}% (${kor.sector_employed_k.toLocaleString()}천 명)` : "데이터 없음"}
      </div>
      <div class="muted" style="margin-top:4px;">${kor && kor.trend_pct !== null ? `2023→${kor.year}: ${kor.trend_pct > 0 ? "+" : ""}${kor.trend_pct}%` : ""}</div>
    </div>
    <div class="summary-card" style="--stagger:2">
      <div class="summary-card-head">
        <strong>📈 3년 일자리 성장 1위</strong>
        <span class="tag tag-wh">2023→최신</span>
      </div>
      <div style="font-size:1.15rem; font-weight:800; color:var(--good);">
        ${fastest ? `${fastest.name_ko} (${fastest.code}) · ${fastest.trend_pct > 0 ? "+" : ""}${fastest.trend_pct}%` : "데이터 없음"}
      </div>
      <div class="muted" style="margin-top:4px;">청년 취업자 수 증가율 기준</div>
    </div>
  `;
}

function renderSectorChart(data) {
  const ctx = document.getElementById("sectorBarChart");
  if (!ctx) return;

  let chartRows = data.rankings.slice(0, 20);
  const korRow = data.rankings.find((r) => r.is_korea);
  if (korRow && !chartRows.some((r) => r.is_korea)) {
    chartRows.push(korRow);
  }

  const labels = chartRows.map((r) => `${r.rank}. ${r.name_ko} (${r.code})`);
  const values = chartRows.map((r) => r.share_pct);
  const colors = chartRows.map((r) => {
    if (r.is_korea) return "rgba(22, 101, 52, 0.9)";
    if (r.is_wh_target) return "rgba(217, 119, 6, 0.85)";
    return "rgba(120, 113, 108, 0.65)";
  });

  if (state.charts.sectorBar) state.charts.sectorBar.destroy();
  state.charts.sectorBar = new Chart(ctx, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: `${data.sector_label_ko} 비중 (%)`,
          data: values,
          backgroundColor: colors,
          borderRadius: 6,
        },
      ],
    },
    options: {
      indexAxis: "y",
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { beginAtZero: true },
        y: {
          ticks: {
            autoSkip: false,
            font: { size: 12 },
          },
        },
      },
    },
  });
}

function renderSectorTable(data) {
  const tbody = document.getElementById("sectorTableBody");
  if (!tbody) return;

  tbody.innerHTML = data.rankings
    .map((r) => {
      const rowCls = r.is_korea ? "row-kor" : r.is_wh_target ? "row-wh" : "";
      const tags = [];
      if (r.is_korea) tags.push(`<span class="tag tag-kor">기준국</span>`);
      if (r.is_wh_target) tags.push(`<span class="tag tag-wh">워홀 주요국</span>`);

      let trendHtml = `<span class="muted">-</span>`;
      if (r.trend_pct !== null && r.trend_pct !== undefined) {
        const sign = r.trend_pct > 0 ? "+" : "";
        const cls = r.trend_pct >= 0 ? "diff-good" : "diff-bad";
        trendHtml = `<span class="${cls}">${sign}${r.trend_pct}%</span>`;
      }

      return `
        <tr class="${rowCls}">
          <td>${r.rank}</td>
          <td><span class="clickable-evidence" data-evidence-code="${r.code}" title="클릭해서 CSV 원자료 출처 확인">${flagHtml(r.code)}${r.name_ko} (${r.code})</span> ${tags.join("")}</td>
          <td><strong>${r.share_pct}%</strong></td>
          <td>${r.sector_employed_k.toLocaleString()}</td>
          <td>${r.total_employed_k.toLocaleString()}</td>
          <td>${trendHtml}</td>
        </tr>
      `;
    })
    .join("");
}

async function loadSectors() {
  const sectorEl = document.getElementById("sectorSelect");
  const ageEl = document.getElementById("sectorAgeSelect");
  const sexEl = document.getElementById("sectorSexSelect");
  const whEl = document.getElementById("sectorWhOnly");

  const sector = sectorEl && sectorEl.value ? sectorEl.value : "I. Accommodation and food service activities";
  const age = ageEl ? ageEl.value : "15-29";
  const sex = sexEl ? sexEl.value : "Total";
  const whOnly = whEl ? whEl.checked : false;

  try {
    const res = await fetch(
      `/api/sectors?sector=${encodeURIComponent(sector)}&age=${encodeURIComponent(age)}&sex=${encodeURIComponent(sex)}&wh_only=${whOnly}`
    );
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();

    if (sectorEl && sectorEl.options.length === 0 && data.sector_options) {
      sectorEl.innerHTML = data.sector_options
        .map((opt) => `<option value="${opt.key}">${opt.label_ko}</option>`)
        .join("");
      sectorEl.value = data.sector_key;
    }

    renderSectorHighlights(data);
    renderSectorChart(data);
    renderSectorTable(data);
    logFront(`[SECTOR] 탭 4 산업별(${data.sector_label_ko}, ${age}세) 분석 완료 (${data.total}개국)`);
    await syncBackendLogs();
  } catch (err) {
    logFront(`[ERROR] 탭 4 산업별 분석 실패: ${err.message}`, true);
  }
}
