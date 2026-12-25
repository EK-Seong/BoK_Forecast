import { defineConfig } from "astro/config";
import { readFileSync } from "node:fs";

process.env.PUBLIC_DATA_VERSION = JSON.parse(readFileSync("public/data/latest.json", "utf8")).build_hash;

const repository = process.env.GITHUB_REPOSITORY?.split("/")[1];
const onGitHubPages = process.env.GITHUB_PAGES === "true" && repository;

export default defineConfig({
  output: "static",
  site: onGitHubPages ? `https://${process.env.GITHUB_REPOSITORY.split("/")[0].toLowerCase()}.github.io` : process.env.SITE_URL,
  base: onGitHubPages ? `/${repository}/` : "/",
  trailingSlash: "always",
  build: { assets: "assets" },
});
