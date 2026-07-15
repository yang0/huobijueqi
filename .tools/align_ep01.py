#!/usr/bin/env python3
"""Clean alignment for ep01 only."""
import re

md = r"E:\projectHome\huobijueqi\episodes\part-01-money-origin\ep01-why-money-has-value\visuals\image-prompts.md"
srt = r"E:\projectHome\huobijueqi\episodes\part-01-money-origin\ep01-why-money-has-value\narration-zh.srt"

# Read SRT cues
cues = []
with open(srt, 'r', encoding='utf-8') as f:
    text = f.read()
for block in re.split(r'\n\s*\n', text.strip()):
    lines = [l.strip() for l in block.splitlines() if l.strip()]
    if len(lines) < 3: continue
    m = re.match(r'(\d+):(\d+):(\d+)[,\.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,\.](\d+)', lines[1])
    if not m: continue
    s = int(m.group(1))*3600+int(m.group(2))*60+int(m.group(3))+int(m.group(4))/1000
    e = int(m.group(5))*3600+int(m.group(6))*60+int(m.group(7))+int(m.group(8))/1000
    cues.append((s, e, ' '.join(lines[2:])))

# Read md
with open(md, 'r', encoding='utf-8') as f:
    content = f.read()
lines = content.split('\n')

# Find timing table boundaries - first table header to first non-table line after rows
t_start = None
t_end = None
found_header = False
row_count = 0

for i, line in enumerate(lines):
    stripped = line.strip()
    # Skip separator lines
    if '|---' in stripped:
        continue
    # Match actual data rows
    m = re.match(r'\|\s*(\d+)\s*\|', stripped)
    if m:
        if t_start is None:
            t_start = i
        row_count += 1
    elif t_start is not None and row_count > 0:
        t_end = i
        break

if t_end is None:
    t_end = len(lines)

print(f"Table: rows {t_start}-{t_end}, {row_count} data rows")

# Read section content types from the prompt sections below
section_info = []
sec_num = None
sec_type = ''
sec_content = ''
for i, line in enumerate(lines):
    m = re.match(r'^### (\d+)[｜|]', line)
    if m:
        if sec_num is not None:
            section_info.append((sec_num, sec_type, sec_content))
        sec_num = int(m.group(1))
        sec_type = ''
        sec_content = ''
        # Look ahead for type and content from the old timing table or infer
    elif sec_num is not None and line.strip().startswith('对应字幕：'):
        # Can't get type from here, use the section header text as content hint
        pass
if sec_num is not None:
    section_info.append((sec_num, sec_type, sec_content))

# Get type and content from the existing timing rows if available
old_types = {}
old_contents = {}
for i in range(t_start, t_end):
    m = re.match(r'\|\s*(\d+)\s*\|', lines[i])
    if m:
        parts = [p.strip() for p in lines[i].split('|')]
        num = int(m.group(1))
        if len(parts) >= 5:
            old_types[num] = parts[-3]
            old_contents[num] = parts[-2]

# Group SRT cues into N contiguous groups
N = row_count
total_cues = len(cues)

# Simple approach: assign cues to sections by index proportion
groups = []
cue_idx = 0
for sec_idx in range(N):
    # How many cues for this section
    target = (sec_idx + 1) * total_cues / N
    count = max(1, int(target - cue_idx + 0.5))
    if sec_idx == N - 1:
        count = total_cues - cue_idx
    
    group_cues = cues[cue_idx:cue_idx + count]
    if group_cues:
        g_start = group_cues[0][0]
        g_end = group_cues[-1][1]
        groups.append((g_start, g_end))
        cue_idx += count
    else:
        groups.append((0, 0))

# Pad if needed
while len(groups) < N:
    groups.append((groups[-1][1] if groups else 0, cues[-1][1]))

# For first 30%, slightly compress by nudging starts forward
fast_n = max(3, int(N * 0.3))
for i in range(1, fast_n):
    if i < len(groups):
        # Move start to 70% of the gap
        gap = groups[i][0] - groups[i-1][1]
        if gap > 0.5:
            new_start = groups[i-1][1] + gap * 0.4
            groups[i] = (new_start, groups[i][1])

# Ensure last ends at audio duration
audio_end = cues[-1][1]
if groups and abs(groups[-1][1] - audio_end) > 0.3:
    groups[-1] = (groups[-1][0], audio_end)

# Build new table
def fmt(t):
    return f"{int(t//60):02d}:{t-int(t//60)*60:06.3f}"

new_table = [
    "| 图号 | 时间段 | 时长 | 类型 | 内容 |",
    "|---:|---:|---:|---|---|"
]
for i in range(N):
    num = i + 1
    s, e = groups[i]
    if e - s < 1.5:
        e = s + 2.0
    typ = old_types.get(num, '')
    cont = old_contents.get(num, '')
    new_table.append(f"| {num:02d} | {fmt(s)}-{fmt(e)} | {e-s:.1f}s | {typ} | {cont} |")

# Replace old table
new_lines = lines[:t_start] + new_table + lines[t_end:]

# Remove any duplicate header lines that may have accumulated
result = '\n'.join(new_lines)
# Remove consecutive duplicate "| 图号" rows
result = re.sub(r'\| 图号.*\n\|-{3}:.*\n(\| 图号.*\n\|-{3}:.*\n)+', '', result)
# Also remove triple duplicates
result = re.sub(r'(\| 图号.*\n\|-{3}:.*\n)\1+', '', result)

with open(md, 'w', encoding='utf-8') as f:
    f.write(result)

# Verify
lines2 = result.split('\n')
for i, line in enumerate(lines2):
    if re.match(r'\|\s*01\s*\|', line):
        print(f"Row 01: {line.strip()}")
    if re.match(r'\|\s*02\s*\|', line):
        print(f"Row 02: {line.strip()}")
    if re.match(r'\|\s*05\s*\|', line):
        print(f"Row 05: {line.strip()}")

print(f"\nTotal rows in table: {sum(1 for l in lines2 if re.match(r'\|\s*\d+\s*\|', l) and '---' not in l)}")
