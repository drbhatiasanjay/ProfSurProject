import React, { useCallback, useMemo, useState } from 'react';
import { GitFork, Info, Calendar } from 'lucide-react';
import { FinancialChartFrame } from '../shared/FinancialChartFrame';
import type { AuditPointInfo } from '../shared/FinancialChartFrame';

export type DickinsonStage = 'Introduction' | 'Growth' | 'Mature' | 'Shake-out' | 'Decline';

export interface CashFlowYearRecord {
  year: number;
  vintage: string;
  ncfo: number | null;
  ncfi: number | null;
  ncff: number | null;
}

export interface DickinsonLifeCycleMatrixProps {
  companyCode?: string | number;
  companyName?: string;
  history?: CashFlowYearRecord[];
  dataset?: string;
  yearMin: number;
  yearMax: number;
  theme?: 'dark' | 'light';
  className?: string;
}

interface MatrixPattern {
  id: number;
  cfoSign: '+' | '-';
  cfiSign: '+' | '-';
  cffSign: '+' | '-';
  stage: DickinsonStage;
  subType: string;
  economicMeaning: string;
  colorBg: string;
  colorBorder: string;
  colorText: string;
}

const DICKINSON_PATTERNS: MatrixPattern[] = [
  {
    id: 1,
    cfoSign: '-',
    cfiSign: '-',
    cffSign: '+',
    stage: 'Introduction',
    subType: 'Organic Startup / CapEx Push',
    economicMeaning: 'Operating losses and heavy capital expenditures funded by external debt/equity issuance.',
    colorBg: 'bg-sky-500/10',
    colorBorder: 'border-sky-500/30',
    colorText: 'text-sky-400',
  },
  {
    id: 2,
    cfoSign: '+',
    cfiSign: '-',
    cffSign: '+',
    stage: 'Growth',
    subType: 'Expansionary Engine',
    economicMeaning: 'Positive operating cash flow reinvested alongside debt/equity to aggressively expand capacity.',
    colorBg: 'bg-emerald-500/10',
    colorBorder: 'border-emerald-500/30',
    colorText: 'text-emerald-400',
  },
  {
    id: 3,
    cfoSign: '+',
    cfiSign: '-',
    cffSign: '-',
    stage: 'Mature',
    subType: 'Cash Cow / Deleveraging',
    economicMeaning: 'Robust operating cash flow funds sustaining CapEx and repays debt / yields dividends.',
    colorBg: 'bg-indigo-500/10',
    colorBorder: 'border-indigo-500/30',
    colorText: 'text-indigo-400',
  },
  {
    id: 4,
    cfoSign: '-',
    cfiSign: '-',
    cffSign: '-',
    stage: 'Shake-out',
    subType: 'Liquidity Squeeze',
    economicMeaning: 'Operating deficits paired with debt retirement or dividend inertia, depleting liquidity.',
    colorBg: 'bg-amber-500/10',
    colorBorder: 'border-amber-500/30',
    colorText: 'text-amber-400',
  },
  {
    id: 5,
    cfoSign: '+',
    cfiSign: '+',
    cffSign: '+',
    stage: 'Shake-out',
    subType: 'Restructuring / Asset Sales',
    economicMeaning: 'Operating cash augmented by asset/division sales and new debt to maintain solvency.',
    colorBg: 'bg-amber-500/10',
    colorBorder: 'border-amber-500/30',
    colorText: 'text-amber-400',
  },
  {
    id: 6,
    cfoSign: '+',
    cfiSign: '+',
    cffSign: '-',
    stage: 'Shake-out',
    subType: 'Strategic Divestment',
    economicMeaning: 'Harvesting cash from operations and asset sales to rapidly pay down debt obligations.',
    colorBg: 'bg-amber-500/10',
    colorBorder: 'border-amber-500/30',
    colorText: 'text-amber-400',
  },
  {
    id: 7,
    cfoSign: '-',
    cfiSign: '+',
    cffSign: '+',
    stage: 'Decline',
    subType: 'Distress / Asset Liquidation',
    economicMeaning: 'Operating cash deficits funded by emergency asset sales and expensive external debt/infusions.',
    colorBg: 'bg-rose-500/10',
    colorBorder: 'border-rose-500/30',
    colorText: 'text-rose-400',
  },
  {
    id: 8,
    cfoSign: '-',
    cfiSign: '+',
    cffSign: '-',
    stage: 'Decline',
    subType: 'Terminal Contraction',
    economicMeaning: 'Negative operations, liquidation of core assets, and creditor claims forcing cash outflows.',
    colorBg: 'bg-rose-500/10',
    colorBorder: 'border-rose-500/30',
    colorText: 'text-rose-400',
  },
];

function cashFlowSign(value: number | null) {
  if (value === null || !Number.isFinite(value)) return '—';
  if (value === 0) return '0';
  return value > 0 ? '+' : '-';
}

export function classifyDickinsonStage(cfo: number | null, cfi: number | null, cff: number | null) {
  const [o, i, f] = [cfo, cfi, cff].map(cashFlowSign);
  const match = DICKINSON_PATTERNS.find(
    (p) => p.cfoSign === o && p.cfiSign === i && p.cffSign === f
  );
  return match ? { stage: match.stage, patternId: match.id } : null;
}

const CASH_FLOWS = [
  { field: 'ncfo', name: 'Operating', color: '#38bdf8' },
  { field: 'ncfi', name: 'Investing', color: '#a78bfa' },
  { field: 'ncff', name: 'Financing', color: '#f59e0b' },
] as const;

const CASH_FLOW_LAYOUT: Partial<Plotly.Layout> = {
  barmode: 'group',
  xaxis: { tickformat: 'd', dtick: 1 },
  yaxis: { title: { text: 'Reported amount' }, zeroline: true },
};

export const DickinsonLifeCycleMatrix: React.FC<DickinsonLifeCycleMatrixProps> = ({
  companyCode,
  companyName,
  history = [],
  dataset,
  yearMin,
  yearMax,
  theme = 'dark',
  className = '',
}) => {
  const [selectedYear, setSelectedYear] = useState<number>();
  const selectPointYear = useCallback(({ x }: AuditPointInfo) => setSelectedYear(Number(x)), []);
  const years = useMemo(() => history
    .filter((row) => row.year >= yearMin && row.year <= yearMax)
    .sort((a, b) => a.year - b.year)
    .map((row) => ({
      ...row,
      classification: classifyDickinsonStage(row.ncfo, row.ncfi, row.ncff),
    })), [history, yearMin, yearMax]);
  const chartData = useMemo((): Plotly.Data[] => CASH_FLOWS.map(({ field, name, color }) => ({
    type: 'bar',
    name,
    x: years.map((row) => row.year),
    y: years.map((row) => row[field]),
    customdata: years.map((row) => row.vintage),
    marker: { color },
    hovertemplate: 'FY%{x} · %{y}<br>Vintage: %{customdata}<extra>%{fullData.name}</extra>',
  })), [years]);
  const latest = years[years.length - 1];
  const selected = years.find((row) => row.year === selectedYear) ?? latest;
  const hasCashFlows = years.some((row) => CASH_FLOWS.some(({ field }) => row[field] !== null));
  let longevity = 0;
  if (latest?.classification) {
    for (let i = years.length - 1; i >= 0; i--) {
      const row = years[i];
      if (row.year !== latest.year - longevity || row.vintage !== latest.vintage ||
          row.classification?.stage !== latest.classification.stage) break;
      longevity++;
    }
  }
  const patternYearMap = useMemo(() => {
    const map = new Map<number, number[]>();
    for (const { classification, year } of years) {
      if (!classification) continue;
      const list = map.get(classification.patternId) ?? [];
      list.push(year);
      map.set(classification.patternId, list);
    }
    return map;
  }, [years]);

  if (years.some((row, index) => row.year === years[index - 1]?.year)) {
    return <p role="alert" className="text-sm text-amber-500">Annual cash flows have overlapping fiscal years in this dataset.</p>;
  }

  const exportCsv = () => {
    const rows = years.map((row) => [
      companyCode, dataset, row.year, row.vintage, row.ncfo, row.ncfi, row.ncff,
      CASH_FLOWS.map(({ field }) => cashFlowSign(row[field])).join(' '),
      row.classification?.stage,
    ].join(','));
    const csv = ['company_code,dataset,year,vintage,ncfo,ncfi,ncff,sign_pattern,stage', ...rows].join('\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `dickinson-${companyCode}-${yearMin}-${yearMax}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div
      className={`rounded-2xl border p-6 ${
        theme === 'dark'
          ? 'bg-[#0d1527] border-white/10 text-slate-100 shadow-xl'
          : 'bg-white border-slate-200 text-slate-900 shadow-md'
      } ${className}`}
    >
      {/* ── Header ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/5 pb-4 mb-6">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono font-bold bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 uppercase tracking-wider">
              Dickinson (2011) Model
            </span>
            <span className="text-xs text-slate-400 font-mono">
              F010 &middot; 8-Phase Cash Flow Vector
            </span>
          </div>
          <h3 className="text-xl font-black tracking-tight mt-1 flex items-center gap-2">
            <GitFork className="w-5 h-5 shrink-0 text-cyan-400" />
            <span>Corporate Life-Cycle Transition Matrix</span>
          </h3>
          {companyName && <p className="mt-1 text-sm">{companyName} ({companyCode})</p>}
          <p className="text-xs text-slate-400 mt-1 max-w-3xl leading-relaxed">
            Classifies enterprise maturity through signed cash flow vectors (Operating, Investing, Financing)
            following Victoria Dickinson (2011, <em>The Accounting Review</em>).
          </p>
          {dataset && <p className="mt-1 text-xs">Dataset {dataset} · FY{yearMin}–{yearMax}</p>}
        </div>

        {latest && (
          <div className="flex items-center gap-3 font-mono text-xs self-start sm:self-auto">
            <div className="bg-slate-900/90 border border-white/10 rounded-xl px-3 py-2 text-right">
              <span className="text-[10px] text-slate-400 block uppercase">FY{latest.year} stage</span>
              <span className="text-sm font-black text-white">{latest.classification?.stage ?? 'Unclassified'}</span>
            </div>
            {longevity > 0 && <div className="bg-slate-900/90 border border-white/10 rounded-xl px-3 py-2 text-right">
              <span className="text-[10px] text-slate-400 block uppercase">Consecutive years</span>
              <span className="text-sm font-black text-white font-mono">
                {longevity}
              </span>
            </div>}
          </div>
        )}
      </div>

      {/* ── 8-Phase Dickinson Matrix Grid ── */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-3.5 mb-6">
        {DICKINSON_PATTERNS.map((p) => {
          const yearsInCell = patternYearMap.get(p.id) || [];
          const hasActiveYear = selected && yearsInCell.includes(selected.year);
          const isOccupied = yearsInCell.length > 0;

          return (
            <div
              key={p.id}
              className={`rounded-xl border p-3.5 transition-all flex flex-col justify-between relative overflow-hidden ${
                p.colorBg
              } ${p.colorBorder} ${
                hasActiveYear
                  ? 'ring-2 ring-cyan-400 shadow-lg shadow-cyan-500/20'
                  : isOccupied
                  ? 'shadow-sm opacity-100'
                  : 'opacity-70 hover:opacity-100'
              }`}
            >
              {/* Pattern Badge & Stage */}
              <div>
                <div className="flex flex-wrap items-center justify-between gap-1 mb-2">
                  <span className={`text-xs font-black uppercase tracking-wider ${theme === 'dark' ? p.colorText : 'text-slate-800'}`}>
                    {p.stage}
                  </span>
                  <div className="flex items-center gap-1 whitespace-nowrap font-mono text-[10px] bg-slate-900/80 text-slate-100 px-1.5 py-0.5 rounded border border-white/10">
                    <span title="Operating CF">O: {p.cfoSign}</span>
                    <span title="Investing CF">I: {p.cfiSign}</span>
                    <span title="Financing CF">F: {p.cffSign}</span>
                  </div>
                </div>

                <div className="text-xs font-bold mb-1 leading-snug">{p.subType}</div>
                <p className="text-[11px] leading-relaxed font-sans">{p.economicMeaning}</p>
              </div>

              {/* Occupying Years Chips */}
              <div className="mt-3 pt-2.5 border-t border-white/10">
                <div className="flex items-center justify-between text-[10px] text-slate-400 font-mono mb-1.5">
                  <span>HISTORICAL YEARS:</span>
                  <span className="font-bold">{yearsInCell.length}</span>
                </div>
                {yearsInCell.length > 0 ? (
                  <div className="flex flex-wrap gap-1">
                    {yearsInCell.map((yr) => (
                      <button
                        key={yr}
                        type="button"
                        onClick={() => setSelectedYear(yr)}
                        className={`px-1.5 py-0.5 text-[10px] font-mono rounded cursor-pointer transition-all ${
                          yr === selected?.year
                            ? 'bg-cyan-500 text-slate-950 font-black shadow-sm'
                            : 'bg-cyan-500/10 hover:bg-cyan-500/20'
                        }`}
                      >
                        {yr}
                      </button>
                    ))}
                  </div>
                ) : (
                  <span className="text-[10px] text-slate-500 italic font-mono">No sample years</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* ── Annual Cash Flow Vector Strip ── */}
      {selected && (
        <div className="border border-current/15 rounded-xl p-4 mb-4">
          <div className="flex items-center justify-between mb-3 text-xs">
            <span className="font-bold font-mono flex items-center gap-2">
              <Calendar className="w-4 h-4 text-cyan-400" />
              ANNUAL LIFE-CYCLE EVOLUTION STRIP (CHRONOLOGICAL)
            </span>
            <span className="text-[11px] text-slate-400 font-mono">
              Select a fiscal year to inspect the reported amounts
            </span>
          </div>

          <div className="flex items-stretch gap-1.5 overflow-x-auto pb-2 scrollbar-thin scrollbar-thumb-white/20">
            {years.map((rec) => {
                const stage = rec.classification?.stage;
                const isSelected = rec.year === selected.year;

                const stageColor =
                  stage === 'Mature'
                     ? 'bg-indigo-500/20 border-indigo-500/40'
                    : stage === 'Growth'
                     ? 'bg-emerald-500/20 border-emerald-500/40'
                    : stage === 'Introduction'
                     ? 'bg-cyan-500/20 border-cyan-500/40'
                    : stage === 'Shake-out'
                     ? 'bg-amber-500/20 border-amber-500/40'
                     : stage === 'Decline'
                     ? 'bg-rose-500/20 border-rose-500/40'
                     : 'bg-slate-500/10 border-slate-500/40';

                return (
                  <button
                    key={rec.year}
                    type="button"
                    onClick={() => setSelectedYear(rec.year)}
                    aria-pressed={isSelected}
                    aria-label={`FY${rec.year} ${stage ?? 'Unclassified'}`}
                    className={`flex flex-col items-center justify-between min-w-[58px] p-2 rounded-lg border text-center transition-all cursor-pointer ${stageColor} ${
                      isSelected ? 'ring-2 ring-cyan-400 scale-105 z-10' : 'hover:brightness-125'
                    }`}
                  >
                    <span className="text-xs font-mono font-bold">{rec.year}</span>
                    <span className="text-[9px] uppercase font-bold tracking-tighter my-1">
                      {stage?.slice(0, 3) ?? '—'}
                    </span>
                    <div className="flex items-center gap-0.5 text-[8px] font-mono opacity-80">
                      {CASH_FLOWS.map(({ field }) => <span key={field}>{cashFlowSign(rec[field])}</span>)}
                    </div>
                  </button>
                );
              })}
          </div>
          <p className="mt-2 text-xs font-semibold">
            FY{selected.year} · {selected.vintage} · {selected.classification?.stage ?? 'Unclassified'}
          </p>
          <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-2 text-xs">
            {CASH_FLOWS.map(({ field, name }) => (
              <div key={field}>
                <dt>{name}</dt>
                <dd className="font-mono">{selected[field] ?? 'Unavailable'}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}

      {hasCashFlows ? (
        <FinancialChartFrame
          title="Reported annual cash flows"
          subtitle="Reported operating, investing and financing amounts (NCFO, NCFI, NCFF)"
          data={chartData}
          height={340}
          theme={theme}
          showEventBands={false}
          allowEventBandToggle={false}
          layoutOverrides={CASH_FLOW_LAYOUT}
          onPointClick={selectPointYear}
          onExportCsv={exportCsv}
        />
      ) : (
        <p role="status" className="mb-4 text-sm">No reported annual cash-flow amounts for this company and fiscal window.</p>
      )}

      {/* ── Academic Methodology Footnote ── */}
      <div className="flex items-start gap-2.5 text-[11px] text-slate-400 border-t border-white/5 pt-3">
        <Info className="w-4 h-4 text-cyan-400 shrink-0 mt-0.5" />
        <p className="leading-relaxed">
          Years with a zero or missing cash flow stay unclassified. The strip shows reported zero as 0 and missing amounts as —.{' '}
          <a href="https://doi.org/10.2308/accr-10130" target="_blank" rel="noreferrer" className="underline">
            Dickinson (2011), Cash Flow Patterns as a Proxy for Firm Life Cycle
          </a>
        </p>
      </div>
    </div>
  );
};
