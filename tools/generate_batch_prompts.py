#!/usr/bin/env python3
"""
批量生成增强版 image-prompts-batch.txt
从每个 episode 的 visuals/image-prompts.md 提取数据，
去掉全局 C4D 提示词，添加编号、字幕信息、画面意图。
输出到 prompts/image-prompts-batch.txt
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "episodes"

# === 排除 ep01（已有参考 batch 文件） ===
EXCLUDE = {"ep01-why-money-has-value"}


def get_episode_dirs() -> list[Path]:
    """扫描所有 episode 目录（每个都有 prompts/ 目录）"""
    dirs = []
    for prompts_dir in ROOT.rglob("prompts"):
        ep_dir = prompts_dir.parent
        if ep_dir.name not in EXCLUDE:
            dirs.append(ep_dir)
    return sorted(dirs, key=lambda d: d.name)


def parse_timing_table(md_text: str) -> dict[str, str]:
    """从 切图节奏总览 表格提取 图号→时间段"""
    timing = {}
    for m in re.finditer(
        r"^\|\s*(\d+)\s*\|\s*([\d:.]+-[\d:.]+)\s*\|",
        md_text,
        re.MULTILINE,
    ):
        timing[m.group(1).zfill(2)] = m.group(2)
    return timing


def strip_global_c4d_style(md_text: str) -> str:
    """
    去掉全局 C4D 风格那一行。
    以 '横屏16:9，C4D 渲染 3D 软萌盲盒手办' 开头，
    以 '底部大面积留白留给后期字幕。' 结尾。
    出现在 '## 逐张提示词' 或 '## 统一生成要求' 下方。
    """
    return re.sub(
        r"横屏16:9，C4D 渲染 3D 软萌盲盒手办[^#]*?底部大面积留白留给后期字幕。\n*",
        "",
        md_text,
    )


def parse_image_entries(md_text: str) -> list[dict]:
    """逐行解析图片条目（state machine）"""
    entries = []
    lines = md_text.split("\n")
    current = None
    prompt_lines = []
    in_prompt = False

    for line in lines:
        stripped = line.strip()

        # 检测标题行: ### NN｜title 或 ## NN｜title
        hm = re.match(r"^#{2,4}\s+(\d+)\s*[｜|]\s*(.*?)$", line)
        if hm:
            # 保存之前的条目
            if current and current.get("subtitle"):
                if prompt_lines:
                    current["prompt"] = "\n".join(prompt_lines).strip()
                entries.append(current)
            current = {
                "num": hm.group(1).zfill(2),
                "title": hm.group(2).strip(),
                "subtitle": "",
                "intent": "",
                "prompt": "",
            }
            prompt_lines = []
            in_prompt = False
            continue

        if current is None:
            continue

        # 对应字幕
        sm = re.match(r"对应字幕[：:]\s*(.*?)$", line)
        if sm:
            current["subtitle"] = sm.group(1).strip()
            in_prompt = False
            continue

        # 画面意图
        im = re.match(r"画面意图[：:]\s*(.*?)$", line)
        if im:
            current["intent"] = im.group(1).strip()
            in_prompt = False
            continue

        # 提示词开始: 【 开头
        lstrip = stripped.lstrip("（")
        if lstrip.startswith("【"):
            in_prompt = True
            prompt_lines.append(lstrip)
            continue

        if in_prompt:
            # 检查是否遇到下一个标题
            if re.match(r"^#{2,4}\s+\d+\s*[｜|]", line):
                if current.get("subtitle"):
                    current["prompt"] = "\n".join(prompt_lines).strip()
                    entries.append(current)
                current = None
                prompt_lines = []
                in_prompt = False
                continue
            if stripped:
                prompt_lines.append(stripped)

    # 保存最后一个
    if current and current.get("subtitle"):
        if prompt_lines:
            current["prompt"] = "\n".join(prompt_lines).strip()
        entries.append(current)

    return entries


def clean_prompt_text(prompt: str) -> str:
    """清理提示词文本，去掉首尾的【】（）符号"""
    prompt = re.sub(r"^【", "", prompt)
    prompt = re.sub(r"^（", "", prompt)
    prompt = re.sub(r"[)）]$", "", prompt)
    prompt = re.sub(r"】$", "", prompt)
    return prompt.strip()


def generate_batch_content(entries: list[dict], timing_map: dict[str, str]) -> str:
    """生成最终的 batch 内容，一行一条"""
    lines = []
    for entry in entries:
        num = entry["num"]
        subtitle = entry.get("subtitle", "")
        intent = entry.get("intent", "")
        prompt = clean_prompt_text(entry.get("prompt", ""))

        # 一行格式: [NN] 对应字幕：xxx｜画面意图：xxx｜场景描述
        parts = []
        if subtitle:
            parts.append(f"对应字幕：{subtitle}")
        if intent:
            parts.append(f"画面意图：{intent}")
        if prompt:
            # 清理 prompt 中的换行，合并为一行
            prompt_one_line = prompt.replace("\n", " ")
            parts.append(prompt_one_line)

        line = f"[{num}] " + "｜".join(parts)
        lines.append(line)

    return "\n".join(lines)


def process_episode(ep_dir: Path) -> tuple[bool, str]:
    """处理单个 episode，返回 (成功, 消息)"""
    md_path = ep_dir / "visuals" / "image-prompts.md"
    prompts_out = ep_dir / "prompts" / "image-prompts-batch.txt"
    visuals_out = ep_dir / "visuals" / "image-prompts-batch.txt"

    if not md_path.exists():
        return False, "no visuals/image-prompts.md"

    md_text = md_path.read_text(encoding="utf-8")

    # 1. 去掉全局 C4D 风格
    md_clean = strip_global_c4d_style(md_text)

    # 2. 解析时间表
    timing_map = parse_timing_table(md_clean)

    # 3. 解析图片条目
    entries = parse_image_entries(md_clean)

    if not entries:
        return False, "no image entries found"

    # 4. 生成内容
    content = generate_batch_content(entries, timing_map)

    # 5. 写入 prompts/ 和 visuals/ 两个位置
    prompts_out.parent.mkdir(parents=True, exist_ok=True)
    prompts_out.write_text(content, encoding="utf-8")
    visuals_out.write_text(content, encoding="utf-8")

    return True, f"{len(entries)} entries -> prompts/ + visuals/"


def main():
    debug = "-v" in sys.argv

    episodes = get_episode_dirs()
    total = len(episodes)
    success = 0

    print(f"Found {total} episodes to process\n")

    for i, ep_dir in enumerate(episodes, 1):
        ok, msg = process_episode(ep_dir)
        status = "OK" if ok else "SKIP"
        if ok:
            success += 1
        prefix = "  " if not debug else ""
        print(f"{prefix}[{i}/{total}] {status} {ep_dir.name} - {msg}")

    print(f"\n{'='*50}")
    print(f"Total: {total}, Success: {success}")

    # 快速检查几个
    print("\n--- 快速抽查 ---")
    for ep in episodes[:3]:
        batch = ep / "prompts" / "image-prompts-batch.txt"
        if batch.exists():
            content = batch.read_text(encoding="utf-8")
            lines = content.strip().split("\n")
            print(f"\n{ep.name}:")
            print(f"  First 5 lines: {lines[:5]}")
            print(f"  Total chars: {len(content)}")


if __name__ == "__main__":
    main()
