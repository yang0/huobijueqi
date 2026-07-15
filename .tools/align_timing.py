#!/usr/bin/env python3
"""Align timing table with actual SRT subtitle timings."""
import re
import os
import sys

def read_srt_cues(srt_path):
    """Read SRT and return list of (start_sec, end_sec, text) tuples."""
    cues = []
    with open(srt_path, 'r', encoding='utf-8') as f:
        content = f.read()
    blocks = re.split(r'\n\s*\n', content.strip())
    for block in blocks:
        lines = [l.strip() for l in block.splitlines() if l.strip()]
        if len(lines) < 3:
            continue
        m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', lines[1])
        if not m:
            continue
        start = int(m.group(1))*3600 + int(m.group(2))*60 + int(m.group(3)) + int(m.group(4))/1000
        end = int(m.group(5))*3600 + int(m.group(6))*60 + int(m.group(7)) + int(m.group(8))/1000
        text = ' '.join(lines[2:])
        cues.append((start, end, text))
    return cues

def find_cue_for_text(cues, search_text, start_idx=0):
    """Find the SRT cue index that best matches the search text."""
    # Clean text for matching
    search_clean = re.sub(r'\s+', '', search_text)[:20]  # First 20 chars, no spaces
    
    for i in range(start_idx, len(cues)):
        cue_clean = re.sub(r'\s+', '', cues[i][2])
        # Check if search text is contained in cue text or vice versa
        if search_clean in cue_clean or cue_clean in search_clean:
            return i
        # Check overlapping segments
        for j in range(i, min(i+3, len(cues))):
            combined = ''.join(re.sub(r'\s+', '', cues[k][2]) for k in range(i, j+1))
            if search_clean in combined:
                return i
    return None

def align_episode(ep_dir):
    md_path = os.path.join(ep_dir, 'visuals', 'image-prompts.md')
    
    # Find SRT
    srt_path = None
    for cand in ['narration-zh.srt', 'media/audio/narration-zh.srt', 'subtitles/narration-zh.srt', 'audio/narration-zh.srt']:
        p = os.path.join(ep_dir, cand)
        if os.path.exists(p):
            srt_path = p
            break
    if not srt_path:
        print(f"  No SRT found", file=sys.stderr)
        return False
    
    cues = read_srt_cues(srt_path)
    if not cues:
        print(f"  No cues in SRT", file=sys.stderr)
        return False
    
    # Read md
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    lines = content.split('\n')
    
    # Find timing table boundaries
    table_start = None
    table_end = None
    for i, line in enumerate(lines):
        if re.match(r'\| \d+ \|', line.strip()):
            if table_start is None:
                table_start = i
        elif table_start is not None and not line.strip().startswith('|'):
            table_end = i
            break
    
    if table_start is None or table_end is None:
        print(f"  Could not find timing table", file=sys.stderr)
        return False
    
    # Parse sections from the table (not from section headers, to keep original row count)
    old_rows = []
    for i in range(table_start, table_end):
        m = re.match(r'\|\s*(\d+)\s*\|', lines[i])
        if m:
            parts = [p.strip() for p in lines[i].split('|')]
            old_rows.append({
                'num': int(m.group(1)),
                'type': parts[-3] if len(parts) >= 5 else '',
                'content': parts[-2] if len(parts) >= 5 else ''
            })
    
    if not old_rows:
        print(f"  No rows in table", file=sys.stderr)
        return False
    
    # Extract section subtitle texts from the section content below the table
    # Find all ### NN sections and their 对应字幕
    sections_text = {}
    for i, line in enumerate(lines):
        m = re.match(r'^### (\d+)[｜|]', line)
        if m:
            num = int(m.group(1))
            # Look for 对应字幕 in next few lines
            for j in range(i+1, min(i+10, len(lines))):
                sm = re.match(r'对应字幕：(.+)', lines[j])
                if sm:
                    sections_text[num] = sm.group(1).strip()
                    break
    
    if not sections_text:
        print(f"  Could not find section subtitle texts", file=sys.stderr)
        return False
    
    # Build new timing rows
    new_rows = []
    last_end = 0.0
    last_cue_idx = 0
    
    for row in old_rows:
        num = row['num']
        search = sections_text.get(num, '')
        
        if not search:
            # Fallback: estimate timing
            dur = 3.5
            new_rows.append((last_end, last_end + dur, num, row['type'], row['content']))
            last_end += dur
            continue
        
        # Find matching cue
        cue_idx = find_cue_for_text(cues, search, last_cue_idx)
        
        if cue_idx is not None:
            start = cues[cue_idx][0]
            # Find all consecutive cues that match (subtitles may span multiple)
            end = cues[cue_idx][1]
            for k in range(cue_idx + 1, min(cue_idx + 5, len(cues))):
                combined = ' '.join(cues[j][2] for j in range(cue_idx, k+1))
                search_clean = re.sub(r'\s+', '', search)
                combined_clean = re.sub(r'\s+', '', combined)
                # Check partial overlap
                txt_overlap = set(search_clean) & set(combined_clean)
                if len(txt_overlap) > len(search_clean) * 0.3:
                    end = cues[k][1]
                else:
                    break
            
            # Don't go backward
            if start < last_end - 0.1:
                start = last_end
            
            dur = end - start
            if dur < 1.5:
                end = start + 2.0
                dur = 2.0
            
            new_rows.append((start, end, num, row['type'], row['content']))
            last_end = end
            last_cue_idx = cue_idx
        else:
            # No match found, use estimate
            dur = 3.5
            new_rows.append((last_end, last_end + dur, num, row['type'], row['content']))
            last_end += dur
    
    # If total is less than audio duration, extend last image
    audio_duration = cues[-1][1] if cues else last_end
    if new_rows and new_rows[-1][1] < audio_duration:
        start, end, num, t, c = new_rows[-1]
        new_rows[-1] = (start, audio_duration, num, t, c)
    
    # Build new table
    def fmt_time(sec):
        m = int(sec // 60)
        s = sec - m * 60
        return f"{m:02d}:{s:06.3f}"
    
    new_table = []
    new_table.append("| 图号 | 时间段 | 时长 | 类型 | 内容 |")
    new_table.append("|---:|---:|---:|---|---|")
    
    for start, end, num, typ, cont in new_rows:
        dur = end - start
        new_table.append(
            f"| {num:02d} | {fmt_time(start)}-{fmt_time(end)} | {dur:.1f}s | {typ} | {cont} |"
        )
    
    # Build final content
    old_lines = content.split('\n')
    new_lines = old_lines[:table_start] + new_table + old_lines[table_end:]
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(new_lines))
    
    total = new_rows[-1][1] if new_rows else 0
    print(f"  {len(new_rows)} rows aligned, total {total:.1f}s (audio: {audio_duration:.1f}s)")
    return True

if __name__ == '__main__':
    root = r"E:\projectHome\huobijueqi\episodes"
    # Default: run for ep01 only
    target = sys.argv[1] if len(sys.argv) > 1 else "ep01"
    
    for part in sorted(os.listdir(root)):
        pp = os.path.join(root, part)
        if not os.path.isdir(pp):
            continue
        for ep in sorted(os.listdir(pp)):
            if not ep.startswith(target):
                continue
            ep_path = os.path.join(pp, ep)
            if not os.path.isdir(ep_path):
                continue
            print(f"\n{ep}:")
            align_episode(ep_path)
