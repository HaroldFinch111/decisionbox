"""离线生成参考工程清单、源码定位和经过筛选的本地复用材料。"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "reference" / "fpga-tutor-web-v2"
OUTPUT = ROOT / "analysis"
KIT = ROOT / "reuse-kit" / "upstream"
UPSTREAM = "https://github.com/SRTP-FPGA-AGENT/fpga-tutor-web-v2"

FRONTEND_FILES = [
    "src/shared/api/http.ts",
    "src/shared/api/useAsync.ts",
    "src/shared/api/__tests__/http.spec.ts",
    "src/shared/api/__tests__/uploadForm.spec.ts",
    "src/shared/files/fileKinds.ts",
    "src/shared/files/__tests__/fileKinds.spec.ts",
    "src/shared/url.ts",
    "src/shared/__tests__/url.spec.ts",
    "src/shared/format/time.ts",
    "src/shared/format/__tests__/time.spec.ts",
    "src/shared/ui/ConfirmDialog.vue",
    "src/shared/ui/EmptyState.vue",
    "src/shared/ui/LoadState.vue",
    "src/shared/ui/PrimaryButton.vue",
    "src/shared/ui/SectionCard.vue",
    "src/shared/ui/StatusBadge.vue",
    "src/shared/ui/StatusBar.vue",
    "src/shared/ui/FileCard.vue",
    "src/shared/ui/FileDropOverlay.vue",
    "src/shared/ui/PdfViewer.vue",
    "src/shared/ui/usePopover.ts",
    "src/shared/styles/theme.css",
    "src/shared/styles/components.css",
    "scripts/prepare-pdfjs.mjs",
]
COPY_FILES = ["LICENSE"] + ["frontend/" + path for path in FRONTEND_FILES]


def git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", "-c", f"safe.directory={SOURCE.as_posix()}", "-C", str(SOURCE), *arguments],
        capture_output=True,
        check=True,
        encoding="utf-8",
    )
    return result.stdout.strip()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def evidence(relative: str, marker: str, commit: str) -> dict:
    path = SOURCE / relative
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    matches = [i for i, value in enumerate(lines, 1) if marker in value]
    if not matches:
        raise ValueError(f"源码标记不存在 {relative} / {marker}")
    return {
        "path": relative,
        "marker": marker,
        "line": matches[0],
        "permalink": f"{UPSTREAM}/blob/{commit}/{relative}#L{matches[0]}",
        "sha256": digest(path),
    }


def imports(relative: str) -> list[str]:
    text = (SOURCE / relative).read_text(encoding="utf-8-sig")
    if relative.endswith(".py"):
        tree = ast.parse(text)
        values = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                values.extend(item.name for item in node.names)
            elif isinstance(node, ast.ImportFrom):
                values.append("." * node.level + (node.module or ""))
        return sorted(set(values))
    return sorted(set(re.findall(r"\bfrom\s+['\"]([^'\"]+)['\"]", text)))


def extract() -> None:
    # 先检查完整清单，避免重跑时覆盖用户已改过的材料。
    for relative in COPY_FILES:
        destination = KIT / relative
        if destination.exists() and digest(destination) != digest(SOURCE / relative):
            raise ValueError(f"目标已有修改，保留现有文件并停止提取 {destination}")
    for relative in COPY_FILES:
        destination = KIT / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists():
            shutil.copyfile(SOURCE / relative, destination)


def kit_report(commit: str) -> dict:
    files = []
    missing_imports = []
    packages = set()
    for relative in COPY_FILES:
        source = SOURCE / relative
        target = KIT / relative
        files.append({
            "path": relative,
            "sha256": digest(source),
            "present": target.exists(),
            "unchanged": target.exists() and digest(target) == digest(source),
        })
        if source.suffix not in {".ts", ".vue", ".mjs"}:
            continue
        for specifier in imports(relative):
            if not specifier.startswith("."):
                if not specifier.startswith("node:"):
                    package = specifier.split("/")
                    packages.add("/".join(package[:2]) if specifier.startswith("@") else package[0])
                continue
            base = target.parent / specifier.split("?", 1)[0]
            candidates = [base] + [Path(str(base) + suffix) for suffix in (".ts", ".vue", ".js", ".mjs")]
            candidates += [base / "index.ts"]
            if not any(path.is_file() for path in candidates):
                missing_imports.append({"path": relative, "import": specifier})
    return {
        "upstream": UPSTREAM,
        "commit": commit,
        "license": "LicenseRef-MITNC-1.0",
        "copyright": "Copyright (c) 2026 YaomoHuanyue",
        "description": "按原路径逐字节复制的前端模块与上游测试，尚未接入决策箱应用。",
        "file_count": len(files),
        "files": files,
        "external_packages": sorted(packages),
        "missing_relative_imports": missing_imports,
        "limitations": [
            "导入检查采用静态语法匹配，不替代 TypeScript 编译或 Vue 构建。",
            "未复制的第三方依赖须独立安装并遵守其各自许可证。",
            "PDF 字体、CMap 与 wasm 资源由 prepare-pdfjs.mjs 在安装依赖后准备。",
            "保留的上游 Vitest 测试本轮未执行，离线冒烟测试另列。",
        ],
    }


def write_source_index(modules: list[dict], commit: str) -> None:
    lines = [
        "# 源码复用索引",
        "",
        f"参考版本 `{commit}`。本文件由 `scripts/inspect_reference.py` 从迁移清单和实际源码生成。",
        "",
        "优先级、目标模块和改造方式均为本轮建议。测试路径表示上游已有测试，本轮执行情况见拆解报告。",
        "",
    ]
    for number, item in enumerate(modules, 1):
        lines += [
            f"## {number}. {item['name']}",
            "",
            f"**{item['priority']} · {item['action']}**",
            "",
            f"用于{item['target']}。{item['adaptation']}",
            "",
            "| 源文件 | 定位标记 |",
            "| --- | --- |",
        ]
        for entry in item["evidence"]:
            lines.append(f"| [{entry['path']} 第 {entry['line']} 行]({entry['permalink']}) | `{entry['marker']}` |")
        if item.get("tests"):
            lines += ["", "可配套迁移的上游测试如下。", ""]
            for path in item["tests"]:
                lines.append(f"- [{path}]({UPSTREAM}/blob/{commit}/{path})")
        lines.append("")
    destination = ROOT / "docs" / "源码复用索引.md"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", action="store_true", help="提取本地前端复用材料，拒绝覆盖已有修改")
    args = parser.parse_args()
    commit = git("rev-parse", "HEAD")
    tracked = [line for line in git("ls-files").splitlines() if (SOURCE / line).is_file()]
    config = json.loads((OUTPUT / "reuse-map.json").read_text(encoding="utf-8-sig"))
    modules = []
    for item in config["modules"]:
        item = dict(item)
        item["evidence"] = [evidence(entry["path"], entry["marker"], commit) for entry in item["evidence"]]
        item["direct_imports"] = {entry["path"]: imports(entry["path"]) for entry in item["evidence"]}
        for test in item.get("tests", []):
            if not (SOURCE / test).is_file():
                raise ValueError(f"测试路径不存在 {test}")
        modules.append(item)
    python_errors = []
    python_count = 0
    for relative in tracked:
        if relative.endswith(".py"):
            python_count += 1
            try:
                ast.parse((SOURCE / relative).read_text(encoding="utf-8-sig"), filename=relative)
            except SyntaxError as exc:
                python_errors.append({"path": relative, "line": exc.lineno, "message": exc.msg})
    inventory = {
        "upstream": UPSTREAM,
        "commit": commit,
        "commit_date": git("show", "-s", "--format=%aI", "HEAD"),
        "tracked_files": len(tracked),
        "top_level_counts": dict(sorted(Counter(path.split("/")[0] for path in tracked).items())),
        "frontend_vue_files": sum(path.startswith("frontend/src/") and path.endswith(".vue") for path in tracked),
        "frontend_test_files": sum(path.startswith("frontend/") and path.endswith(".spec.ts") for path in tracked),
        "backend_test_files": sum(path.startswith("backend/tests/") and path.endswith(".py") and Path(path).name.startswith("test_") for path in tracked),
        "backend_migrations": sum(path.startswith("backend/alembic/versions/") and path.endswith(".py") for path in tracked),
        "python_files_parsed": python_count,
        "python_syntax_errors": python_errors,
        "tracked_worktree_clean": git("diff", "HEAD", "--name-only") == "",
        "new_files_in_snapshot": git("ls-files", "--others", "--exclude-standard").splitlines(),
        "actions": {"remote_reads": ["git clone --depth 1"], "remote_writes": [], "upstream_runtime_started": False, "model_requests": 0},
        "scope": "全量文件清单与 Python 语法扫描，重点模块静态审阅。没有逐行审阅全仓，也没有执行上游后端、浏览器或模型测试。",
        "modules": modules,
    }
    if args.extract:
        extract()
    report = kit_report(commit)
    save(OUTPUT / "reference-inventory.json", inventory)
    save(ROOT / "reuse-kit" / "manifest.json", report)
    write_source_index(modules, commit)
    print(json.dumps({
        "commit": commit,
        "tracked_files": len(tracked),
        "reviewed_modules": len(modules),
        "python_files_parsed": python_count,
        "python_syntax_errors": len(python_errors),
        "snapshot_clean": inventory["tracked_worktree_clean"] and not inventory["new_files_in_snapshot"],
        "kit_files": len(report["files"]),
        "kit_copies_match": all(item["unchanged"] for item in report["files"]),
        "kit_missing_relative_imports": report["missing_relative_imports"],
    }, ensure_ascii=False, indent=2))
    if python_errors or report["missing_relative_imports"] or not all(item["unchanged"] for item in report["files"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
