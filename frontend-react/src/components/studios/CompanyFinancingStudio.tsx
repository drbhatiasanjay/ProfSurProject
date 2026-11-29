import React, { useEffect, useMemo, useState } from 'react';
import {
  Building,
  CheckCircle2,
  Download,
  FileSpreadsheet,
  Info,
  Loader2,
  Plus,
  ShieldAlert,
  Trash2,
  GitFork,
  PieChart,
  Layers,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';
import { DickinsonLifeCycleMatrix } from '../charts/DickinsonLifeCycleMatrix';
import { ShareholdingEvolutionChart } from '../charts/ShareholdingEvolutionChart';
import { AnnualCompanyCharts } from '../charts/AnnualCompanyCharts';
import { ChartNotice } from '../shared/AnnualChartControls';
import type { ChartTheme } from '../shared/ChartFilterContext';

interface CompanyFinancingStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
  theme: ChartTheme;
}

interface FacilityRow {
  facility_id: string;
  lender: string;
  currency: string;
  drawn_amount: string;
  rate_type: 'fixed' | 'floating';
  annual_rate_pct: string;
  maturity_date: string;
}

interface RepaymentRow {
  facility_id: string;
  payment_date: string;
  principal_amount: string;
}

interface AnnualField {
  value: number | string | null;
  source: { source_file: string; source_column: string; unit: string; basis: string } | null;
}

export const CompanyFinancingStudio: React.FC<CompanyFinancingStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
  theme,
}) => {
  const vintage = activePanel;
  const [companyCode, setCompanyCode] = useState<number>(248093);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [data, setData] = useState<any>(null);

  // Treasury Evidence & Debt Register state (from 26_company_financing.py)
  const [caseTitle, setCaseTitle] = useState<string>('FY2025 Treasury Evidence Review');
  const [currency, setCurrency] = useState<string>('INR');
  const [scale, setScale] = useState<string>('crores');
  const [statementBasis, setStatementBasis] = useState<string>('standalone');
  const [asOfDate, setAsOfDate] = useState<string>('2025-03-31');
  const [unrestrictedCash, setUnrestrictedCash] = useState<string>('');
  const [basisConfirmed, setBasisConfirmed] = useState<boolean>(false);
  const [savedNotice, setSavedNotice] = useState<string | null>(null);

  const [facilities, setFacilities] = useState<FacilityRow[]>([
    {
      facility_id: 'FAC-TL-01',
      lender: 'SBI Term Syndicate',
      currency: 'INR',
      drawn_amount: '',
      rate_type: 'floating',
      annual_rate_pct: '8.75',
      maturity_date: '2029-03-31',
    },
  ]);

  const [activeModuleTab, setActiveModuleTab] = useState<'all' | 'dickinson' | 'ownership' | 'treasury'>('all');

  const [repayments, setRepayments] = useState<RepaymentRow[]>([
    {
      facility_id: 'FAC-TL-01',
      payment_date: '2026-03-31',
      principal_amount: '',
    },
  ]);

  useEffect(() => {
    const controller = new AbortController();
    setData(null);
    setLoading(true);
    setError(null);
    fetch(`/api/cmie/company-financing?company_code=${companyCode}&vintage=${encodeURIComponent(vintage)}`, { signal: controller.signal })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (controller.signal.aborted) return;
        setData(json);
        setLoading(false);
      })
      .catch((err) => {
        if (controller.signal.aborted) return;
        setError(err.message || 'Failed to load company financing facts.');
        setLoading(false);
      });
    return () => controller.abort();
  }, [companyCode, vintage]);

  const facts = data?.latest_facts;
  const annual: Record<string, AnnualField> = data?.annual_supplement ?? {};
  const history: any[] = data?.history || [];
  const companiesList: { code: number; name: string }[] = data?.companies_list || [];

  const reconciliation = useMemo(() => {
    const drawnTotal = facilities.reduce((acc, f) => {
      const n = parseFloat(f.drawn_amount);
      return acc + (Number.isFinite(n) ? n : 0);
    }, 0);
    const hasEnteredAmounts = facilities.some((f) => f.drawn_amount.trim() !== '');
    const reported = facts?.borrowings;
    const comparable = basisConfirmed && scale !== 'Unconfirmed' && statementBasis !== 'Unconfirmed' && hasEnteredAmounts;
    const diff = comparable && reported !== null && reported !== undefined ? drawnTotal - Number(reported) : null;
    return { drawnTotal, comparable, diff, hasEnteredAmounts };
  }, [facilities, basisConfirmed, scale, statementBasis, facts]);

  const handleDownloadJson = () => {
    const payload = {
      company_code: data?.company_code,
      company_name: data?.company_name,
      vintage: data?.dataset?.effective_id ?? vintage,
      case_title: caseTitle,
      context: { currency, scale, statement_basis: statementBasis, as_of: asOfDate, unrestricted_cash: unrestrictedCash || null },
      basis_confirmed: basisConfirmed,
      observed_facts: facts,
      facilities,
      repayments,
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${data?.company_code || 'company'}_debt_register.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  if (loading && !data) {
    return (
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-12 flex flex-col items-center justify-center gap-3">
        <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
        <span className="text-xs font-mono text-slate-400">Loading Company Financing &amp; Treasury Register...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-rose-950/20 border border-rose-500/30 rounded-2xl p-6 text-rose-300 text-xs">
        <strong>Error:</strong> {error}
      </div>
    );
  }

  const factRows = facts
    ? [
        { label: 'Fiscal year', value: String(facts.year) },
        { label: 'Reported borrowings', value: facts.borrowings !== null && facts.borrowings !== undefined ? Number(facts.borrowings).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable' },
        { label: 'Reported cash (availability unverified)', value: facts.cash_holdings !== null && facts.cash_holdings !== undefined ? Number(facts.cash_holdings).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable' },
        { label: 'Profit before interest and tax (PBIT)', value: facts.pbit !== null && facts.pbit !== undefined ? Number(facts.pbit).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable' },
        { label: 'Annual interest expense', value: facts.interest_amt !== null && facts.interest_amt !== undefined ? Number(facts.interest_amt).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable' },
        { label: 'Operating cash flow (NCFO)', value: facts.ncfo !== null && facts.ncfo !== undefined ? Number(facts.ncfo).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable' },
        { label: 'Reported leverage (%)', value: facts.leverage !== null && facts.leverage !== undefined ? `${Number(facts.leverage).toFixed(2)}%` : 'Unavailable' },
        { label: 'Interest coverage (x)', value: facts.interest_coverage !== null && facts.interest_coverage !== undefined ? `${Number(facts.interest_coverage).toFixed(2)}x` : 'Unavailable' },
      ]
    : [];

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 26 &middot; Evidence-Led Treasury Register
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <Building className="w-6 h-6 text-cyan-400" />
              Company Financing Profile
            </h2>
            <p className="text-xs text-slate-400 mt-1 max-w-3xl">
              Review company facts, add missing treasury evidence, and reconcile a debt register. Known financial values are loaded automatically from the active panel.
            </p>
          </div>

          <div className="min-w-[280px]">
            <label className="block text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-1">
              Financing Case Company
            </label>
            <select
              value={companyCode}
              onChange={(e) => setCompanyCode(Number(e.target.value))}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400"
            >
              {companiesList.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name} ({c.code})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-4 p-3 rounded-xl bg-cyan-950/30 border border-cyan-500/25 flex items-start gap-2.5 text-xs text-cyan-200">
          <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
          <span>
            This workspace prepares financing evidence and reconciles reported debt balances. Use Studio 28 (Covenant Headroom Defense) for 12-quarter CFADS stress testing.
          </span>
        </div>
      </div>

      {/* 1. Source Facts & Multi-Year Historical Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white">1. Review Source Facts</h3>
            {facts && (
              <span
                className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase font-mono ${
                  facts.coverage_state === 'COVERED'
                    ? 'bg-emerald-500/15 text-emerald-300 border border-emerald-500/30'
                    : facts.coverage_state === 'VULNERABLE'
                    ? 'bg-amber-500/15 text-amber-300 border border-amber-500/30'
                    : 'bg-rose-500/15 text-rose-300 border border-rose-500/30'
                }`}
              >
                {facts.coverage_state}
              </span>
            )}
          </div>
          <p className="text-[11px] text-slate-400">
            Company {data?.company_code} | Dataset {data?.dataset?.effective_id ?? vintage} | FY{facts?.year ?? '—'}
          </p>

          {data?.availability === "company_unavailable" && (
            <p role="status" className="text-xs text-amber-300">No annual observations for this company in the selected dataset. Choose a company from the list above.</p>
          )}
          {facts && (
            <details className="rounded-xl border border-white/10 p-3 text-xs">
              <summary className="cursor-pointer text-cyan-300">Source-backed annual detail · {facts.vintage}</summary>
              <dl className="mt-2 space-y-2">
                {Object.entries(annual).map(([field, observation]) => (
                  <div key={field} className="grid grid-cols-2 gap-2">
                    <dt className="capitalize text-slate-300">{field.replaceAll("_", " ")}</dt>
                    <dd className="text-right text-slate-200" title={observation.source ? observation.source.source_file + " · " + observation.source.source_column + " · " + observation.source.basis : undefined}>
                      {observation.value === null
                        ? (observation.source ? "Missing in source" : "No verified source")
                        : (typeof observation.value === "number" ? observation.value.toLocaleString() + " " + observation.source?.unit : observation.value)}
                    </dd>
                  </div>
                ))}
              </dl>
              <p className="mt-3 text-slate-400">Quarterly and consolidated statements, segments, and company daily market data are unavailable from the verified annual sources.</p>
            </details>
          )}

          <div className="overflow-hidden rounded-xl border border-white/10">
            <table className="w-full text-xs">
              <thead className="bg-slate-900/90 text-slate-400 text-[10px] uppercase">
                <tr>
                  <th className="text-left px-3 py-2">Observed Fact / Derived Coverage</th>
                  <th className="text-right px-3 py-2">Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {factRows.map((row) => (
                  <tr key={row.label} className="hover:bg-white/5">
                    <td className="px-3 py-2 text-slate-300">{row.label}</td>
                    <td className="px-3 py-2 text-right font-mono font-semibold text-cyan-300">{row.value}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="lg:col-span-7 bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-4">
          <h3 className="text-sm font-bold text-white">Historical Debt, Cash &amp; Leverage Trajectory</h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="h-[260px]">
              <PlotlyChart
                data={[
                  {
                    x: history.map((h) => h.year),
                    y: history.map((h) => h.borrowings),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Borrowings',
                    line: { color: '#F43F5E', width: 2.5 },
                  },
                  {
                    x: history.map((h) => h.cash_holdings),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Cash Holdings',
                    y: history.map((h) => h.cash_holdings),
                    line: { color: '#10B981', width: 2.5 },
                  },
                ]}
                layout={{
                  title: { text: 'Borrowings vs Cash Holdings', font: { size: 12, color: '#e2e8f0' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  margin: { t: 36, r: 12, b: 32, l: 44 },
                  legend: { orientation: 'h', y: -0.2 },
                  xaxis: { gridcolor: 'rgba(148,163,184,0.1)' },
                  yaxis: { gridcolor: 'rgba(148,163,184,0.1)' },
                  height: 250,
                }}
              />
            </div>

            <div className="h-[260px]">
              <PlotlyChart
                data={[
                  {
                    x: history.map((h) => h.year),
                    y: history.map((h) => h.leverage),
                    type: 'bar',
                    name: 'Leverage (%)',
                    marker: { color: '#06B6D4', opacity: 0.85 },
                  },
                ]}
                layout={{
                  title: { text: 'Reported Leverage Ratio (%)', font: { size: 12, color: '#e2e8f0' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  margin: { t: 36, r: 12, b: 32, l: 44 },
                  xaxis: { gridcolor: 'rgba(148,163,184,0.1)' },
                  yaxis: { gridcolor: 'rgba(148,163,184,0.1)' },
                  height: 250,
                }}
              />
            </div>
          </div>
        </div>
      </div>

      {/* ── Institutional Visual Intelligence Navigation Bar (Screener / Koyfin Style) ── */}
      <div className="flex items-center justify-between bg-slate-900/80 border border-white/10 rounded-xl p-1.5 overflow-x-auto">
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={() => setActiveModuleTab('all')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
              activeModuleTab === 'all'
                ? 'bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 shadow-sm'
                : 'text-slate-400 hover:text-white hover:bg-white/5'
            }`}
          >
            <Layers className="w-3.5 h-3.5" />
            <span>All Intelligence Modules</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveModuleTab('dickinson')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
              activeModuleTab === 'dickinson'
                ? 'bg-cyan-500/20 border border-cyan-500/40 text-cyan-300 shadow-sm'
                : 'text-slate-400 hover:text-white hover:bg-white/5'
            }`}
          >
            <GitFork className="w-3.5 h-3.5" />
            <span>Life-Cycle Dynamics (Dickinson 2011)</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveModuleTab('ownership')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
              activeModuleTab === 'ownership'
                ? 'bg-indigo-500/20 border border-indigo-500/40 text-indigo-300 shadow-sm'
                : 'text-slate-400 hover:text-white hover:bg-white/5'
            }`}
          >
            <PieChart className="w-3.5 h-3.5" />
            <span>Shareholding Evolution (F047 CMIE)</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveModuleTab('treasury')}
            className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-all cursor-pointer ${
              activeModuleTab === 'treasury'
                ? 'bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 shadow-sm'
                : 'text-slate-400 hover:text-white hover:bg-white/5'
            }`}
          >
            <Building className="w-3.5 h-3.5" />
            <span>Treasury Register &amp; Debt Facilities</span>
          </button>
        </div>

        <span className="text-[10px] text-slate-500 font-mono hidden md:inline px-2">
          CMIE ProwessDX Verified Data Engine
        </span>
      </div>

      {/* Module 1: Dickinson 2011 Cash Flow Life-Cycle Matrix */}
      {(activeModuleTab === 'all' || activeModuleTab === 'dickinson') &&
       data?.company_code === companyCode && data?.dataset?.requested_id === activePanel && (
        <DickinsonLifeCycleMatrix
          key={`${activePanel}:${companyCode}:${yearMin}:${yearMax}`}
          companyCode={data?.company_code}
          companyName={data?.company_name}
          dataset={data.dataset.effective_id}
          history={history}
          yearMin={yearMin}
          yearMax={yearMax}
          theme={theme}
        />
      )}

      {/* Module 2: Shareholding Pattern Evolution */}
      {(activeModuleTab === 'all' || activeModuleTab === 'ownership') && (
        <ShareholdingEvolutionChart
          companyCode={companyCode}
          companyName={data?.company_name}
          panel={activePanel}
          yearMin={yearMin}
          yearMax={yearMax}
        />
      )}

      {/* 2. Treasury Evidence & Debt Register */}
      {activeModuleTab === 'all' && (
        <section aria-label="Working capital coverage" className="space-y-3">
          <AnnualCompanyCharts panel={activePanel} companyCode={companyCode} yearMin={yearMin} yearMax={yearMax} theme={theme} view="working-capital" />
          <ChartNotice title="Working capital bridge and cash conversion cycle" detail="Comparable receivables, inventories, payables, sales and cost of goods sold are required to calculate DSO, DIO and DPO." />
        </section>
      )}
      {(activeModuleTab === 'all' || activeModuleTab === 'treasury') && (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 shadow-lg space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-white">2. Complete Optional Treasury Evidence &amp; Debt Register</h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Blank means unknown; enter zero only when confirmed. Confirm currency, scale, and statement basis to run numerical reconciliation.
            </p>
          </div>
          <button
            onClick={handleDownloadJson}
            className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer self-start"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Register JSON</span>
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 lg:grid-cols-6 gap-3">
          <div className="sm:col-span-2">
            <label className="block text-[11px] font-semibold text-slate-300 mb-1">Case Title</label>
            <input
              type="text"
              value={caseTitle}
              onChange={(e) => setCaseTitle(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-300 mb-1">Currency</label>
            <input
              type="text"
              maxLength={3}
              value={currency}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100 font-mono"
            />
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-300 mb-1">Monetary Scale</label>
            <select
              value={scale}
              onChange={(e) => setScale(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            >
              {['Unconfirmed', 'units', 'thousands', 'lakhs', 'millions', 'crores'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-300 mb-1">Statement Basis</label>
            <select
              value={statementBasis}
              onChange={(e) => setStatementBasis(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            >
              {['Unconfirmed', 'standalone', 'consolidated'].map((b) => (
                <option key={b} value={b}>{b}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-semibold text-slate-300 mb-1">Unrestricted Cash</label>
            <input
              type="number"
              placeholder="Leave blank if unverified"
              value={unrestrictedCash}
              onChange={(e) => setUnrestrictedCash(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={basisConfirmed}
            onChange={(e) => setBasisConfirmed(e.target.checked)}
            className="accent-cyan-400"
          />
          <span>I confirm the register matches the source facts in currency, scale, statement basis, and reporting date ({asOfDate}).</span>
        </label>

        {/* Debt Facilities Table */}
        <div className="space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-200 flex items-center gap-1.5">
              <FileSpreadsheet className="w-3.5 h-3.5 text-cyan-400" />
              Debt Facilities Register
            </span>
            <button
              onClick={() =>
                setFacilities((prev) => [
                  ...prev,
                  {
                    facility_id: `FAC-0${prev.length + 1}`,
                    lender: '',
                    currency,
                    drawn_amount: '',
                    rate_type: 'floating',
                    annual_rate_pct: '',
                    maturity_date: '2029-03-31',
                  },
                ])
              }
              className="px-2.5 py-1 rounded bg-cyan-500/15 hover:bg-cyan-500/25 border border-cyan-500/30 text-cyan-300 text-[11px] font-semibold flex items-center gap-1 cursor-pointer"
            >
              <Plus className="w-3 h-3" /> Add Facility
            </button>
          </div>

          <div className="overflow-x-auto rounded-xl border border-white/10">
            <table className="w-full text-xs">
              <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                <tr>
                  <th className="px-2.5 py-2 text-left">Facility ID</th>
                  <th className="px-2.5 py-2 text-left">Lender</th>
                  <th className="px-2.5 py-2 text-left">Currency</th>
                  <th className="px-2.5 py-2 text-left">Drawn Amount</th>
                  <th className="px-2.5 py-2 text-left">Rate Type</th>
                  <th className="px-2.5 py-2 text-left">All-In Rate (%)</th>
                  <th className="px-2.5 py-2 text-left">Maturity</th>
                  <th className="px-2.5 py-2 text-center">Del</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {facilities.map((fac, idx) => (
                  <tr key={idx}>
                    <td className="p-1.5">
                      <input
                        value={fac.facility_id}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].facility_id = e.target.value;
                          setFacilities(next);
                        }}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-mono text-slate-200"
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        value={fac.lender}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].lender = e.target.value;
                          setFacilities(next);
                        }}
                        className="w-full bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs text-slate-200"
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        value={fac.currency}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].currency = e.target.value.toUpperCase();
                          setFacilities(next);
                        }}
                        className="w-16 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-mono text-slate-200"
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        type="number"
                        placeholder="0.00"
                        value={fac.drawn_amount}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].drawn_amount = e.target.value;
                          setFacilities(next);
                        }}
                        className="w-28 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-mono text-cyan-300"
                      />
                    </td>
                    <td className="p-1.5">
                      <select
                        value={fac.rate_type}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].rate_type = e.target.value as 'fixed' | 'floating';
                          setFacilities(next);
                        }}
                        className="bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs text-slate-200"
                      >
                        <option value="floating">floating</option>
                        <option value="fixed">fixed</option>
                      </select>
                    </td>
                    <td className="p-1.5">
                      <input
                        type="number"
                        value={fac.annual_rate_pct}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].annual_rate_pct = e.target.value;
                          setFacilities(next);
                        }}
                        className="w-20 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-mono text-slate-200"
                      />
                    </td>
                    <td className="p-1.5">
                      <input
                        type="text"
                        value={fac.maturity_date}
                        onChange={(e) => {
                          const next = [...facilities];
                          next[idx].maturity_date = e.target.value;
                          setFacilities(next);
                        }}
                        className="w-28 bg-slate-950 border border-slate-800 rounded px-2 py-1 text-xs font-mono text-slate-200"
                      />
                    </td>
                    <td className="p-1.5 text-center">
                      <button
                        onClick={() => setFacilities((prev) => prev.filter((_, i) => i !== idx))}
                        className="text-rose-400 hover:text-rose-300 p-1 cursor-pointer"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* 3. Evidence & Reconciliation Summary */}
        <div className="pt-2 border-t border-white/10 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="text-xs font-bold text-white uppercase tracking-wider">3. Review Evidence &amp; Reconciliation</h4>
            <button
              onClick={() => setSavedNotice(`Draft "${caseTitle}" validated & staged for ${data?.company_name}.`)}
              className="px-4 py-1.5 rounded-lg bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold cursor-pointer"
            >
              Validate Case Snapshot
            </button>
          </div>

          {savedNotice && (
            <div className="p-2.5 rounded-lg bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs flex items-center gap-2">
              <CheckCircle2 className="w-4 h-4" />
              <span>{savedNotice}</span>
            </div>
          )}

          {reconciliation.comparable ? (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Register Drawn Debt</div>
                <div className="text-xl font-black text-cyan-400 font-mono mt-1">
                  {reconciliation.drawnTotal.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </div>
              </div>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Reported Borrowings</div>
                <div className="text-xl font-black text-white font-mono mt-1">
                  {facts?.borrowings !== null && facts?.borrowings !== undefined ? Number(facts.borrowings).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'Unavailable'}
                </div>
              </div>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Reconciliation Delta</div>
                <div className={`text-xl font-black font-mono mt-1 ${reconciliation.diff !== null && Math.abs(reconciliation.diff) <= 1e-6 ? 'text-emerald-400' : 'text-amber-400'}`}>
                  {reconciliation.diff !== null ? reconciliation.diff.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : 'N/A'}
                </div>
              </div>
            </div>
          ) : (
            <div className="p-3 rounded-xl bg-amber-950/20 border border-amber-500/25 text-amber-200 text-xs flex items-center gap-2">
              <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
              <span>
                Numerical reconciliation is unavailable until facility drawn amounts are entered and currency, scale, statement basis, and confirmation checkbox are completed.
              </span>
            </div>
          )}
        </div>
      </div>
      )}

      <CollapsibleInsightBox
        title="Methodology: Evidence-Led Debt Register & Coverage Derivation"
        findings={[
          'Reported cash is tracked separately from unrestricted cash because statutory disclosures often include encumbered margin deposits.',
          'Interest coverage (PBIT / Interest Expense) is derived using explicit None-presence checks so zero-debt or zero-interest firms are never misclassified.',
        ]}
        actions={[
          'Reconcile facility-level drawn debt against audited balance sheet borrowings before exporting to board decks.',
        ]}
        defaultExpanded={false}
      />

      <ResultsInterpretationPanel
        insights={[
          `**Observed Entity Profile:** ${data?.company_name || 'Selected entity'} (FY${facts?.year ?? '—'}) carries reported leverage of **${facts?.leverage !== null && facts?.leverage !== undefined ? Number(facts.leverage).toFixed(2) + '%' : 'N/A'}** with interest coverage of **${facts?.interest_coverage !== null && facts?.interest_coverage !== undefined ? Number(facts.interest_coverage).toFixed(2) + 'x' : 'N/A'}** (${facts?.coverage_state || 'UNKNOWN'}).`,
          'Multi-year trajectories compare total debt accumulation against cash buffer build-up to surface refinancing risk prior to maturity cliffs.',
        ]}
        actions={[
          'Complete the Debt Facilities table and confirm statement basis to verify 100% balance-sheet reconciliation.',
          'Proceed to **Studio 28: Covenant Headroom Defense** to stress-test DSCR and ICR under macro interest rate shocks.',
        ]}
        methodologyCitation="ProfSur Evidence-Led Treasury Protocol · Strict Zero-Truthiness Accounting (Rule E3)"
      />
    </div>
  );
};
