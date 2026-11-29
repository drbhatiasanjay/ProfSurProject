import { useId, useState } from 'react';
import { ChartNotice } from '../shared/AnnualChartControls';
import { useAnnualWindow, useChartFilters } from '../shared/ChartFilterContext';
import type { AnnualLedgerPoint, ChartTheme } from '../shared/ChartFilterContext';
import { FinancialChartFrame } from '../shared/FinancialChartFrame';
import type { AuditPointInfo } from '../shared/FinancialChartFrame';
import { exportVisualCsv, useVisualRequest, visualUrl } from '../shared/visualIntelligence';
import type { AnnualField, AnnualObservation, CompanyVisualResponse } from '../shared/visualIntelligence';

const fields: Record<AnnualField, string> = {
  pbit: 'Profit before interest and tax',
  pbt: 'Profit before tax',
  interest_amt: 'Interest expense',
  borrowings: 'Borrowings',
  cash_holdings: 'Cash holdings',
  leverage: 'Book leverage',
  ncfo: 'Operating cash flow',
  ncfi: 'Investing cash flow',
  ncff: 'Financing cash flow',
};
const FUNDAMENTALS = ['pbit', 'pbt', 'borrowings', 'cash_holdings', 'leverage'] as const;
const CASH_FLOWS = ['ncfo', 'ncfi', 'ncff'] as const;
const COLORS = ['#2563eb', '#0d9488', '#d97706', '#9333ea', '#64748b'];
const INR_CRORE_FIELDS = new Set<AnnualField>(['pbit', 'pbt', 'borrowings']);
const INR_SCALE = {
  reported: { factor: 1, label: 'INR crore' },
  'inr-crore': { factor: 1, label: 'INR crore' },
  'inr-lakh': { factor: 100, label: 'INR lakh' },
  'inr-million': { factor: 10, label: 'INR million' },
} as const;

interface Props {
  panel: string;
  companyCode: number | null;
  yearMin: number;
  yearMax: number;
  theme: ChartTheme;
  view?: 'fundamentals' | 'dashboard' | 'working-capital';
  onLedgerPoint?: (point: AnnualLedgerPoint) => void;
}

export function AnnualCompanyCharts({
  panel, companyCode, yearMin, yearMax, theme, view = 'fundamentals', onLedgerPoint,
}: Props) {
  const firstYear = useAnnualWindow(yearMin, yearMax);
  const query = companyCode === null ? null : visualUrl('company', panel, companyCode, firstYear, yearMax);
  const result = useVisualRequest<CompanyVisualResponse>(query);
  if (result.kind === 'error') return <p role="alert">Could not load annual company financials.</p>;
  if (result.kind === 'loading') {
    return <p role="status" className="min-h-64 rounded-xl border border-slate-700 p-4">Loading annual financials…</p>;
  }
  if (result.kind !== 'success') {
    return <ChartNotice title="Annual financials" detail="Select a company to inspect its reported annual financials." />;
  }
  const { data } = result;
  const chartProps = { data, panel, theme, onLedgerPoint };
  if (view === 'fundamentals') return (
    <AnnualSeries {...chartProps} key={query} title="Annual fundamentals" fieldKeys={FUNDAMENTALS} />
  );
  if (view === 'working-capital') return (
    <AnnualSeries {...chartProps} key={query} title="Reported cash and borrowings" fieldKeys={['cash_holdings', 'borrowings']} />
  );
  return (
    <div className="space-y-4">
      <ProfitBridge key={query} data={data} theme={theme} />
      <AnnualSeries {...chartProps} key={`cash:${query}`} title="Signed annual cash flows" fieldKeys={CASH_FLOWS} />
    </div>
  );
}

function AnnualSeries({
  data, theme, panel, title, fieldKeys, onLedgerPoint,
}: {
  data: CompanyVisualResponse;
  theme: ChartTheme;
  panel: string;
  title: string;
  fieldKeys: readonly AnnualField[];
  onLedgerPoint?: Props['onLedgerPoint'];
}) {
  const unitId = useId();
  const { amountUnit, setAmountUnit } = useChartFilters();
  const active = fieldKeys.filter((field) => data.rows.some((row) => row.values[field] !== null));
  const missing = fieldKeys.filter((field) => !active.includes(field));
  const monetary = active.filter((field) => field !== 'leverage');
  const hasVerifiedUnit = monetary.length > 0 && monetary.every((field) =>
    INR_CRORE_FIELDS.has(field) && data.rows.every((row) => row.values[field] === null ||
      (row.vintage === 'cmie_2025' && row.source_file === 'T617_financialsBSEnf401y2025.txt')),
  );
  const scale = hasVerifiedUnit ? INR_SCALE[amountUnit] : { factor: 1, label: 'Reported amount' };
  if (!active.length) return <ChartNotice
    title={title}
    detail="No verified source-file observations for this company, dataset and fiscal window."
  />;
  const traces: Plotly.Data[] = active.map((field, index) => {
    const ratio = field === 'leverage';
    return {
      type: ratio ? 'scatter' : 'bar',
      ...(ratio ? { mode: 'lines+markers', yaxis: 'y2' } : {}),
      name: fields[field],
      marker: { color: COLORS[index] },
      x: data.rows.map((row) => row.year),
      y: data.rows.map((row) => row.values[field] === null || ratio ? row.values[field] : row.values[field] * scale.factor),
      customdata: data.rows.map((row) => [row.vintage, row.source_file ?? '', field, row.values[field]]),
      hovertemplate: 'FY%{x} · %{y}<br>%{customdata[0]}<extra>%{fullData.name}</extra>',
    } as Plotly.Data;
  });
  const exportCsv = () => exportVisualCsv('annual-financials.csv',
    ['company_code', 'dataset', 'year', 'vintage', 'source_file', ...active],
    data.rows.map((row) => [data.company_code, data.dataset, row.year, row.vintage, row.source_file,
      ...active.map((field) => row.values[field])]),
  );
  const renderAudit = (point: AuditPointInfo) => {
    const [vintage, file, field, reported] = point.customdata as [string, string, AnnualField, number | null];
    return (
      <div className="space-y-2">
        <p>{fields[field]} · stored field <code>{field}</code></p>
        <p>FY{point.x} · {vintage} · {file}</p>
        <p>Reported value {reported ?? 'Unavailable'}</p>
        {onLedgerPoint && <button
          type="button"
          className="rounded-md border border-current px-2 py-1 font-semibold"
          onClick={() => onLedgerPoint({ panel, companyCode: data.company_code, year: Number(point.x), vintage })}
        >Open matching ledger row</button>}
      </div>
    );
  };
  return (
    <div className="space-y-2">
    {hasVerifiedUnit && (
      <div className="flex items-center gap-2">
        <label htmlFor={unitId} className="text-sm font-semibold">Amount scale</label>
        <select id={unitId} value={amountUnit} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100" onChange={(event) => {
          const option = event.target.value;
          if (option === 'reported' || option === 'inr-crore' || option === 'inr-lakh' || option === 'inr-million') setAmountUnit(option);
        }}>
          <option value="reported">As reported (INR crore)</option>
          <option value="inr-crore">INR crore</option>
          <option value="inr-lakh">INR lakh</option>
          <option value="inr-million">INR million</option>
        </select>
      </div>
    )}
    <FinancialChartFrame
      title={title}
      subtitle={`Company ${data.company_code} · ${data.dataset} · Reported annual values${missing.length
        ? ` · Unavailable: ${missing.map((field) => fields[field]).join(', ')}` : ''}`}
      theme={theme}
      data={traces}
      showEventBands={false}
      allowEventBandToggle={false}
      layoutOverrides={{
        barmode: 'group',
        margin: { l: 65, r: active.includes('leverage') ? 84 : 20, t: 22, b: 78 },
        xaxis: { tickformat: 'd' },
        yaxis: {
          title: { text: scale.label, standoff: 10 },
          gridcolor: theme === 'dark' ? 'rgba(148,163,184,0.18)' : '#e2e8f0',
          zeroline: true,
          automargin: true,
        },
        yaxis2: { title: { text: 'Book leverage (%)', standoff: 10 }, tickformat: '.1f', automargin: true,
          overlaying: 'y', side: 'right', showgrid: false },
      }}
      height={360}
      onExportCsv={exportCsv}
      renderPointSource={renderAudit}
    />
    </div>
  );
}

function ProfitBridge({ data, theme }: { data: CompanyVisualResponse; theme: ChartTheme }) {
  const selectorId = useId();
  const eligible = data.rows.filter((row) => row.pbt_reconciliation !== null);
  const [year, setYear] = useState<number>();
  const row = eligible.find((point) => point.year === year) ?? eligible[eligible.length - 1];
  if (!row) return <ChartNotice
    title="Profit before interest and tax to pre-tax profit"
    detail="Reported PBIT, interest expense and pre-tax profit are required for the same year."
  />;
  const labels = ['PBIT', 'Interest expense', 'Reconciling difference', 'Pre-tax profit (PBT)'];
  const bridgeValues = (point: AnnualObservation) => [
    point.values.pbit, point.values.interest_amt === null ? null : -point.values.interest_amt,
    point.pbt_reconciliation, point.values.pbt,
  ];
  return (
    <div className="space-y-2">
      <label htmlFor={selectorId} className="mr-2 text-sm font-semibold">Profit bridge fiscal year</label>
      <select id={selectorId} value={row.year} onChange={(event) => setYear(Number(event.target.value))} className="rounded border border-slate-600 bg-slate-900 px-2 py-1 text-slate-100">
        {eligible.map((point) => <option key={point.year} value={point.year}>FY{point.year}</option>)}
      </select>
      <FinancialChartFrame
        title="Profit before interest and tax to pre-tax profit"
        subtitle={`FY${row.year} · ${row.vintage} · The reconciling difference is calculated from the reported amounts.`}
        data={[{
          type: 'waterfall',
          x: labels,
          y: bridgeValues(row),
          measure: ['absolute', 'relative', 'relative', 'total'],
          increasing: { marker: { color: '#059669' } },
          decreasing: { marker: { color: '#e11d48' } },
          totals: { marker: { color: '#2563eb' } },
        } as Plotly.Data]}
        theme={theme}
        showEventBands={false}
        allowEventBandToggle={false}
        layoutOverrides={{ yaxis: { title: { text: 'Reported amount' }, rangemode: 'tozero' } }}
        sourceFilingInfo={row.source_file ?? undefined}
        onExportCsv={() => exportVisualCsv('profit-bridge.csv',
          ['company_code', 'dataset', 'year', 'vintage', 'source_file', 'pbit', 'interest_impact', 'reconciling_difference', 'pbt'],
          [[data.company_code, data.dataset, row.year, row.vintage, row.source_file, ...bridgeValues(row)]])}
      />
    </div>
  );
}
