#!/usr/bin/env python3
"""
Find specific locations in manuscript where citations need to be fixed.
"""

import re
import os
from docx import Document

# Citations that need year corrections
# Note: Diamond 1995 is VALID - refers to Discover magazine article, not Collapse (2005)
YEAR_FIXES = [
    {
        # Note: "Lipo and Hunt 2009" is VALID (Asian Perspectives paper), only flag "Hunt and Lipo 2009"
        'search_patterns': [r'Hunt and Lipo[,\s]+2009', r'Hunt & Lipo[,\s]+2009'],
        'issue': 'Hunt & Lipo (2009) should be (2010)',
        'context': '"Ecological catastrophe" chapter in Questioning Collapse was published 2010'
    },
    {
        # Specific pattern - Hunt/Lipo directly followed by 2012 (not Morrison 2012, etc.)
        'search_patterns': [r'Hunt and Lipo[,\s]+2012', r'Hunt & Lipo[,\s]+2012', r'Lipo and Hunt[,\s]+2012', r'Lipo & Hunt[,\s]+2012'],
        'issue': 'Hunt & Lipo (2012) should be (2010)',
        'context': '"Ecological catastrophe" chapter - 2012 is SSRN date, book is 2010'
    },
    {
        'search_patterns': [r'Simpson.*2017', r'\(Simpson.*2017'],
        'issue': 'Simpson et al. (2017) should be (2018)',
        'context': 'Geochemical/radiometric moai quarry paper published 2018 in J. Pacific Archaeology'
    },
    {
        # Specific pattern - DiNapoli followed by 2018 within ~30 chars (same citation)
        'search_patterns': [r'DiNapoli[a-z,.\s]{0,25}2018'],
        'issue': 'DiNapoli et al. (2018) should be (2019)',
        'context': 'Ahu freshwater paper published January 2019 in PLOS ONE'
    },
    # Note: Mulrooney et al. 2010 is VALID - different paper from Mulrooney et al. 2009 "Myth of AD 1680"
    # Note: Mulrooney et al. 2014 is VALID - different paper from Mulrooney et al. 2009
    {
        # Specific pattern - Thomson directly followed by 1889 as citation year (not in report title)
        'search_patterns': [r'Thomson[,\s]+1889', r'Thomson \(1889\)', r'\(Thomson[,\s]+1889'],
        'issue': 'Thomson (1889) should be Thomson (1891)',
        'context': '"Te Pito te Henua" was published in 1891 Annual Report (data collected 1886)'
    },
]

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


def find_context(text, match_start, match_end, context_chars=100):
    """Extract context around a match."""
    start = max(0, match_start - context_chars)
    end = min(len(text), match_end + context_chars)

    context = text[start:end]
    if start > 0:
        context = "..." + context
    if end < len(text):
        context = context + "..."

    return context


def main():
    # Use Google Drive shared folder - Oxford Books/Academic Book
    gdrive_base = '/Users/clipo/Library/CloudStorage/GoogleDrive-clipo@binghamton.edu/Shared drives/Hunt-Lipo/Oxford Books/Academic Book'
    output_file = '/Users/clipo/PycharmProjects/ref-gettr/output/action_items/SPECIFIC_FIXES_BY_CHAPTER.md'

    # Get all chapter files from Google Drive "Ch *" folders
    chapter_files = []
    for folder in sorted(os.listdir(gdrive_base)):
        if folder.startswith('Ch ') and os.path.isdir(os.path.join(gdrive_base, folder)):
            folder_path = os.path.join(gdrive_base, folder)
            for f in os.listdir(folder_path):
                if f.endswith('.docx') and f.startswith('Chapter') and not f.startswith('~$'):
                    chapter_files.append(os.path.join(folder_path, f))
    chapter_files.sort()

    # Collect all fixes by chapter
    fixes_by_chapter = {}

    for chapter_file in chapter_files:
        chapter_name = os.path.basename(chapter_file).replace('.docx', '')
        paragraphs = extract_text_from_docx(chapter_file)

        chapter_fixes = []
        seen = set()  # Track (paragraph, issue) to avoid duplicates

        for para in paragraphs:
            text = para['text']
            para_num = para['paragraph_num']

            for fix in YEAR_FIXES:
                # Check if this issue already found in this paragraph
                key = (para_num, fix['issue'])
                if key in seen:
                    continue

                for pattern in fix['search_patterns']:
                    match = re.search(pattern, text, re.IGNORECASE)
                    if match:
                        context = find_context(text, match.start(), match.end(), 80)
                        chapter_fixes.append({
                            'paragraph': para_num,
                            'issue': fix['issue'],
                            'note': fix['context'],
                            'search_text': context,
                            'matched': match.group()
                        })
                        seen.add(key)
                        break  # Found this issue in this paragraph, move to next fix

        if chapter_fixes:
            fixes_by_chapter[chapter_name] = chapter_fixes

    # Write report
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("# Specific Fixes Needed By Chapter\n\n")
        f.write("Use Ctrl+F (or Cmd+F) with the **Search Text** to find each location in your document.\n\n")
        f.write("---\n\n")

        total_fixes = 0

        for chapter_name in sorted(fixes_by_chapter.keys()):
            fixes = fixes_by_chapter[chapter_name]
            f.write(f"## {chapter_name}\n\n")
            f.write(f"**{len(fixes)} fix(es) needed**\n\n")

            for i, fix in enumerate(fixes, 1):
                total_fixes += 1
                f.write(f"### Fix {i}\n\n")
                f.write(f"**Issue**: {fix['issue']}\n\n")
                f.write(f"**Paragraph**: {fix['paragraph']}\n\n")
                f.write(f"**Search Text** (copy this to find it):\n")
                f.write(f"```\n{fix['matched']}\n```\n\n")
                f.write(f"**Context**:\n")
                f.write(f"> {fix['search_text']}\n\n")
                f.write(f"**Note**: {fix['note']}\n\n")
                f.write("---\n\n")

        f.write(f"\n## Summary\n\n")
        f.write(f"**Total fixes needed**: {total_fixes}\n\n")
        f.write("| Chapter | Fixes |\n")
        f.write("|---------|-------|\n")
        for chapter_name in sorted(fixes_by_chapter.keys()):
            f.write(f"| {chapter_name} | {len(fixes_by_chapter[chapter_name])} |\n")

    print(f"Report written to: {output_file}")
    print(f"\nTotal fixes needed: {total_fixes}")
    print("\nFixes by chapter:")
    for chapter_name in sorted(fixes_by_chapter.keys()):
        print(f"  {chapter_name}: {len(fixes_by_chapter[chapter_name])}")


if __name__ == '__main__':
    main()
