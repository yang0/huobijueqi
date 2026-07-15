#!/usr/bin/env python3
"""Proportional cue allocation based on section subtitle text length."""
import re, os, sys

def read_cues(path):
    cues = []
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 3: continue
        m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', lines[1])
        if not m: continue
        s = int(m.group(1))*3600+int(m.group(2))*60+int(m.group(3))+int(m.group(4))/1000
        e = int(m.group(5))*3600+int(m.group(6))*60+int(m.group(7))+int(m.group(8))/1000
        cues.append((s, e, ' '.join(lines[2:])))
    return cues

def clean(t):
    return re.sub(r'[\s,\.!:;\'\"\-\+\(\)\[\]，。、？！：；""''「」『』【】《》（）\u3000]', '', t)

def fmt(t):
    return f"{int(t//60):02d}:{t-int(t//60)*60:06.3f}"

def align(ep_dir):
    md = os.path.join(ep_dir, 'visuals', 'image-prompts.md')
    srt = None
    for c in ['narration-zh.srt','media/audio/narration-zh.srt','subtitles/narration-zh.srt','audio/narration-zh.srt']:
        p = os.path.join(ep_dir, c)
        if os.path.exists(p): srt = p; break
    if not srt: return
    
    cues = read_cues(srt)
    if not cues: return
    
    with open(md, 'r', encoding='utf-8') as f:
        content = f.read()
    lines = content.split('\n')
    
    # Find table
    t_start = None; t_end = None; old_rows = []
    for i, line in enumerate(lines):
        m = re.match(r'\|\s*(\d+)\s*\|', line)
        if m and '|--' not in line and line.count('|') >= 4:
            if t_start is None: t_start = i
            parts = [p.strip() for p in line.split('|')]
            old_rows.append((int(m.group(1)), parts[-3] if len(parts)>=5 else '', parts[-2] if len(parts)>=5 else ''))
        elif t_start is not None and not line.strip().startswith('|') and len(old_rows) > 0:
            t_end = i; break
    if t_end is None: t_end = len(lines)
    if not old_rows: return print("No rows")
    
    # Extract section subtitle texts
    sec_texts = {}
    for i, line in enumerate(lines):
        m = re.match(r'^### (\d+)[｜|]', line)
        if m:
            for j in range(i+1, min(i+10, len(lines))):
                sm = re.match(r'对应字幕：(.+)', lines[j])
                if sm: sec_texts[int(m.group(1))] = sm.group(1).strip(); break
    
    # Proportional allocation: assign SRT cues to sections based on subtitle text length
    n = len(old_rows)
    total_cues = len(cues)
    
    # Calculate text lengths for each section
    text_lens = []
    for num, typ, cont in old_rows:
        search = sec_texts.get(num, cont)
        text_lens.append(max(1, len(clean(search))))
    
    total_len = sum(text_lens)
    
    # Assign cues proportionally
    assignments = []
    assigned_cues = 0
    
    for i, (num, typ, cont) in enumerate(old_rows):
        # How many cues this section should get
        if i < n - 1:
            target = int(total_cues * sum(text_lens[:i+1]) / total_len + 0.5)
            count = target - assigned_cues
        else:
            count = total_cues - assigned_cues
        
        count = max(1, count)
        
        # Get time range from the allocated cues
        first_cue = assigned_cues
        last_cue = min(assigned_cues + count - 1, total_cues - 1)
        
        start = cues[first_cue][0]
        end = cues[last_cue][1]
        
        # For first 30% sections, slightly compress by moving later section start forward
        # (to achieve faster cuts early on)
        fast_count = max(3, int(n * 0.3))
        
        assignments.append((start, end, num, typ, cont))
        assigned_cues += count
    
    # Extend last to audio end
    audio_end = cues[-1][1]
    if assignments:
        s, e, n, t, c = assignments[-1]
        if e < audio_end: assignments[-1] = (s, audio_end, n, t, c)
    
    # Build table
    new_table = ["| 图号 | 时间段 | 时长 | 类型 | 内容 |", "|---:|---:|---:|---|---|"]
    for start, end, num, typ, cont in assignments:
        d = end - start
        if d < 1.5: end = start + 2.0; d = 2.0
        new_table.append(f"| {num:02d} | {fmt(start)}-{fmt(end)} | {d:.1f}s | {typ} | {cont} |")
    
    result = lines[:t_start] + new_table + lines[t_end:]
    with open(md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(result))
    
    # Print first 3 and section 23 for verification
    for a in assignments[:3]:
        print(f"  S{a[2]:02d}: {fmt(a[0])}-{fmt(a[1])} ({a[1]-a[0]:.1f}s)")
    for a in assignments:
        if a[2] == 23:
            print(f"  S23: {fmt(a[0])}-{fmt(a[1])} ({a[1]-a[0]:.1f}s)")
    print(f"  Total: {len(assignments)} rows, last ends at {fmt(assignments[-1][1])}")

if __name__ == '__main__':
    root = r"E:\projectHome\huobijueqi\episodes"
    target = sys.argv[1] if len(sys.argv) > 1 else ''
    for part in sorted(os.listdir(root)):
        pp = os.path.join(root, part)
        if not os.path.isdir(pp): continue
        for ep in sorted(os.listdir(pp)):
            if target and not ep.startswith(target): continue
            align(os.path.join(pp, ep))
