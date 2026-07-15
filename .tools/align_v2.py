#!/usr/bin/env python3
"""Align timing: divide SRT cues into N sequential groups, preserve actual cue timing."""
import re, os, sys, math

def read_cues(path):
    cues = []
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 3: continue
        m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', lines[1])
        if not m: continue
        s = int(m.groups()[0])*3600+int(m.groups()[1])*60+int(m.groups()[2])+int(m.groups()[3])/1000
        e = int(m.groups()[4])*3600+int(m.groups()[5])*60+int(m.groups()[6])+int(m.groups()[7])/1000
        cues.append((s, e, ' '.join(lines[2:])))
    return cues

def fmt(t):
    m = int(t // 60)
    s = t - m*60
    return f"{m:02d}:{s:06.3f}"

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
    t_start = None; t_end = None; rows = []
    for i, line in enumerate(lines):
        m = re.match(r'\|\s*(\d+)\s*\|', line)
        if m and '|--' not in line and line.count('|') >= 4:
            if t_start is None: t_start = i
            parts = [p.strip() for p in line.split('|')]
            rows.append((int(m.group(1)), 
                        parts[-3] if len(parts)>=5 else '',
                        parts[-2] if len(parts)>=5 else ''))
        elif t_start is not None and not line.strip().startswith('|') and len(rows) > 0:
            t_end = i; break
    if t_end is None: t_end = len(lines)
    
    n = len(rows)
    if n == 0: return
    
    total_dur = cues[-1][1]
    
    # Group SRT cues into N groups by approximate character count
    # First calculate total characters
    total_chars = sum(len(c[2]) for c in cues)
    chars_per_group = total_chars / n
    
    groups = []
    current_group = []
    current_chars = 0
    target = chars_per_group
    
    for cue in cues:
        current_group.append(cue)
        current_chars += len(cue[2])
        if current_chars >= target and len(groups) < n - 1:
            # End this group
            g_start = current_group[0][0]
            g_end = current_group[-1][1]
            groups.append((g_start, g_end))
            current_group = []
            current_chars = 0
            target += chars_per_group
    
    # Last group: all remaining cues
    if current_group:
        g_start = current_group[0][0]
        g_end = current_group[-1][1]
        groups.append((g_start, g_end))
    elif len(groups) < n:
        # Pad with remaining time
        last_end = groups[-1][1] if groups else 0
        groups.append((last_end, total_dur))
    
    # Ensure we have exactly n groups
    while len(groups) < n:
        groups.append((groups[-1][1] if groups else 0, total_dur))
    groups = groups[:n]
    
    # For first 30% of sections, slightly compress by moving start later
    # (faster cuts in first 30s)
    fast_count = max(3, int(n * 0.3))
    for i in range(1, fast_count):
        if i < len(groups):
            # Move start forward slightly for faster transition
            mid = (groups[i-1][1] + groups[i][0]) / 2
            groups[i] = (mid, groups[i][1])
    
    # Build table
    new_table = ["| 图号 | 时间段 | 时长 | 类型 | 内容 |", "|---:|---:|---:|---|---|"]
    for i, (rnum, rtyp, rcont) in enumerate(rows):
        if i < len(groups):
            s, e = groups[i]
        else:
            s, e = 0, total_dur
        d = e - s
        if d < 1.0:
            e = s + 2.0; d = 2.0
        new_table.append(f"| {rnum:02d} | {fmt(s)}-{fmt(e)} | {d:.1f}s | {rtyp} | {rcont} |")
    
    # Fix last to end at audio
    if new_table:
        last_end_actual = groups[-1][1] if len(groups) == n else total_dur
        if abs(last_end_actual - total_dur) > 0.5:
            # Adjust
            pass
    
    result = lines[:t_start] + new_table + lines[t_end:]
    with open(md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(result))
    
    # Quick verification
    first_end = groups[0][1] if groups else 0
    print(f"{os.path.basename(ep_dir)}: {n} sec, first 3 cuts end at {fmt(groups[0][1])}, {fmt(groups[1][1])}, {fmt(groups[2][1])}, total {fmt(total_dur)}")

if __name__ == '__main__':
    root = r"E:\projectHome\huobijueqi\episodes"
    target = sys.argv[1] if len(sys.argv) > 1 else ''
    for part in sorted(os.listdir(root)):
        pp = os.path.join(root, part)
        if not os.path.isdir(pp): continue
        for ep in sorted(os.listdir(pp)):
            if target and not ep.startswith(target): continue
            align(os.path.join(pp, ep))
