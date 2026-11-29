# -*- coding: utf-8 -*-
"""
models/pre_ipo_evaluator_contracts.py
=====================================
Pydantic v2 Typed Contracts for the 4-Block IPO Evaluator Framework:
1. Background & Norms (Formula, standards, thresholds)
2. Dynamic Detailed Interpretation (Polarity, economic narrative, citation, paired chart, indicators)
3. Call for Action (Underwriting action directive for Investment Committee)
4. What More is Required to Do (Missing data, blind spots, supplementary diligence checklist)
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum


class Polarity(str, Enum):
    POSITIVE_CONTRIBUTOR = "POSITIVE_CONTRIBUTOR"   # Green / Safe Moat
    NEUTRAL_MONITOR = "NEUTRAL_MONITOR"             # Cyan / Watchlist
    NEGATIVE_CONTRIBUTOR = "NEGATIVE_CONTRIBUTOR"   # Amber / Valuation Froth
    BLOCKING_RISK = "BLOCKING_RISK"                 # Red / Fatal Gate Violation


class LiteratureEvidenceCitation(BaseModel):
    citation_id: str
    short_tag: str                           # e.g. "[Beneish 1999]"
    formal_citation: str                     # e.g. "Beneish, M. D. (1999). 'The Detection of Earnings Manipulation'..."
    statutory_or_paper_quote: str            # Verbatim rule quote
    verified_cutoff: str                     # e.g. "M > -1.78"
    governing_body_or_journal: str           # e.g. "Financial Analysts Journal"
    downstream_module: str


class CitedInput(BaseModel):
    attribute_id: str
    label: str
    value_display: str
    page_number: int                         # Clickable jump to DRHP page
    bounding_box: List[float]                # [x0, y0, x1, y1] on PDF
    chapter_reference: str


class FrameworkBackground(BaseModel):
    framework_name: str                      # e.g. "Earnings Manipulation & Accrual Quality"
    governing_standard: str                  # e.g. "Beneish (1999) & SEBI ICDR Schedule VI"
    mathematical_formula: str                # Full formula equation
    industry_thresholds: Dict[str, str]      # {"Safe": "M <= -2.22", "Manipulator": "M > -1.78"}
    economic_concept: str                    # Economic mechanism description


class AnalyticalEvaluationBlock(BaseModel):
    metric_id: str
    polarity: Polarity
    
    # 1. Background & Norms
    background: FrameworkBackground
    
    # 2. Dynamic Detailed Interpretation
    headline: str                            # e.g. "Beneish M-Score = -2.48 · Clean Accruals"
    what_it_means: str                       # Multi-paragraph economic interpretation
    literature_citation: LiteratureEvidenceCitation
    cited_inputs: List[CitedInput] = Field(default_factory=list)
    paired_chart_type: str                   # "BAR_DISPERSION" | "WATERFALL" | "CONES" | "HEATMAP"
    key_indicators: Dict[str, Any] = Field(default_factory=dict) # {"mScore": -2.48, "sloanRatio": 0.024}
    
    # 3. Call for Action
    call_to_action: str                      # Concrete Investment Committee underwriting directive
    
    # 4. What More is Required to Do
    what_more_required: List[str] = Field(default_factory=list) # Checklist of missing data, blind spots, and pending tasks
