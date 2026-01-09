#!/usr/bin/env python3
"""
Extract tables and figures with their captions from Word documents.
"""

import re
import os
from docx import Document
from docx.table import Table


def extract_tables_and_figures(docx_path):
    """Extract tables and figures from a Word document."""
    doc = Document(docx_path)
    chapter_name = os.path.basename(docx_path).replace('.docx', '')

    tables = []
    figures = []

    # Track paragraph numbers
    para_num = 0

    # First, find all tables in the document
    for i, table in enumerate(doc.tables):
        tables.append({
            'chapter': chapter_name,
            'table_num': i + 1,
            'rows': len(table.rows),
            'cols': len(table.columns),
            'caption': None,  # Will try to find caption
            'first_row_text': ' | '.join([cell.text[:50] for cell in table.rows[0].cells]) if table.rows else ''
        })

    # Now scan paragraphs for table captions, figure references, and figure captions
    for para in doc.paragraphs:
        para_num += 1
        text = para.text.strip()

        if not text:
            continue

        # Look for table captions (typically start with "Table X" or "Table X.")
        table_caption_match = re.match(r'^Table\s+(\d+(?:\.\d+)?)[.:]?\s*(.*)', text, re.IGNORECASE)
        if table_caption_match:
            table_num = table_caption_match.group(1)
            caption_text = table_caption_match.group(2) if table_caption_match.group(2) else text
            tables.append({
                'chapter': chapter_name,
                'table_id': table_num,
                'paragraph': para_num,
                'caption': text,
                'type': 'caption'
            })

        # Look for figure captions (typically start with "Figure X" or "Fig. X")
        figure_caption_match = re.match(r'^(?:Figure|Fig\.?)\s+(\d+(?:\.\d+)?)[.:]?\s*(.*)', text, re.IGNORECASE)
        if figure_caption_match:
            fig_num = figure_caption_match.group(1)
            caption_text = figure_caption_match.group(2) if figure_caption_match.group(2) else text
            figures.append({
                'chapter': chapter_name,
                'figure_id': fig_num,
                'paragraph': para_num,
                'caption': text,
                'type': 'caption'
            })

        # Also look for inline figure/table references to track what's mentioned
        # This helps identify figures that may be images without explicit captions

    return tables, figures


def main():
    # Use Google Drive shared folder - Oxford Books/Academic Book
    gdrive_base = '/Users/clipo/Library/CloudStorage/GoogleDrive-clipo@binghamton.edu/Shared drives/Hunt-Lipo/Oxford Books/Academic Book'
    output_file = '/Users/clipo/PycharmProjects/ref-gettr/output/reports/TABLES_AND_FIGURES.md'

    # Get all chapter files from Google Drive "Ch *" folders
    chapter_files = []
    for folder in sorted(os.listdir(gdrive_base)):
        if folder.startswith('Ch ') and os.path.isdir(os.path.join(gdrive_base, folder)):
            folder_path = os.path.join(gdrive_base, folder)
            for f in os.listdir(folder_path):
                if f.endswith('.docx') and f.startswith('Chapter') and not f.startswith('~$'):
                    chapter_files.append(os.path.join(folder_path, f))
    chapter_files.sort()

    all_tables = []
    all_figures = []

    print("Extracting tables and figures from chapters...")

    for chapter_file in chapter_files:
        chapter_name = os.path.basename(chapter_file).replace('.docx', '')
        print(f"  Processing {chapter_name}...")

        tables, figures = extract_tables_and_figures(chapter_file)
        all_tables.extend(tables)
        all_figures.extend(figures)

    print(f"\nFound {len(all_tables)} table entries")
    print(f"Found {len(all_figures)} figure entries")

    # Write output
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write("# Tables and Figures List\n\n")
        f.write(f"Generated from {len(chapter_files)} chapters\n\n")

        # Tables section
        f.write("---\n\n")
        f.write("# TABLES\n\n")
        f.write(f"**Total table entries found: {len(all_tables)}**\n\n")

        current_chapter = None
        for table in all_tables:
            if table['chapter'] != current_chapter:
                current_chapter = table['chapter']
                f.write(f"\n## {current_chapter}\n\n")

            if table.get('type') == 'caption':
                f.write(f"- **Table {table.get('table_id', '?')}** (Para {table.get('paragraph', '?')})\n")
                f.write(f"  - Caption: {table.get('caption', 'N/A')}\n\n")
            else:
                f.write(f"- **Embedded Table {table.get('table_num', '?')}**\n")
                f.write(f"  - Size: {table.get('rows', '?')} rows × {table.get('cols', '?')} columns\n")
                if table.get('first_row_text'):
                    f.write(f"  - Header: {table.get('first_row_text')[:100]}...\n\n")

        # Figures section
        f.write("\n---\n\n")
        f.write("# FIGURES\n\n")
        f.write(f"**Total figure entries found: {len(all_figures)}**\n\n")

        current_chapter = None
        for figure in all_figures:
            if figure['chapter'] != current_chapter:
                current_chapter = figure['chapter']
                f.write(f"\n## {current_chapter}\n\n")

            f.write(f"- **Figure {figure.get('figure_id', '?')}** (Para {figure.get('paragraph', '?')})\n")
            f.write(f"  - Caption: {figure.get('caption', 'N/A')}\n\n")

    print(f"\nOutput written to: {output_file}")

    # Also create simple CSV files
    tables_csv = '/Users/clipo/PycharmProjects/ref-gettr/output/reports/tables_list.csv'
    figures_csv = '/Users/clipo/PycharmProjects/ref-gettr/output/reports/figures_list.csv'

    with open(tables_csv, 'w', encoding='utf-8') as f:
        f.write("Chapter,Table ID,Paragraph,Caption\n")
        for table in all_tables:
            if table.get('type') == 'caption':
                caption = table.get('caption', '').replace('"', '""')
                f.write(f'"{table["chapter"]}","{table.get("table_id", "")}",{table.get("paragraph", "")},"{caption}"\n')

    with open(figures_csv, 'w', encoding='utf-8') as f:
        f.write("Chapter,Figure ID,Paragraph,Caption\n")
        for figure in all_figures:
            caption = figure.get('caption', '').replace('"', '""')
            f.write(f'"{figure["chapter"]}","{figure.get("figure_id", "")}",{figure.get("paragraph", "")},"{caption}"\n')

    print(f"CSV files written to: {tables_csv} and {figures_csv}")


if __name__ == '__main__':
    main()
