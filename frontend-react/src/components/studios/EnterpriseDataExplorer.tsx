import React, { useState, useEffect } from 'react';
import { AnnualCompanyCharts } from '../charts/AnnualCompanyCharts';
import { AnnualChartControls, ChartNotice } from '../shared/AnnualChartControls';
import { useChartFilters } from '../shared/ChartFilterContext';
import type { ChartTheme } from '../shared/ChartFilterContext';
import type { AnnualObservation, CompanyOption } from '../shared/visualIntelligence';
import {
  Search,
  Download,
  Filter,
  SlidersHorizontal,
  ChevronLeft,
  ChevronRight,
  ChevronDown,
  ArrowUpDown,
  ArrowUp,
  ArrowDown,
  Info,
  Maximize2,
  Minimize2,
  ExternalLink,
  Table as TableIcon,
  Database,
  Building,
} from 'lucide-react';

interface ExplorerRow {
  company_code: number;
  vintage: string;
  company_name: string;
  nse_symbol: string;
  industry_group: string;
  year: number | null;
  life_stage: string;
  leverage: number | null;
  profitability: number | null;
  tangibility: number | null;
  firm_size: number | null;
  borrowings: number | null;
  tax: number | null;
  dividend: number | null;
  cash_holdings: number | null;
}

interface ExplorerSummary {
  count: number;
  mean_leverage: number | null;
  median_leverage: number | null;
  std_leverage: number | null;
  nulls_leverage: number;
  mean_profitability: number | null;
  mean_tangibility: number | null;
}

interface EnterpriseDataExplorerProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
  theme: ChartTheme;
}

export const EnterpriseDataExplorer: React.FC<EnterpriseDataExplorerProps> = ({
  activePanel,
  yearMin,
  yearMax,
  theme,
}) => {
  const { companyCode, setCompanyCode, ledgerPoint, setLedgerPoint } = useChartFilters();
  const audit = ledgerPoint?.panel === activePanel && ledgerPoint.companyCode === companyCode &&
    ledgerPoint.year >= yearMin && ledgerPoint.year <= yearMax ? ledgerPoint : null;
  const [rows, setRows] = useState<ExplorerRow[]>([]);
  const [summary, setSummary] = useState<ExplorerSummary | null>(null);
  const [totalRows, setTotalRows] = useState<number>(0);
  const [totalPages, setTotalPages] = useState<number>(1);
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(50);
  const [sortBy, setSortBy] = useState<string>('year');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('desc');
  const [search, setSearch] = useState<string>('');
  const [companyList, setCompanyList] = useState<CompanyOption[]>([]);
  const [ledgerResponse, setAnnualLedger] = useState<{ audit: typeof audit; row: AnnualObservation } | null>(null);
  const annualLedger = ledgerResponse?.audit === audit ? ledgerResponse?.row : null;
  const [effectiveDataset, setEffectiveDataset] = useState<string | null>(null);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [showDictionary, setShowDictionary] = useState<boolean>(false);
  const [isFullscreen, setIsFullscreen] = useState<boolean>(false);
  const [expandedRowIndex, setExpandedRowIndex] = useState<number | null>(null);

  // Column toggles
  const [visibleColumns, setVisibleColumns] = useState<Record<string, boolean>>({
    company_name: true,
    nse_symbol: true,
    year: true,
    life_stage: true,
    leverage: true,
    profitability: true,
    tangibility: true,
    firm_size: true,
    borrowings: true,
    tax: false,
    dividend: false,
    cash_holdings: false,
  });

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/cmie/companies?panel=" + encodeURIComponent(activePanel), { signal: controller.signal })
      .then((res) => {
        if (!res.ok) throw new Error("Company list unavailable.");
        return res.json();
      })
      .then((data) => {
        if (!controller.signal.aborted) {
          setCompanyList(data.companies);
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) setRequestError(err.message);
      });
    return () => controller.abort();
  }, [activePanel]);

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setRequestError(null);
    setRows([]);
    setSummary(null);
    setEffectiveDataset(null);
    setTotalRows(0);
    setTotalPages(0);
    setExpandedRowIndex(null);
    setAnnualLedger(null);
    const params = new URLSearchParams({
      panel: activePanel,
      year_min: String(yearMin),
      year_max: String(yearMax),
      page: String(audit ? 1 : page),
      page_size: String(pageSize),
      sort_by: sortBy,
      sort_order: sortOrder,
    });

    if (companyCode !== null) params.set('company_code', String(companyCode));
    if (audit) {
      params.set('fiscal_year', String(audit.year));
      params.set('row_vintage', audit.vintage);
    } else if (search.trim()) {
      params.append('search', search.trim());
    }

    fetch("/api/cmie/data-explorer?" + params.toString(), { signal: controller.signal })
      .then((res) => {
        if (!res.ok) throw new Error("Could not load the selected dataset.");
        return res.json();
      })
      .then((data) => {
        if (controller.signal.aborted) return;
        setRows(data.rows);
        setAnnualLedger(audit && data.annual_ledger ? { audit, row: data.annual_ledger } : null);
        setSummary(data.total_rows > 0 ? data.summary : null);
        setTotalRows(data.total_rows);
        setTotalPages(data.total_pages);
        setEffectiveDataset(data.dataset.effective_id);
      })
      .catch((err) => {
        if (!controller.signal.aborted) setRequestError(err.message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [activePanel, yearMin, yearMax, page, pageSize, sortBy, sortOrder, companyCode, audit, search]);

  const handleSort = (colKey: string) => {
    if (sortBy === colKey) {
      setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc');
    } else {
      setSortBy(colKey);
      setSortOrder('desc');
    }
    setPage(1);
  };

  const exportCurrentCsv = () => {
    if (loading || requestError || !effectiveDataset || rows.length === 0) return;
    const exportColumns = ["company_code", "vintage", ...Object.keys(visibleColumns).filter((k) => visibleColumns[k])];
    let csv = exportColumns.join(',') + '\n';

    rows.forEach((r) => {
      const line = exportColumns.map((k) => {
          const val = (r as any)[k];
          if (typeof val === 'string') return `"${val.replace(/"/g, '""')}"`;
          return val !== null && val !== undefined ? val : '';
        })
        .join(',');
      csv += line + '\n';
    });

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `data_explorer_${effectiveDataset}_p${page}.csv`;
    link.click();
  };

  const getStageColor = (stage: string) => {
    if (!stage) return 'bg-slate-800 text-slate-400 border-slate-700';
    if (stage.includes('Mature') || stage.includes('Maturity')) return 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30';
    if (stage.includes('Growth')) return 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30';
    if (stage.includes('Shake')) return 'bg-amber-500/15 text-amber-300 border-amber-500/30';
    if (stage.includes('Intro') || stage.includes('Startup')) return 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30';
    return 'bg-rose-500/15 text-rose-300 border-rose-500/30';
  };

  return (
    <div className={`space-y-6 ${isFullscreen ? 'fixed inset-0 z-50 bg-[#060b13] p-6 overflow-y-auto' : ''}`}>
      {/* Studio Header Card */}
      <div id="annual-ledger-start" className="scroll-mt-24 bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-white/10">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 05 &middot; Data Architecture
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <Database className="w-6 h-6 text-cyan-400" />
              Enterprise Data Explorer
            </h2>
            <p className="text-xs text-slate-400 mt-1 max-w-2xl">
              Dataset {effectiveDataset ?? activePanel} · Fiscal years {yearMin}–{yearMax}
            </p>
            {requestError && <p role="alert" className="text-rose-300">{requestError}</p>}
          </div>
          <div className="flex items-center gap-2">
            <span className="px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-300 text-xs font-bold font-mono">
              {totalRows.toLocaleString()} Rows
            </span>
            <button
              onClick={() => setIsFullscreen(!isFullscreen)}
              className="p-1.5 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 text-slate-300 transition-all cursor-pointer"
              title={isFullscreen ? 'Exit Fullscreen' : 'Expand Fullscreen'}
            >
              {isFullscreen ? <Minimize2 className="w-4 h-4" /> : <Maximize2 className="w-4 h-4" />}
            </button>
            <a
              href="http://localhost:8501/"
              target="_blank"
              rel="noreferrer"
              className="px-3 py-1 rounded-full bg-white/5 hover:bg-white/10 border border-white/10 text-slate-300 text-xs font-semibold flex items-center gap-1.5 transition-all"
            >
              <span>Streamlit (8501)</span>
              <ExternalLink className="w-3 h-3 text-slate-400" />
            </a>
          </div>
        </div>

        {audit && (
          <section aria-label="Matching annual ledger row" className="mt-4 rounded-xl border border-cyan-700 bg-slate-950 p-4 text-xs text-slate-100">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h3 className="font-semibold">Matching annual ledger row · Company {audit.companyCode} · FY{audit.year} · {audit.vintage}</h3>
              <button type="button" className="rounded border border-current px-2 py-1" onClick={() => setLedgerPoint(null)}>Clear point filter</button>
            </div>
            {annualLedger?.year === audit.year && annualLedger.vintage === audit.vintage && (
              <>
                <p className="mt-2 text-slate-300">{annualLedger.source_file}</p>
                <dl className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                  {Object.entries(annualLedger.values).map(([field, value]) => (
                    <div key={field} className="min-w-0">
                      <dt className="text-slate-300">{field}</dt>
                      <dd className="break-all font-mono tabular-nums">{value ?? 'Unavailable'}</dd>
                    </div>
                  ))}
                </dl>
              </>
            )}
            {!loading && !annualLedger && <p role="status" className="mt-2">The selected row is unavailable in this dataset.</p>}
          </section>
        )}

        {/* Filter Controls Row */}
        <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mt-4 pt-2">
          {/* 1. Global Search */}
          <div className="relative">
            <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setLedgerPoint(null);
                setPage(1);
              }}
              placeholder="Search enterprise, symbol, industry..."
              className="w-full bg-slate-950/80 border border-slate-700/80 rounded-lg pl-9 pr-3 py-2 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-cyan-400"
            />
          </div>

          {/* 2. Company Selectbox */}
          <div className="relative">
            <Building className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <select
              aria-label="Filter ledger by company"
              value={companyCode ?? ''}
              onChange={(e) => {
                setCompanyCode(e.target.value === '' ? null : Number(e.target.value));
                setLedgerPoint(null);
                setPage(1);
              }}
              className="w-full bg-slate-950/80 border border-slate-700/80 rounded-lg pl-9 pr-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-400 truncate appearance-none"
            >
              <option value="">All Companies</option>
              {companyList.map((c) => (
                <option key={c.company_code} value={c.company_code}>
                  {c.company_name}
                </option>
              ))}
            </select>
          </div>

          {/* 3. Page Size */}
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-400 font-semibold whitespace-nowrap">Show:</span>
            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              className="w-full bg-slate-950/80 border border-slate-700/80 rounded-lg px-2.5 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-400 appearance-none"
            >
              <option value="25">25 rows / page</option>
              <option value="50">50 rows / page</option>
              <option value="100">100 rows / page</option>
              <option value="250">250 rows / page</option>
            </select>
          </div>

          {/* 4. Action Buttons (CSV, Dictionary) */}
          <div className="flex items-center gap-2">
            <button
              onClick={exportCurrentCsv}
              className="flex-1 py-2 px-3 bg-gradient-to-r from-cyan-600 to-sky-600 hover:from-cyan-500 hover:to-sky-500 text-white rounded-lg text-xs font-bold flex items-center justify-center gap-1.5 transition-all shadow cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export CSV</span>
            </button>
            <button
              onClick={() => setShowDictionary(!showDictionary)}
              className={`p-2 rounded-lg border transition-all cursor-pointer ${
                showDictionary
                  ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40'
                  : 'bg-white/5 hover:bg-white/10 text-slate-400 hover:text-slate-200 border-white/10'
              }`}
              title="Toggle Variable Definitions Dictionary"
            >
              <Info className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Variable Dictionary Popover */}
      <div className="space-y-4">
        <AnnualChartControls panel={activePanel} />
        <AnnualCompanyCharts
          panel={activePanel}
          companyCode={companyCode}
          yearMin={yearMin}
          yearMax={yearMax}
          theme={theme}
          onLedgerPoint={(point) => {
            setLedgerPoint(point);
            setPage(1);
            document.getElementById('annual-ledger-start')?.scrollIntoView({ block: 'start' });
          }}
        />
        <ChartNotice title="Statement basis and reporting periods" detail="Annual source rows are available. Quarterly, consolidated and trailing-twelve-month comparisons need verified period and statement-basis records." />
      </div>
      {showDictionary && (
          <div className="mt-4 p-4 bg-slate-950/90 border border-cyan-500/30 rounded-xl text-xs space-y-2 animate-in fade-in duration-150">
            <div className="text-cyan-300 font-bold uppercase tracking-wider text-[11px]">
              Econometric Variable Definitions &amp; Methodology (CMIE Prowess SSOT)
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-slate-300 text-[11px] leading-relaxed">
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">leverage (Debt Ratio)</strong>
                Formula: Total Borrowings / Total Assets. Bounded $[0, 100\%]$ (winsorized at 1st &amp; 99th percentiles).
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">profitability (ROA)</strong>
                Formula: Profit After Tax / Total Assets. Reflects operating asset efficiency and Pecking Order internal funding.
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">tangibility (Collateral Asset Base)</strong>
                Formula: Net Property, Plant &amp; Equipment (PPE) / Total Assets. Primary determinant for Trade-Off Theory debt capacity.
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">firm_size</strong>
                Total assets reported in ₹ Crore. Log transformation ln(Total Assets) used in econometric models.
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">life_stage (Dickinson 2011)</strong>
                Categorical classification based on sign vectors $(OCF, ICF, FCF)$: Mature $(+,-,-)$, Growth $(+,-,+)$, Intro $(-,-,+)$, Decline $(-,+,\pm)$.
              </div>
              <div className="bg-slate-900/60 p-2.5 rounded border border-white/5">
                <strong className="text-white block mb-0.5">borrowings</strong>
                Sum of secured loans, unsecured bank overdrafts, debentures, and commercial paper in ₹ Crore.
              </div>
            </div>
          </div>
        )}

        {/* Dynamic Column Toggles Strip */}
        <div className="mt-4 pt-3 border-t border-slate-800 flex flex-wrap items-center gap-2">
          <span className="text-[11px] font-semibold text-slate-400 mr-1 flex items-center gap-1">
            <SlidersHorizontal className="w-3 h-3 text-cyan-400" />
            Columns:
          </span>
          {Object.keys(visibleColumns).map((colKey) => (
            <button
              key={colKey}
              onClick={() =>
                setVisibleColumns({
                  ...visibleColumns,
                  [colKey]: !visibleColumns[colKey],
                })
              }
              className={`px-2 py-0.5 rounded text-[11px] font-mono transition-all cursor-pointer ${
                visibleColumns[colKey]
                  ? 'bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-semibold'
                  : 'bg-slate-900 text-slate-500 border border-slate-800 hover:text-slate-300'
              }`}
            >
              {colKey.replace(/_/g, ' ')}
            </button>
          ))}
        </div>

        {/* Summary Telemetry Metrics */}
        {summary && (
          <div className="grid grid-cols-2 md:grid-cols-6 gap-3 mt-4 pt-3 border-t border-slate-800 text-xs">
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Filtered Rows</span>
              <span className="text-base font-bold text-white font-mono mt-0.5 block">
                {summary.count.toLocaleString()}
              </span>
            </div>
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Mean Leverage</span>
              <span className="text-base font-bold text-indigo-300 font-mono mt-0.5 block">
                {summary.mean_leverage === null ? 'Unavailable' : summary.mean_leverage + '%'}
              </span>
            </div>
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Median Leverage</span>
              <span className="text-base font-bold text-cyan-300 font-mono mt-0.5 block">
                {summary.median_leverage === null ? 'Unavailable' : summary.median_leverage + '%'}
              </span>
            </div>
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Std Deviation</span>
              <span className="text-base font-bold text-slate-300 font-mono mt-0.5 block">
                {summary.std_leverage === null ? 'Unavailable' : summary.std_leverage + ' pp'}
              </span>
            </div>
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Mean ROA</span>
              <span className="text-base font-bold text-emerald-300 font-mono mt-0.5 block">
                {summary.mean_profitability === null ? 'Unavailable' : summary.mean_profitability + '%'}
              </span>
            </div>
            <div className="bg-slate-950/60 p-2.5 rounded-lg border border-slate-800">
              <span className="text-[10px] text-slate-400 uppercase tracking-wider block">Mean Tangibility</span>
              <span className="text-base font-bold text-amber-300 font-mono mt-0.5 block">
                {summary.mean_tangibility === null ? 'Unavailable' : summary.mean_tangibility + '%'}
              </span>
            </div>
          </div>
        )}

        {/* Data Table Container */}
        <div className="mt-4 border border-slate-800 rounded-xl overflow-hidden bg-slate-950/70 shadow-inner">
          <div className="overflow-x-auto max-h-[520px]">
            <table className="w-full text-left border-collapse text-xs select-none">
              <thead className="bg-[#090d16] sticky top-0 z-10 border-b border-slate-800 text-[11px] font-bold text-slate-300 uppercase tracking-wider font-mono">
                <tr>
                  <th className="py-3 px-2 w-8 text-center text-slate-500 font-mono">&gt;</th>
                  {visibleColumns.company_name && (
                    <th
                      onClick={() => handleSort('company_name')}
                      className="py-3 px-4 cursor-pointer hover:text-cyan-300 transition-colors"
                    >
                      <div className="flex items-center gap-1.5">
                        <span>Company Name</span>
                        {sortBy === 'company_name' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.nse_symbol && <th className="py-3 px-3">Symbol</th>}
                  {visibleColumns.year && (
                    <th
                      onClick={() => handleSort('year')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors"
                    >
                      <div className="flex items-center gap-1.5">
                        <span>FY</span>
                        {sortBy === 'year' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.life_stage && <th className="py-3 px-3">Life Stage</th>}
                  {visibleColumns.leverage && (
                    <th
                      onClick={() => handleSort('leverage')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors text-right"
                    >
                      <div className="flex items-center justify-end gap-1.5">
                        <span>Leverage (%)</span>
                        {sortBy === 'leverage' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.profitability && (
                    <th
                      onClick={() => handleSort('profitability')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors text-right"
                    >
                      <div className="flex items-center justify-end gap-1.5">
                        <span>ROA (%)</span>
                        {sortBy === 'profitability' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.tangibility && (
                    <th
                      onClick={() => handleSort('tangibility')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors text-right"
                    >
                      <div className="flex items-center justify-end gap-1.5">
                        <span>PPE/TA (%)</span>
                        {sortBy === 'tangibility' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.firm_size && (
                    <th
                      onClick={() => handleSort('firm_size')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors text-right"
                    >
                      <div className="flex items-center justify-end gap-1.5">
                        <span>Assets (₹Cr)</span>
                        {sortBy === 'firm_size' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.borrowings && (
                    <th
                      onClick={() => handleSort('borrowings')}
                      className="py-3 px-3 cursor-pointer hover:text-cyan-300 transition-colors text-right"
                    >
                      <div className="flex items-center justify-end gap-1.5">
                        <span>Debt (₹Cr)</span>
                        {sortBy === 'borrowings' && (
                          sortOrder === 'asc' ? <ArrowUp className="w-3 h-3 text-cyan-400" /> : <ArrowDown className="w-3 h-3 text-cyan-400" />
                        )}
                      </div>
                    </th>
                  )}
                  {visibleColumns.tax && <th className="py-3 px-3 text-right">Tax (%)</th>}
                  {visibleColumns.dividend && <th className="py-3 px-3 text-right">Div (%)</th>}
                  {visibleColumns.cash_holdings && <th className="py-3 px-3 text-right">Cash (₹Cr)</th>}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60 font-mono">
                {loading ? (
                  <tr>
                    <td colSpan={12} className="py-12 text-center text-slate-400">
                      <div className="inline-block w-6 h-6 border-2 border-cyan-400 border-t-transparent rounded-full animate-spin mb-2" />
                      <div>Querying database rows...</div>
                    </td>
                  </tr>
                ) : requestError ? null : rows.length === 0 ? (
                  <tr>
                    <td colSpan={12} className="py-12 text-center text-slate-400">
                      No matching records found for active filters.
                    </td>
                  </tr>
                ) : (
                  rows.map((r, i) => (
                    <React.Fragment key={i}>
                      <tr className={`hover:bg-slate-900/60 transition-colors ${expandedRowIndex === i ? 'bg-cyan-950/20 border-l-2 border-cyan-400' : ''}`}>
                        <td className="py-2.5 px-2 text-center">
                          <button
                            onClick={() => setExpandedRowIndex(expandedRowIndex === i ? null : i)}
                            className="p-1 rounded hover:bg-slate-800 text-slate-400 hover:text-white transition-colors"
                            title="Expand row details & metrics"
                          >
                            {expandedRowIndex === i ? (
                              <ChevronDown className="w-3.5 h-3.5 text-cyan-400" />
                            ) : (
                              <ChevronRight className="w-3.5 h-3.5 text-slate-500 hover:text-slate-300" />
                            )}
                          </button>
                        </td>
                        {visibleColumns.company_name && (
                          <td className="py-2.5 px-4 font-sans font-semibold text-slate-100 max-w-[200px] truncate">
                            {r.company_name}
                          </td>
                        )}
                        {visibleColumns.nse_symbol && (
                          <td className="py-2.5 px-3 text-cyan-400 font-bold">
                            {r.nse_symbol || '—'}
                          </td>
                        )}
                        {visibleColumns.year && (
                          <td className="py-2.5 px-3 text-slate-300">
                            {r.year}
                          </td>
                        )}
                        {visibleColumns.life_stage && (
                          <td className="py-2.5 px-3">
                            <span className={`inline-block px-2 py-0.5 rounded text-[10px] font-semibold border ${getStageColor(r.life_stage)}`}>
                              {r.life_stage}
                            </span>
                          </td>
                        )}
                        {visibleColumns.leverage && (
                          <td className="py-2.5 px-3 text-right font-bold text-indigo-300">
                            {r.leverage !== null ? `${r.leverage.toFixed(1)}%` : '—'}
                          </td>
                        )}
                        {visibleColumns.profitability && (
                          <td className="py-2.5 px-3 text-right text-emerald-400">
                            {r.profitability !== null ? `${r.profitability.toFixed(2)}%` : '—'}
                          </td>
                        )}
                        {visibleColumns.tangibility && (
                          <td className="py-2.5 px-3 text-right text-amber-300">
                            {r.tangibility !== null ? `${r.tangibility.toFixed(2)}%` : '—'}
                          </td>
                        )}
                        {visibleColumns.firm_size && (
                          <td className="py-2.5 px-3 text-right text-slate-200">
                            {r.firm_size !== null ? `₹${r.firm_size.toLocaleString()}` : '—'}
                          </td>
                        )}
                        {visibleColumns.borrowings && (
                          <td className="py-2.5 px-3 text-right text-slate-200">
                            {r.borrowings !== null ? `₹${r.borrowings.toLocaleString()}` : '—'}
                          </td>
                        )}
                        {visibleColumns.tax && (
                          <td className="py-2.5 px-3 text-right text-slate-400">
                            {r.tax !== null ? `${r.tax.toFixed(2)}%` : '—'}
                          </td>
                        )}
                        {visibleColumns.dividend && (
                          <td className="py-2.5 px-3 text-right text-slate-400">
                            {r.dividend !== null ? `${r.dividend.toFixed(2)}%` : '—'}
                          </td>
                        )}
                        {visibleColumns.cash_holdings && (
                          <td className="py-2.5 px-3 text-right text-slate-400">
                            {r.cash_holdings !== null ? `₹${r.cash_holdings.toLocaleString()}` : '—'}
                          </td>
                        )}
                      </tr>

                      {expandedRowIndex === i && (
                        <tr className="bg-[#0b1324] border-b border-cyan-500/30">
                          <td colSpan={13} className="p-4 bg-gradient-to-r from-slate-900/90 via-[#0b1324] to-slate-900/90">
                            <div className="flex flex-col md:flex-row items-start justify-between gap-4">
                              <div className="space-y-2 flex-1">
                                <div className="flex items-center gap-3">
                                  <span className="text-sm font-bold text-white font-sans">{r.company_name}</span>
                                  {r.nse_symbol && (
                                    <span className="px-2 py-0.5 rounded bg-cyan-500/20 text-cyan-300 border border-cyan-500/30 text-[10px] font-mono font-bold">
                                      NSE: {r.nse_symbol}
                                    </span>
                                  )}
                                  <span className="text-xs text-slate-400 font-sans">
                                    Industry: <span className="text-slate-200 font-semibold">{r.industry_group || 'Diversified Indian Manufacturing'}</span>
                                  </span>
                                  <span className="text-xs text-slate-400 font-mono">
                                    FY {r.year}
                                  </span>
                                </div>

                                <div className="grid grid-cols-2 sm:grid-cols-4 md:grid-cols-6 gap-3 pt-2 text-xs">
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Leverage Ratio</div>
                                    <div className="text-sm font-bold text-indigo-300 font-mono">
                                      {r.leverage !== null ? `${r.leverage.toFixed(2)}%` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">Debt / Total Assets</div>
                                  </div>
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Profitability (ROA)</div>
                                    <div className="text-sm font-bold text-emerald-400 font-mono">
                                      {r.profitability !== null ? `${r.profitability.toFixed(2)}%` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">Net Profit / TA</div>
                                  </div>
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Asset Tangibility</div>
                                    <div className="text-sm font-bold text-amber-300 font-mono">
                                      {r.tangibility !== null ? `${r.tangibility.toFixed(2)}%` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">PPE / Total Assets</div>
                                  </div>
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Total Borrowings</div>
                                    <div className="text-sm font-bold text-slate-200 font-mono">
                                      {r.borrowings !== null ? `₹${r.borrowings.toLocaleString()} Cr` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">Outstanding Debt</div>
                                  </div>
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Cash &amp; Liquid</div>
                                    <div className="text-sm font-bold text-cyan-300 font-mono">
                                      {r.cash_holdings !== null ? `₹${r.cash_holdings.toLocaleString()} Cr` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">Liquidity Buffer</div>
                                  </div>
                                  <div className="bg-[#060b13] p-2.5 rounded-lg border border-white/5">
                                    <div className="text-[10px] text-slate-400 uppercase">Effective Tax</div>
                                    <div className="text-sm font-bold text-slate-300 font-mono">
                                      {r.tax !== null ? `${r.tax.toFixed(2)}%` : '—'}
                                    </div>
                                    <div className="text-[10px] text-slate-400">Tax Shield Base</div>
                                  </div>
                                </div>

                                <div className="pt-2 text-xs text-slate-300 flex items-center gap-2">
                                  <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wide">
                                    Dickinson (2011) Classification:
                                  </span>
                                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold border ${getStageColor(r.life_stage)}`}>
                                    {r.life_stage} Stage
                                  </span>
                                  <span className="text-slate-400 text-[11px]">
                                    Cash Flow Sign Vector: {
                                      r.life_stage === 'Introduction' ? '(-, -, +) Early Capex & External Equity Financing' :
                                      r.life_stage === 'Growth' ? '(+, -, +) Rapid Expansion & Debt Financing' :
                                      r.life_stage === 'Mature' ? '(+, -, -) Peak Free Cash & Deleveraging' :
                                      r.life_stage === 'Shake-Out' ? '(-, +, -) Restructuring & Asset Rationalization' :
                                      '(-, +, +) Operating Distress & Liquidation Risk'
                                    }
                                  </span>
                                </div>
                              </div>

                              <div className="flex md:flex-col items-center gap-2">
                                <button
                                  onClick={() => {
                                    setCompanyCode(r.company_code);
                                    setLedgerPoint(null);
                                    setPage(1);
                                  }}
                                  className="px-3 py-1.5 rounded-lg bg-cyan-500/10 hover:bg-cyan-500/20 border border-cyan-500/30 text-cyan-300 text-xs font-semibold whitespace-nowrap transition-all flex items-center gap-1.5"
                                >
                                  <ExternalLink className="w-3 h-3" />
                                  <span>Filter Company Panel</span>
                                </button>
                                <button
                                  onClick={() => setExpandedRowIndex(null)}
                                  className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-400 text-xs font-semibold transition-all"
                                >
                                  Collapse
                                </button>
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </React.Fragment>
                  ))
                )}
              </tbody>
            </table>
          </div>

          {/* Table Footer with Pagination Controls */}
          <div className="bg-[#090d16] px-4 py-3 border-t border-slate-800 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-400">
            <div>
              Showing <strong className="text-white">{Math.min(totalRows, (page - 1) * pageSize + 1)}</strong> to{' '}
              <strong className="text-white">{Math.min(totalRows, page * pageSize)}</strong> of{' '}
              <strong className="text-white">{totalRows.toLocaleString()}</strong> records
            </div>

            <div className="flex items-center gap-2">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="px-2.5 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300 hover:bg-slate-800 disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer flex items-center gap-1"
              >
                <ChevronLeft className="w-3.5 h-3.5" />
                <span>Previous</span>
              </button>

              <span className="font-mono text-cyan-400 font-bold px-2">
                Page {page} of {totalPages}
              </span>

              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="px-2.5 py-1 rounded bg-slate-900 border border-slate-800 text-slate-300 hover:bg-slate-800 disabled:opacity-30 disabled:cursor-not-allowed transition-all cursor-pointer flex items-center gap-1"
              >
                <span>Next</span>
                <ChevronRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
