import { AnnualChartControls, ChartNotice } from '../shared/AnnualChartControls';
import { useAnnualWindow, useChartFilters } from '../shared/ChartFilterContext';
import type { ChartTheme } from '../shared/ChartFilterContext';
import { FinancialChartFrame } from '../shared/FinancialChartFrame';
import { exportVisualCsv, useVisualRequest, visualUrl } from '../shared/visualIntelligence';
import type { CompanyVisualResponse, LeverageDiagnostics, SerialDiagnostics } from '../shared/visualIntelligence';

export function SerialDiagnosticCharts({ diagnostics, series, theme, companyCode }: {
  diagnostics: SerialDiagnostics;
  series: string;
  theme: ChartTheme;
  companyCode: number;
}) {
  const first = diagnostics.observations[0];
  const last = diagnostics.observations[diagnostics.observations.length - 1];
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      {(['acf', 'pacf'] as const).map((kind) => {
        const points = diagnostics[kind];
        const lags = points.map((point) => point.lag);
        return (
          <FinancialChartFrame
            key={kind}
            title={`${series} ${kind.toUpperCase()}`}
            subtitle={`Company ${companyCode} · FY${first.year}–${last.year} · ${diagnostics.vintage} · 95% ${kind === 'acf' ? 'Bartlett' : 'asymptotic'} bands`}
            theme={theme}
            data={[
              {
                type: 'scatter', mode: 'lines', x: lags, y: points.map((point) => point.lower),
                name: 'Lower bound', line: { color: '#64748b' }, showlegend: false,
              },
              {
                type: 'scatter', mode: 'lines', x: lags, y: points.map((point) => point.upper),
                name: '95% bands', line: { color: '#64748b' }, fill: 'tonexty', fillcolor: 'rgba(100,116,139,0.18)',
              },
              {
                type: 'bar', x: lags, y: points.map((point) => point.value),
                name: kind.toUpperCase(), marker: { color: points.map((point) => point.value !== null && point.value < 0 ? '#e11d48' : '#059669') },
              },
            ]}
            height={300}
            showEventBands={false}
            allowEventBandToggle={false}
            layoutOverrides={{ xaxis: { title: { text: 'Annual lag' }, dtick: 1 }, yaxis: { zeroline: true } }}
            onExportCsv={() => exportVisualCsv(`${kind}-annual.csv`,
              ['company_code', 'series', 'vintage', 'first_year', 'last_year', 'lag', 'estimate', 'lower_band', 'upper_band'],
              points.map((point) => [companyCode, series, diagnostics.vintage, first.year, last.year,
                point.lag, point.value, point.lower, point.upper]),
            )}
          />
        );
      })}
    </div>
  );
}

export function AnnualLeverageDiagnostics({ panel, yearMin, yearMax, theme }: {
  panel: string; yearMin: number; yearMax: number; theme: ChartTheme;
}) {
  const { companyCode } = useChartFilters();
  const firstYear = useAnnualWindow(yearMin, yearMax);
  const query = companyCode === null ? null : visualUrl('company', panel, companyCode, firstYear, yearMax, true);
  const result = useVisualRequest<CompanyVisualResponse>(query);
  const diagnostics = result.kind === 'success' ? result.data.leverage_diagnostics : null;
  return (
    <section aria-label="Annual leverage diagnostics" className="space-y-4">
      <h3 className="text-lg font-semibold">Annual leverage diagnostics</h3>
      <AnnualChartControls panel={panel} showCompany />
      {result.kind === 'loading' && <p role="status" className="min-h-64">Computing annual leverage diagnostics…</p>}
      {result.kind === 'error' && <p role="alert">Could not compute annual leverage diagnostics.</p>}
      {result.kind === 'success' && !diagnostics && <ChartNotice
        title="Annual leverage diagnostics unavailable"
        detail="The latest annual series needs eight consecutive, nonconstant, sourced book-leverage observations within one vintage."
      />}
      {diagnostics && companyCode !== null && (
        <>
          <SerialDiagnosticCharts key={`serial:${query}`} diagnostics={diagnostics} series="Book leverage" companyCode={companyCode} theme={theme} />
          <LeverageFanChart key={`fan:${query}`} diagnostics={diagnostics} companyCode={companyCode} theme={theme} />
        </>
      )}
    </section>
  );
}

function LeverageFanChart({ diagnostics, companyCode, theme }: {
  diagnostics: LeverageDiagnostics;
  companyCode: number;
  theme: ChartTheme;
}) {
  const { observations, forecast, vintage } = diagnostics;
  const last = observations[observations.length - 1];
  const years = [last.year, ...forecast.map((point) => point.year)];
  const traces: Plotly.Data[] = [];
  const levels = ['95', '80', '50'] as const;
  for (const [index, level] of levels.entries()) {
    traces.push({
      type: 'scatter', mode: 'lines', x: years,
      y: [last.value, ...forecast.map((point) => point.intervals[level][0])],
      name: `${level}% lower`, line: { width: 0 }, hoverinfo: 'skip', showlegend: false,
    }, {
      type: 'scatter', mode: 'lines', x: years,
      y: [last.value, ...forecast.map((point) => point.intervals[level][1])],
      name: `${level}% prediction interval`, line: { width: 0 }, fill: 'tonexty',
      fillcolor: `rgba(37,99,235,${0.12 + index * 0.07})`, hoverinfo: 'skip',
    });
  }
  traces.push({
    type: 'scatter', mode: 'lines+markers', name: 'Reported leverage',
    x: observations.map((point) => point.year), y: observations.map((point) => point.value),
    line: { color: '#0d9488' },
  }, {
    type: 'scatter', mode: 'lines+markers', name: 'AR(1) forecast',
    x: years, y: [last.value, ...forecast.map((point) => point.value)],
    line: { color: '#2563eb', dash: 'dash' },
  });
  return (
    <FinancialChartFrame
      title="Annual AR(1) leverage fan chart"
      subtitle={`Company ${companyCode} · ${vintage} · Separate annual benchmark with model-based prediction intervals`}
      data={traces}
      theme={theme}
      showEventBands={false}
      allowEventBandToggle={false}
      layoutOverrides={{ xaxis: { tickformat: 'd' }, yaxis: { title: { text: 'Book leverage (%)' } } }}
      onExportCsv={() => exportVisualCsv('annual-ar1-forecast.csv',
        ['company_code', 'vintage', 'year', 'estimate', ...levels.flatMap((level) => [`lower_${level}`, `upper_${level}`])],
        forecast.map((point) => [companyCode, vintage, point.year, point.value, ...levels.flatMap((level) => point.intervals[level])]),
      )}
    />
  );
}
