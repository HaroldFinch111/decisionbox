import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import {
  parseColor,
  contrastRatio,
} from "../.agents/skills/apple-design/scripts/contrast.mjs";
const css = readFileSync(
  new URL("../frontend/src/style.css", import.meta.url),
  "utf8",
);
if (css.includes("prefers-color-scheme"))
  throw new Error("Appearance must follow the saved manual choice.");
const roots = [
  ...css.matchAll(/:root(?:\[data-appearance=['"]dark['"]\])?\s*\{([^}]+)\}/g),
].map((match) =>
  Object.fromEntries(
    [...match[1].matchAll(/(--[\w-]+)\s*:\s*(#[\da-fA-F]{6})/g)].map((m) => [
      m[1],
      m[2],
    ]),
  ),
);
if (roots.length !== 4)
  throw new Error(
    "Expected light, dark, and both high-contrast token overrides.",
  );
const variants = [
  roots[0],
  { ...roots[0], ...roots[1] },
  { ...roots[0], ...roots[2] },
  { ...roots[0], ...roots[1], ...roots[3] },
];
const report = [];
for (const [index, vars] of variants.entries())
  for (const fg of ["--label", "--label-2", "--label-3"])
    for (const bg of ["--bg", "--bg-grouped", "--fill", "--hover"]) {
      const ratio = contrastRatio(parseColor(vars[fg]), parseColor(vars[bg]));
      if (ratio < 4.5)
        throw new Error(`${index} ${fg}/${bg} failed at ${ratio}`);
      report.push({
        theme: ["light", "dark", "light-high-contrast", "dark-high-contrast"][
          index
        ],
        fg,
        bg,
        ratio: Number(ratio.toFixed(2)),
      });
    }
// Exercise the skill's own CLI as well as its exported calculation across all custom text tokens.
for (const [fg, bg] of [
  [variants[0]["--label-3"], variants[0]["--hover"]],
  [variants[1]["--label-3"], variants[1]["--hover"]],
]) {
  const result = spawnSync(
    process.execPath,
    [
      ".agents/skills/apple-design/scripts/contrast.mjs",
      "--fg",
      fg,
      "--bg",
      bg,
    ],
    { encoding: "utf8" },
  );
  process.stdout.write(result.stdout);
  if (result.status !== 0) process.exit(result.status || 1);
}
mkdirSync(new URL("../artifacts/", import.meta.url), { recursive: true });
writeFileSync(
  new URL("../artifacts/contrast-v3.json", import.meta.url),
  JSON.stringify(report, null, 2),
);
console.log(
  `Passed ${report.length} text/background pairs. Minimum ${Math.min(...report.map((r) => r.ratio))}:1.`,
);
