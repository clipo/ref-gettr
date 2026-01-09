#!/usr/bin/env python3
"""
Extract citations from Word documents and match them to RIS library references.
"""

import re
import os
from collections import defaultdict
from docx import Document


def parse_ris_file(ris_path):
    """Parse RIS file and return list of entries and lookup dictionary."""
    entries = []
    current_entry = {}
    current_authors = []

    with open(ris_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.rstrip('\n\r')
            if not line.strip():
                continue

            # Check for tag format: "TY  - value" or "AU  - value"
            match = re.match(r'^([A-Z][A-Z0-9])  - (.*)$', line)
            if match:
                tag, value = match.groups()

                if tag == 'TY':
                    # Start new entry
                    if current_entry:
                        current_entry['authors'] = current_authors
                        entries.append(current_entry)
                    current_entry = {'type': value, 'raw_lines': [line]}
                    current_authors = []
                elif tag == 'ER':
                    # End entry
                    current_entry['raw_lines'].append(line)
                    current_entry['authors'] = current_authors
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
                else:
                    if current_entry:
                        current_entry['raw_lines'].append(line)
            else:
                # Continuation of previous value
                if current_entry and current_entry.get('raw_lines'):
                    current_entry['raw_lines'].append(line)

    # Handle last entry if file doesn't end with ER
    if current_entry:
        current_entry['authors'] = current_authors
        entries.append(current_entry)

    return entries


def extract_author_lastname(author_str):
    """Extract last name from author string like 'Smith, John' or 'Smith, J.'"""
    if ',' in author_str:
        return author_str.split(',')[0].strip()
    parts = author_str.split()
    if parts:
        return parts[0].strip()
    return author_str.strip()


def normalize_name(name):
    """Normalize author name for matching."""
    # Remove accents and special characters for basic matching
    name = name.strip().lower()
    # Common variations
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


def build_reference_lookup(entries):
    """Build lookup dictionary from author+year to entries."""
    lookup = defaultdict(list)

    for entry in entries:
        year = entry.get('year', '')
        authors = entry.get('authors', [])

        if not year or not authors:
            continue

        # Extract all author last names
        lastnames = []
        for author in authors:
            lastname = extract_author_lastname(author)
            lastnames.append(normalize_name(lastname))

        # Create lookup keys for first author + year
        if lastnames:
            key = (lastnames[0], year)
            lookup[key].append(entry)

            # Also add for all other authors - they might be cited by any author
            for i, lastname in enumerate(lastnames[1:], 1):
                key = (lastname, year)
                if entry not in lookup[key]:
                    lookup[key].append(entry)

    return lookup


def extract_text_from_docx(docx_path):
    """Extract all text from a Word document with paragraph tracking."""
    doc = Document(docx_path)
    paragraphs = []

    for i, para in enumerate(doc.paragraphs):
        text = para.text
        if text.strip():
            paragraphs.append({
                'text': text,
                'paragraph_num': i + 1
            })

    return paragraphs


def clean_author_name(author):
    """Clean author name - remove possessive, trailing punctuation, etc."""
    author = author.strip()
    # Remove possessive 's or just trailing apostrophe
    author = re.sub(r"['']s?$", '', author)
    # Remove trailing punctuation
    author = re.sub(r'[.,;:]+$', '', author)
    return author.strip()


# Known book titles that get cited as if they're authors
BOOK_TITLE_TO_AUTHOR = {
    'collapse': ('Diamond', '2005'),
    'aku-aku': ('Heyerdahl', '1958'),
    'kon-tiki': ('Heyerdahl', '1950'),
    'civilisation': None,  # Skip - false positive
    'conflict': None,
    'democracy': None,
    'commons': None,
}


def find_citations_in_text(text):
    """Find all citations in text. Returns list of (author, year) tuples."""
    citations = []

    # Pattern 1: (Author Year) or (Author Year:page)
    # e.g., (Routledge 1919) or (Routledge 1919:238)
    pattern1 = r'\(([A-Z][a-zA-Z\-\']+(?:\s+(?:and|&)\s+[A-Z][a-zA-Z\-\']+)?)\s+(\d{4})[a-z]?(?::\d+(?:-\d+)?)?\)'

    def add_citation(author, year):
        """Add citation after cleaning and handling book titles."""
        author = clean_author_name(author)
        # Check if this is a known book title
        author_lower = author.lower()
        if author_lower in BOOK_TITLE_TO_AUTHOR:
            mapping = BOOK_TITLE_TO_AUTHOR[author_lower]
            if mapping is None:
                return  # Skip false positive
            author, year = mapping
        citations.append((author, year))

    for match in re.finditer(pattern1, text):
        author = match.group(1)
        year = match.group(2)
        # Handle "Author and Author" or "Author & Author"
        if ' and ' in author or ' & ' in author:
            parts = re.split(r'\s+(?:and|&)\s+', author)
            for part in parts:
                add_citation(part.strip(), year)
        else:
            add_citation(author.strip(), year)

    # Pattern 2: (Author1 and Author2 Year) - already handled above

    # Pattern 3: Author (Year) - author in sentence, year in parentheses
    # e.g., "Routledge (1919)" or "Routledge (1919:238)"
    pattern3 = r"([A-Z][a-zA-Z\-\'']+(?:\s+(?:and|&)\s+[A-Z][a-zA-Z\-\'']+)?)\s*\((\d{4})[a-z]?(?::\d+(?:-\d+)?)?\)"

    for match in re.finditer(pattern3, text):
        author = match.group(1)
        year = match.group(2)
        # Skip common false positives
        if author.lower().rstrip("'s") in ['figure', 'table', 'chapter', 'see', 'e.g', 'i.e', 'cf', 'ca', 'c', 'ad', 'bc', 'bp', 'cal']:
            continue
        if ' and ' in author or ' & ' in author:
            parts = re.split(r'\s+(?:and|&)\s+', author)
            for part in parts:
                add_citation(part.strip(), year)
        else:
            add_citation(author.strip(), year)

    # Pattern 4: (Author et al. Year) or (Author et al., Year)
    pattern4 = r'\(([A-Z][a-zA-Z\-\']+)\s+et\s+al\.?,?\s*(\d{4})[a-z]?(?::\d+(?:-\d+)?)?\)'

    for match in re.finditer(pattern4, text):
        author = match.group(1)
        year = match.group(2)
        add_citation(author.strip(), year)

    # Pattern 5: Author et al. (Year)
    pattern5 = r'([A-Z][a-zA-Z\-\']+)\s+et\s+al\.?\s*\((\d{4})[a-z]?(?::\d+(?:-\d+)?)?\)'

    for match in re.finditer(pattern5, text):
        author = match.group(1)
        year = match.group(2)
        add_citation(author.strip(), year)

    # Pattern 6: Multiple citations in parentheses: (Author Year; Author Year)
    pattern6 = r'\(([^()]+)\)'
    for match in re.finditer(pattern6, text):
        content = match.group(1)
        # Check if it contains semicolon-separated citations
        if ';' in content:
            parts = content.split(';')
            for part in parts:
                part = part.strip()
                # Try to match Author Year pattern
                sub_match = re.match(r"([A-Z][a-zA-Z\-\'']+(?:\s+(?:and|&)\s+[A-Z][a-zA-Z\-\'']+)?(?:\s+et\s+al\.?)?)\s*,?\s*(\d{4})[a-z]?(?::\d+(?:-\d+)?)?", part)
                if sub_match:
                    author = sub_match.group(1)
                    year = sub_match.group(2)
                    # Remove "et al." from author
                    author = re.sub(r'\s+et\s+al\.?', '', author)
                    if ' and ' in author or ' & ' in author:
                        parts2 = re.split(r'\s+(?:and|&)\s+', author)
                        for part2 in parts2:
                            add_citation(part2.strip(), year)
                    else:
                        add_citation(author.strip(), year)

    return citations


def match_citation_to_reference(author, year, lookup, entries):
    """Try to match a citation to a reference entry."""
    normalized_author = normalize_name(author)

    # Direct lookup
    key = (normalized_author, year)
    if key in lookup:
        matches = lookup[key]
        if len(matches) == 1:
            return matches[0], 'exact'
        else:
            return matches, 'multiple'

    # Try partial matching on author name
    partial_matches = []
    for entry in entries:
        entry_year = entry.get('year', '')
        if entry_year != year:
            continue

        for entry_author in entry.get('authors', []):
            entry_lastname = normalize_name(extract_author_lastname(entry_author))
            # Check if one is substring of other or they're similar
            if normalized_author in entry_lastname or entry_lastname in normalized_author:
                partial_matches.append(entry)
                break
            # Check for hyphenated names
            if '-' in entry_lastname or '-' in normalized_author:
                if entry_lastname.replace('-', '') == normalized_author.replace('-', ''):
                    partial_matches.append(entry)
                    break

    if len(partial_matches) == 1:
        return partial_matches[0], 'partial'
    elif len(partial_matches) > 1:
        return partial_matches, 'multiple_partial'

    return None, 'not_found'


def entry_to_ris(entry):
    """Convert entry back to RIS format string."""
    return '\n'.join(entry.get('raw_lines', [])) + '\n'


def get_entry_key(entry):
    """Get a unique key for an entry to check for duplicates."""
    authors = entry.get('authors', [])
    year = entry.get('year', '')
    title = entry.get('title', '')
    return (tuple(authors), year, title)


def main():
    # Use Google Drive shared folder - Oxford Books/Academic Book
    gdrive_base = '/Users/clipo/Library/CloudStorage/GoogleDrive-clipo@binghamton.edu/Shared drives/Hunt-Lipo/Oxford Books/Academic Book'
    ris_path = '/Users/clipo/PycharmProjects/ref-gettr/Rapa Nui Book Library.ris'
    output_ris = '/Users/clipo/PycharmProjects/ref-gettr/output/book_references_extracted.ris'
    missing_report = '/Users/clipo/PycharmProjects/ref-gettr/output/reports/missing_references.txt'

    print("Parsing RIS library...")
    entries = parse_ris_file(ris_path)
    print(f"Found {len(entries)} entries in RIS library")

    lookup = build_reference_lookup(entries)
    print(f"Built lookup with {len(lookup)} unique author+year combinations")

    # Get all chapter files from Google Drive "Ch *" folders
    chapter_files = []
    for folder in sorted(os.listdir(gdrive_base)):
        if folder.startswith('Ch ') and os.path.isdir(os.path.join(gdrive_base, folder)):
            folder_path = os.path.join(gdrive_base, folder)
            for f in os.listdir(folder_path):
                if f.endswith('.docx') and f.startswith('Chapter') and not f.startswith('~$'):
                    chapter_files.append(os.path.join(folder_path, f))
    chapter_files.sort()

    print(f"\nFound {len(chapter_files)} chapter files")

    # Track all found citations and matched references
    all_citations = []  # (chapter, paragraph, author, year, context)
    matched_entries = {}  # entry_key -> entry
    missing_citations = []  # (chapter, paragraph, author, year, context, match_status)
    ambiguous_citations = []  # Citations with multiple possible matches

    for chapter_file in chapter_files:
        chapter_name = os.path.basename(chapter_file)
        print(f"\nProcessing {chapter_name}...")

        paragraphs = extract_text_from_docx(chapter_file)
        chapter_citations = 0

        for para in paragraphs:
            text = para['text']
            para_num = para['paragraph_num']

            citations = find_citations_in_text(text)

            for author, year in citations:
                chapter_citations += 1
                all_citations.append((chapter_name, para_num, author, year, text[:100]))

                # Try to match
                result, status = match_citation_to_reference(author, year, lookup, entries)

                if status == 'exact' or status == 'partial':
                    key = get_entry_key(result)
                    if key not in matched_entries:
                        matched_entries[key] = result
                elif status == 'multiple' or status == 'multiple_partial':
                    # Store for manual review
                    ambiguous_citations.append({
                        'chapter': chapter_name,
                        'paragraph': para_num,
                        'author': author,
                        'year': year,
                        'context': text[:150],
                        'matches': result
                    })
                    # Add ALL matches - we de-duplicate by key anyway
                    for match in result:
                        key = get_entry_key(match)
                        if key not in matched_entries:
                            matched_entries[key] = match
                else:
                    missing_citations.append({
                        'chapter': chapter_name,
                        'paragraph': para_num,
                        'author': author,
                        'year': year,
                        'context': text[:150]
                    })

        print(f"  Found {chapter_citations} citations")

    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"Total citations found: {len(all_citations)}")
    print(f"Unique references matched: {len(matched_entries)}")
    print(f"Missing citations (not found in library): {len(missing_citations)}")
    print(f"Ambiguous citations (multiple matches): {len(ambiguous_citations)}")

    # Write output RIS file
    print(f"\nWriting matched references to {output_ris}...")
    with open(output_ris, 'w', encoding='utf-8') as f:
        for entry in matched_entries.values():
            f.write(entry_to_ris(entry))
            f.write('\n')

    print(f"Wrote {len(matched_entries)} references to RIS file")

    # Write missing citations report
    print(f"\nWriting missing citations report to {missing_report}...")
    with open(missing_report, 'w', encoding='utf-8') as f:
        f.write("MISSING REFERENCES REPORT\n")
        f.write("="*80 + "\n\n")
        f.write(f"Total missing citations: {len(missing_citations)}\n")
        f.write(f"Total ambiguous citations: {len(ambiguous_citations)}\n\n")

        # Group missing by unique author+year
        unique_missing = {}
        for m in missing_citations:
            key = (m['author'], m['year'])
            if key not in unique_missing:
                unique_missing[key] = []
            unique_missing[key].append(m)

        f.write(f"Unique missing author+year combinations: {len(unique_missing)}\n")
        f.write("="*80 + "\n\n")

        f.write("MISSING CITATIONS (grouped by author+year):\n")
        f.write("-"*80 + "\n\n")

        for (author, year), occurrences in sorted(unique_missing.items()):
            f.write(f"\n{author} ({year})\n")
            f.write(f"  Occurrences: {len(occurrences)}\n")
            f.write(f"  Locations:\n")
            for occ in occurrences[:3]:  # Show first 3 occurrences
                f.write(f"    - {occ['chapter']}, paragraph {occ['paragraph']}\n")
                f.write(f"      Context: \"{occ['context']}...\"\n")
            if len(occurrences) > 3:
                f.write(f"    ... and {len(occurrences) - 3} more occurrences\n")

        if ambiguous_citations:
            f.write("\n\n" + "="*80 + "\n")
            f.write("AMBIGUOUS CITATIONS (multiple possible matches):\n")
            f.write("-"*80 + "\n\n")

            for amb in ambiguous_citations[:20]:  # Show first 20
                f.write(f"\n{amb['author']} ({amb['year']})\n")
                f.write(f"  Location: {amb['chapter']}, paragraph {amb['paragraph']}\n")
                f.write(f"  Context: \"{amb['context']}...\"\n")
                f.write(f"  Possible matches ({len(amb['matches'])}):\n")
                for match in amb['matches'][:3]:
                    f.write(f"    - {match.get('title', 'No title')[:60]}...\n")

    print(f"Wrote missing citations report")
    print("\nDone!")


if __name__ == '__main__':
    main()
