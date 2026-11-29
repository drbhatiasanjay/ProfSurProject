import { useEffect, useState } from 'react';
import { FinancialChartFrame } from '../shared/FinancialChartFrame';
import { exportVisualCsv } from '../shared/visualIntelligence';

interface OwnershipSource {
  source_file: string;
  source_column: string;
  sha256: string;
  unit: string;
  basis: string;
}

interface OwnershipHistory {
  company_code: number;
  dataset: { effective_id: string; vintages: string[] };
  year_min: number;
  year_max: number;
  sources: Record<string, Record<string, OwnershipSource>>;
  observations: { year: number; vintage: string; values: Record<string, number | null> }[];
  composition?: { year: number; vintage: string; promoters: number; non_promoters: number }[];
}

interface ShareholdingEvolutionChartProps {
  companyCode: string | number;
  companyName?: string;
  panel: string;
  yearMin: number;
  yearMax: number;
  theme?: 'dark' | 'light';
}

const fieldLabels: Record<string, string> = {
  promoter_share: 'Promoter group holdings',
  promoters_pledged: 'Promoter group pledges',
  non_promoter_fiis: 'Non-promoter FIIs',
  non_promoter_fiis_pledged: 'Non-promoter FII pledges',
  non_promoter_banks_fis: 'Non-promoter banks, financial institutions and insurers',
  non_promoter_banks_fis_pledged: 'Non-promoter bank, financial institution and insurer pledges',
  non_promoter_fin_institutions: 'Non-promoter financial institutions',
  qfi: 'Qualified foreign investors',
  foreign_vc: 'Foreign venture capital',
};

function fieldLabel(field: string) {
  return fieldLabels[field] ?? field.replace(/_/g, ' ').replace(/^./, (first) => first.toUpperCase());
}

function OwnershipPlot({ history, companyName, theme }: {
  history: OwnershipHistory;
  companyName?: string;
  theme: 'dark' | 'light';
}) {
  const [selectedField, setSelectedField] = useState<string>();
  const [tableOpen, setTableOpen] = useState(false);
  const fields = [...new Set(Object.values(history.sources).flatMap(Object.keys))];
  const populated = new Set(history.observations.flatMap(({ values }) =>
    Object.keys(values).filter((field) => values[field] != null),
  ));
  const field = selectedField ?? (populated.has('promoter_share')
    ? 'promoter_share' : populated.values().next().value ?? fields[0]);
  const years = Array.from(
    { length: history.year_max - history.year_min + 1 }, (_, index) => history.year_min + index,
  );
  const rowsByYear = new Map(history.observations.map((observation) => [observation.year, observation]));
  const rows = years.map((year) => {
    const row = rowsByYear.get(year);
    const previous = rowsByYear.get(year - 1);
    const value = row?.values[field] ?? null;
    const priorValue = previous?.values[field] ?? null;
    const change = value !== null && priorValue !== null && row?.vintage === previous?.vintage
      ? value - priorValue : null;
    return { year, vintage: row?.vintage, value, change };
  });

  const title = fieldLabel(field);
  const hasValues = populated.has(field);
  const gridColor = theme === 'dark' ? 'rgba(148, 163, 184, 0.16)' : '#e2e8f0';
  const traces: Plotly.Data[] = history.dataset.vintages
    .filter((vintage) => rows.some((row) => row.vintage === vintage && row.value !== null))
    .map((vintage, index) => ({
      type: 'scatter',
      mode: 'lines+markers',
      name: vintage,
      x: years,
      y: rows.map((row) => row.vintage === vintage ? row.value : null),
      customdata: rows.map(({ change }) => change === null ? 'Unavailable' : `${change.toFixed(2)} pp`),
      connectgaps: false,
      cliponaxis: false,
      marker: { size: 8, color: index === 0 ? (theme === 'dark' ? '#818cf8' : '#4338ca') : '#0d9488' },
      hovertemplate: 'FY %{x} · %{y:.2f}%<br>YoY %{customdata}<extra>%{fullData.name}</extra>',
    }));

  function exportCsv() {
    const csv = [
      ['Company code', 'Dataset', 'Fiscal year', 'Vintage', 'Field', 'Value', 'YoY (pp)',
        'Source file', 'Source column', 'SHA-256', 'Unit', 'Basis'],
      ...rows.map(({ year, vintage, value, change }) => {
        const source = vintage ? history.sources[vintage]?.[field] : undefined;
        return [history.company_code, history.dataset.effective_id, year, vintage, field, value, change,
          source?.source_file, source?.source_column, source?.sha256, source?.unit, source?.basis];
      }),
    ].map((row) => row.map((cell) => `"${String(cell ?? '').replace(/"/g, '""')}"`).join(',')).join('\r\n');
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `shareholding-${history.company_code}-${field}.csv`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <>
      <div className="mt-4 mb-3 flex flex-wrap items-end gap-3">
        <label className="block max-w-full text-xs font-semibold">
          Reported category
          <select
            className="mt-1 block max-w-full rounded-lg border border-slate-500 px-3 py-2 text-sm [color-scheme:inherit]"
            value={field}
            onChange={(event) => setSelectedField(event.target.value)}
          >
            {fields.map((item) => (
              <option key={item} value={item}>{fieldLabel(item)}{populated.has(item) ? '' : ' (unavailable)'}</option>
            ))}
          </select>
        </label>
        <button
          type="button"
          className="rounded-lg border border-slate-500 px-3 py-2 text-sm"
          aria-expanded={tableOpen}
          onClick={() => setTableOpen(!tableOpen)}
        >
          {tableOpen ? 'Hide annual values' : 'Show annual values'}
        </button>
      </div>
      {hasValues ? (
        <FinancialChartFrame
          key={field}
          title={title}
          subtitle={companyName ?? String(history.company_code)}
          data={traces}
          layoutOverrides={{
            paper_bgcolor: theme === 'dark' ? '#0d1527' : '#ffffff',
            hovermode: 'closest',
            showlegend: traces.length > 1,
            legend: { orientation: 'h', x: 0.5, xanchor: 'center', y: -0.29, yanchor: 'top' },
            xaxis: { title: { text: 'Fiscal year' }, dtick: years.length > 15 ? 5 : 1,
              range: [history.year_min - 0.5, history.year_max + 0.5], gridcolor: gridColor },
            yaxis: { title: { text: 'Reported percentage' }, ticksuffix: '%', rangemode: 'tozero',
              gridcolor: gridColor },
            margin: { l: 60, r: 15, t: 12, b: traces.length > 1 ? 104 : 68 },
          }}
          height={350}
          theme={theme}
          showEventBands={false}
          allowEventBandToggle={false}
          onExportCsv={exportCsv}
          renderPointSource={({ seriesName, customdata }) => {
            const source = history.sources[seriesName]?.[field];
            if (!source) return null;
            return (
              <dl className="mt-2 grid grid-cols-[auto_minmax(0,1fr)] gap-x-2 gap-y-1 break-words">
                <dt>Vintage</dt><dd>{seriesName}</dd>
                <dt>Source file</dt><dd>{source.source_file}</dd>
                <dt>Source column</dt><dd>{source.source_column}</dd>
                <dt>Unit</dt><dd>{source.unit}</dd>
                <dt>Basis</dt><dd>{source.basis}</dd>
                <dt>YoY</dt><dd>{customdata}</dd>
              </dl>
            );
          }}
        />
      ) : (
        <p role="status" className="py-4 text-sm">No reported values for {title.toLowerCase()} in this fiscal window.</p>
      )}
      {tableOpen && (
        <div className="max-h-80 overflow-auto">
          <table className="w-full text-left text-xs tabular-nums">
            <caption className="sr-only">{title} annual observations</caption>
            <thead>
              <tr className="border-b border-slate-500">
                <th className="p-2" scope="col">Fiscal year</th>
                <th className="p-2" scope="col">Vintage</th>
                <th className="p-2 text-right" scope="col">Reported (%)</th>
                <th className="p-2 text-right" scope="col">YoY (pp)</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(({ year, vintage, value, change }) => (
                <tr className="border-b border-slate-500/30" key={year}>
                  <th className="p-2" scope="row">{year}</th>
                  <td className="p-2">{vintage ?? '—'}</td>
                  <td className="p-2 text-right">{value?.toFixed(2) ?? '—'}</td>
                  <td className="p-2 text-right">{change?.toFixed(2) ?? '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <OwnershipComposition history={history} theme={theme} />
    </>
  );
}

function OwnershipComposition({ history, theme }: { history: OwnershipHistory; theme: 'dark' | 'light' }) {
  const [open, setOpen] = useState(false);
  const rows = history.composition ?? [];
  const segments: (typeof rows)[] = [];
  for (const row of rows) {
    const latestSegment = segments[segments.length - 1];
    const previous = latestSegment?.[latestSegment.length - 1];
    if (previous && previous.year + 1 === row.year && previous.vintage === row.vintage) latestSegment.push(row);
    else segments.push([row]);
  }
  const categories = [
    { field: 'promoters', sourceField: 'promoter_share', name: 'Promoters', color: '#4338ca' },
    { field: 'non_promoters', sourceField: 'non_promoters', name: 'Non-promoters', color: '#0d9488' },
  ] as const;
  return (
    <details className="mt-4 rounded-xl border border-slate-500/50 p-3" onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-sm font-semibold">Composition of reported holdings</summary>
      {open && (rows.length ? (
        <FinancialChartFrame
          className="mt-3"
          title="Annual shareholding composition"
          subtitle={`${rows.length} fiscal years with independently reported promoter and non-promoter holdings that reconcile to 100%.`}
          data={segments.flatMap((segment, index) => categories.map(({ field, name, color }) => ({
            type: 'scatter',
            mode: 'lines+markers',
            name,
            x: segment.map((row) => row.year),
            y: segment.map((row) => row[field]),
            customdata: segment.map((row) => [row[field], row.vintage, field]),
            stackgroup: String(index),
            showlegend: index === 0,
            legendgroup: field,
            marker: { color },
            hovertemplate: 'FY%{x} · %{customdata[0]:.2f}%<br>%{customdata[1]}<extra>%{fullData.name}</extra>',
          } as Plotly.Data)))}
          theme={theme}
          showEventBands={false}
          allowEventBandToggle={false}
          layoutOverrides={{ xaxis: { tickformat: 'd', range: [history.year_min - 0.5, history.year_max + 0.5] }, yaxis: { range: [0, 101], ticksuffix: '%' } }}
          renderPointSource={({ customdata }) => {
            const [value, vintage, field] = customdata;
            const category = categories.find((item) => item.field === field);
            const source = category && history.sources[vintage]?.[category.sourceField];
            return source ? <p>{value}% · {vintage} · {source.source_file} · {source.source_column}</p> : null;
          }}
          onExportCsv={() => exportVisualCsv('annual-shareholding-composition.csv',
            ['company_code', 'dataset', 'year', 'vintage', 'category', 'reported_percent', 'source_file', 'source_column', 'sha256'],
            rows.flatMap((row) => categories.map(({ field, sourceField }) => {
              const source = history.sources[row.vintage][sourceField];
              return [history.company_code, history.dataset.effective_id, row.year, row.vintage, field, row[field],
                source.source_file, source.source_column, source.sha256];
            })),
          )}
        />
      ) : <p role="status" className="mt-2 text-xs">No verified pair of reported holdings reconciles to 100% in this window.</p>)}
    </details>
  );
}

export function ShareholdingEvolutionChart({
  companyCode, companyName, panel, yearMin, yearMax, theme = 'dark',
}: ShareholdingEvolutionChartProps) {
  const query = new URLSearchParams({
    company_code: String(companyCode), panel, year_min: String(yearMin), year_max: String(yearMax),
  }).toString();

  return <ShareholdingRequest key={query} query={query} companyName={companyName} theme={theme} />;
}

function ShareholdingRequest({ query, companyName, theme }: {
  query: string;
  companyName?: string;
  theme: 'dark' | 'light';
}) {
  const [history, setHistory] = useState<OwnershipHistory>();
  const [error, setError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`/api/cmie/navigator/shareholding?${query}`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<OwnershipHistory>;
      })
      .then((data) => {
        if (!controller.signal.aborted) setHistory(data);
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [query]);

  const hasSources = history && Object.values(history.sources).some((mapping) => Object.keys(mapping).length > 0);
  return (
    <section
      id="annual-shareholding"
      aria-labelledby="annual-shareholding-title"
      className={`min-w-0 scroll-mt-24 rounded-2xl border p-4 sm:p-5 ${theme === 'dark'
        ? 'border-white/10 bg-[#0d1527] text-slate-100 [color-scheme:dark]'
        : 'border-slate-300 bg-white text-slate-900 [color-scheme:light]'}`}
    >
      <h3 id="annual-shareholding-title" className="text-base font-bold">Annual shareholding</h3>
      {history && (
        <p className="mt-1 text-xs">
          {history.dataset.effective_id} · FY {history.year_min}–{history.year_max}
        </p>
      )}
      {error ? (
        <p role="alert" className="py-4 text-sm">Annual shareholding could not be loaded.</p>
      ) : !history ? (
        <p role="status" className="min-h-28 pt-4 text-sm">Loading annual shareholding…</p>
      ) : !hasSources ? (
        <p role="status" className="py-4 text-sm">No verified CMIE ownership sources for this dataset.</p>
      ) : !history.observations.some(({ values }) => Object.values(values).some((value) => value !== null)) ? (
        <p role="status" className="py-4 text-sm">No reported ownership values for this company and fiscal window.</p>
      ) : (
        <OwnershipPlot history={history} companyName={companyName} theme={theme} />
      )}
    </section>
  );
}
