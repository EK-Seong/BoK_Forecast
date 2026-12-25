import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";

const base = "/" + process.env.GITHUB_REPOSITORY.split("/")[1] + "/";
const html = path => readFileSync(join("dist", path, "index.html"), "utf8");
const { build_hash } = JSON.parse(readFileSync("dist/data/site.json", "utf8"));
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
