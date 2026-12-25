import Plotly from "plotly.js-basic-dist-min";

type Row = Record<string, any>;
type SiteData = { generated_at: string; build_hash: string; status: Row; forecasts: Row[]; corrections: Row[]; performance: Row[]; releases: Row[]; actuals: Row[] };

const root = document.querySelector<HTMLElement>("[data-dashboard]");
if (!root) throw new Error("Dashboard root not found");
const lang = root.dataset.lang || "ko";
const section = root.dataset.section || "home";
const base = root.dataset.base || "/";
const resource = (path: string) => `${base}${path}?v=${root.dataset.version}`;
const ko = lang === "ko";
const colors = { bok: "#a8b5bd", ar1: "#ff735d", me: "#2fc7c2", sd_ar1: "#f3bd4d", sd_me: "#9c8ce8" };
const names: Record<string, string> = { bok: "BOK", ar1: "AR(1)", me: "ME", sd_ar1: "SD-AR(1)", sd_me: "SD-ME" };

const one = <T extends Element>(selector: string) => root.querySelector<T>(selector);
const all = <T extends Element>(selector: string) => Array.from(root.querySelectorAll<T>(selector));
const fmt = (value: any, digits = 1) => value === null || value === undefined || value === "" || Number.isNaN(Number(value)) ? "—" : Number(value).toFixed(digits);
const releaseLabel = (id: string) => `${id.slice(0, 4)}.${id.slice(4)}`;
const cell = (value: any) => { const node = document.createElement("td"); node.textContent = String(value ?? "—"); return node; };
const option = (value: string, label = value) => { const node = document.createElement("option"); node.value = value; node.textContent = label; return node; };
const unique = (rows: Row[], key: string) => [...new Set(rows.map((row) => String(row[key])))];
const plotConfig = { responsive: true, displaylogo: false, scrollZoom: true, modeBarButtonsToRemove: ["lasso2d", "select2d"] };
const plotLayout = (yTitle: string) => ({
  autosize: true, margin: { l: 58, r: 24, t: 26, b: 62 }, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
  font: { family: "Inter, Pretendard, system-ui, sans-serif", color: "#d8e2e8", size: 12 },
  xaxis: { gridcolor: "rgba(168,181,189,.12)", linecolor: "rgba(168,181,189,.3)", tickangle: -28, automargin: true },
  yaxis: { title: yTitle, gridcolor: "rgba(168,181,189,.14)", zerolinecolor: "rgba(168,181,189,.4)", automargin: true },
  legend: { orientation: "h", y: 1.14, x: 0 }, hovermode: "x unified",
});

function metric(label: string, value: string, detail: string, tone = "") {
  return `<article class="metric ${tone}"><span>${label}</span><strong>${value}</strong><small>${detail}</small></article>`;
}

function addSelect(selector: string, values: string[], labels?: (value: string) => string) {
  const select = one<HTMLSelectElement>(selector);
  values.forEach((value) => select?.append(option(value, labels ? labels(value) : value)));
}

function setDownloads() {
  all<HTMLAnchorElement>("[data-download]").forEach((anchor) => {
    anchor.href = resource(`data/${anchor.dataset.download}.csv`);
    anchor.download = `${anchor.dataset.download}.csv`;
  });
  all<HTMLAnchorElement>("[data-endpoint]").forEach((anchor) => anchor.href = resource(anchor.dataset.endpoint!));
}

function renderHome(data: SiteData) {
  const releaseId = unique(data.forecasts, "release_id").sort().at(-1) || "";
  const forecasts = data.forecasts.filter((row) => String(row.release_id) === releaseId).sort((a, b) => a.period_order - b.period_order);
  const corrections = data.corrections.filter((row) => String(row.release_id) === releaseId);
  const release = data.releases.find((row) => String(row.release_id) === releaseId);
  const generated = one<HTMLElement>("[data-generated]");
  if (generated) generated.textContent = `${ko ? "빌드" : "Built"} ${new Date(data.generated_at).toLocaleString(lang === "ko" ? "ko-KR" : "en-US", { dateStyle: "medium", timeStyle: "short" })} · ${data.build_hash}`;
  const status = one<HTMLElement>("[data-latest-status]");
  const checked = release?.extraction_status === "pdf_checked" || release?.extraction_status === "manual_verified";
  const review = checked ? (ko ? "PDF 대조" : "PDF checked") : (ko ? "검토 대기" : "Pending review");
  const lastActual = unique(data.actuals.filter(row => row.actual_latest != null), "target_period").sort().at(-1);
  if (status) status.textContent = ko ? `수록 전망 ${releaseLabel(releaseId)} · 확정 실적 ${lastActual ?? "—"}까지` : `Outlook through ${releaseLabel(releaseId)} · Actuals through ${lastActual ?? "—"}`;
  const source = one<HTMLAnchorElement>("[data-source-link]");
  if (source && release) { source.href = release.page_url; source.target = "_blank"; source.rel = "noreferrer"; }
  const target = forecasts[0]?.target_period || "—";
  const ar1 = corrections.find((row) => row.target_period === target && row.method === "ar1");
  const metrics = one<HTMLElement>("[data-latest-metrics]");
  if (metrics) metrics.innerHTML = [
    metric(ko ? "수록된 최신 전망" : "Latest in dataset", releaseLabel(releaseId), `${forecasts.length} ${ko ? "개 반기 전망" : "half-year forecasts"}`),
    metric(ko ? "대표 보정" : "Default correction", ar1 ? `${fmt(ar1.corrected_forecast)}%` : "—", `AR(1) · ${target}`, "accent"),
    metric(ko ? "공식 보정 범위" : "Correction scope", "h 0–3", ko ? "논문 평가 범위" : "paper-evaluated horizons"),
    metric(ko ? "검토 상태" : "Review", review, release?.pdf_sha256 ? `SHA ${String(release.pdf_sha256).slice(0, 10)}…` : "legacy source", checked ? "good" : ""),
  ].join("");
  const tbody = one<HTMLTableSectionElement>("[data-latest-table]");
  forecasts.forEach((forecast) => {
    const row = document.createElement("tr");
    row.append(cell(forecast.target_period), cell(`h=${forecast.horizon_quarters}`), cell(fmt(forecast.bok_forecast)));
    ["ar1", "me", "sd_ar1", "sd_me"].forEach((method) => {
      const corrected = corrections.find((item) => item.target_period === forecast.target_period && item.method === method);
      const node = cell(corrected ? fmt(corrected.corrected_forecast) : "—");
      if (corrected?.adjustment > 0) node.className = "up";
      if (corrected?.adjustment < 0) node.className = "down";
      row.append(node);
    });
    tbody?.append(row);
  });
  const chart = one<HTMLElement>('[data-chart="latest"]');
  if (chart) {
    chart.setAttribute("role", "img");
    chart.setAttribute("aria-label", ko ? "최신 한국은행 및 보정 전망 비교 그래프" : "Chart comparing latest BOK and corrected forecasts");
    const traces: any[] = [{ x: forecasts.map((r) => r.target_period), y: forecasts.map((r) => r.bok_forecast), name: "BOK", mode: "lines+markers", line: { color: colors.bok, width: 3, dash: "dot" } }];
    ["ar1", "me", "sd_ar1", "sd_me"].forEach((method) => traces.push({ x: forecasts.map((r) => r.target_period), y: forecasts.map((r) => corrections.find((c) => c.target_period === r.target_period && c.method === method)?.corrected_forecast ?? null), connectgaps: false, name: names[method], mode: "lines+markers", line: { color: colors[method as keyof typeof colors], width: method === "ar1" ? 4 : 2 }, marker: { size: method === "ar1" ? 9 : 7 } }));
    Plotly.newPlot(chart, traces, plotLayout(ko ? "전년동기대비, %" : "year-on-year, %"), plotConfig);
  }
}

function renderForecasts(data: SiteData) {
  addSelect('[data-filter="release"]', unique(data.forecasts, "release_id").sort().reverse(), releaseLabel);
  addSelect('[data-filter="target"]', unique(data.forecasts, "target_period").sort().reverse());
  addSelect('[data-filter="horizon"]', unique(data.forecasts, "horizon_quarters").sort((a, b) => +a - +b), (v) => `h=${v}`);
  addSelect('[data-filter="method"]', ["ar1", "me", "sd_ar1", "sd_me", "bok"], (v) => v === "bok" ? (ko ? "BOK 원 전망만" : "BOK only") : names[v]);
  const selects = all<HTMLSelectElement>("[data-filter]");
  const bokOnly: Row[] = data.forecasts.map((row): Row => ({
    ...row, method: "bok", corrected_forecast: null, adjustment: null, training_observations: null,
  }));
  const explorerRows: Row[] = [...data.corrections, ...bokOnly.filter(row => Number(row.horizon_quarters) >= 4)];
  const render = () => {
    const value = (name: string) => one<HTMLSelectElement>(`[data-filter="${name}"]`)?.value || "all";
    const release = value("release"), target = value("target"), horizon = value("horizon"), method = value("method");
    let rows = (method === "bok" ? bokOnly : explorerRows).filter((row) => (release === "all" || String(row.release_id) === release) && (target === "all" || row.target_period === target) && (horizon === "all" || String(row.horizon_quarters) === horizon) && (method === "all" || row.method === method));
    rows = rows.sort((a, b) => a.period_order - b.period_order || String(a.release_id).localeCompare(String(b.release_id)));
    const tbody = one<HTMLTableSectionElement>("[data-forecast-table]");
    if (tbody) { tbody.replaceChildren(); rows.slice(-200).reverse().forEach((item) => { const tr = document.createElement("tr"); [releaseLabel(String(item.release_id)), item.target_period, `h=${item.horizon_quarters}`, names[item.method], fmt(item.bok_forecast), fmt(item.corrected_forecast), item.adjustment == null ? "—" : `${item.adjustment > 0 ? "+" : ""}${fmt(item.adjustment)}`, item.training_observations].forEach((v) => tr.append(cell(v))); tbody.append(tr); }); }
    const chart = one<HTMLElement>('[data-chart="forecasts"]');
    if (!chart) return;
    const methods = method === "all" ? ["ar1", "me", "sd_ar1", "sd_me"] : method === "bok" ? [] : [method];
    const keys = [...new Set(rows.map((r) => `${r.target_period} · ${releaseLabel(String(r.release_id))}`))];
    const bokByKey = new Map(rows.map((r) => [`${r.target_period} · ${releaseLabel(String(r.release_id))}`, r.bok_forecast]));
    const traces: any[] = [{ x: keys, y: keys.map((key) => bokByKey.get(key)), name: "BOK", mode: "markers", marker: { color: colors.bok, size: 7, symbol: "circle-open" } }];
    methods.forEach((m) => { const byKey = new Map(rows.filter((r) => r.method === m).map((r) => [`${r.target_period} · ${releaseLabel(String(r.release_id))}`, r.corrected_forecast])); traces.push({ x: keys, y: keys.map((key) => byKey.get(key) ?? null), name: names[m], mode: "lines+markers", line: { color: colors[m as keyof typeof colors], width: m === "ar1" ? 3 : 2 }, marker: { size: 7 } }); });
    Plotly.react(chart, traces, { ...plotLayout(ko ? "전년동기대비, %" : "year-on-year, %"), xaxis: { ...plotLayout("").xaxis, type: "category" } }, plotConfig);
  };
  selects.forEach((select) => select.addEventListener("change", render)); render();
}

function renderPerformance(data: SiteData) {
  const periods = data.actuals.map((row) => String(row.target_period)).filter((period) => period >= "2012H1").sort();
  addSelect('[data-filter="horizon"]', ["0", "1", "2", "3"], (v) => `h=${v}`);
  addSelect('[data-filter="start"]', periods);
  addSelect('[data-filter="end"]', periods);
  const horizonSelect = one<HTMLSelectElement>('[data-filter="horizon"]');
  const sampleSelect = one<HTMLSelectElement>('[data-filter="sample"]');
  const startSelect = one<HTMLSelectElement>('[data-filter="start"]');
  const endSelect = one<HTMLSelectElement>('[data-filter="end"]');
  if (horizonSelect) horizonSelect.value = "0";
  if (startSelect) startSelect.value = periods.includes("2012H1") ? "2012H1" : periods[0];
  if (endSelect) endSelect.value = periods.at(-1) || "";
  const applyPreset = () => {
    if (!sampleSelect || !startSelect || !endSelect) return;
    if (sampleSelect.value === "full") { startSelect.value = periods.includes("2012H1") ? "2012H1" : periods[0]; endSelect.value = periods.at(-1) || ""; }
    if (sampleSelect.value === "pre") { startSelect.value = periods.includes("2012H1") ? "2012H1" : periods[0]; endSelect.value = periods.includes("2019H2") ? "2019H2" : periods.at(-1) || ""; }
    if (sampleSelect.value === "post") { startSelect.value = periods.includes("2020H1") ? "2020H1" : periods[0]; endSelect.value = periods.at(-1) || ""; }
  };
  const cumulative = (rows: Row[], actuals: Map<string, number>, start: string, end: string) => {
    const output: Row[] = [];
    for (const horizon of [0, 1, 2, 3]) for (const method of ["ar1", "me", "sd_ar1", "sd_me"]) {
      const group = rows.filter((row) => Number(row.horizon_quarters) === horizon && row.method === method && row.target_period >= start && row.target_period <= end && actuals.has(row.target_period) && row.corrected_forecast != null).sort((a, b) => a.target_period.localeCompare(b.target_period));
      for (let index = 0; index < group.length; index++) {
        const sample = group.slice(0, index + 1);
        const correctedErrors = sample.map((row) => actuals.get(row.target_period)! - Number(row.corrected_forecast));
        const bokErrors = sample.map((row) => actuals.get(row.target_period)! - Number(row.bok_forecast));
        const rmse = Math.sqrt(correctedErrors.reduce((sum, value) => sum + value * value, 0) / sample.length);
        const bokRmse = Math.sqrt(bokErrors.reduce((sum, value) => sum + value * value, 0) / sample.length);
        output.push({ evaluation_end: sample.at(-1)!.target_period, horizon_quarters: horizon, method, n: sample.length, rmse, mae: correctedErrors.reduce((sum, value) => sum + Math.abs(value), 0) / sample.length, mean_error: correctedErrors.reduce((sum, value) => sum + value, 0) / sample.length, rrmsfe: bokRmse ? rmse / bokRmse : null });
      }
    }
    return output;
  };
  const render = () => {
    const horizon = horizonSelect?.value || "all";
    const start = startSelect?.value || "2012H1";
    const end = endSelect?.value || periods.at(-1) || "";
    const vintage = one<HTMLSelectElement>('[data-filter="vintage"]')?.value || "historical_latest";
    const actualColumn = vintage === "first_release" ? "actual_first_release" : "actual_latest";
    const actuals = new Map<string, number>(data.actuals.filter((row) => row[actualColumn] != null).map((row) => [String(row.target_period), Number(row[actualColumn])]));
    const computed = cumulative(data.corrections.filter(row => row.in_common_sample), actuals, start, end);
    const history = computed.filter((r) => (horizon === "all" || String(r.horizon_quarters) === horizon));
    const snapshot = [...new Map(history.map(r => [`${r.horizon_quarters}:${r.method}`, r])).values()];
    const tbody = one<HTMLTableSectionElement>("[data-performance-table]");
    if (tbody) { tbody.replaceChildren(); snapshot.sort((a, b) => a.horizon_quarters - b.horizon_quarters || a.method.localeCompare(b.method)).forEach((item) => { const tr = document.createElement("tr"); [`h=${item.horizon_quarters}`, names[item.method], item.n, fmt(item.rmse, 3), fmt(item.mae, 3), fmt(item.mean_error, 3), fmt(item.rrmsfe, 3)].forEach((v) => tr.append(cell(v))); tbody.append(tr); }); }
    const metrics = one<HTMLElement>("[data-performance-metrics]");
    if (metrics) metrics.innerHTML = snapshot.length ? snapshot.sort((a, b) => Number(a.rrmsfe) - Number(b.rrmsfe)).slice(0, 4).map((item, index) => metric(`${names[item.method]} · h=${item.horizon_quarters}`, fmt(item.rrmsfe, 3), `RMSE ${fmt(item.rmse, 3)} · n=${item.n}`, index === 0 ? "good" : "")).join("") : metric(ko ? "선택 표본" : "Selected sample", "—", ko ? "이 빈티지에 완성된 실적이 없습니다" : "No completed outcomes for this vintage");
    const chart = one<HTMLElement>('[data-chart="performance"]');
    if (!chart) return;
    const traceGroups = horizon === "all" ? [0, 1, 2, 3].flatMap((h) => ["ar1", "me", "sd_ar1", "sd_me"].map((method) => ({h, method}))) : ["ar1", "me", "sd_ar1", "sd_me"].map((method) => ({h:Number(horizon), method}));
    const traces = traceGroups.map(({h, method}) => { const methodRows = history.filter((r) => r.method === method && Number(r.horizon_quarters) === h).sort((a, b) => a.evaluation_end.localeCompare(b.evaluation_end)); return { x: methodRows.map((r) => r.evaluation_end), y: methodRows.map((r) => r.rrmsfe), name: horizon === "all" ? `${names[method]} · h=${h}` : names[method], mode: "lines+markers", line: { color: colors[method as keyof typeof colors], width: method === "ar1" ? 4 : 2 }, marker: { size: 6 } }; });
    Plotly.react(chart, [...traces, { x: history.map((r) => r.evaluation_end), y: history.map(() => 1), name: "BOK baseline", mode: "lines", line: { color: colors.bok, dash: "dot", width: 1 }, hoverinfo: "skip" }], plotLayout("RRMSFE"), plotConfig);
  };
  sampleSelect?.addEventListener("change", () => { applyPreset(); render(); });
  startSelect?.addEventListener("change", () => { if (sampleSelect) sampleSelect.value = "custom"; render(); });
  endSelect?.addEventListener("change", () => { if (sampleSelect) sampleSelect.value = "custom"; render(); });
  [horizonSelect, one<HTMLSelectElement>('[data-filter="vintage"]')].forEach((select) => select?.addEventListener("change", render));
  applyPreset(); render();
}

function renderData(data: SiteData) {
  const lastRelease = [...data.releases].sort((a, b) => String(a.release_id).localeCompare(String(b.release_id))).at(-1);
  const cards = one<HTMLElement>("[data-status-cards]");
  if (cards) cards.innerHTML = [
    metric(ko ? "마지막 성공 빌드" : "Last successful build", new Date(data.generated_at).toLocaleDateString(lang === "ko" ? "ko-KR" : "en-US"), new Date(data.generated_at).toLocaleTimeString(lang === "ko" ? "ko-KR" : "en-US")),
    metric(ko ? "최신 전망" : "Latest outlook", releaseLabel(String(lastRelease?.release_id || "")), lastRelease?.extraction_status || "—", "accent"),
    metric(ko ? "전망 빈티지" : "Forecast vintages", data.forecasts.length.toLocaleString(), `${data.releases.length} ${ko ? "회 발표" : "releases"}`),
    metric(ko ? "성과 관측치" : "Performance rows", data.performance.length.toLocaleString(), "h=0–3 · 4 methods"),
    metric(ko ? "다음 예정 월" : "Next expected month", data.status?.next_expected_release_month || "—", ko ? "정확한 발표일은 공식 일정 확인" : "confirm exact date on official calendar"),
    metric(ko ? "데이터 빌드 해시" : "Data build hash", data.build_hash, ko ? "두 호스트 동일성 확인값" : "cross-host identity value", "good"),
  ].join("");
  const tbody = one<HTMLTableSectionElement>("[data-release-table]");
  data.releases.sort((a, b) => String(b.release_id).localeCompare(String(a.release_id))).slice(0, 20).forEach((item) => { const tr = document.createElement("tr"); tr.append(cell(releaseLabel(String(item.release_id))), cell(item.extraction_status), cell(item.pdf_sha256 ? `${String(item.pdf_sha256).slice(0, 12)}…` : "legacy")); const linkCell = document.createElement("td"); if (item.page_url) { const link = document.createElement("a"); link.href = item.page_url; link.target = "_blank"; link.rel = "noreferrer"; link.textContent = ko ? "보기 ↗" : "Open ↗"; linkCell.append(link); } else linkCell.textContent = "—"; tr.append(linkCell); tbody?.append(tr); });
}

async function main() {
  setDownloads();
  const response = await fetch(resource("data/site.json"));
  if (!response.ok) throw new Error(`Data request failed: ${response.status}`);
  const data = await response.json() as SiteData;
  if (section === "home") renderHome(data);
  if (section === "forecasts") renderForecasts(data);
  if (section === "performance") renderPerformance(data);
  if (section === "data") renderData(data);
}

main().catch((error) => {
  console.error(error);
  const status = one<HTMLElement>("[data-latest-status]");
  if (status) status.textContent = ko ? "데이터를 불러오지 못했습니다" : "Could not load data";
});
