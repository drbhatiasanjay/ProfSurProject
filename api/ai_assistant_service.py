"""
AI Financial Assistant Service for FastAPI / React 19 Backend.
Implements full parity with Streamlit Page 19 (19_ai_assistant.py) & Page 24 Guide:
- Researcher vs CFO mode + 9 curated corporate archetypes + 4-tier progressive ladder
- Provider-aware streaming (Gemini 2.5 Flash, Claude Sonnet, Ollama) with automatic fallback
- Fast-path Stata 18 SE execution with theory scorecard & literature citations
- Deterministic Covenant Pilot draft/confirm routing
- SQLite session & message persistence
"""

import json
import os
import time
import uuid
from typing import Any, Dict, Generator, List, Optional

import pandas as pd

import db
from models.covenant_chat import handle_query as covenant_handle_query
from models.econometric_literature_vault import get_relevant_vault_citations
from models.guide_data import AI_ASSISTANT_PROMPTS
from models.llm_adapters import (
    build_company_context,
    build_panel_context,
    classify_query,
    count_tokens,
    log_chat_query,
    normalize_assistant_chunk,
    normalize_assistant_response,
    parse_followup_chips,
    should_generate_chart,
    stream_anthropic,
    stream_gemini_agent,
    stream_ollama,
    stream_with_fallback,
)
from models.runtime_config import get_gemini_api_key
from models.stata_engine import execute_stata_command


_FEATURED_CODES = [
    100632,  # Infosys (IT Services / Cash Rich / Low Debt)
    248136,  # Tata Steel (Steel / Heavy Cyclical Capex / Tangibility)
    34162,   # Bharti Airtel (Telecom / High Leverage / Spectrum Debt)
    395047,  # InterGlobe Aviation - IndiGo (Aviation / Operating Leases)
    239726,  # Sun Pharmaceutical Inds. (Pharma / IP-Heavy)
    196667,  # Reliance Industries
    136444,  # Mahindra & Mahindra
    97066,   # ITC Ltd.
    125123,  # UltraTech Cement
]

_STATA_VERBS = (
    "twoway", "xtset", "xtreg", "lgraph", "regress", "reg ", "summarize", "sum ",
    "tabstat", "pwcorr", "correlate", "corr ", "hausman", "estat", "estimates",
    "esttab", "coefplot", "scatter", "histogram", "hist ", "export", "thesis",
    "tabulate", "tab ", "graph box", "box ", "graph hbox", "xttest0", "xtserial",
    "margins", "marginsplot",
)

_FALLBACK_CHIPS = {
    "Researcher": [
        "What is the mean leverage across all life stages?",
        "Explain the theoretical mechanism behind this result — pecking order vs trade-off.",
        "How does leverage differ across industries?",
    ],
    "CFO": [
        "How does my company's leverage compare to industry peers?",
        "What is the practical implication of this for capital structure decisions?",
        "Run +150 bps rate hike stress test on ICR covenant headroom",
    ],
}

_CHART_INSTRUCTION = (
    "\n\nVISUALIZATION INSTRUCTIONS:\n"
    "When the user requests a chart, plot, graph, or visual representation, provide your table and analytical explanation in markdown, and ALWAYS include an embedded JSON chart specification in this exact format:\n"
    "```json\n"
    "{\n"
    '  "chart_type": "line",\n'
    '  "title": "<Chart Title>",\n'
    '  "x_axis_label": "<X Axis Label>",\n'
    '  "y_axis_label": "<Y Axis Label>",\n'
    '  "categories": ["2001", "2002", "2003"],\n'
    '  "series": [{"name": "<Series Name>", "values": [10.0, 12.0, 11.5]}]\n'
    "}\n"
    "```\n"
    "Allowed chart_types: 'line', 'bar', 'scatter', 'box', 'histogram'.\n"
)

_FOLLOWUP_INSTRUCTION = (
    "\n\n---\nAfter your answer, on a new line output exactly:\n"
    'FOLLOWUPS_JSON: {"followups":["<specific stat or number question>?","<theory or mechanism question>?","<one focused industry, time-period, or peer comparison question>?"]}\n'
    "Replace each placeholder with one real follow-up question. Output ONLY that line after your answer."
)

# Per-session covenant pilot conversation state
_COVENANT_STATES: Dict[str, Dict[str, Any]] = {}


def _map_panel_mode(panel: str) -> str:
    low = (panel or "").lower()
    if "thesis" in low:
        return "thesis"
    if "sept26" in low or "bf2001" in low:
        return "bf2001-25_Sept26"
    if "april26" in low:
        return "run3"
    if "us" in low:
        return "us_av_2024"
    return "latest"


def get_cfo_scenario_ladder(comp_code: int, comp_name: str, ind_name: str) -> List[Dict[str, str]]:
    cname = (comp_name or "our company").strip()
    cind = (ind_name or "the industry").strip()
    if comp_code == 100632 or "Infosys" in cname:
        return [
            {
                "tier": "Tier 1: Simple",
                "badge": "1. Simple",
                "title": "Baseline Structure & Dickinson Stage",
                "desc": "Assess Infosys's near-zero leverage (4.2%), Dickinson cash flow stage, and cash reserves relative to IT peers.",
                "query": f"As CFO of {cname}, analyze our baseline capital structure and cash-flow profile in {cind}. What Dickinson lifecycle stage are we currently in, and how does our 4.2% leverage compare to the IT software industry median?",
            },
            {
                "tier": "Tier 2: Medium",
                "badge": "2. Medium",
                "title": "Peer Benchmark & Tax Shields",
                "desc": "Compare 34.2% ROA and low leverage against direct peers TCS and Wipro; evaluate tax shields vs financial flexibility.",
                "query": f"Benchmark {cname}'s leverage (4.2%) and ROA (33.4%) against direct peers TCS and Wipro. Under Trade-Off Theory, are we under-leveraged (missing interest tax shields) or is zero-debt flexibility optimal under Pecking Order?",
            },
            {
                "tier": "Tier 3: Complex",
                "badge": "3. Complex",
                "title": "Macro Rate Shock (+150 bps)",
                "desc": "Stress test cash conversion cycle, interest coverage ratio (ICR), and debt covenant headroom.",
                "query": f"Conduct a macroeconomic stress test for {cname}: if global IT client spending slows and benchmark borrowing rates rise by 150 bps, evaluate our cash conversion cycle and confirm our debt covenant headroom.",
            },
            {
                "tier": "Tier 4: Strategic",
                "badge": "4. Strategic",
                "title": "Capital Allocation & Buyback",
                "desc": "Formulate a 3-year capital return strategy balancing dividend payouts, buybacks, and M&A dry powder.",
                "query": f"Formulate a 3-year strategic capital allocation plan for {cname}: recommend the optimal split between buybacks, dividends, and M&A reserves while preserving AAA credit flexibility.",
            },
        ]
    return [
        {
            "tier": "Tier 1: Simple",
            "badge": "1. Simple",
            "title": "Baseline Structure & Dickinson Stage",
            "desc": f"Analyze {cname}'s current leverage, profitability, and Dickinson (2011) cash flow lifecycle stage.",
            "query": f"As CFO of {cname}, analyze our baseline capital structure in {cind}. What Dickinson lifecycle stage are we in, and how does our leverage compare to the sector median?",
        },
        {
            "tier": "Tier 2: Medium",
            "badge": "2. Medium",
            "title": "Peer Benchmark & Theory Fit",
            "desc": f"Benchmark {cname} against top {cind} peers under Pecking Order vs Trade-Off Theory.",
            "query": f"Benchmark {cname}'s leverage, profitability, and asset tangibility against top peers in {cind}. Does Trade-Off or Pecking Order better explain our debt policy?",
        },
        {
            "tier": "Tier 3: Complex",
            "badge": "3. Complex",
            "title": "Macro Rate Shock (+150 bps)",
            "desc": "Stress test interest coverage ratio (ICR) and debt covenant headroom under rate tightening.",
            "query": f"Run a +150 bps interest rate shock stress test for {cname} and evaluate debt covenant headroom and liquidity buffers.",
        },
        {
            "tier": "Tier 4: Strategic",
            "badge": "4. Strategic",
            "title": "Target Capital Structure Plan",
            "desc": "Formulate an actionable 3-year deleveraging or debt-capacity optimization roadmap.",
            "query": f"Formulate an actionable 3-year capital structure plan for {cname} balancing debt capacity, interest tax shields, and refinancing risk.",
        },
    ]


def get_ai_bootstrap(
    panel: str = "bf2001-25_Sept26",
    company_code: Optional[int] = None,
) -> Dict[str, Any]:
    panel_mode = _map_panel_mode(panel)
    companies_df = db.get_companies(panel_mode)
    if companies_df.empty:
        companies_df = db.get_companies("thesis")

    ordered_companies: List[Dict[str, Any]] = []
    if not companies_df.empty:
        feat_df = companies_df[companies_df["company_code"].isin(_FEATURED_CODES)]
        other_df = companies_df[~companies_df["company_code"].isin(_FEATURED_CODES)].sort_values("company_name")
        combined = pd.concat([feat_df, other_df], ignore_index=True)
        for _, r in combined.head(250).iterrows():
            ordered_companies.append({
                "code": int(r["company_code"]),
                "name": str(r["company_name"]),
                "industry": str(r.get("industry_group", "") or ""),
                "featured": int(r["company_code"]) in _FEATURED_CODES,
            })

    sel_code = company_code or (ordered_companies[0]["code"] if ordered_companies else 100632)
    sel_comp = next((c for c in ordered_companies if c["code"] == sel_code), None)
    sel_name = sel_comp["name"] if sel_comp else "Infosys Ltd."
    sel_ind = sel_comp["industry"] if sel_comp else "IT Services"

    bento_starters = [
        {
            "pillar": "Empirical Baseline",
            "tag": "Dickinson (2011)",
            "accent": "#06B6D4",
            "title": "Leverage Across Corporate Life Stages",
            "desc": "Compare mean book leverage, profitability, and tangibility across Startup, Growth, Maturity, Shakeout, and Decline.",
            "query": "What is the mean leverage, profitability, and tangibility across all Dickinson life stages? Present a summary table and chart.",
        },
        {
            "pillar": "Econometric Validation",
            "tag": "Fixed Effects",
            "accent": "#10B981",
            "title": "Pecking Order vs Trade-Off Mechanisms",
            "desc": "Run panel Fixed Effects estimation in Stata and evaluate profitability vs asset tangibility coefficients.",
            "query": ". xtreg leverage profitability tangibility log_size, fe cluster(company_code)",
        },
        {
            "pillar": "Macro Regime Shock",
            "tag": "GFC vs COVID",
            "accent": "#F59E0B",
            "title": "Crisis Borrowing & Liquidity Dynamics",
            "desc": "Contrast Indian corporate debt trajectories during the 2008 Global Financial Crisis and 2020 COVID-19 shock.",
            "query": "Compare corporate leverage and profitability trends during GFC (2008-2009) versus COVID-19 (2020-2021) with a line chart.",
        },
    ]

    prompt_library = [
        {
            "id": p.get("id"),
            "category": p.get("category", "General"),
            "title": p.get("title", ""),
            "subtitle": p.get("subtitle", ""),
            "query": p.get("query", ""),
            "stata_cmd": p.get("stata_cmd", ""),
        }
        for p in AI_ASSISTANT_PROMPTS
    ]

    has_gemini = bool(get_gemini_api_key())
    has_anthropic = bool(os.environ.get("ANTHROPIC_API_KEY"))

    return {
        "provider_status": {
            "gemini_configured": has_gemini,
            "anthropic_configured": has_anthropic,
            "default_backend": "gemini" if has_gemini else ("anthropic" if has_anthropic else "ollama"),
        },
        "companies": ordered_companies,
        "selected_company": {"code": sel_code, "name": sel_name, "industry": sel_ind},
        "bento_starters": bento_starters,
        "cfo_ladder": get_cfo_scenario_ladder(sel_code, sel_name, sel_ind),
        "prompt_library": prompt_library,
    }


def _build_theory_scorecard_from_stata(stata_res: Dict[str, Any], clean_cmd: str) -> Optional[Dict[str, Any]]:
    coefs = stata_res.get("coefficients")
    if not isinstance(coefs, dict) or not coefs:
        return None
    prof_coef = None
    tang_coef = None
    for k, v in coefs.items():
        val = v.get("coef") if isinstance(v, dict) else v
        if "profitability" in k.lower() or k.lower() in ("prof", "roa"):
            prof_coef = val
        if "tangibility" in k.lower() or k.lower() in ("tang", "ppe"):
            tang_coef = val
    return {
        "pecking_order": "Supported" if (prof_coef is not None and prof_coef < 0) else ("Contradicted" if prof_coef is not None else "—"),
        "trade_off": "Supported" if (tang_coef is not None and tang_coef > 0) else ("Contradicted" if tang_coef is not None else "—"),
        "lifecycle_dynamic": "Non-Monotonic" if "corplifestage" in clean_cmd.lower() or "stage" in clean_cmd.lower() else "—",
        "r_squared": stata_res.get("r2") or stata_res.get("r2_within"),
        "f_stat": stata_res.get("f_stat"),
    }


def _sse_line(event: Dict[str, Any]) -> str:
    return f"data: {json.dumps(event, default=str)}\n\n"


def stream_ai_chat_events(
    session_id: str,
    username: str,
    role: str,
    query: str,
    mode: str = "Researcher",
    backend: str = "gemini",
    panel: str = "bf2001-25_Sept26",
    year_min: int = 2001,
    year_max: int = 2025,
    company_code: Optional[int] = None,
    citations_on: bool = True,
) -> Generator[str, None, None]:
    """Stream SSE events for a single AI Assistant turn with full persistence."""
    user_q = (query or "").strip()
    if not user_q:
        yield _sse_line({"type": "error", "message": "Empty prompt provided."})
        return

    panel_mode = _map_panel_mode(panel)

    # Ensure session exists in DB
    existing_sessions = db.list_chat_sessions(username, limit=50)
    if not any(s["chat_session_id"] == session_id for s in existing_sessions):
        db.create_chat_session(
            session_id,
            username,
            role,
            panel_mode=panel_mode,
            mode=mode,
            company_code=company_code,
        )

    # Persist user message immediately
    db.append_chat_message(session_id, "user", user_q)
    t0 = time.time()

    # ── 1. Deterministic Covenant Pilot Route ──
    cov_state = _COVENANT_STATES.get(session_id, {})
    cov_res = covenant_handle_query(user_q, cov_state, selected_company=company_code)
    if cov_res is not None:
        _COVENANT_STATES[session_id] = cov_res.get("state", cov_state)
        elapsed = round(time.time() - t0, 2)
        content = cov_res.get("content", "")
        followups = (
            ["Confirm scenario", "Cancel scenario"]
            if cov_res.get("draft")
            else ["Compare scenarios", "Run +200 bps rate shock for Tata Steel", "Covenant pilot for IndiGo"]
        )
        envelope = {"capability": "covenant_pilot", "draft": cov_res.get("draft"), "result": cov_res.get("result")}
        db.append_chat_message(
            session_id,
            "assistant",
            content,
            model_used="Deterministic Covenant Pilot",
            elapsed_s=elapsed,
            followups=followups,
            result_envelope=envelope,
        )
        yield _sse_line({"type": "status", "message": "Executed Deterministic Covenant Pilot"})
        yield _sse_line({
            "type": "done",
            "turn": {
                "role": "assistant",
                "content": content,
                "model_used": "Deterministic Covenant Pilot",
                "elapsed_s": elapsed,
                "followups": followups,
                "result_envelope": envelope,
                "literature_citations": [],
            },
        })
        return

    # ── 2. Fast-Path Stata 18 SE Execution ──
    q_clean = user_q.strip()
    is_stata = q_clean.startswith(".") or any(q_clean.lower().startswith(v) for v in _STATA_VERBS)
    if is_stata:
        yield _sse_line({"type": "status", "message": "Executing Stata 18 SE econometric engine..."})
        exec_cmd = q_clean if q_clean.startswith(".") else f". {q_clean}"
        clean_cmd = exec_cmd.lstrip(". ")
        stata_res = execute_stata_command(exec_cmd)
        ascii_text = stata_res.get("ascii_output", "")
        interp = stata_res.get("interpretation", "")
        reply_content = f"```stata\n{exec_cmd}\n\n{ascii_text}\n```"
        if interp:
            reply_content += f"\n\n{interp}"
        elapsed = round(time.time() - t0, 2)
        followups = ["esttab, se r2 star", "coefplot, drop(_cons) xline(0)", "summarize leverage profitability tangibility, detail"]
        scorecard = _build_theory_scorecard_from_stata(stata_res, clean_cmd)
        citations = get_relevant_vault_citations(clean_cmd)
        chart_spec = stata_res.get("chart_spec")

        db.append_chat_message(
            session_id,
            "assistant",
            reply_content,
            model_used="Stata 18 SE Engine",
            elapsed_s=elapsed,
            followups=followups,
            chart_spec=chart_spec,
        )
        yield _sse_line({
            "type": "done",
            "turn": {
                "role": "assistant",
                "content": reply_content,
                "stata_command": exec_cmd,
                "stata_output": ascii_text,
                "interpretation": interp,
                "theory_scorecard": scorecard,
                "chart_spec": chart_spec,
                "literature_citations": citations,
                "model_used": "Stata 18 SE Engine",
                "elapsed_s": elapsed,
                "followups": followups,
            },
        })
        return

    # ── 3. Agentic LLM Streaming with Fallback ──
    yield _sse_line({"type": "status", "message": "Building active panel context & telemetry..."})
    filters = {"year_range": (year_min, year_max), "industry_groups": [], "life_stages": []}
    if mode == "CFO" and company_code:
        ctx = build_company_context(int(company_code), panel_mode=panel_mode)
    else:
        ctx = build_panel_context(panel_mode=panel_mode, filters=filters)

    telemetry_ctx = (
        f"## [SOURCE: Active UI Telemetry]\n"
        f"- Active Panel: {panel} ({panel_mode})\n"
        f"- Filtered Year Range: {year_min}–{year_max}\n\n"
    )
    ctx = telemetry_ctx + ctx

    history = db.load_chat_messages(session_id)
    messages = []
    for turn in history[:-1][-4:]:
        c_txt = str(turn.get("content", "")).strip()
        if turn.get("role") == "assistant" and len(c_txt) > 800:
            c_txt = c_txt[:800].rstrip() + "..."
        messages.append({"role": turn["role"], "content": c_txt})
    messages.append({"role": "user", "content": user_q})

    q_type = classify_query(user_q)
    chart_requested = should_generate_chart(user_q)
    if q_type == "factual" and not chart_requested:
        ctx = "Answer in 1-2 sentences. State the exact number first, then one sentence of context.\n\n" + ctx
    ctx += (
        "\n\nAnswer only the current user question. Do not repeat headings, tables, charts, or analysis "
        "from earlier conversation turns unless explicitly asked."
        + _CHART_INSTRUCTION
        + _FOLLOWUP_INSTRUCTION
    )

    yield _sse_line({"type": "status", "message": f"Streaming multi-tool synthesis via {backend.title()}..."})

    if backend == "gemini":
        model_to_use = "gemini-2.5-flash"
        primary_stream = stream_gemini_agent(
            messages, system=ctx, model=model_to_use, max_tokens=2048,
            role=role, citations=citations_on, panel_mode=panel_mode,
            filters=filters, chart_requested=chart_requested,
        )
        fb_backend, fb_model = "anthropic", "claude-sonnet-4-6"
        fb_stream_fn = lambda: stream_anthropic(
            messages, system=ctx, model=fb_model, max_tokens=2048,
            role=role, citations=citations_on, panel_mode=panel_mode,
            filters=filters, chart_requested=chart_requested,
        )
    elif backend == "ollama":
        model_to_use = "ollama"
        primary_stream = stream_ollama(
            [{"role": "system", "content": ctx}] + messages,
            panel_mode=panel_mode, filters=filters, chart_requested=chart_requested,
        )
        fb_backend, fb_model = "gemini", "gemini-2.5-flash"
        fb_stream_fn = lambda: stream_gemini_agent(
            messages, system=ctx, model=fb_model, max_tokens=2048,
            role=role, citations=citations_on, panel_mode=panel_mode,
            filters=filters, chart_requested=chart_requested,
        )
    else:
        model_to_use = "claude-sonnet-4-6"
        primary_stream = stream_anthropic(
            messages, system=ctx, model=model_to_use, max_tokens=2048,
            role=role, citations=citations_on, panel_mode=panel_mode,
            filters=filters, chart_requested=chart_requested,
        )
        fb_backend, fb_model = "gemini", "gemini-2.5-flash"
        fb_stream_fn = lambda: stream_gemini_agent(
            messages, system=ctx, model=fb_model, max_tokens=2048,
            role=role, citations=citations_on, panel_mode=panel_mode,
            filters=filters, chart_requested=chart_requested,
        )

    actual_provider = {"backend": backend, "model": model_to_use}
    buf: List[str] = []
    chart_found = None

    try:
        stream_iter = stream_with_fallback(
            primary_stream,
            fb_stream_fn,
            on_fallback=lambda: actual_provider.update(backend=fb_backend, model=fb_model),
        )
        for chunk in stream_iter:
            if isinstance(chunk, dict) and chunk.get("type") == "descriptive":
                continue
            c_text, c_chart = normalize_assistant_chunk(chunk)
            if c_chart and chart_found is None:
                chart_found = c_chart
                yield _sse_line({"type": "chart", "chart_spec": chart_found})
            if c_text:
                buf.append(c_text)
                yield _sse_line({"type": "token", "text": c_text})
    except Exception as exc:
        err_msg = f"Provider stream interrupted ({exc}). Run a `.` Stata command (e.g. `. xtreg leverage profitability tangibility log_size, fe`) or Covenant Pilot query for instant deterministic analysis."
        buf.append(err_msg)
        yield _sse_line({"type": "token", "text": err_msg})

    elapsed = round(time.time() - t0, 2)
    full_raw = "".join(buf)
    normalized = normalize_assistant_response(
        full_raw,
        chart_spec=chart_found,
        user_query=user_q,
        chart_requested=chart_requested,
    )
    full_ans = normalized["answer"]
    if normalized.get("chart_spec"):
        chart_found = normalized["chart_spec"]

    full_display, chips_found = parse_followup_chips(full_ans)
    if not chips_found:
        pool = _FALLBACK_CHIPS.get(mode, _FALLBACK_CHIPS["Researcher"])
        chips_found = [q for q in pool if q.strip().lower() != user_q.strip().lower()][:3]

    citations = get_relevant_vault_citations(f"{user_q} {full_display}")
    used_model = actual_provider["model"]

    db.append_chat_message(
        session_id,
        "assistant",
        full_display or "",
        model_used=used_model,
        elapsed_s=elapsed,
        followups=chips_found,
        chart_spec=chart_found,
    )
    log_chat_query(
        username=username or "anonymous",
        role=role or "viewer",
        backend=f"{actual_provider['backend']}:{used_model}",
        token_count=count_tokens(ctx) + count_tokens(user_q) + count_tokens(full_display or ""),
        query=user_q,
        session_id=session_id,
    )

    yield _sse_line({
        "type": "done",
        "turn": {
            "role": "assistant",
            "content": full_display or "",
            "chart_spec": chart_found,
            "literature_citations": citations,
            "model_used": used_model,
            "elapsed_s": elapsed,
            "followups": chips_found,
        },
    })
