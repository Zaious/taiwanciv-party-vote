// CI：確認目錄下每個 .json 都能解析（網站資料壞掉時擋下佈署）。用法：node scripts/ci_check_json.mjs web/data
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const root = process.argv[2] || "web/data";
let ok = 0, bad = 0;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p);
    else if (name.endsWith(".json")) {
      try {
        JSON.parse(readFileSync(p, "utf8"));
        ok++;
      } catch (err) {
        bad++;
        console.error(`壞掉的 JSON：${p}：${err.message}`);
      }
    }
  }
};
walk(root);
console.log(`${ok} 個 JSON 可解析，${bad} 個失敗`);
process.exit(bad ? 1 : 0);
