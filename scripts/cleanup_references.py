#!/usr/bin/env python3
"""
Clean up RIS file by removing hallucinated entries and fixing duplicates.
"""

import re
import os
from collections import defaultdict
from docx import Document


# Known hallucinated or incorrect entries to REMOVE
ENTRIES_TO_REMOVE = [
    {
        'title_contains': 'The archaeology of statues: New approaches',
        'reason': 'Hallucinated reference - this paper does not exist'
    },
]

# Known year corrections (correct year for each title)
YEAR_CORRECTIONS = {
    'collapse: how societies choose to fail or succeed': '2005',  # Diamond's book
    'the mystery of easter island: the story of an expedition': '1919',  # Routledge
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
            line = line.rstrip('\n\r')

            match = re.match(r'^([A-Z][A-Z0-9])  - (.*)$', line)
            if match:
                tag, value = match.groups()

                if tag == 'TY':
                    if current_entry:
                        current_entry['authors'] = current_authors
                        current_entry['raw_text'] = ''.join(current_lines)
                        entries.append(current_entry)
                    current_entry = {'type': value}
                    current_authors = []
                    current_lines = [original_line]
                elif tag == 'ER':
                    current_lines.append(original_line)
                    current_entry['authors'] = current_authors
                    current_entry['raw_text'] = ''.join(current_lines)
                    entries.append(current_entry)
                    current_entry = {}
                    current_authors = []
                    current_lines = []
                elif tag == 'AU':
                    current_authors.append(value)
                    current_lines.append(original_line)
                elif tag == 'PY':
                    current_entry['year'] = value.strip()
                    current_lines.append(original_line)
                elif tag == 'TI':
                    current_entry['title'] = value
                    current_lines.append(original_line)
                elif tag == 'T2':
                    current_entry['journal'] = value
                    current_lines.append(original_line)
                else:
                    current_lines.append(original_line)
            else:
                current_lines.append(original_line)

    return entries


def extract_author_lastname(author_str):
    if ',' in author_str:
        return author_str.split(',')[0].strip()
    parts = author_str.split()
    if parts:
        return parts[0].strip()
    return author_str.strip()


def normalize_name(name):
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


def normalize_title(title):
    """Normalize title for comparison."""
    title = title.lower().strip()
    title = re.sub(r'[^\w\s]', '', title)
    return ' '.join(title.split())


def should_remove_entry(entry):
    """Check if entry should be removed."""
    title = entry.get('title', '').lower()
    for removal in ENTRIES_TO_REMOVE:
        if removal['title_contains'].lower() in title:
            return True, removal['reason']
    return False, None


def find_citations_for_entry(entry, chapters_dir):
    """Find where an entry is cited in the chapters."""
    citations = []
    authors = entry.get('authors', [])
    year = entry.get('year', '')

    if not authors or not year:
        return citations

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
            pattern = rf'{re.escape(first_author)}.*?{year}'
            if re.search(pattern, text, re.IGNORECASE):
                citations.append({
                    'chapter': chapter_name,
                    'paragraph': i + 1,
                    'context': text[:300]
                })

    return citations


def main():
    ris_path = '/Users/clipo/PycharmProjects/ref-gettr/book_references.ris'
    chapters_dir = '/Users/clipo/PycharmProjects/ref-gettr/chapters'
    output_ris = '/Users/clipo/PycharmProjects/ref-gettr/book_references_cleaned.ris'
    fix_report = '/Users/clipo/PycharmProjects/ref-gettr/manuscript_fixes_needed.txt'

    print("Parsing RIS file...")
    entries = parse_ris_file(ris_path)
    print(f"Found {len(entries)} entries")

    # Track entries to remove and manuscript locations
    removed_entries = []
    duplicate_removals = []
    kept_entries = []

    # Group by normalized title to find duplicates
    by_title = defaultdict(list)
    for entry in entries:
        title_norm = normalize_title(entry.get('title', ''))
        by_title[title_norm].append(entry)

    # Process entries
    seen_titles = set()
    for entry in entries:
        title = entry.get('title', '')
        title_norm = normalize_title(title)

        # Check if should remove
        should_remove, reason = should_remove_entry(entry)
        if should_remove:
            cites = find_citations_for_entry(entry, chapters_dir)
            removed_entries.append({
                'entry': entry,
                'reason': reason,
                'citations': cites
            })
            continue

        # Check for duplicates
        if title_norm in seen_titles:
            # This is a duplicate - check if we should keep it or the previous one
            duplicate_removals.append({
                'entry': entry,
                'reason': 'Duplicate entry'
            })
            continue

        seen_titles.add(title_norm)
        kept_entries.append(entry)

    print(f"\nRemoved {len(removed_entries)} hallucinated entries")
    print(f"Removed {len(duplicate_removals)} duplicate entries")
    print(f"Kept {len(kept_entries)} entries")

    # Write cleaned RIS file
    print(f"\nWriting cleaned RIS to {output_ris}...")
    with open(output_ris, 'w', encoding='utf-8') as f:
        for entry in kept_entries:
            f.write(entry['raw_text'])
            f.write('\n')

    # Write manuscript fix report
    print(f"Writing fix report to {fix_report}...")
    with open(fix_report, 'w', encoding='utf-8') as f:
        f.write("MANUSCRIPT FIXES NEEDED\n")
        f.write("=" * 80 + "\n\n")
        f.write("This report lists citations in your manuscript that need attention.\n\n")

        if removed_entries:
            f.write("=" * 80 + "\n")
            f.write("HALLUCINATED/INCORRECT REFERENCES\n")
            f.write("=" * 80 + "\n")
            f.write("These references do not exist and need to be removed or corrected.\n\n")

            for removal in removed_entries:
                entry = removal['entry']
                f.write(f"\n{'='*60}\n")
                f.write(f"REMOVED: {entry.get('title', 'N/A')}\n")
                f.write(f"Authors: {', '.join(entry.get('authors', []))}\n")
                f.write(f"Year: {entry.get('year', 'N/A')}\n")
                f.write(f"Reason: {removal['reason']}\n")
                f.write(f"\nThis citation appears in the manuscript {len(removal['citations'])} times:\n")
                f.write("-" * 60 + "\n")
                for cite in removal['citations']:
                    f.write(f"\nChapter: {cite['chapter']}\n")
                    f.write(f"Paragraph: {cite['paragraph']}\n")
                    f.write(f"Context:\n")
                    f.write(f"  \"{cite['context']}...\"\n")
                f.write("\n")

        # Also report on year discrepancies that need manual review
        f.write("\n" + "=" * 80 + "\n")
        f.write("YEAR DISCREPANCY SUMMARY\n")
        f.write("=" * 80 + "\n")
        f.write("Review these entries where the same work appears with different years.\n")
        f.write("Check the original source to confirm the correct publication year.\n\n")

        # Find year discrepancies
        for title_norm, group in by_title.items():
            if len(group) > 1:
                years = set(e.get('year', '') for e in group)
                if len(years) > 1:
                    f.write(f"\nTitle: {group[0].get('title', 'N/A')}\n")
                    f.write(f"Years found: {', '.join(sorted(years))}\n")
                    for entry in group:
                        f.write(f"  - {entry.get('year')}: Authors = {', '.join(entry.get('authors', [])[:2])}\n")

    print("\nDone!")
    print(f"\nCleaned RIS file: {output_ris}")
    print(f"Fix report: {fix_report}")


if __name__ == '__main__':
    main()
