import Plotly from "plotly.js-basic-dist-min";

type Row = Record<string, any>;
type SiteData = { generated_at: string; build_hash: string; status: Row; forecasts: Row[]; corrections: Row[]; performance: Row[]; releases: Row[]; actuals: Row[]; monthly_cpi?: Row[] };

const root = document.querySelector<HTMLElement>("[data-dashboard]");
if (!root) throw new Error("Dashboard root not found");
const lang = root.dataset.lang || "ko";
const section = root.dataset.section || "home";
const base = root.dataset.base || "/";
const resource = (path: string) => `${base}${path}?v=${root.dataset.version}`;
const ko = lang === "ko";
const colors = { bok: "#bc5819", ar1: "#1b55df", me: "#00816f", sd_ar1: "#812c88", sd_me: "#8f4624" };
const names: Record<string, string> = { bok: "BOK", ar1: "AR(1)", me: "ME", sd_ar1: "SD-AR(1)", sd_me: "SD-ME" };

const one = <T extends Element>(selector: string) => root.querySelector<T>(selector);
const all = <T extends Element>(selector: string) => Array.from(root.querySelectorAll<T>(selector));
const fmt = (value: any, digits = 1) => value === null || value === undefined || value === "" || Number.isNaN(Number(value)) ? "—" : Number(value).toFixed(digits);
const releaseLabel = (id: string) => `${id.slice(0, 4)}.${id.slice(4)}`;
const cell = (value: any) => { const node = document.createElement("td"); node.textContent = String(value ?? "—"); return node; };
const option = (value: string, label = value) => { const node = document.createElement("option"); node.value = value; node.textContent = label; return node; };
const unique = (rows: Row[], key: string) => [...new Set(rows.map((row) => String(row[key])))];
const plotConfig = { responsive: true, displaylogo: false, scrollZoom: false, modeBarButtonsToRemove: ["lasso2d", "select2d"] };
const plotLayout = (yTitle: string) => ({
  autosize: true, margin: { l: 58, r: 24, t: 26, b: 62 }, paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
  font: { family: "Inter, Pretendard, system-ui, sans-serif", color: "#465975", size: 13 },
  xaxis: { gridcolor: "rgba(168,181,189,.12)", linecolor: "rgba(168,181,189,.3)", tickangle: -28, automargin: true },
  yaxis: { title: { text: yTitle }, gridcolor: "rgba(168,181,189,.14)", zerolinecolor: "rgba(168,181,189,.4)", automargin: true },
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
  const issue = one<HTMLSelectElement>("[data-issue]")!;
  const target = one<HTMLSelectElement>("[data-target]")!;
  const methods = all<HTMLButtonElement>("[data-model]");
  const ranges = all<HTMLButtonElement>("[data-years]");
  const chart = one<HTMLElement>('[data-chart="latest"]')!;
  const tbody = one<HTMLTableSectionElement>("[data-latest-table]")!;
  const label = (p: string) => ko ? p.slice(0,4)+"년 "+(p.endsWith("1") ? "상반기" : "하반기") : p.slice(0,4)+" "+p.slice(4);
  const set = (key: string, str: string) => { one<HTMLElement>("[data-"+key+"]")!.textContent = str; };
  const percent = (v: any) => v == null ? "—" : fmt(v)+"%";
  let model = "ar1", years = 5;
  let forecasts: Row[] = [], corrections: Row[] = [];
  const correction = (p: string, m = model) => corrections.find(r=>r.target_period===p && r.method===m);
  addSelect("[data-issue]",unique(data.forecasts,"release_id").sort().reverse(), id=>ko ? id.slice(0,4)+"년 "+Number(id.slice(4))+"월" : releaseLabel(id));

  function draw() {
    const first = forecasts[0].target_period;
    const history = data.actuals.filter(r=>r.target_period<first && r.actual_latest!=null).slice(-years*2);
    const points = history.concat(forecasts);
    const x = points.map((_,i)=>i);
    const cut = history.length;
    const ticks = points.map(r=>r.target_period.slice(2,4)+" "+r.target_period.slice(4));
    const mobile = chart.clientWidth < 480;
    const labels = points.map(r=>label(r.target_period));
    const tail = history.length ? [history[history.length-1].actual_latest] : [];
    const start = cut-tail.length;
    const line = (name:string, from:number, values:any[], color:string, dash:string, symbol:string) => ({
      x: x.slice(from,from+values.length), y: values, name, mode:"lines+markers",
      customdata:labels.slice(from,from+values.length),
      hovertemplate: "%{customdata}<br>"+name+"  <b>%{y:.1f}%</b><extra></extra>",
      line:{color,dash,width:dash==="solid"?3:2.5},
      marker:{symbol,size:values.map((_,i)=>from+i<cut ? (from===0 ? 5 : 0) : 9), color, line:{color:"#fff",width:1}},
    });
    const traces = [
      line(ko?"실적":"Actual",0,history.map(r=>r.actual_latest),"#233759","solid","circle"),
      line(ko?"한국은행":"BOK",start,[...tail,...forecasts.map(r=>r.bok_forecast)],"#D36A20","dash","diamond"),
      line(names[model],start,[...tail,...forecasts.map(r=>correction(r.target_period)?.corrected_forecast??null)],"#1B55DF","solid","circle"),
    ];
    const show=x.filter(i=>i===cut || i===x.length-1 || (i<cut-1 && i%Math.max(1,Math.ceil(cut/(mobile?3:6)))===0));
    const layout = {
      ...plotLayout(""),showlegend:false,hovermode:"closest",margin:{l:38,r:18,t:14,b:38},
      xaxis:{tickmode:"array",tickvals:show,ticktext:show.map(i=>ticks[i]),range:[-0.18,points.length-0.72],tickangle:0,showgrid:false,zeroline:false,tickfont:{size:mobile?11:13},fixedrange:false},
      yaxis:{gridcolor:"#e3e9f1",tickformat:".1f",zerolinecolor:"#bac7d7",nticks:6,fixedrange:true,rangemode:"tozero"},
      shapes:[{type:"rect",xref:"x",yref:"paper",x0:cut-.5,x1:points.length,y0:0,y1:1,fillcolor:"#edf3ff",line:{width:0},layer:"below"}],
      annotations:[{x:cut-.5+(forecasts.length-.25)/2,xref:"x",y:.99,yref:"paper",text:ko?"전망":"Forecast",font:{size:12,color:"#355da9"},showarrow:false}],
    };
    Plotly.react(chart,traces,layout,{...plotConfig,displayModeBar:false,scrollZoom:false});
  }

  function render() {
    const focus = forecasts.find(r=>r.target_period===target.value) ?? forecasts[0];
    const estimate = correction(focus.target_period);
    const diff = estimate?.adjustment;
    set("focus",percent(estimate?.corrected_forecast));
    set("diff",diff == null ? (ko?"보정치 없음":"Unavailable") : (diff>0?"+":"")+fmt(diff)+(ko?"%p":" pp"));
    set("original",percent(focus.bok_forecast));
    set("horizon","h = "+focus.horizon_quarters);
    set("series",names[model]);
    methods.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.model===model)));
    all<HTMLElement>("[data-col]").forEach(th=>th.classList.toggle("chosen",th.dataset.col===model));
    tbody.replaceChildren();
    for (const f of forecasts) {
      const tr = document.createElement("tr");
      tr.append(cell(label(f.target_period)),cell("h="+f.horizon_quarters),cell(fmt(f.bok_forecast)));
      for(const m of ["ar1","me","sd_ar1","sd_me"]) {
        const td = cell(fmt(correction(f.target_period,m)?.corrected_forecast));
        if(m===model) td.className="chosen";
        tr.append(td);
      }
      tbody.append(tr);
    }
    draw();
  }

  function selectIssue(){
    forecasts=data.forecasts.filter(r=>String(r.release_id)===issue.value).sort((a,b)=>a.period_order-b.period_order);
    corrections=data.corrections.filter(r=>String(r.release_id)===issue.value);
    const release=data.releases.find(r=>String(r.release_id)===issue.value);
    const source=one<HTMLAnchorElement>("[data-source-link]")!;
    source.hidden=!release?.page_url;
    if(release?.page_url) source.href=release.page_url;
    const checked=["manual_verified","pdf_checked"].includes(release?.extraction_status);
    set("review",release?.extraction_status==="auto_validated" ? (ko?"자동 검증 완료":"Automatically validated") :
      checked ? (ko?"PDF 대조 완료":"PDF checked") : release?.extraction_status==="needs_review" ? (ko?"검토 대기":"Pending review") : (ko?"기존 연구 데이터":"Research archive"));
    const last=data.actuals.filter(r=>r.actual_latest!=null).at(-1)?.target_period;
    const issueName=issue.selectedOptions[0].text;
    set("latest-status",ko ? issueName+" 한국은행 경제전망 기준  ·  확정 실적 "+label(last)+"까지" : "BOK release "+issueName+"  ·  Actuals through "+label(last));
    target.replaceChildren();
    const eligible=forecasts.filter(r=>r.horizon_quarters>=0 && r.horizon_quarters<=3);
    for(const f of (eligible.length?eligible:forecasts)) target.append(option(f.target_period,label(f.target_period)));
    render();
  }
  issue.addEventListener("change",selectIssue);
  target.addEventListener("change",render);
  methods.forEach(b=>b.addEventListener("click",()=>{model=b.dataset.model!;render()}));
  ranges.forEach(b=>b.addEventListener("click",()=>{
    years=Number(b.dataset.years);
    ranges.forEach(other=>other.setAttribute("aria-pressed",String(other===b)));
    draw();
  }));
  selectIssue();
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
  const cpi = data.monthly_cpi?.at(-1);
  const lastRelease = [...data.releases].sort((a, b) => String(a.release_id).localeCompare(String(b.release_id))).at(-1);
  const cards = one<HTMLElement>("[data-status-cards]");
  if (cards) cards.innerHTML = [
    metric(ko ? "마지막 성공 빌드" : "Last successful build", new Date(data.generated_at).toLocaleDateString(lang === "ko" ? "ko-KR" : "en-US"), new Date(data.generated_at).toLocaleTimeString(lang === "ko" ? "ko-KR" : "en-US")),
    metric(ko ? "최신 전망" : "Latest outlook", releaseLabel(String(lastRelease?.release_id || "")), lastRelease?.extraction_status || "—", "accent"),
    cpi ? metric(ko ? "전국 소비자물가지수" : "National CPI", String(cpi.latest_value), releaseLabel(String(cpi.observation_month)) + " · KOSIS · " + cpi.base_year + "=100") : "",
    metric(ko ? "전망 빈티지" : "Forecast vintages", data.forecasts.length.toLocaleString(), `${data.releases.length} ${ko ? "회 발표" : "releases"}`),
    metric(ko ? "성과 관측치" : "Performance rows", data.performance.length.toLocaleString(), "h=0–3 · 4 methods"),
    metric(ko ? "다음 예정 월" : "Next expected month", data.status?.next_expected_release_month || "—", ko ? "정확한 발표일은 공식 일정 확인" : "confirm exact date on official calendar"),
    metric(ko ? "데이터 빌드 해시" : "Data build hash", data.build_hash, ko ? "두 호스트 동일성 확인값" : "cross-host identity value", "good"),
  ].join("");
  const tbody = one<HTMLTableSectionElement>("[data-release-table]");
  data.releases.sort((a, b) => String(b.release_id).localeCompare(String(a.release_id))).slice(0, 20).forEach((item) => { const tr = document.createElement("tr"); tr.append(cell(releaseLabel(String(item.release_id))), cell(item.extraction_status), cell(item.pdf_sha256 ? `${String(item.pdf_sha256).slice(0, 12)}…` : "legacy")); const linkCell = document.createElement("td"); if (item.page_url) { const link = document.createElement("a"); link.href = item.page_url; link.target = "_blank"; link.rel = "noreferrer"; link.textContent = ko ? "보기" : "Open"; linkCell.append(link); } else linkCell.textContent = "—"; tr.append(linkCell); tbody?.append(tr); });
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
