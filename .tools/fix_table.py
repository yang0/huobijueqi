#!/usr/bin/env python3
"""Clean up timing table: remove duplicate headers, fix overlaps."""
import re, sys

def fix(md_path):
    with open(md_path, 'r', encoding='utf-8') as f:
        lines = f.read().split('\n')
    
    # Step 1: Remove duplicate headers and separators
    cleaned = []
    found_header = False
    for line in lines:
        if re.match(r'^\|\s*图号\s*\|', line):
            if not found_header:
                cleaned.append('| 图号 | 时间段 | 时长 | 类型 | 内容 |')
                cleaned.append('|---:|---:|---:|---|---|')
                found_header = True
            continue
        if re.match(r'^\|---', line):
            continue
        cleaned.append(line)
    
    # Step 2: Fix overlapping sections
    def parse(t):
        p = t.split(':')
        return int(p[0])*60 + float(p[1])
    
    def fmt(s):
        return f"{int(s//60):02d}:{s-int(s//60)*60:06.3f}"
    
    result = []
    prev_end = 0.0
    for line in cleaned:
        m = re.match(r'^\|\s*(\d+)\s*\|\s*([\d:\.]+)-([\d:\.]+)\s*\|', line)
        if m:
            num = int(m.group(1))
            start = parse(m.group(2))
            end = parse(m.group(3))
            
            if start < prev_end:
                start = prev_end
            if end <= start:
                end = start + 2.0
            
            dur = end - start
            
            # Keep columns after duration
            parts = line.split('|')
            suffix = ''
            if len(parts) >= 5:
                suffix = '|' + '|'.join(parts[4:])
            
            result.append(f"| {num:02d} | {fmt(start)}-{fmt(end)} | {dur:.1f}s{suffix}")
            prev_end = end
        else:
            result.append(line)
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(result))
    
    # Verify section 23
    for line in result:
        if '| 23 |' in line:
            print(f"S23: {line.strip()}")
        if '| 01 |' in line and '---' not in line:
            print(f"S01: {line.strip()}")

if __name__ == '__main__':
    fix(r"E:\projectHome\huobijueqi\episodes\part-01-money-origin\ep01-why-money-has-value\visuals\image-prompts.md")
