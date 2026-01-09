# Manuscript Update Checklist

## 1. CRITICAL: Remove Hallucinated Reference from Source Library

**Action**: Delete lines 20006-20018 from `Rapa Nui Book Library.ris`

The following entry does NOT exist and should be removed:
```
TY  - JOUR
TI  - The archaeology of statues: New approaches to the study of monumental architecture
AU  - Lipo, Carl P.
AU  - Hunt, Terry L.
T2  - Journal of Archaeological Method and Theory
PY  - 2016
```

**Note**: The manuscript citations mentioning "Lipo 2016" with "mata'a" or "morphometrics" are correctly citing the REAL paper "Weapons of war? Rapa Nui mata'a morphometric analyses" - no manuscript changes needed for those.

---

## 2. Fix Year Errors in Manuscript

Check these citations in your manuscript and correct the years if wrong:

| If you cite... | Change to... | Notes |
|----------------|--------------|-------|
| Diamond (1995) for "Collapse" | Diamond (2005) | Book published in 2005 |
| Hunt & Lipo (2009) or (2012) for "Ecocide" chapter | Hunt & Lipo (2010) | In "Questioning Collapse" |
| Simpson et al. (2017) for moai quarry geochemistry | Simpson et al. (2018) | J. Pacific Archaeology |
| DiNapoli et al. (2018) for ahu freshwater | DiNapoli et al. (2019) | PLOS ONE |
| Mulrooney et al. (2010) or (2014) for "Myth of AD 1680" | Mulrooney et al. (2009) | Rapa Nui Journal |
| Thomson (1889) for "Te Pito te Henua" | Thomson (1891) | Published in 1891 report |

---

## 3. Review Missing References (332 remaining)

Open `missing_references_updated.txt` and review each entry. For each:

### Option A: Citation is correct but reference missing from library
→ Find the full reference online and add it to your library

### Option B: Citation has a typo (wrong year or author spelling)
→ Fix the citation in the manuscript

### Option C: Citation refers to something that doesn't exist
→ Remove or replace the citation

### High-Priority Missing (cited 3+ times):
- Stevenson (1999) - 7 occurrences - verify this exists
- Navarro (2017) - 6 occurrences - couldn't find online
- Spriggs (2018) - 5 occurrences - verify specific paper
- Love (2000) - 5 occurrences - couldn't find online
- Stevenson (2002) - 4 occurrences - verify this exists
- Stein (2024) - 4 occurrences - very recent, may need DOI
- Millerstrom (2001) - 4 occurrences - verify spelling/year

---

## 4. Use the Cleaned Reference List

Replace your working reference list with:
**`book_references_final.ris`** (775 entries, cleaned and corrected)

This file has:
- ✅ Hallucinated entries removed
- ✅ Duplicate entries removed
- ✅ Year discrepancies corrected
- ✅ 40+ missing references added from online searches

---

## Quick Reference: Files Created

| File | Purpose |
|------|---------|
| `book_references_final.ris` | Your clean reference library |
| `missing_references_updated.txt` | Citations still needing attention |
| `manuscript_fixes_needed.txt` | Locations of hallucinated citation |
| `year_fixes_log.txt` | Log of year corrections made |
| `CLEANUP_SUMMARY.md` | Full documentation |

---

## Verification Steps

After making changes:

1. Re-run the extraction script to verify all citations now match:
   ```
   python3 extract_citations.py
   ```

2. Check that "Missing citations" count has decreased

3. Any remaining missing references need manual review
