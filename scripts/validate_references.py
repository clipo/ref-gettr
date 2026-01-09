#!/usr/bin/env python3
"""
Validate RIS references and find duplicates/potential issues.
"""

import re
import os
from collections import defaultdict
from docx import Document


def parse_ris_file(ris_path):
    """Parse RIS file and return list of entries."""
    entries = []
    current_entry = {}
    current_authors = []
    line_start = 0

    with open(ris_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    for i, line in enumerate(lines):
        line = line.rstrip('\n\r')
        if not line.strip():
            continue

        match = re.match(r'^([A-Z][A-Z0-9])  - (.*)$', line)
        if match:
            tag, value = match.groups()

            if tag == 'TY':
                if current_entry:
                    current_entry['authors'] = current_authors
                    current_entry['line_end'] = i
                    entries.append(current_entry)
                current_entry = {'type': value, 'raw_lines': [line], 'line_start': i + 1}
                current_authors = []
            elif tag == 'ER':
                current_entry['raw_lines'].append(line)
                current_entry['authors'] = current_authors
                current_entry['line_end'] = i + 1
                entries.append(current_entry)
                current_entry = {}
                current_authors = []
            elif tag == 'AU':
                current_authors.append(value)
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'PY':
                current_entry['year'] = value.strip()
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'TI':
                current_entry['title'] = value
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'T2':
                current_entry['journal'] = value
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'VL':
                current_entry['volume'] = value
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'SP':
                current_entry['start_page'] = value
                if current_entry:
                    current_entry['raw_lines'].append(line)
            elif tag == 'DO':
                current_entry['doi'] = value
                if current_entry:
                    current_entry['raw_lines'].append(line)
            else:
                if current_entry:
                    current_entry['raw_lines'].append(line)
        else:
            if current_entry and current_entry.get('raw_lines'):
                current_entry['raw_lines'].append(line)

    return entries


def extract_author_lastname(author_str):
    """Extract last name from author string."""
    if ',' in author_str:
        return author_str.split(',')[0].strip()
    parts = author_str.split()
    if parts:
        return parts[0].strip()
    return author_str.strip()


def normalize_name(name):
    """Normalize author name for matching."""
    name = name.strip().lower()
    replacements = {
        'á': 'a', 'à': 'a', 'ä': 'a', 'â': 'a', 'ã': 'a',
        'é': 'e', 'è': 'e', 'ë': 'e', 'ê': 'e',
        'í': 'i', 'ì': 'i', 'ï': 'i', 'î': 'i',
        'ó': 'o', 'ò': 'o', 'ö': 'o', 'ô': 'o', 'õ': 'o',
        'ú': 'u', 'ù': 'u', 'ü': 'u', 'û': 'u',
        'ñ': 'n', 'ç': 'c',
    }
    for old, new in replacements.items():
        name = name.replace(old, new)
    return name


def get_author_year_key(entry):
    """Get normalized author+year key for an entry."""
    authors = entry.get('authors', [])
    year = entry.get('year', '')
    if not authors or not year:
        return None
    first_author = normalize_name(extract_author_lastname(authors[0]))
    return (first_author, year)


def find_duplicates(entries):
    """Find duplicate entries based on author+year+title similarity."""
    duplicates = []

    # Group by author+year
    by_author_year = defaultdict(list)
    for entry in entries:
        key = get_author_year_key(entry)
        if key:
            by_author_year[key].append(entry)

    # Check for duplicates within each group
    for key, group in by_author_year.items():
        if len(group) > 1:
            # Check if titles are similar or if there are year discrepancies
            duplicates.append({
                'author_year': key,
                'entries': group
            })

    return duplicates


def find_potential_issues(entries):
    """Find entries that might be hallucinated or have issues."""
    issues = []

    for entry in entries:
        entry_issues = []

        # Check for suspicious patterns
        title = entry.get('title', '')
        authors = entry.get('authors', [])
        year = entry.get('year', '')
        journal = entry.get('journal', '')

        # Missing critical fields for journal articles
        if entry.get('type') == 'JOUR':
            if not entry.get('volume') and not entry.get('doi'):
                entry_issues.append("Journal article missing volume and DOI")
            if not entry.get('start_page') and not entry.get('doi'):
                entry_issues.append("Journal article missing page numbers and DOI")

        # Generic/vague titles that might indicate hallucination
        vague_patterns = [
            r'^New approaches',
            r'^Recent advances',
            r'^A study of',
            r'^An analysis of',
            r'^The archaeology of.*new',
        ]
        for pattern in vague_patterns:
            if re.search(pattern, title, re.IGNORECASE):
                entry_issues.append(f"Potentially vague/generic title pattern: {pattern}")
                break

        if entry_issues:
            issues.append({
                'entry': entry,
                'issues': entry_issues
            })

    return issues


def find_year_discrepancies(entries):
    """Find entries where same title/authors appear with different years."""
    discrepancies = []

    # Group by normalized title
    by_title = defaultdict(list)
    for entry in entries:
        title = entry.get('title', '').lower().strip()
        # Normalize title - remove punctuation
        title_norm = re.sub(r'[^\w\s]', '', title)
        title_norm = ' '.join(title_norm.split())
        if len(title_norm) > 20:  # Only consider titles with enough content
            by_title[title_norm].append(entry)

    for title, group in by_title.items():
        years = set(e.get('year', '') for e in group)
        if len(years) > 1 and '' not in years:
            discrepancies.append({
                'title': group[0].get('title', ''),
                'years': list(years),
                'entries': group
            })

    return discrepancies


def find_citations_for_entry(entry, chapters_dir):
    """Find where an entry is cited in the chapters."""
    citations = []
    authors = entry.get('authors', [])
    year = entry.get('year', '')

    if not authors or not year:
        return citations

    # Get first author last name
    first_author = extract_author_lastname(authors[0])

    chapter_files = sorted([
        os.path.join(chapters_dir, f)
        for f in os.listdir(chapters_dir)
        if f.endswith('.docx') and f.startswith('Chapter')
    ])

    for chapter_file in chapter_files:
        chapter_name = os.path.basename(chapter_file)
        doc = Document(chapter_file)

        for i, para in enumerate(doc.paragraphs):
            text = para.text
            # Look for author+year pattern
            pattern = rf'{re.escape(first_author)}.*?{year}'
            if re.search(pattern, text, re.IGNORECASE):
                citations.append({
                    'chapter': chapter_name,
                    'paragraph': i + 1,
                    'context': text[:200]
                })

    return citations


def main():
    ris_path = '/Users/clipo/PycharmProjects/ref-gettr/book_references.ris'
    chapters_dir = '/Users/clipo/PycharmProjects/ref-gettr/chapters'
    output_report = '/Users/clipo/PycharmProjects/ref-gettr/reference_issues_report.txt'

    print("Parsing RIS file...")
    entries = parse_ris_file(ris_path)
    print(f"Found {len(entries)} entries")

    print("\nFinding duplicates...")
    duplicates = find_duplicates(entries)
    print(f"Found {len(duplicates)} author+year combinations with multiple entries")

    print("\nFinding year discrepancies...")
    discrepancies = find_year_discrepancies(entries)
    print(f"Found {len(discrepancies)} titles with different years")

    print("\nFinding potential issues...")
    issues = find_potential_issues(entries)
    print(f"Found {len(issues)} entries with potential issues")

    # Write report
    print(f"\nWriting report to {output_report}...")
    with open(output_report, 'w', encoding='utf-8') as f:
        f.write("REFERENCE ISSUES REPORT\n")
        f.write("=" * 80 + "\n\n")

        # Year discrepancies first (most likely to be errors)
        f.write("YEAR DISCREPANCIES (Same title, different years)\n")
        f.write("-" * 80 + "\n")
        f.write("These entries have the same title but different publication years.\n")
        f.write("One of the years is likely incorrect.\n\n")

        for disc in discrepancies:
            f.write(f"\nTitle: {disc['title']}\n")
            f.write(f"Years found: {', '.join(disc['years'])}\n")
            for entry in disc['entries']:
                f.write(f"\n  Entry (Year: {entry.get('year', 'N/A')}, Line {entry.get('line_start', '?')}):\n")
                f.write(f"    Authors: {', '.join(entry.get('authors', []))}\n")
                f.write(f"    Journal: {entry.get('journal', 'N/A')}\n")
                # Find citations
                cites = find_citations_for_entry(entry, chapters_dir)
                if cites:
                    f.write(f"    Cited in manuscript ({len(cites)} times):\n")
                    for cite in cites[:3]:
                        f.write(f"      - {cite['chapter']}, paragraph {cite['paragraph']}\n")
                    if len(cites) > 3:
                        f.write(f"      ... and {len(cites) - 3} more\n")

        # Duplicate author+year combinations
        f.write("\n\n" + "=" * 80 + "\n")
        f.write("DUPLICATE AUTHOR+YEAR COMBINATIONS\n")
        f.write("-" * 80 + "\n")
        f.write("These entries have the same first author and year.\n")
        f.write("Review to ensure these are distinct works.\n\n")

        for dup in duplicates[:50]:  # Limit to first 50
            author, year = dup['author_year']
            f.write(f"\n{author.title()} ({year}) - {len(dup['entries'])} entries:\n")
            for entry in dup['entries']:
                f.write(f"\n  Title: {entry.get('title', 'N/A')[:80]}...\n")
                f.write(f"  Line: {entry.get('line_start', '?')}\n")
                f.write(f"  Journal: {entry.get('journal', 'N/A')}\n")

        # Potential issues
        f.write("\n\n" + "=" * 80 + "\n")
        f.write("ENTRIES WITH POTENTIAL ISSUES\n")
        f.write("-" * 80 + "\n")
        f.write("These entries have patterns that might indicate problems.\n\n")

        for issue in issues:
            entry = issue['entry']
            f.write(f"\nTitle: {entry.get('title', 'N/A')}\n")
            f.write(f"Authors: {', '.join(entry.get('authors', []))}\n")
            f.write(f"Year: {entry.get('year', 'N/A')}\n")
            f.write(f"Line in RIS: {entry.get('line_start', '?')}\n")
            f.write(f"Issues:\n")
            for iss in issue['issues']:
                f.write(f"  - {iss}\n")
            # Find citations
            cites = find_citations_for_entry(entry, chapters_dir)
            if cites:
                f.write(f"Cited in manuscript ({len(cites)} times):\n")
                for cite in cites[:3]:
                    f.write(f"  - {cite['chapter']}, paragraph {cite['paragraph']}\n")
                    f.write(f"    Context: \"{cite['context']}...\"\n")

    print("Done!")

    # Also specifically search for the known problematic entry
    print("\n" + "=" * 60)
    print("SPECIFIC CHECK: 'The archaeology of statues' entry")
    print("=" * 60)
    for entry in entries:
        if 'archaeology of statues' in entry.get('title', '').lower():
            print(f"\nFound entry:")
            print(f"  Title: {entry.get('title')}")
            print(f"  Authors: {entry.get('authors')}")
            print(f"  Year: {entry.get('year')}")
            print(f"  Journal: {entry.get('journal')}")
            print(f"  Line in RIS: {entry.get('line_start')}")
            cites = find_citations_for_entry(entry, chapters_dir)
            print(f"  Cited {len(cites)} times in manuscript")
            for cite in cites[:5]:
                print(f"    - {cite['chapter']}, paragraph {cite['paragraph']}")


if __name__ == '__main__':
    main()
