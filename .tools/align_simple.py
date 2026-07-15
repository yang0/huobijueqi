#!/usr/bin/env python3
"""Align timing based on SRT, using sequential cue grouping."""
import re, os, sys, math

def read_srt_cues(path):
    cues = []
    with open(path, 'r', encoding='utf-8') as f:
        text = f.read()
    for block in re.split(r'\n\s*\n', text.strip()):
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', lines[1])
        if not m:
            continue
        start = int(m.group(1))*3600+int(m.group(2))*60+int(m.group(3))+int(m.group(4))/1000
        end = int(m.group(5))*3600+int(m.group(6))*60+int(m.group(7))+int(m.group(8))/1000
        cues.append((start, end, ' '.join(lines[2:])))
    return cues

def align(ep_dir):
    md = os.path.join(ep_dir, 'visuals', 'image-prompts.md')
    srt = None
    for c in ['narration-zh.srt','media/audio/narration-zh.srt','subtitles/narration-zh.srt','audio/narration-zh.srt']:
        p = os.path.join(ep_dir, c)
        if os.path.exists(p): srt = p; break
    if not srt: return print("No SRT")
    
    cues = read_srt_cues(srt)
    if not cues: return print("Empty SRT")
    
    with open(md, 'r', encoding='utf-8') as f:
        lines = f.read().split('\n')
    
    # Find table rows and section texts
    table_start = None
    table_end = None
    table_rows = []  # (line_idx, num, type_val, content_val)
    
    for i, line in enumerate(lines):
        m = re.match(r'\|\s*(\d+)\s*\|', line)
        if m and line.count('|') >= 4:
            if not line.startswith('|---'):
                if table_start is None: table_start = i
                parts = [p.strip() for p in line.split('|')]
                if len(parts) >= 5:
                    table_rows.append((i, int(m.group(1)), parts[-3] if len(parts)>=5 else '', parts[-2] if len(parts)>=5 else ''))
            else:
                if table_start is None: table_start = i
        elif table_start is not None and not line.strip().startswith('|') and not line.strip().startswith('|---'):
            if table_end is None and len(table_rows) > 0:
                table_end = i
                break
    if table_end is None: table_end = len(lines)
    
    # Extract section subtitle texts
    sec_texts = {}
    for i, line in enumerate(lines):
        m = re.match(r'^### (\d+)[｜|]', line)
        if m:
            num = int(m.group(1))
            for j in range(i+1, min(i+10, len(lines))):
                sm = re.match(r'对应字幕：(.+)', lines[j])
                if sm: sec_texts[num] = sm.group(1).strip(); break
    
    n = len(table_rows)
    if n == 0: return print("No table rows")
    
    # Strategy: group SRT cues into N groups by character count proportion
    # Calculate total character count of all subtitles
    total_chars = sum(len(c[2]) for c in cues)
    
    # Calculate each section's character count (based on its subtitle text)
    sec_chars = {}
    for num in sorted(sec_texts.keys()):
        # Count chars including the section's own text
        text = sec_texts.get(num, '')
        sec_chars[num] = len(re.sub(r'\s+', '', text))
    
    # If we have section texts, use their character proportions
    # Otherwise, distribute evenly
    if sum(sec_chars.values()) > 0:
        total_sec_chars = sum(sec_chars.values())
        total_dur = cues[-1][1]
        
        # First 30% of sections: compress timing (multiply by 0.7)
        # Last 70%: expand (multiply by 1.1)
        fast_count = max(3, int(n * 0.3))
        
        # Calculate raw proportion-based durations
        raw_durs = []
        for row in table_rows:
            num = row[1]
            prop = sec_chars.get(num, 1) / total_sec_chars if total_sec_chars > 0 else 1.0/n
            dur = prop * total_dur
            raw_durs.append(dur)
        
        # Apply compression/expansion
        for i in range(n):
            if i < fast_count:
                raw_durs[i] *= 0.7  # compress first 30%
            else:
                raw_durs[i] *= 1.05  # slightly expand rest
        
        # Scale to match total duration
        total_raw = sum(raw_durs)
        scale = total_dur / total_raw
        durs = [d * scale for d in raw_durs]
    else:
        # Even distribution
        total_dur = cues[-1][1]
        durs = [total_dur / n] * n
    
    # Build new table
    def fmt(t): return f"{int(t//60):02d}:{t-int(t//60)*60:06.3f}"
    
    new_table = []
    new_table.append("| 图号 | 时间段 | 时长 | 类型 | 内容 |")
    new_table.append("|---:|---:|---:|---|---|")
    
    start = 0.0
    for i, row in enumerate(table_rows):
        num, typ, cont = row[1], row[2], row[3]
        dur = durs[i]
        end = start + dur
        new_table.append(f"| {num:02d} | {fmt(start)}-{fmt(end)} | {dur:.1f}s | {typ} | {cont} |")
        start = end
    
    # Ensure last section ends at audio duration
    audio_dur = cues[-1][1]
    if new_table and new_table[-1]:
        last_parts = new_table[-1].split('|')
        if len(last_parts) >= 3:
            try:
                old_end = float(last_parts[2].strip().split('-')[1].split(':')[0])*60 + float(last_parts[2].strip().split('-')[1].split(':')[1])
                if abs(old_end - audio_dur) > 0.1:
                    # Recalc last row
                    start_sec = sum(durs[:-1])
                    dur = audio_dur - start_sec
                    num2 = table_rows[-1][1]
                    typ2 = table_rows[-1][2]
                    cont2 = table_rows[-1][3]
                    if dur < 1.0: dur = 1.0
                    new_table[-1] = f"| {num2:02d} | {fmt(start_sec)}-{fmt(audio_dur)} | {dur:.1f}s | {typ2} | {cont2} |"
            except: pass
    
    old_lines = lines
    new_lines = old_lines[:table_start] + new_table + old_lines[table_end:]
    
    with open(md, 'w', encoding='utf-8') as f:
        f.write('\n'.join(new_lines))
    
    print(f"{os.path.basename(ep_dir)}: {n} rows, total {audio_dur:.1f}s")

if __name__ == '__main__':
    root = r"E:\projectHome\huobijueqi\episodes"
    target = sys.argv[1] if len(sys.argv) > 1 else ''
    for part in sorted(os.listdir(root)):
        pp = os.path.join(root, part)
        if not os.path.isdir(pp): continue
        for ep in sorted(os.listdir(pp)):
            if target and not ep.startswith(target): continue
            align(os.path.join(pp, ep))
