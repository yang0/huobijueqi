#!/usr/bin/env python3
"""Fix timing tables in all image-prompts.md files to align with SRT durations."""
import os
import re
import math
import glob

def get_srt_duration(srt_path):
    """Get total duration from SRT file."""
    max_end = 0.0
    with open(srt_path, 'r', encoding='utf-8') as f:
        for line in f:
            m = re.match(r'\d{2}:\d{2}:\d{2},\d{3}\s*-->\s*(\d{2}:\d{2}:\d{2},\d{3})', line)
            if m:
                end = m.group(1)
                parts = re.split(r'[:,]', end)
                sec = int(parts[0])*3600 + int(parts[1])*60 + int(parts[2]) + int(parts[3])/1000.0
                if sec > max_end:
                    max_end = sec
    return max_end

def generate_timings(n, total):
    """Generate n timings that sum to total, with faster cuts early."""
    if n <= 0:
        return []
    
    # First ~30% sections: 2.5-3.5s
    fast_count = max(3, int(n * 0.3))
    if fast_count > n:
        fast_count = n
    
    timings = []
    fast_sum = 0
    for i in range(fast_count):
        d = 2.5 + (i / max(fast_count-1, 1)) * 1.0
        timings.append(d)
        fast_sum += d
    
    remaining = n - fast_count
    if remaining > 0:
        remaining_time = total - fast_sum
        if remaining_time < remaining * 2:
            # Not enough time, rebalance
            avg = total / n
            timings = [avg * (1 + (i/n) * 0.3) for i in range(n)]
        else:
            base = remaining_time / remaining * 0.85
            extra = remaining_time / remaining * 0.3
            for i in range(remaining):
                ratio = i / max(remaining-1, 1)
                d = base + ratio * extra
                timings.append(d)
    
    # Scale to exact total
    total_calc = sum(timings)
    scale = total / total_calc
    timings = [t * scale for t in timings]
    
    return timings

def format_time(seconds):
    m = int(seconds // 60)
    s = seconds - m * 60
    return f"{m:02d}:{s:06.3f}"

def fix_md_table(md_path, total_duration):
    """Fix timing table in image-prompts.md."""
    with open(md_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find timing table - lines between header and first non-table line
    lines = content.split('\n')
    
    # Count sections first
    sections = 0
    for line in lines:
        if re.match(r'^### \d+[｜|]', line):
            sections += 1
    
    if sections == 0:
        print(f"  No sections found in {md_path}")
        return False
    
    # Generate new timings
    timings = generate_timings(sections, total_duration)
    
    # Build new timing table
    new_table = []
    new_table.append("| 图号 | 时间段 | 时长 | 类型 | 内容 |")
    new_table.append("|---:|---:|---:|---|---|")
    
    # Find start time and content from old table
    old_rows = []
    in_table = False
    for line in lines:
        if line.strip().startswith('|') and re.match(r'\|\s*\d+\s*\|', line):
            in_table = True
        elif in_table and not line.strip().startswith('|'):
            break
    
    # Extract old type and content info
    old_types = []
    old_contents = []
    for line in lines:
        parts = [p.strip() for p in line.split('|')]
        if len(parts) >= 6 and parts[1].strip().isdigit():
            old_types.append(parts[-3] if len(parts) >= 4 else '')
            old_contents.append(parts[-2] if len(parts) >= 4 else '')
    
    # Pad if needed
    while len(old_types) < sections:
        old_types.append('')
    while len(old_contents) < sections:
        old_contents.append('')
    
    start = 0.0
    for i in range(sections):
        dur = timings[i]
        end = start + dur
        num = f"{i+1:02d}"
        type_str = old_types[i] if i < len(old_types) else ''
        content_str = old_contents[i] if i < len(old_contents) else ''
        start_time = format_time(start)
        end_time = format_time(end)
        dur_str = f"{dur:.1f}s"
        new_table.append(f"| {num} | {start_time}-{end_time} | {dur_str} | {type_str} | {content_str} |")
        start = end
    
    # Replace old timing table
    new_table_str = '\n'.join(new_table)
    
    # Find the timing table in content
    table_start = None
    table_end = None
    table_lines = content.split('\n')
    for i, line in enumerate(table_lines):
        if '切图节奏总览' in line:
            # Table starts 2 lines after this header
            for j in range(i+1, min(i+5, len(table_lines))):
                if table_lines[j].strip().startswith('|') and not table_lines[j].strip().startswith('|---'):
                    table_start = j
                    break
        if table_start is not None and i > table_start:
            if not table_lines[i].strip().startswith('|'):
                table_end = i
                break
    
    if table_start is None:
        print(f"  Could not find timing table in {md_path}")
        return False
    if table_end is None:
        table_end = len(table_lines)
    
    # Rebuild content
    old_lines = content.split('\n')
    new_lines = old_lines[:table_start] + new_table + old_lines[table_end:]
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(new_lines))
    
    print(f"  Updated {sections} rows, total {total_duration:.1f}s")
    return True


def main():
    root = r"E:\projectHome\huobijueqi\episodes"
    
    # Find all episode directories
    for part_dir in sorted(os.listdir(root)):
        part_path = os.path.join(root, part_dir)
        if not os.path.isdir(part_path):
            continue
        for ep_dir in sorted(os.listdir(part_path)):
            ep_path = os.path.join(part_path, ep_dir)
            if not os.path.isdir(ep_path) or not ep_dir.startswith('ep'):
                continue
            
            md_path = os.path.join(ep_path, 'visuals', 'image-prompts.md')
            if not os.path.exists(md_path):
                continue
            
            # Find SRT file
            srt_path = None
            for candidate in ['narration-zh.srt', 'media/audio/narration-zh.srt', 
                              'subtitles/narration-zh.srt', 'audio/narration-zh.srt']:
                p = os.path.join(ep_path, candidate)
                if os.path.exists(p):
                    srt_path = p
                    break
            
            if not srt_path:
                print(f"SKIP {ep_dir}: no SRT found")
                continue
            
            total_dur = get_srt_duration(srt_path)
            if total_dur <= 0:
                print(f"SKIP {ep_dir}: invalid SRT duration ({total_dur})")
                continue
            
            print(f"\n{ep_dir}: total={total_dur:.1f}s")
            fix_md_table(md_path, total_dur)

if __name__ == '__main__':
    main()
