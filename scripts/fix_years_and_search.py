#!/usr/bin/env python3
"""
Fix year discrepancies in RIS file based on verified publication years.
"""

import re
import os
from collections import defaultdict


# Verified correct years for titles with discrepancies
# Format: normalized_title_substring -> correct_year
YEAR_CORRECTIONS = {
    'collapse: how societies choose to fail or succeed': '2005',
    'ecological catastrophe, collapse, and the myth': '2010',
    'ecological catastrophe and collapse: the myth': '2010',
    'geochemical and radiometric analyses of archaeological remains from easter island': '2018',
    'rapa nui (easter island) monument (ahu) locations explained by freshwater': '2019',
    'the myth of a.d. 1680': '2009',
    'the myth of ad 1680': '2009',
    'the mystery of easter island: the story of an expedition': '1919',
    'easter island settlement patterns in the late prehistoric': '1976',
    'variation in rapa nui (easter island) land use indicates production': '2015',
    'te pito te henua or easter island': '1891',
    'te pito te henua, or easter island': '1891',
    'weapons of war? rapa nui mata': '2016',
}


def parse_ris_file(ris_path):
    """Parse RIS file and return list of entries."""
    entries = []
    current_entry = {}
    current_authors = []
    current_lines = []

    with open(ris_path, 'r', encoding='utf-8') as f:
        for line in f:
            original_line = line
            line_stripped = line.rstrip('\n\r')

            match = re.match(r'^([A-Z][A-Z0-9])  - (.*)$', line_stripped)
            if match:
                tag, value = match.groups()

                if tag == 'TY':
                    if current_entry:
                        current_entry['authors'] = current_authors
                        current_entry['raw_lines'] = current_lines
                        entries.append(current_entry)
                    current_entry = {'type': value}
                    current_authors = []
                    current_lines = [original_line]
                elif tag == 'ER':
                    current_lines.append(original_line)
                    current_entry['authors'] = current_authors
                    current_entry['raw_lines'] = current_lines
                    entries.append(current_entry)
                    current_entry = {}
                    current_authors = []
                    current_lines = []
                elif tag == 'AU':
                    current_authors.append(value)
                    current_lines.append(original_line)
                elif tag == 'PY':
                    current_entry['year'] = value.strip()
                    current_entry['year_line_idx'] = len(current_lines)
                    current_lines.append(original_line)
                elif tag == 'DA':
                    current_entry['da_line_idx'] = len(current_lines)
                    current_lines.append(original_line)
                elif tag == 'TI':
                    current_entry['title'] = value
                    current_lines.append(original_line)
                else:
                    current_lines.append(original_line)
            else:
                current_lines.append(original_line)

    return entries


def normalize_title(title):
    """Normalize title for comparison."""
    return title.lower().strip()


def get_correct_year(title):
    """Check if title has a known year correction."""
    title_lower = normalize_title(title)
    for pattern, correct_year in YEAR_CORRECTIONS.items():
        if pattern in title_lower:
            return correct_year
    return None


def fix_entry_year(entry, correct_year):
    """Fix the year in an entry's raw lines."""
    new_lines = []
    for i, line in enumerate(entry['raw_lines']):
        if line.startswith('PY  - '):
            new_lines.append(f'PY  - {correct_year}\n')
        elif line.startswith('DA  - '):
            # Also fix DA field if present
            # Keep the month/day if present, just fix year
            match = re.match(r'DA  - (\d{4})(/.*)?', line.strip())
            if match:
                rest = match.group(2) if match.group(2) else '///'
                new_lines.append(f'DA  - {correct_year}{rest}\n')
            else:
                new_lines.append(line)
        else:
            new_lines.append(line)
    entry['raw_lines'] = new_lines
    entry['year'] = correct_year
    return entry


def main():
    ris_path = '/Users/clipo/PycharmProjects/ref-gettr/book_references_cleaned.ris'
    output_path = '/Users/clipo/PycharmProjects/ref-gettr/book_references_final.ris'
    fix_log = '/Users/clipo/PycharmProjects/ref-gettr/year_fixes_log.txt'

    print("Parsing RIS file...")
    entries = parse_ris_file(ris_path)
    print(f"Found {len(entries)} entries")

    # Track fixes
    fixes_made = []

    # Group by normalized title to handle duplicates
    by_title = defaultdict(list)
    for entry in entries:
        title = entry.get('title', '')
        title_norm = normalize_title(title)
        # Create a simplified key
        title_key = re.sub(r'[^\w\s]', '', title_norm)
        title_key = ' '.join(title_key.split())[:50]  # First 50 chars
        by_title[title_key].append(entry)

    # Fix years and remove duplicates
    final_entries = []
    seen_titles = set()

    for entry in entries:
        title = entry.get('title', '')
        title_norm = normalize_title(title)
        title_key = re.sub(r'[^\w\s]', '', title_norm)
        title_key = ' '.join(title_key.split())[:50]

        # Check for year correction
        correct_year = get_correct_year(title)
        original_year = entry.get('year', '')

        if correct_year and original_year != correct_year:
            fixes_made.append({
                'title': title,
                'original_year': original_year,
                'correct_year': correct_year,
                'authors': entry.get('authors', [])
            })
            entry = fix_entry_year(entry, correct_year)

        # Skip duplicates (keep first occurrence with correct year)
        if title_key in seen_titles:
            continue

        seen_titles.add(title_key)
        final_entries.append(entry)

    print(f"\nYear corrections made: {len(fixes_made)}")
    print(f"Final entries after deduplication: {len(final_entries)}")

    # Write corrected RIS file
    print(f"\nWriting corrected RIS to {output_path}...")
    with open(output_path, 'w', encoding='utf-8') as f:
        for entry in final_entries:
            f.write(''.join(entry['raw_lines']))
            f.write('\n')

    # Write fix log
    print(f"Writing fix log to {fix_log}...")
    with open(fix_log, 'w', encoding='utf-8') as f:
        f.write("YEAR CORRECTIONS LOG\n")
        f.write("=" * 80 + "\n\n")
        f.write(f"Total corrections made: {len(fixes_made)}\n\n")

        for fix in fixes_made:
            f.write(f"\nTitle: {fix['title']}\n")
            f.write(f"Authors: {', '.join(fix['authors'][:2])}\n")
            f.write(f"Changed: {fix['original_year']} -> {fix['correct_year']}\n")
            f.write("-" * 40 + "\n")

    print("\nDone!")

    # Print summary of fixes
    print("\n" + "=" * 60)
    print("YEAR CORRECTIONS SUMMARY")
    print("=" * 60)
    for fix in fixes_made[:20]:
        print(f"  {fix['original_year']} -> {fix['correct_year']}: {fix['title'][:50]}...")


if __name__ == '__main__':
    main()
