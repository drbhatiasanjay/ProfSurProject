import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Download,
  FileSpreadsheet,
  Loader2,
  Printer,
  Sparkles,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface BoardDeckStudioProps {
  username?: string;
  initialCompanyCode?: string | null;
}

interface CompanyOption {
  company_code: string;
  company_name: string;
  industry: string;
  current_stage: string;
  years_count: number;
}

const ALL_TOPIC_IDS = Array.from({ length: 13 }, (_, i) => i + 1);

export const BoardDeckStudio: React.FC<BoardDeckStudioProps> = ({
  username = 'profsurkumar',
  initialCompanyCode,
}) => {
  const [companies, setCompanies] = useState<CompanyOption[]>([]);
  const [selectedCode, setSelectedCode] = useState<string>(initialCompanyCode || '');
  const [deckMode, setDeckMode] = useState<'analytical' | 'debt_strategy'>('analytical');

  // Analytical Deck state
  const [selectedTopics, setSelectedTopics] = useState<number[]>(ALL_TOPIC_IDS);
  const [includeAI, setIncludeAI] = useState<boolean>(false);
  const [analyticalData, setAnalyticalData] = useState<any>(null);
  const [analyticalLoading, setAnalyticalLoading] = useState<boolean>(false);
  const [expandedTopic, setExpandedTopic] = useState<number>(1);
  const [topic1View, setTopic1View] = useState<number>(0);

  // Debt Strategy Deck state
  const [scenarioEnabled, setScenarioEnabled] = useState<boolean>(false);
  const [scenarioType, setScenarioType] = useState<'funding' | 'stress'>('funding');
  const [purpose, setPurpose] = useState<string>('');
  const [fundingUses, setFundingUses] = useState<string>('');
  const [internalFunding, setInternalFunding] = useState<string>('');
  const [newDebt, setNewDebt] = useState<string>('');
  const [newRate, setNewRate] = useState<string>('');
  const [floatingShare, setFloatingShare] = useState<string>('');
  const [rateShock, setRateShock] = useState<string>('');
  const [earningsShock, setEarningsShock] = useState<string>('');
  const [coverageFloor, setCoverageFloor] = useState<string>('2.0');
  const [appliedScenario, setAppliedScenario] = useState<any>(null);
  const [appendixTopics, setAppendixTopics] = useState<number[]>([]);
  const [debtData, setDebtData] = useState<any>(null);
  const [debtLoading, setDebtLoading] = useState<boolean>(false);
  const [formError, setFormError] = useState<string | null>(null);

  // Export state
  const [exporting, setExporting] = useState<boolean>(false);
  const [exportWarnings, setExportWarnings] = useState<string[]>([]);
  const [exportSuccess, setExportSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (initialCompanyCode) {
      setSelectedCode(initialCompanyCode);
    }
  }, [initialCompanyCode]);

  useEffect(() => {
    fetch('/api/cmie/board-deck/companies')
      .then((r) => r.json())
      .then((d) => {
        const list: CompanyOption[] = d.companies || [];
        setCompanies(list);
        if (!selectedCode && list.length > 0) {
          setSelectedCode(list[0].company_code);
        }
      })
      .catch(() => {});
  }, []);

  const loadAnalyticalPreview = async (code: string) => {
    if (!code) return;
    setAnalyticalLoading(true);
    try {
      const res = await fetch('/api/cmie/board-deck/analytical/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_code: code,
          selected_topics: selectedTopics,
          include_ai: includeAI,
        }),
      });
      if (res.ok) {
        setAnalyticalData(await res.json());
      }
    } finally {
      setAnalyticalLoading(false);
    }
  };

  const loadDebtPreview = async (code: string, applied: any, appendix: number[]) => {
    if (!code) return;
    setDebtLoading(true);
    try {
      const res = await fetch('/api/cmie/board-deck/debt-strategy/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_code: code,
          applied_scenario: applied,
          appendix_topics: appendix,
        }),
      });
      if (res.ok) {
        setDebtData(await res.json());
      }
    } finally {
      setDebtLoading(false);
    }
  };

  useEffect(() => {
    if (!selectedCode) return;
    setExportWarnings([]);
    setExportSuccess(null);
    if (deckMode === 'analytical') {
      loadAnalyticalPreview(selectedCode);
    } else {
      loadDebtPreview(selectedCode, appliedScenario, appendixTopics);
    }
  }, [selectedCode, deckMode, includeAI]);

  const handleApplyScenario = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const parseNum = (s: string): number | null => {
      if (s.trim() === '') return null;
      const n = Number(s);
      return Number.isFinite(n) ? n : null;
    };

    const fs = parseNum(floatingShare);
    const rs = parseNum(rateShock);
    const es = parseNum(earningsShock);
    const cf = parseNum(coverageFloor);
    if (fs === null || rs === null || es === null || cf === null) {
      setFormError('Complete Floating debt share (0–1), Rate shock (bps), Earnings shock (0–1), and Coverage floor (>0). Blank fields are not treated as zero.');
      return;
    }

    const candidate: Record<string, any> = {
      scenario_type: scenarioType,
      floating_share: fs,
      rate_shock: rs,
      earnings_shock: es,
      coverage_floor: cf,
    };

    if (scenarioType === 'funding') {
      const fu = parseNum(fundingUses);
      const inf = parseNum(internalFunding);
      const nd = parseNum(newDebt);
      const nr = parseNum(newRate);
      if (fu === null || inf === null || nd === null || nr === null || purpose.trim() === '') {
        setFormError('Complete all funding proposal fields (uses, internal funding, new debt, rate, and purpose). Blank fields are not treated as zero.');
        return;
      }
      candidate.funding_uses = fu;
      candidate.internal_funding = inf;
      candidate.new_debt = nd;
      candidate.new_rate = nr;
      candidate.purpose = purpose.trim();
    } else {
      candidate.purpose = 'Stress test of existing borrowings';
    }

    setAppliedScenario(candidate);
    await loadDebtPreview(selectedCode, candidate, appendixTopics);
    await fetch('/api/cmie/board-deck/prefs', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        username,
        company_code: selectedCode,
        prefs: { scenario_version: 2, enabled: true, assumptions: candidate, appendix: appendixTopics },
      }),
    }).catch(() => {});
  };

  const handleExportPptx = async () => {
    if (!selectedCode) return;
    setExporting(true);
    setExportWarnings([]);
    setExportSuccess(null);
    try {
      const url =
        deckMode === 'analytical'
          ? '/api/cmie/board-deck/analytical/export'
          : '/api/cmie/board-deck/debt-strategy/export';
      const body =
        deckMode === 'analytical'
          ? { company_code: selectedCode, selected_topics: selectedTopics }
          : { company_code: selectedCode, applied_scenario: appliedScenario, appendix_topics: appendixTopics };

      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error(`Export failed (HTTP ${res.status})`);
      const warnHdr = res.headers.get('X-Deck-Warnings');
      if (warnHdr) {
        try {
          setExportWarnings(JSON.parse(warnHdr));
        } catch {
          // ignore header parse issue
        }
      }
      const blob = await res.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = objUrl;
      a.download =
        deckMode === 'analytical'
          ? `${selectedCode}_Board_Deck.pptx`
          : `${selectedCode}_Debt_Strategy.pptx`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(objUrl);
      setExportSuccess('PowerPoint deck generated and downloaded.');
    } catch (err: any) {
      setExportWarnings([err?.message || 'PowerPoint export failed.']);
    } finally {
      setExporting(false);
    }
  };

  const toggleTopic = (tid: number) => {
    setSelectedTopics((prev) =>
      prev.includes(tid) ? prev.filter((x) => x !== tid) : [...prev, tid].sort((a, b) => a - b)
    );
  };

  return (
    <div className="space-y-6">
      {/* Header & Top Controls */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 17 &middot; Executive Reporting &amp; PPTX Engine
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <FileSpreadsheet className="w-6 h-6 text-cyan-400" />
              Board Deck Studio
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Generate 13-topic empirical board decks or structured debt-strategy presentations exported directly to PowerPoint (.pptx).
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => window.print()}
              className="px-3 py-2 rounded-lg bg-slate-900 border border-white/10 text-xs font-semibold text-slate-300 hover:text-white flex items-center gap-1.5 cursor-pointer"
            >
              <Printer className="w-3.5 h-3.5" /> Print / PDF
            </button>
            <button
              onClick={handleExportPptx}
              disabled={exporting || !selectedCode}
              className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center gap-2 cursor-pointer disabled:opacity-50"
            >
              {exporting ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
              {exporting ? 'Building PPTX...' : 'Download .pptx'}
            </button>
          </div>
        </div>

        {/* Company & Mode Selector */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-white/10">
          <div>
            <label className="text-[11px] font-bold text-slate-400 uppercase block mb-1.5">
              Target Enterprise
            </label>
            <select
              value={selectedCode}
              onChange={(e) => setSelectedCode(e.target.value)}
              className="w-full bg-slate-950 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
            >
              {companies.map((c) => (
                <option key={c.company_code} value={c.company_code}>
                  {c.company_name} ({c.company_code}) — {c.current_stage}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-[11px] font-bold text-slate-400 uppercase block mb-1.5">
              Deck Format
            </label>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => setDeckMode('analytical')}
                className={`py-2 px-3 rounded-xl text-xs font-bold border transition-all cursor-pointer ${
                  deckMode === 'analytical'
                    ? 'bg-cyan-500/15 border-cyan-500/50 text-cyan-300'
                    : 'bg-slate-950 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                Full Analytical Deck (13 Topics)
              </button>
              <button
                onClick={() => setDeckMode('debt_strategy')}
                className={`py-2 px-3 rounded-xl text-xs font-bold border transition-all cursor-pointer ${
                  deckMode === 'debt_strategy'
                    ? 'bg-indigo-500/15 border-indigo-500/50 text-indigo-300'
                    : 'bg-slate-950 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                Debt Strategy Board Deck
              </button>
            </div>
          </div>
        </div>

        {exportWarnings.length > 0 && (
          <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
            <div>{exportWarnings.join(' | ')}</div>
          </div>
        )}
        {exportSuccess && (
          <div className="p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4" />
            <span>{exportSuccess}</span>
          </div>
        )}
      </div>

      {/* MODE A: FULL ANALYTICAL DECK */}
      {deckMode === 'analytical' && (
        <div className="space-y-6">
          {analyticalLoading && (
            <div className="p-8 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-cyan-400" /> Building 13-topic analytical deck...
            </div>
          )}

          {analyticalData && !analyticalLoading && (
            <>
              {/* 4 Executive Bento KPIs */}
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Leverage (Debt / Assets)</div>
                  <div className="text-xl font-black text-cyan-300 font-mono mt-1">
                    {analyticalData.kpis.leverage !== null
                      ? `${(analyticalData.kpis.leverage * 100).toFixed(1)}%`
                      : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">FY {analyticalData.kpis.latest_year}</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Profitability (ROA)</div>
                  <div className="text-xl font-black text-emerald-300 font-mono mt-1">
                    {analyticalData.kpis.profitability !== null
                      ? `${(analyticalData.kpis.profitability * 100).toFixed(1)}%`
                      : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">Operating Return</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Tangibility</div>
                  <div className="text-xl font-black text-indigo-300 font-mono mt-1">
                    {analyticalData.kpis.tangibility !== null
                      ? `${(analyticalData.kpis.tangibility * 100).toFixed(1)}%`
                      : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">Fixed / Total Assets</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Dickinson Stage</div>
                  <div className="text-xl font-black text-amber-300 mt-1">
                    {analyticalData.kpis.current_stage}
                  </div>
                  <div className="text-[11px] text-slate-500 truncate">{analyticalData.kpis.industry}</div>
                </div>
              </div>

              {/* Topic Selector + AI Narrative Toggle */}
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-white">Deck Topics Included in PPTX ({selectedTopics.length}/13)</span>
                  <label className="flex items-center gap-2 text-xs text-cyan-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={includeAI}
                      onChange={(e) => setIncludeAI(e.target.checked)}
                      className="accent-cyan-500"
                    />
                    <Sparkles className="w-3.5 h-3.5" /> Include AI Narratives
                  </label>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {ALL_TOPIC_IDS.map((tid) => {
                    const active = selectedTopics.includes(tid);
                    const lbl = analyticalData.topic_labels?.[String(tid)] || `Topic ${tid}`;
                    return (
                      <button
                        key={tid}
                        onClick={() => toggleTopic(tid)}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border cursor-pointer ${
                          active
                            ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                            : 'bg-slate-900 border-white/10 text-slate-500'
                        }`}
                      >
                        {tid}. {lbl}
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* Topics Accordion */}
              <div className="space-y-3">
                {(analyticalData.topics || []).map((t: any) => {
                  const isOpen = expandedTopic === t.topic_id;
                  return (
                    <div key={t.topic_id} className="bg-[#0d1527] border border-white/10 rounded-2xl overflow-hidden">
                      <button
                        onClick={() => setExpandedTopic(isOpen ? -1 : t.topic_id)}
                        className="w-full px-5 py-3.5 flex items-center justify-between text-left hover:bg-white/5 cursor-pointer"
                      >
                        <span className="text-sm font-bold text-white">
                          {t.topic_id}. {t.label}
                        </span>
                        {isOpen ? (
                          <ChevronDown className="w-4 h-4 text-slate-400" />
                        ) : (
                          <ChevronRight className="w-4 h-4 text-slate-400" />
                        )}
                      </button>
                      {isOpen && (
                        <div className="px-5 pb-5 pt-2 border-t border-white/10 space-y-4">
                          {t.topic_id === 1 && t.figs && t.figs.length >= 3 && (
                            <div className="flex gap-2">
                              {['5-Yr Trends & Indicators', 'Peer Benchmark Radar', 'Peer Quartile Distribution'].map(
                                (lbl, idx) => (
                                  <button
                                    key={lbl}
                                    onClick={() => setTopic1View(idx)}
                                    className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                                      topic1View === idx
                                        ? 'bg-cyan-600 text-white'
                                        : 'bg-slate-900 text-slate-400 hover:text-white'
                                    }`}
                                  >
                                    {lbl}
                                  </button>
                                )
                              )}
                            </div>
                          )}

                          {t.figs &&
                            (t.topic_id === 1 && t.figs.length >= 3 ? [t.figs[topic1View]] : t.figs).map(
                              (fig: any, idx: number) =>
                                fig && (
                                  <PlotlyChart
                                    key={idx}
                                    data={fig.data}
                                    layout={fig.layout}
                                    style={{ height: 340 }}
                                  />
                                )
                            )}

                          {t.tables &&
                            t.tables.map((tbl: any[], tIdx: number) =>
                              tbl.length > 0 ? (
                                <div key={tIdx} className="overflow-x-auto">
                                  <table className="w-full text-xs text-left">
                                    <thead>
                                      <tr className="border-b border-white/10 text-slate-400 text-[10px] uppercase">
                                        {Object.keys(tbl[0]).map((col) => (
                                          <th key={col} className="py-2 pr-4">{col}</th>
                                        ))}
                                      </tr>
                                    </thead>
                                    <tbody className="divide-y divide-white/5">
                                      {tbl.slice(0, 12).map((r, rIdx) => (
                                        <tr key={rIdx}>
                                          {Object.keys(tbl[0]).map((col) => (
                                            <td key={col} className="py-1.5 pr-4 text-slate-200">
                                              {r[col] !== null && r[col] !== undefined ? String(r[col]) : '—'}
                                            </td>
                                          ))}
                                        </tr>
                                      ))}
                                    </tbody>
                                  </table>
                                </div>
                              ) : null
                            )}

                          {t.ai_narrative && (
                            <div className="p-3 rounded-xl bg-indigo-500/10 border border-indigo-500/30 text-xs text-indigo-200">
                              <span className="font-bold block mb-1">AI Executive Narrative</span>
                              {t.ai_narrative}
                            </div>
                          )}

                          <ResultsInterpretationPanel
                            title={`${t.label} — Evidence & Actions`}
                            insights={t.insights}
                            actions={t.actions}
                          />
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      )}

      {/* MODE B: DEBT STRATEGY BOARD DECK */}
      {deckMode === 'debt_strategy' && (
        <div className="space-y-6">
          {debtLoading && (
            <div className="p-8 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
              <Loader2 className="w-4 h-4 animate-spin text-indigo-400" /> Preparing Debt Strategy Board Pack...
            </div>
          )}

          {debtData && !debtLoading && (
            <>
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <Building2 className="w-4 h-4 text-indigo-400" />
                    Step 1 &middot; Reported Company Facts &amp; Analysis
                  </h3>
                  <span className="text-[11px] text-slate-400 font-mono">{debtData.provenance}</span>
                </div>
                <div className="space-y-2">
                  {(debtData.fact_sections || []).map((sec: any, idx: number) => (
                    <details key={idx} open={idx === 0} className="bg-slate-900/60 border border-white/10 rounded-xl p-4">
                      <summary className="text-xs font-bold text-white cursor-pointer">{sec.title}</summary>
                      <div className="mt-3 space-y-3">
                        {sec.figs?.map((fig: any, fIdx: number) => (
                          <PlotlyChart key={fIdx} data={fig.data} layout={fig.layout} style={{ height: 320 }} />
                        ))}
                        <ResultsInterpretationPanel title="Evidence & Next Step" insights={sec.insights} actions={sec.actions} />
                      </div>
                    </details>
                  ))}
                </div>
              </div>

              {/* Step 2: Optional Scenario Form */}
              <div className="bg-[#0d1527] border border-indigo-500/30 rounded-2xl p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white">Step 2 &middot; Optional Funding Proposal or Stress Test</h3>
                  <label className="flex items-center gap-2 text-xs text-indigo-300 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={scenarioEnabled}
                      onChange={(e) => {
                        setScenarioEnabled(e.target.checked);
                        if (!e.target.checked && appliedScenario) {
                          setAppliedScenario(null);
                          loadDebtPreview(selectedCode, null, appendixTopics);
                        }
                      }}
                      className="accent-indigo-500"
                    />
                    Add scenario to deck
                  </label>
                </div>

                {scenarioEnabled && (
                  <form onSubmit={handleApplyScenario} className="space-y-4">
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => setScenarioType('funding')}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                          scenarioType === 'funding' ? 'bg-indigo-600 text-white' : 'bg-slate-900 text-slate-400'
                        }`}
                      >
                        Assess a Funding Proposal
                      </button>
                      <button
                        type="button"
                        onClick={() => setScenarioType('stress')}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                          scenarioType === 'stress' ? 'bg-indigo-600 text-white' : 'bg-slate-900 text-slate-400'
                        }`}
                      >
                        Stress Existing Debt Only
                      </button>
                    </div>

                    {scenarioType === 'funding' && (
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        <input
                          type="number"
                          step="any"
                          placeholder="Planned Funding Uses (Rs Cr)"
                          value={fundingUses}
                          onChange={(e) => setFundingUses(e.target.value)}
                          className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                        />
                        <input
                          type="number"
                          step="any"
                          placeholder="Internal Funding (Rs Cr)"
                          value={internalFunding}
                          onChange={(e) => setInternalFunding(e.target.value)}
                          className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                        />
                        <input
                          type="number"
                          step="any"
                          placeholder="Proposed New Borrowing (Rs Cr)"
                          value={newDebt}
                          onChange={(e) => setNewDebt(e.target.value)}
                          className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                        />
                        <input
                          type="number"
                          step="any"
                          placeholder="Annual Borrowing Rate (%)"
                          value={newRate}
                          onChange={(e) => setNewRate(e.target.value)}
                          className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                        />
                        <input
                          type="text"
                          placeholder="Funding Purpose (e.g. Plant Capex)"
                          value={purpose}
                          onChange={(e) => setPurpose(e.target.value)}
                          className="md:col-span-2 bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                        />
                      </div>
                    )}

                    <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
                      <input
                        type="number"
                        step="any"
                        placeholder="Floating Share (0 to 1)"
                        value={floatingShare}
                        onChange={(e) => setFloatingShare(e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                      />
                      <input
                        type="number"
                        step="any"
                        placeholder="Rate Shock (bps, e.g. 150)"
                        value={rateShock}
                        onChange={(e) => setRateShock(e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                      />
                      <input
                        type="number"
                        step="any"
                        placeholder="Earnings Shock (0 to 1)"
                        value={earningsShock}
                        onChange={(e) => setEarningsShock(e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                      />
                      <input
                        type="number"
                        step="any"
                        placeholder="Coverage Floor (x, e.g. 2.0)"
                        value={coverageFloor}
                        onChange={(e) => setCoverageFloor(e.target.value)}
                        className="bg-slate-950 border border-white/10 rounded-lg px-3 py-2 text-xs text-white"
                      />
                    </div>

                    {formError && <div className="text-xs text-rose-300">{formError}</div>}

                    <button
                      type="submit"
                      className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold cursor-pointer"
                    >
                      Apply Scenario to Board Pack
                    </button>
                  </form>
                )}
              </div>

              {/* Step 3: Results */}
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-bold text-white">Step 3 &middot; Strategy Results &amp; Export ({debtData.total_sections} Sections)</h3>
                  <span className="text-[11px] text-slate-400">Prepared {debtData.generated_at}</span>
                </div>
                <div className="space-y-2">
                  {(debtData.result_sections || []).map((sec: any, idx: number) => (
                    <details key={idx} open={idx === 0} className="bg-slate-900/60 border border-white/10 rounded-xl p-4">
                      <summary className="text-xs font-bold text-white cursor-pointer">{sec.title}</summary>
                      <div className="mt-3 space-y-3">
                        {sec.figs?.map((fig: any, fIdx: number) => (
                          <PlotlyChart key={fIdx} data={fig.data} layout={fig.layout} style={{ height: 320 }} />
                        ))}
                        <ResultsInterpretationPanel title="Evidence & Next Step" insights={sec.insights} actions={sec.actions} />
                      </div>
                    </details>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      )}
    </div>
  );
};
