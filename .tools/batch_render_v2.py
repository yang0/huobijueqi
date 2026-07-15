#!/usr/bin/env python3
"""Batch render episodes 06-40 - generate timelines directly from md, then render."""
import json, os, subprocess, re, sys

SKILL_ROOT = r"E:\projectHome\srt-img-skill\openmontage-silent-video"
RENDER_SCRIPT = os.path.join(SKILL_ROOT, "scripts", "render_silent_video.py")
ROOT = r"E:\projectHome\huobijueqi\episodes"

ANIM_CYCLE = ["zoom-in","pan-right","zoom-in","drift-up","pan-left","zoom-in",
              "drift-down","parallax","pan-right","zoom-in","pan-left","drift-up",
              "pan-right","zoom-out","ken-burns","pan-left","drift-down","zoom-in",
              "parallax","zoom-in","pan-left","drift-up","zoom-in","ken-burns"]

def find_episodes():
    eps = []
    pat = re.compile(r'ep(0[6-9]|[12]\d|3[0-9]|40)-')
    for part in sorted(os.listdir(ROOT)):
        pp = os.path.join(ROOT, part)
        if not os.path.isdir(pp): continue
        for ep in sorted(os.listdir(pp)):
            if pat.match(ep):
                eps.append(os.path.join(pp, ep))
    return eps

def parse_md_timing(md_path):
    """Parse timing table from image-prompts.md."""
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    rows = []
    for line in content.split('\n'):
        m = re.match(r'\|\s*(\d+)\s*\|\s*([\d:\.]+)-([\d:\.]+)\s*\|', line)
        if m:
            num = int(m.group(1))
            start = m.group(2)
            end = m.group(3)
            # Parse time
            def to_sec(t):
                p = t.split(':')
                return int(p[0])*60 + float(p[1]) if len(p) == 2 else float(p[0])*3600 + int(p[1])*60 + float(p[2])
            rows.append({
                "index": num,
                "image_name": f"{num:03d}.png",
                "start_seconds": round(to_sec(start), 3),
                "end_seconds": round(to_sec(end), 3)
            })
    return rows

def count_images(img_dir):
    if not os.path.isdir(img_dir): return 0
    return sum(1 for f in os.listdir(img_dir) 
               if os.path.isfile(os.path.join(img_dir, f)) and re.match(r'\d', f) and not f.endswith('.json'))

def render_one(ep_dir):
    name = os.path.basename(ep_dir)
    md_path = os.path.join(ep_dir, "visuals", "image-prompts.md")
    img_dir = os.path.join(ep_dir, "visuals", "images")
    output_dir = os.path.join(ep_dir, "output")
    os.makedirs(output_dir, exist_ok=True)
    output = os.path.join(output_dir, f"{name}-video.mp4")
    
    if not os.path.exists(md_path):
        return f"{name}: SKIP - no md"
    
    img_count = count_images(img_dir)
    if img_count == 0:
        return f"{name}: SKIP - no images ({img_count})"
    
    # Parse timeline from md
    timeline = parse_md_timing(md_path)
    if len(timeline) < 2:
        return f"{name}: SKIP - only {len(timeline)} rows in timing table"
    
    # Save timeline
    tl_path = os.path.join(ep_dir, "visuals", "timeline", "image-timeline.json")
    os.makedirs(os.path.dirname(tl_path), exist_ok=True)
    with open(tl_path, 'w', encoding='utf-8') as f:
        json.dump(timeline, f, ensure_ascii=False, indent=2)
    
    # Create motion plan
    plan = []
    for i in range(1, len(timeline) + 1):
        anim = ANIM_CYCLE[(i - 1) % len(ANIM_CYCLE)]
        plan.append({"index": i, "animation": anim, "particles": None, "reason": "auto"})
    plan_path = os.path.join(SKILL_ROOT, f"tmp-{name}-plan.json")
    with open(plan_path, 'w', encoding='utf-8') as f:
        json.dump(plan, f)
    
    # Render
    cmd = [
        sys.executable, RENDER_SCRIPT,
        "--timeline", tl_path,
        "--images-dir", img_dir,
        "--output", output,
        "--motion-plan", plan_path,
        "--profile", "youtube_landscape",
        "--playbook", "anime-ghibli",
        "--crf", "18",
        "--transition-duration", "1.0"
    ]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, cwd=SKILL_ROOT, timeout=600)
    except subprocess.TimeoutExpired:
        if os.path.exists(plan_path): os.remove(plan_path)
        return f"{name}: TIMEOUT"
    
    if os.path.exists(plan_path): os.remove(plan_path)
    
    if result.returncode == 0:
        try:
            data = json.loads(result.stdout)
            dur = data.get("duration_seconds", "?")
            return f"{name}: OK ({len(timeline)} imgs, {dur}s)"
        except:
            return f"{name}: OK (parse: {result.stdout.strip()[-100:]})"
    else:
        err = result.stdout.strip()[-300:] if result.stdout else result.stderr.strip()[-300:]
        return f"{name}: FAIL - {err}"

def main():
    episodes = find_episodes()
    total = len(episodes)
    print(f"Found {total} episodes")
    
    results = []
    for i, ep in enumerate(episodes, 1):
        name = os.path.basename(ep)
        print(f"[{i}/{total}] {name}...", end=" ", flush=True)
        r = render_one(ep)
        print(r)
        results.append(r)
    
    print("\n=== Summary ===")
    for r in results:
        icon = "OK" if ": OK" in r else ("SKIP" if ": SKIP" in r else "FAIL")
        print(f"  {icon} {r}")

if __name__ == "__main__":
    main()
