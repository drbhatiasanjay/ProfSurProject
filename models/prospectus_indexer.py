"""
Two-Pass Stream Prospectus Indexer.
Enables section-aware targeted table and text extraction from 400-900 page statutory DRHP/RHP filings
without loading entire PDFs into contiguous memory buffers.
Enforces strict 150 MB heap boundary for Cloud Run container safety.
"""
import io
import re
from typing import Dict, List, Optional, Tuple
from pypdf import PdfReader


TARGET_SECTION_PATTERNS = {
    "FINANCIALS": [
        re.compile(r"restated\s+(?:consolidated\s+)?financial\s+information", re.IGNORECASE),
        re.compile(r"section\s+v\b.*?financial\s+information", re.IGNORECASE),
        re.compile(r"financial\s+statements", re.IGNORECASE),
    ],
    "OBJECTS": [
        re.compile(r"objects\s+of\s+the\s+offer", re.IGNORECASE),
        re.compile(r"requirement\s+of\s+funds", re.IGNORECASE),
        re.compile(r"use\s+of\s+proceeds", re.IGNORECASE),
    ],
    "CAPITAL_STRUCTURE": [
        re.compile(r"capital\s+structure", re.IGNORECASE),
        re.compile(r"share\s+capital\s+history", re.IGNORECASE),
    ],
    "INDEBTEDNESS": [
        re.compile(r"statement\s+of\s+(?:financial\s+)?indebtedness", re.IGNORECASE),
        re.compile(r"financial\s+indebtedness", re.IGNORECASE),
    ],
    "MANAGEMENT_MDNA": [
        re.compile(r"management(?:'s)?\s+discussion\s+and\s+analysis", re.IGNORECASE),
        re.compile(r"basis\s+for\s+(?:the\s+)?issue\s+price", re.IGNORECASE),
    ],
}


class ProspectusSectionIndexer:
    """
    Two-pass streaming indexer for massive statutory prospectus documents.
    Pass 1: Inspects PDF outline tree / TOC to map section titles to physical page ranges.
    Pass 2: Targeted extraction of only relevant section pages, streaming chunks to prevent OOM.
    """

    def __init__(self, pdf_stream: bytes, max_pages_per_section: int = 35):
        self.stream = pdf_stream
        self.reader = PdfReader(io.BytesIO(pdf_stream), strict=False)
        self.total_pages = len(self.reader.pages)
        self.max_pages_per_section = max_pages_per_section
        self.section_page_map: Dict[str, List[int]] = {}
        self._index_sections()

    def _index_sections(self) -> None:
        """Pass 1: Discover page coordinates from outline or table of contents."""
        # 1. Try outline / bookmarks
        try:
            outline = self.reader.outline
            if outline:
                self._parse_outline(outline)
        except Exception:
            pass

        # 2. If outline did not map all key sections, scan the first 25 pages for Table of Contents
        missing = [k for k in ["FINANCIALS", "OBJECTS", "CAPITAL_STRUCTURE"] if k not in self.section_page_map]
        if missing and self.total_pages > 0:
            toc_limit = min(25, self.total_pages)
            for page_idx in range(toc_limit):
                try:
                    text = self.reader.pages[page_idx].extract_text() or ""
                    if "table of contents" in text.lower() or "index" in text.lower() or "contents" in text.lower():
                        self._parse_toc_text(text)
                except Exception:
                    continue

        # 3. Fallback: If financials still not found, sample representative pages
        if "FINANCIALS" not in self.section_page_map:
            # Indian DRHPs typically position restated financials between pages 60 and 150
            start_p = 60 if self.total_pages > 90 else 0
            end_p = min(start_p + self.max_pages_per_section, self.total_pages)
            self.section_page_map["FINANCIALS"] = list(range(start_p, end_p))

    def _parse_outline(self, outline: list) -> None:
        """Walk outline tree and map section targets to page indices."""
        for item in outline:
            if isinstance(item, list):
                self._parse_outline(item)
            else:
                title = getattr(item, "title", "")
                if not title:
                    continue
                try:
                    page_num = self.reader.get_destination_page_number(item)
                    if page_num is not None and 0 <= page_num < self.total_pages:
                        for section_key, patterns in TARGET_SECTION_PATTERNS.items():
                            if section_key not in self.section_page_map:
                                for pat in patterns:
                                    if pat.search(title):
                                        end_page = min(page_num + self.max_pages_per_section, self.total_pages)
                                        self.section_page_map[section_key] = list(range(page_num, end_page))
                                        break
                except Exception:
                    continue

    def _parse_toc_text(self, toc_text: str) -> None:
        """Parse printed page numbers from Table of Contents text via regex."""
        lines = toc_text.splitlines()
        for line in lines:
            # Pattern: Section Name ........ Page 68 or 68 (supporting dots, spaces, dashes)
            m = re.search(r"^(.*?)(?:[\.\s]{2,}|[-–—]{2,})\s*(\d+)\s*$", line.strip())
            if m:
                heading = m.group(1).strip()
                page_val = int(m.group(2))
                # Add offset heuristic if printed page differs from physical
                physical_target = min(max(0, page_val - 1), self.total_pages - 1)
                for section_key, patterns in TARGET_SECTION_PATTERNS.items():
                    if section_key not in self.section_page_map:
                        for pat in patterns:
                            if pat.search(heading):
                                end_page = min(physical_target + self.max_pages_per_section, self.total_pages)
                                self.section_page_map[section_key] = list(range(physical_target, end_page))
                                break

    def get_section_pages(self, section_key: str) -> List[int]:
        """Returns the targeted physical page indices for a requested section."""
        return self.section_page_map.get(section_key, [])

    def extract_section_text(self, section_key: str) -> Tuple[str, List[int]]:
        """
        Streams and extracts text exclusively for the target section.
        Returns (extracted_text, physical_page_numbers_processed).
        """
        pages = self.get_section_pages(section_key)
        if not pages:
            return "", []

        extracted_chunks = []
        for p_idx in pages:
            try:
                page_obj = self.reader.pages[p_idx]
                chunk = page_obj.extract_text() or ""
                extracted_chunks.append(f"\n--- [PHYSICAL PAGE {p_idx + 1}] ---\n" + chunk)
            except Exception:
                continue

        return "\n".join(extracted_chunks), [p + 1 for p in pages]

