import Plotly from "plotly.js-basic-dist-min";
import { actualByPeriod, comparisonSeries } from "./comparison";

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
  const priorToggle = one<HTMLInputElement>("[data-prior-toggle]")!;
  const label = (p: string) => ko ? p.slice(0,4)+"년 "+(p.endsWith("1") ? "상반기" : "하반기") : p.slice(0,4)+" "+p.slice(4);
  const set = (key: string, str: string) => { one<HTMLElement>("[data-"+key+"]")!.textContent = str; };
  const percent = (v: number | null | undefined) => v == null ? "—" : fmt(v)+"%";
  const unit = ko ? "%p" : " pp";
  const signed = (v: number) => {
    const n = Math.round(v * 10) / 10;
    return (n > 0 ? "+" : n < 0 ? "−" : "") + fmt(Math.abs(n)) + unit;
  };
  const ids = unique(data.forecasts,"release_id").sort().reverse();
  const actuals = actualByPeriod(data.actuals);
  let model = "ar1", years = 0;
  let forecasts: Row[] = [], corrections: Row[] = [];
  let previous = new Map<string, number>(), priorId = "";
  const correction = (p: string, m = model) => corrections.find(r=>r.target_period===p && r.method===m);
  addSelect("[data-issue]",ids, id=>ko ? id.slice(0,4)+"년 "+Number(id.slice(4))+"월" : releaseLabel(id));
  const query = new URLSearchParams(location.search);
  if (ids.includes(query.get("release") || "")) issue.value = query.get("release")!;
  const showPrior = () => priorToggle.checked && !priorToggle.disabled;

  function draw() {
    const points = comparisonSeries(data.actuals, forecasts, corrections, previous, model, years);
    const cut = points.findIndex(p => p.bok != null);
    const x = points.map((_,i)=>i);
    const focus = years === 0;
    const mobile = chart.clientWidth < 480;
    const labels = points.map(r=>label(r.period));
    const priorName = (ko ? "직전 한은 " : "Prior BOK ") + releaseLabel(priorId);
    const actualName = ko ? "실적" : "Actual";
    const bokName = ko ? "한국은행" : "BOK";
    const traces = [];
    const line = (name:string, key:"actual"|"bok"|"corrected"|"prior", color:string, dash:string, symbol:string, size:number) => {
      const values = points.map(p=>p[key]);
      // Join the last actual visually, without inventing a forecast in its tooltip.
      if (cut>0 && (key==="bok" || key==="corrected") && values[cut]!=null) {
        shapes.push({type:"line",x0:cut-1,y0:points[cut-1].actual,x1:cut,y1:values[cut],
          line:{color,dash,width:2.5},layer:"below"});
      }
      return {
        x, y:values, name, mode:"lines+markers", connectgaps:false,
        customdata: labels, hovertemplate: name+"  <b>"+(key==="actual"?"%{y:.2f}":"%{y:.1f}")+"%</b><extra></extra>",
        line:{color,dash,width:key==="prior"?1.8:key==="actual"?2.8:2.5},
        marker:{symbol,size:x.map(i=>i<cut ? (key==="actual" ? 5 : 0) : size),
          color, line:{color:"#fff",width:key==="prior"?0:1.2}},
      };
    };
    const tickStep = Math.max(1,Math.ceil(cut/(mobile?2:5)));
    const show = x.filter(i=>focus || i===cut || i===x.length-1 || (i<cut-1 && i%tickStep===0));
    const vals = points.flatMap(p=>[p.actual,p.bok,p.corrected,showPrior()?p.prior:null])
      .filter((v):v is number=>v!=null);
    const lo = Math.min(...vals), hi = Math.max(...vals);
    const pad = Math.max((hi-lo)*.18, .15);
    const selected = points.findIndex(p=>p.period===target.value);
    const shapes:Row[] = [
      {type:"rect",xref:"x",yref:"paper",x0:cut-.5,x1:points.length,y0:0,y1:1,fillcolor:"#f1f5ff",line:{width:0},layer:"below"},
      {type:"line",xref:"x",yref:"paper",x0:cut-.5,x1:cut-.5,y0:0,y1:1,line:{color:"#9bb2d7",dash:"dot",width:1}},
    ];
    if (selected>=cut) shapes.push({type:"rect",xref:"x",yref:"paper",x0:selected-.45,x1:selected+.45,y0:0,y1:1,fillcolor:"#dfeaff",line:{width:0},layer:"below"});
    if (showPrior()) traces.push(line(priorName,"prior","#74728d","dot","triangle-up",9));
    traces.push(line(actualName,"actual","#203551","solid","square",12));
    traces.push(line(bokName,"bok","#c35c12","dash","diamond",12));
    traces.push(line(names[model],"corrected","#174ed3","solid","circle",8));
    const annotations:Row[] = [];
    for(const i of x) {
      const p=points[i];
      if (p.bok==null || p.corrected==null) continue;
      const delta=p.corrected-p.bok;
      if (delta!==0 && focus) shapes.push({type:"line",x0:i,x1:i,y0:p.bok,y1:p.corrected,
        line:{color:"#849ecf",width:2},layer:"below"});
      if(focus) annotations.push({
        x:i, y:1.01, yref:"paper", yanchor:"bottom", showarrow:false,
        text:"<b>"+signed(delta)+"</b>", font:{size:mobile?12:13,color:delta===0?"#4b617d":"#1349c9"},
      });
    }
    if(focus && cut>0 && !mobile) annotations.push({x:cut-.55,xanchor:"right",y:1.01,yref:"paper",yanchor:"bottom",
      showarrow:false,text:ko?"모형 보정폭":"Adjustment",font:{size:13,color:"#536782"}});
    const compact = mobile && points.length>4;
    const ticks = points.map(p=>p.period.slice(2,4)+(compact?"<br>":" ")+p.period.slice(4));
    const layout = {
      ...plotLayout(""),showlegend:false,hovermode:"x unified",hoverdistance:30,
      margin:{l:39,r:12,t:focus?32:12,b:compact?46:34},
      xaxis:{tickmode:"array",tickvals:show,ticktext:show.map(i=>ticks[i]),range:[-.48,points.length-.52],tickangle:0,
        showgrid:false,zeroline:false,tickfont:{size:mobile?12:13},fixedrange:false,showspikes:false},
      yaxis:{gridcolor:"#d6e0f0",tickformat:".1f",zerolinecolor:"#bac7d7",nticks:6,fixedrange:true,
        range:[lo-pad,hi+pad]},
      shapes,annotations,
    };
    Plotly.react(chart,traces,layout,{...plotConfig,displayModeBar:false,scrollZoom:false});
  }

  function render() {
    const focus = forecasts.find(r=>r.target_period===target.value) ?? forecasts[0];
    const estimate = correction(focus.target_period);
    const diff = estimate?.adjustment;
    const value = actuals.get(focus.target_period);
    const prior = previous.get(focus.target_period);
    const pending = ko?"미발표":"Not released";
    set("focus",percent(estimate?.corrected_forecast));
    set("method-name",names[model]);
    set("diff",diff == null ? (ko?"보정치 없음":"Not available") : signed(diff));
    set("original",percent(focus.bok_forecast));
    set("revision-label",ko?"한은 직전 발표 대비":"BOK vs prior release");
    set("revision",prior == null ? "—" : signed(focus.bok_forecast-prior));
    set("realized",value == null ? pending : fmt(value,2)+"%");
    one<HTMLElement>("[data-errors]")!.hidden = value == null || estimate?.corrected_forecast == null;
    if(value!=null && estimate?.corrected_forecast!=null){
      set("error-label",ko?"절대오차 · 한은 / "+names[model]:"Abs. error · BOK / "+names[model]);
      set("error-pair",fmt(Math.abs(value-focus.bok_forecast),2)+" / "+fmt(Math.abs(value-estimate.corrected_forecast),2)+unit);
    }
    set("series",names[model]);
    const n = forecasts.filter(f=>actuals.has(f.target_period)).length;
    set("realized-count",ko ? "실적 발표 "+n+" / "+forecasts.length+"개 반기" : "Actuals: "+n+" of "+forecasts.length+" periods");
    set("adjust-col",names[model]+(ko?" 보정폭":" Δ"));
    methods.forEach(b=>b.setAttribute("aria-pressed",String(b.dataset.model===model)));
    all<HTMLElement>("[data-col]").forEach(th=>th.classList.toggle("chosen",th.dataset.col===model));
    tbody.replaceChildren();
    for (const f of forecasts) {
      const tr = document.createElement("tr");
      const period = f.target_period;
      const actual = actuals.get(period);
      const d = correction(period)?.adjustment;
      const first = cell(label(period));
      const horizon = document.createElement("small");
      horizon.textContent="h="+f.horizon_quarters;
      first.append(horizon);
      const result = cell(actual==null?pending:fmt(actual,2));
      result.className = actual==null ? "pending-col" : "actual-col";
      const change = cell(d==null?"—":signed(d));
      change.className=d==null||d===0?"flat-change":"model-change";
      tr.append(first,result,cell(fmt(f.bok_forecast)),change);
      for(const m of ["ar1","me","sd_ar1","sd_me"]) {
        const td = cell(fmt(correction(period,m)?.corrected_forecast));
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
    priorId=ids[ids.indexOf(issue.value)+1]??"";
    previous=new Map(data.forecasts.filter(r=>String(r.release_id)===priorId).map(r=>[r.target_period,r.bok_forecast]));
    priorToggle.disabled=!forecasts.some(f=>previous.has(f.target_period));
    one<HTMLElement>("[data-prior-key]")!.hidden=priorToggle.disabled;
    set("prior-label",(ko?"직전 한은 전망 · ":"Prior BOK · ")+releaseLabel(priorId));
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
    for(const f of forecasts) target.append(option(f.target_period,label(f.target_period)));
    const changed=forecasts.find(f=>Math.abs(correction(f.target_period)?.adjustment ?? 0)>0);
    const withActual=forecasts.find(f=>actuals.has(f.target_period) && correction(f.target_period)?.corrected_forecast!=null);
    const realizedChange=forecasts.find(f=>actuals.has(f.target_period) && Math.abs(correction(f.target_period)?.adjustment ?? 0)>0);
    const defaultFocus=realizedChange ?? withActual ?? changed ?? forecasts[0];
    target.value=defaultFocus.target_period;
    render();
  }
  issue.addEventListener("change",()=>{
    selectIssue();
    const url=new URL(location.href);
    url.searchParams.set("release",issue.value);
    history.replaceState(null,"",url);
  });
  priorToggle.addEventListener("change",draw);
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
  const actuals = actualByPeriod(data.actuals);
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
    if (tbody) { tbody.replaceChildren(); rows.slice(-200).reverse().forEach((item) => { const tr = document.createElement("tr"); [releaseLabel(String(item.release_id)), item.target_period, `h=${item.horizon_quarters}`, names[item.method], fmt(item.bok_forecast), fmt(item.corrected_forecast), fmt(actuals.get(item.target_period)), item.adjustment == null ? "—" : `${item.adjustment > 0 ? "+" : ""}${fmt(item.adjustment)}`, item.training_observations].forEach((v) => tr.append(cell(v))); tbody.append(tr); }); }
    const chart = one<HTMLElement>('[data-chart="forecasts"]');
    if (!chart) return;
    const methods = method === "all" ? ["ar1", "me", "sd_ar1", "sd_me"] : method === "bok" ? [] : [method];
    const keys = [...new Set(rows.map((r) => `${r.target_period} · ${releaseLabel(String(r.release_id))}`))];
    const bokByKey = new Map(rows.map((r) => [`${r.target_period} · ${releaseLabel(String(r.release_id))}`, r.bok_forecast]));
    const traces: any[] = [{ x: keys, y: keys.map((key) => bokByKey.get(key)), name: "BOK", mode: "markers", marker: { color: colors.bok, size: 7, symbol: "circle-open" } }];
    methods.forEach((m) => { const byKey = new Map(rows.filter((r) => r.method === m).map((r) => [`${r.target_period} · ${releaseLabel(String(r.release_id))}`, r.corrected_forecast])); traces.push({ x: keys, y: keys.map((key) => byKey.get(key) ?? null), name: names[m], mode: "lines+markers", line: { color: colors[m as keyof typeof colors], width: m === "ar1" ? 3 : 2 }, marker: { size: 7 } }); });
    if (release !== "all") {
      const outcomes = new Map(rows.map(r=>[r.target_period+" · "+releaseLabel(String(r.release_id)),actuals.get(r.target_period)??null]));
      if ([...outcomes.values()].some(v=>v!=null)) traces.push({
        x:keys, y:keys.map(k=>outcomes.get(k)), name:ko?"실적":"Actual",
        mode:"lines+markers", marker:{color:"#203551",size:10,symbol:"square-open",line:{width:2}},
        line:{color:"#203551",width:2}, connectgaps:false
      });
    }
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
