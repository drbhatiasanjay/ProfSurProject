import { useId, useState } from 'react';
import { AnnualChartControls, ChartNotice } from '../shared/AnnualChartControls';
import { useAnnualWindow, useChartFilters } from '../shared/ChartFilterContext';
import type { ChartTheme } from '../shared/ChartFilterContext';
import { FinancialChartFrame } from '../shared/FinancialChartFrame';
import { exportVisualCsv, useVisualRequest, visualUrl } from '../shared/visualIntelligence';
import type { PeerResponse } from '../shared/visualIntelligence';

type Props = {
  panel: string;
  yearMin: number;
  yearMax: number;
  theme: ChartTheme;
  dispersionOnly?: boolean;
};

export function AnnualPeerCharts({ panel, yearMin, yearMax, theme, dispersionOnly = false }: Props) {
  const { companyCode } = useChartFilters();
  const firstYear = useAnnualWindow(yearMin, yearMax);
  const query = companyCode === null ? null : visualUrl('peers', panel, companyCode, firstYear, yearMax);
  const result = useVisualRequest<PeerResponse>(query);
  const modeId = useId();
  const [mode, setMode] = useState<'violin' | 'box'>('violin');

  const cohort = result.kind === 'success' ? result.data.cohort : null;
  const dataset = result.kind === 'success' ? result.data.dataset : null;
  const percentileLabels = ['P10', 'P25', 'Median', 'P75', 'P90'];
  const values = cohort?.peers.map((peer) => peer.value) ?? [];
  const focal = cohort?.focal;
  const baseYear = cohort?.base_year ?? null;
  const title = dispersionOnly ? 'Annual cross-sectional dispersion' : 'Annual peer analytics';

  const exportCohort = () => {
    if (!cohort) return;
    const rows = focal ? [...cohort.peers, focal] : cohort.peers;
    exportVisualCsv('annual-peer-leverage.csv',
      ['company_code', 'dataset', 'year', 'vintage', 'industry_group', 'industry_source', 'role', 'book_leverage_pct'],
      rows.map((row) => [row.company_code, dataset, cohort.year, cohort.vintage, cohort.industry_group,
        cohort.classification_source, row.company_code === focal?.company_code ? 'selected company' : 'peer', row.value]),
    );
  };

  return (
    <section className="space-y-4" aria-label={title}>
      <h3 className="text-lg font-semibold">{title}</h3>
      <AnnualChartControls panel={panel} showCompany />
      {result.kind === 'loading' && <p role="status" className="min-h-64 py-5">Loading the annual peer cohort…</p>}
      {result.kind === 'error' && <p role="alert">Could not load the annual peer cohort.</p>}
      {result.kind === 'success' && (!cohort || !values.length) && <ChartNotice
        title="Peer observations unavailable"
        detail={`FY${yearMax} needs an annual reported industry group and comparable sourced peer observations for this company.`}
      />}
      {cohort && values.length > 0 && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <label htmlFor={modeId} className="text-sm font-semibold">Distribution chart</label>
            <select id={modeId} value={mode} onChange={(event) => setMode(event.target.value === 'box' ? 'box' : 'violin')} className="rounded border border-slate-700 bg-slate-950 px-2 py-1 text-slate-100">
              <option value="violin">Violin and box</option>
              <option value="box">Box plot</option>
            </select>
          </div>
          <FinancialChartFrame
            key={`dispersion:${query}`}
            title="Book leverage dispersion"
            subtitle={`${cohort.industry_group} · FY${cohort.year} · ${cohort.peers.length} peers · ${cohort.vintage}`}
            data={[
              {
                type: mode === 'violin' && new Set(values).size > 1 ? 'violin' : 'box',
                x: values,
                y: values.map(() => 'Industry peers'),
                name: 'Industry peers',
                orientation: 'h',
                spanmode: 'hard',
                box: { visible: true },
                line: { color: '#0d9488' },
                points: false,
              } as Plotly.Data,
              ...(focal ? [{
                type: 'scatter', mode: 'markers', x: [focal.value], y: ['Industry peers'],
                name: focal.company_name, marker: { size: 13, color: '#d97706', symbol: 'diamond' },
              } as Plotly.Data] : []),
            ]}
            theme={theme}
            height={330}
            showEventBands={false}
            allowEventBandToggle={false}
            layoutOverrides={{
              margin: { l: 105, r: 24, t: 24, b: 94 },
              xaxis: { title: { text: 'Book leverage (%)', standoff: 9 }, zeroline: true },
              yaxis: { automargin: true },
              legend: { orientation: 'h', x: 0.5, xanchor: 'center', y: -0.33 },
            }}
            onExportCsv={exportCohort}
            sourceFilingInfo={cohort.classification_source}
          />
          {!dispersionOnly && (
            <>
              <FinancialChartFrame
                key={`percentiles:${query}`}
                title="Peer percentile football field"
                subtitle={`Book leverage · FY${cohort.year} · ${cohort.peers.length} peers, excluding the selected company`}
                data={[
                  {
                    type: 'scatter', mode: 'lines+markers', x: cohort.percentiles,
                    y: cohort.percentiles.map(() => 'Percentiles'), customdata: percentileLabels,
                    name: 'P10–P90', line: { color: '#0d9488', width: 5 }, marker: { size: 10 },
                    hovertemplate: '%{customdata}: %{x:.2f}%<extra></extra>',
                  },
                  ...(focal ? [{
                    type: 'scatter', mode: 'markers', x: [focal.value], y: ['Selected company'],
                    name: focal.company_name, marker: { size: 12, color: '#d97706', symbol: 'diamond' },
                  } as Plotly.Data] : []),
                ]}
                theme={theme}
                height={320}
                showEventBands={false}
                allowEventBandToggle={false}
                layoutOverrides={{
                  margin: { l: 115, r: 24, t: 22, b: 94 },
                  xaxis: { title: { text: 'Book leverage (%)', standoff: 9 } },
                  yaxis: { automargin: true },
                  legend: { orientation: 'h', x: 0.5, xanchor: 'center', y: -0.33 },
                }}
                onExportCsv={() => exportVisualCsv('peer-percentiles.csv',
                  ['company_code', 'dataset', 'year', 'vintage', 'industry_group', 'percentile', 'book_leverage_pct'],
                  cohort.percentiles.map((value, index) => [companyCode, dataset, cohort.year, cohort.vintage,
                    cohort.industry_group, percentileLabels[index], value]),
                )}
              />
              {baseYear !== null && cohort.rebased.length > 0 ? (
                <FinancialChartFrame
                  key={`rebased:${query}`}
                  title="Rebased PBIT comparison"
                  subtitle={`FY${baseYear} = 100 · Same-vintage PBIT · Up to four peers ordered by company code`}
                  data={cohort.rebased.map((peer) => ({
                    type: 'scatter', mode: 'lines+markers', name: peer.company_name,
                    x: peer.values.map((_, index) => baseYear + index), y: peer.values, connectgaps: false,
                  }))}
                  theme={theme}
                  showEventBands={false}
                  allowEventBandToggle={false}
                  layoutOverrides={{ xaxis: { tickformat: 'd' }, yaxis: { title: { text: 'PBIT index' } } }}
                  onExportCsv={() => exportVisualCsv('rebased-pbit.csv',
                    ['company_code', 'dataset', 'year', 'vintage', 'base_year', 'pbit_index'],
                    cohort.rebased.flatMap((peer) => peer.values.map((value, index) => [
                      peer.company_code, dataset, baseYear + index, cohort.vintage, baseYear, value,
                    ])),
                  )}
                />
              ) : <ChartNotice title="Rebased PBIT comparison" detail="A shared positive PBIT base year within one vintage is required." />}
            </>
          )}
        </>
      )}
      <ChartNotice title="Cohort coverage" detail="The comparison uses reported CMIE annual industry groups. Verified NIC-2 mappings and historical Nifty 500 membership are required for those benchmark cohorts." />
      {!dispersionOnly && <ChartNotice title="Valuation and market performance" detail="The revenue growth versus EV/EBITDA scatter and rebased company prices need verified comparable revenue, valuation and adjusted price histories." />}
    </section>
  );
}
