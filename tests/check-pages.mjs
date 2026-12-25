import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { actualByPeriod, comparisonSeries } from "../src/scripts/comparison.ts";

const base = "/" + process.env.GITHUB_REPOSITORY.split("/")[1] + "/";
const html = path => readFileSync(join("dist", path, "index.html"), "utf8");
const { build_hash, actuals, corrections, forecasts } = JSON.parse(readFileSync("dist/data/site.json", "utf8"));
const realized = actualByPeriod(actuals);
assert.equal(actualByPeriod([{target_period:"2001H1",actual_latest:0}]).get("2001H1"),0);
assert.equal(actualByPeriod([{target_period:"2001H1",actual_latest:null}]).size,0);
for (const id of new Set(forecasts.map(r=>r.release_id))) {
  const report = forecasts.filter(r=>r.release_id===id);
  const models = corrections.filter(r=>r.release_id===id);
  for (const method of ["ar1","me","sd_ar1","sd_me"]) {
    const series = comparisonSeries(actuals, report, models, new Map(), method, 0);
    const targets = series.filter(p=>p.bok!=null);
    assert.deepEqual(targets.map(p=>p.period),report.map(f=>f.target_period));
    for (const p of targets) {
      assert.equal(p.actual,realized.get(p.period) ?? null);
      assert.equal(p.corrected,models.find(r=>r.target_period===p.period && r.method===method)?.corrected_forecast ?? null);
    }
  }
}
// Keep the regression example independent of subsequent official CPI revisions.
const demo = comparisonSeries([{target_period:"2022H2",actual_latest:5.5}],
  [{target_period:"2022H2",bok_forecast:4.6},{target_period:"2023H1",bok_forecast:3.3}],
  [{target_period:"2022H2",method:"ar1",corrected_forecast:5.3}],
  new Map([["2022H2",2.7]]),"ar1",5);
assert.deepEqual(demo.find(p=>p.period==="2022H2"),
  {period:"2022H2",actual:5.5,bok:4.6,corrected:5.3,prior:2.7});
assert.deepEqual(demo.at(-1),{period:"2023H1",actual:null,bok:3.3,corrected:null,prior:null});
assert.ok(html("").includes(`url=${base}ko/`), "Incorrect root redirect");
for (const lang of ["ko", "en"]) {
  for (const view of ["", "forecasts", "performance", "method", "data"]) {
    const page = html(join(lang, view));
    if (view !== "method") {
      assert.ok(page.includes(`data-base="${base}"`));
      assert.ok(page.includes(`data-version="${build_hash}"`));
    }
    for (const [, url] of page.matchAll(/(?:src|href)="(\/[^"]*)"/g)) {
      assert.ok(url.startsWith(base), url);
      assert.ok(existsSync(join("dist", url.slice(base.length).split(/[?#]/)[0])), url);
    }
  }
}
for (const file of ["data/latest.json", "data/site.json", "data/forecasts.csv", "data/performance.csv", "downloads/bokForecast.xlsx"]) {
  assert.ok(readFileSync(join("dist", file)).length, file);
}
