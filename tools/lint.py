#!/usr/bin/env python3
"""项目级别 lint 工具——检查目录结构、文件命名和文件结构规范。

用法:
    python tools/lint.py                  # 检查所有集
    python tools/lint.py --episode ep01   # 检查单集（支持部分匹配）
    python tools/lint.py --json           # JSON 输出
    python tools/lint.py --fix            # 报告可自动修复的问题（暂不实施）
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPISODES_ROOT = ROOT / "episodes"


# ─── 规则定义 ──────────────────────────────────────────────

PART_PATTERN = re.compile(r"^part-\d{2}-[a-z0-9-]+$")
EPISODE_PATTERN = re.compile(r"^ep\d{2}-[a-z0-9-]+$")
IMAGE_FILE_PATTERN = re.compile(r"^\d{3}\.png$")

REQUIRED_EPISODE_FILES = [
    "episode.config.json",
    "script.md",
    "media/audio/narration-zh.mp3",
    "media/audio/narration-zh.srt",
    "visuals/image-prompts.md",
    "visuals/image-prompts-batch.txt",
]

REQUIRED_EPISODE_DIRS = [
    "media/audio",
    "visuals",
    "visuals/images/story",
    "visuals/timeline",
]

CONFIG_REQUIRED_KEYS = [
    "schema_version",
    "episode_id",
    "title",
    "part",
    "expected_image_count",
    "paths",
]

CONFIG_REQUIRED_PATHS = [
    "audio",
    "subtitle",
    "image_prompts",
    "image_dir",
    "timeline",
    "subtitle_map",
    "render_dir",
]


# ─── 检查函数 ──────────────────────────────────────────────

def lint_project() -> list[dict]:
    """检查整个 episodes 目录结构。"""
    issues: list[dict] = []

    if not EPISODES_ROOT.exists():
        return [{"level": "error", "location": "episodes/", "message": "episodes 目录不存在"}]

    for part_dir in sorted(EPISODES_ROOT.iterdir()):
        if not part_dir.is_dir():
            issues.append({"level": "warn", "location": str(part_dir.relative_to(ROOT)), "message": "非目录文件不应出现在 episodes/ 下"})
            continue
        if part_dir.name.startswith(".") or part_dir.name == "__pycache__":
            continue
        if not PART_PATTERN.match(part_dir.name):
            issues.append({"level": "error", "location": str(part_dir.relative_to(ROOT)), "message": f"分区目录名不符合规范 '{PART_PATTERN.pattern}'，应为 part-NN-topic-name"})

        for ep_dir in sorted(part_dir.iterdir()):
            if not ep_dir.is_dir():
                issues.append({"level": "warn", "location": str(ep_dir.relative_to(ROOT)), "message": "非目录文件不应出现在分区下"})
                continue
            if ep_dir.name.startswith("."):
                continue
            issues.extend(lint_episode(ep_dir))

    return issues


def lint_episode(ep_dir: Path) -> list[dict]:
    """检查单集目录。"""
    issues: list[dict] = []
    rel = str(ep_dir.relative_to(ROOT))

    # ── 目录名规范 ──
    if not EPISODE_PATTERN.match(ep_dir.name):
        issues.append({"level": "error", "location": rel, "message": f"集目录名不符合规范 '{EPISODE_PATTERN.pattern}'，应为 epNN-slug"})

    # ── 子目录结构 ──
    for subdir in REQUIRED_EPISODE_DIRS:
        d = ep_dir / subdir
        if not d.is_dir():
            issues.append({"level": "error", "location": str(d.relative_to(ROOT)), "message": "缺少必需目录"})

    # ── 必需文件 ──
    for f in REQUIRED_EPISODE_FILES:
        fp = ep_dir / f
        if not fp.is_file():
            issues.append({"level": "error", "location": str(fp.relative_to(ROOT)), "message": "缺少必需文件"})

    # ── 禁止的冗余文件/目录 ──
    forbidden = {
        "audio": "音频请放在 media/audio/ 下",
        "subtitles": "字幕请放在 media/audio/ 下",
        "prompts": "提示词请放在 visuals/ 下",
    }
    for name, hint in forbidden.items():
        candidate = ep_dir / name
        if candidate.exists():
            issues.append({"level": "warn", "location": str(candidate.relative_to(ROOT)), "message": f"冗余目录 - {hint}"})

    # ── 配置文件 ──
    config_path = ep_dir / "episode.config.json"
    if config_path.exists():
        try:
            cfg = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            issues.append({"level": "error", "location": str(config_path.relative_to(ROOT)), "message": f"JSON 格式错误: {e}"})
            cfg = {}

        for key in CONFIG_REQUIRED_KEYS:
            if key not in cfg:
                issues.append({"level": "error", "location": str(config_path.relative_to(ROOT)), "message": f"config 缺少字段: {key}"})

        if "paths" in cfg:
            for pkey in CONFIG_REQUIRED_PATHS:
                if pkey not in cfg["paths"]:
                    issues.append({"level": "error", "location": str(config_path.relative_to(ROOT)), "message": f"config.paths 缺少: {pkey}"})

        # 核对 episode_id
        if "episode_id" in cfg and cfg["episode_id"] != ep_dir.name:
            issues.append({"level": "error", "location": str(config_path.relative_to(ROOT)), "message": f"episode_id '{cfg['episode_id']}' 与目录名 '{ep_dir.name}' 不一致"})

        # 核对 expected_image_count
        image_dir = ep_dir / "visuals" / "images" / "story"
        if image_dir.is_dir() and "expected_image_count" in cfg:
            pngs = sorted([f for f in image_dir.iterdir() if IMAGE_FILE_PATTERN.match(f.name)])
            expected = cfg["expected_image_count"]
            if len(pngs) != expected:
                issues.append({"level": "error", "location": str(image_dir.relative_to(ROOT)), "message": f"图片数量 {len(pngs)} 与 config 声明的 {expected} 不一致"})

    # ── 图片命名 ──
    image_dir = ep_dir / "visuals" / "images" / "story"
    if image_dir.is_dir():
        pngs = [f for f in image_dir.iterdir() if f.suffix.lower() == ".png"]
        for f in pngs:
            if not IMAGE_FILE_PATTERN.match(f.name):
                issues.append({"level": "error", "location": str(f.relative_to(ROOT)), "message": f"图片命名不规范，应为 001.png/002.png/..."})
        # 检查是否从 001 连续
        valid = sorted([f for f in pngs if IMAGE_FILE_PATTERN.match(f.name)])
        if valid:
            expected = [f"{i:03d}.png" for i in range(1, len(valid) + 1)]
            actual = [f.name for f in valid]
            if actual != expected:
                issues.append({"level": "error", "location": str(image_dir.relative_to(ROOT)), "message": f"图片序号不连续: 期望从 001 连续到 {expected[-1]}，实际 {actual[:5]}..."})

    # ── image-prompts.md 结构 ──
    prompts_path = ep_dir / "visuals" / "image-prompts.md"
    if prompts_path.is_file():
        content = prompts_path.read_text(encoding="utf-8")
        if "## 切图节奏总览" not in content:
            issues.append({"level": "error", "location": str(prompts_path.relative_to(ROOT)), "message": "缺少 '## 切图节奏总览' 章节"})
        if "## 逐张提示词" not in content:
            issues.append({"level": "error", "location": str(prompts_path.relative_to(ROOT)), "message": "缺少 '## 逐张提示词' 章节"})
        # 检查是否有待补充的提示词
        if "待补充" in content:
            issues.append({"level": "warn", "location": str(prompts_path.relative_to(ROOT)), "message": "存在待补充的提示词"})

    # ── 无用的旧文件 ──
    legacy_files = ["audio/", "prompts/", "subtitles/"]
    for lf in legacy_files:
        lfp = ep_dir / lf
        if lfp.exists():
            issues.append({"level": "warn", "location": str(lfp.relative_to(ROOT)), "message": "存在旧目录结构，新流程已统一使用 media/ 和 visuals/"})

    return issues


# ─── 输出格式化 ────────────────────────────────────────────

def format_issues(issues: list[dict], json_output: bool = False) -> str:
    if json_output:
        return json.dumps(issues, ensure_ascii=False, indent=2)

    if not issues:
        return "[OK] All checks passed, no issues found."

    errors = [i for i in issues if i["level"] == "error"]
    warns = [i for i in issues if i["level"] == "warn"]

    lines = []
    lines.append(f"\n  Check complete: {len(errors)} error(s), {len(warns)} warning(s)\n")
    lines.append("=" * 72)

    for i in issues:
        prefix = "[ERR]" if i["level"] == "error" else "[WARN]"
        lines.append(f"  {prefix} {i['location']}")
        lines.append(f"         {i['message']}")
        lines.append("")

    lines.append("=" * 72)
    lines.append(f"Total: {len(errors)} error(s), {len(warns)} warning(s)")

    return "\n".join(lines)


# ─── 入口 ──────────────────────────────────────────────────

def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Project lint tool")
    parser.add_argument("--episode", help="检查指定集（支持部分匹配如 ep01 / why-money）")
    parser.add_argument("--json", action="store_true", help="以 JSON 格式输出")
    parser.add_argument("--errors-only", action="store_true", help="only show errors")
    parser.add_argument("--output", help="write JSON results to file (UTF-8)")
    args = parser.parse_args()

    if args.episode:
        # 单集检查
        query = args.episode.lower()
        found = None
        for part_dir in sorted(EPISODES_ROOT.iterdir()):
            if not part_dir.is_dir():
                continue
            for ep_dir in sorted(part_dir.iterdir()):
                if not ep_dir.is_dir():
                    continue
                if query in ep_dir.name.lower():
                    found = ep_dir
                    break
            if found:
                break

        if not found:
            print(f"找不到匹配 '{args.episode}' 的集目录")
            return 1

        issues = lint_episode(found)
    else:
        issues = lint_project()

    if args.errors_only:
        issues = [i for i in issues if i["level"] == "error"]

    print(format_issues(issues, json_output=args.json))
    if hasattr(args, "output") and args.output:
        Path(args.output).write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")
    return 1 if any(i["level"] == "error" for i in issues) else 0


if __name__ == "__main__":
    sys.exit(main())
