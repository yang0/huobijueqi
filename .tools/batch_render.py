#!/usr/bin/env python3
"""Batch render episodes 06-40 with OpenMontage silent video skill."""
import json, os, subprocess, sys, re, glob

SKILL_ROOT = r"E:\projectHome\srt-img-skill\openmontage-silent-video"
RENDER_SCRIPT = os.path.join(SKILL_ROOT, "scripts", "render_silent_video.py")
ROOT = r"E:\projectHome\huobijueqi\episodes"

ANIM_CYCLE = ["zoom-in","pan-right","zoom-in","drift-up","pan-left","zoom-in",
              "drift-down","parallax","pan-right","zoom-in","pan-left","drift-up",
              "pan-right","zoom-out","ken-burns","pan-left","drift-down","zoom-in",
              "parallax","zoom-in","pan-left","drift-up","zoom-in","ken-burns"]

def find_episodes():
    """Find all ep06-ep40 directories."""
    eps = []
    pattern = re.compile(r'ep(0[6-9]|[12]\d|3[0-9]|40)-')
    for part in sorted(os.listdir(ROOT)):
        pp = os.path.join(ROOT, part)
        if not os.path.isdir(pp): continue
        for ep in sorted(os.listdir(pp)):
            if pattern.match(ep):
                eps.append(os.path.join(pp, ep))
    return eps

def count_images(img_dir):
    """Count numbered image files."""
    if not os.path.isdir(img_dir): return 0
    count = 0
    for f in os.listdir(img_dir):
        p = os.path.join(img_dir, f)
        if os.path.isfile(p) and re.match(r'\d', f) and not f.endswith('.json'):
            count += 1
    return count

def create_motion_plan(path, count):
    """Create a motion plan JSON file."""
    plan = []
    for i in range(1, count + 1):
        anim = ANIM_CYCLE[(i - 1) % len(ANIM_CYCLE)]
        plan.append({"index": i, "animation": anim, "particles": None, "reason": "auto"})
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False)

def render_episode(ep_dir):
    """Render one episode."""
    name = os.path.basename(ep_dir)
    tl = os.path.join(ep_dir, "visuals", "timeline", "image-timeline.json")
    img_dir = os.path.join(ep_dir, "visuals", "images")
    output_dir = os.path.join(ep_dir, "output")
    os.makedirs(output_dir, exist_ok=True)
    output = os.path.join(output_dir, f"{name}-video.mp4")
    
    if not os.path.exists(tl):
        return f"{name}: SKIP - no timeline"
    
    img_count = count_images(img_dir)
    if img_count == 0:
        return f"{name}: SKIP - no images"
    
    plan_path = os.path.join(SKILL_ROOT, f"tmp-{name}-plan.json")
    create_motion_plan(plan_path, img_count)
    
    cmd = [
        sys.executable, RENDER_SCRIPT,
        "--timeline", tl,
        "--images-dir", img_dir,
        "--output", output,
        "--motion-plan", plan_path,
        "--profile", "youtube_landscape",
        "--playbook", "anime-ghibli",
        "--crf", "18",
        "--transition-duration", "1.0"
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=SKILL_ROOT, timeout=600)
    
    if os.path.exists(plan_path):
        os.remove(plan_path)
    
    if result.returncode == 0:
        try:
            data = json.loads(result.stdout)
            dur = data.get("duration_seconds", "?")
            return f"{name}: OK ({img_count} imgs, {dur}s)"
        except:
            return f"{name}: OK (parse error)"
    else:
        err = result.stdout.strip()[-200:] if result.stdout else result.stderr.strip()[-200:]
        return f"{name}: FAIL - {err}"

def main():
    episodes = find_episodes()
    total = len(episodes)
    print(f"Found {total} episodes (06-40)")
    
    results = []
    for i, ep in enumerate(episodes, 1):
        name = os.path.basename(ep)
        print(f"[{i}/{total}] {name}...", end=" ", flush=True)
        r = render_episode(ep)
        print(r)
        results.append(r)
    
    print("\n=== Summary ===")
    ok = [r for r in results if ": OK" in r]
    fail = [r for r in results if ": FAIL" in r]
    skip = [r for r in results if ": SKIP" in r]
    for r in ok: print(f"  ✅ {r}")
    for r in fail: print(f"  ❌ {r}")
    for r in skip: print(f"  ⏭️ {r}")
    print(f"\nDone: {len(ok)} OK, {len(fail)} FAIL, {len(skip)} SKIP")

if __name__ == "__main__":
    main()
