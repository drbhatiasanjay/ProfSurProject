import { useId } from 'react';
import { useChartFilters } from './ChartFilterContext';
import { useVisualRequest } from './visualIntelligence';
import type { CompanyOption } from './visualIntelligence';

const fieldClass = 'rounded-md border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100';

export function AnnualChartControls({ panel, showCompany }: { panel: string; showCompany?: boolean }) {
  const companyId = useId();
  const windowId = useId();
  const { companyCode, setCompanyCode, lookback, setLookback, setLedgerPoint } = useChartFilters();
  const result = useVisualRequest<{ companies: CompanyOption[] }>(
    showCompany ? `/api/cmie/companies?${new URLSearchParams({ panel })}` : null,
  );
  const companies = result.kind === 'success' ? result.data.companies : [];
  const selected = companies.some((company) => company.company_code === companyCode) ? companyCode ?? '' : '';
  return (
    <div className="flex flex-wrap items-end gap-4 rounded-xl border border-slate-700/70 bg-slate-900 px-4 py-3 text-slate-100">
      {showCompany && (
        <div className="grid min-w-0 gap-1">
          <label htmlFor={companyId} className="text-xs font-semibold">Chart company</label>
          <select
            id={companyId}
            className={`${fieldClass} max-w-full`}
            value={selected}
            disabled={result.kind !== 'success'}
            onChange={(event) => {
              setLedgerPoint(null);
              setCompanyCode(event.target.value === '' ? null : Number(event.target.value));
            }}
          >
            <option value="">
              {result.kind === 'error' ? 'Company list unavailable' : result.kind === 'loading' ? 'Loading companies…' : 'Choose company'}
            </option>
            {companies.map((company) => (
              <option key={company.company_code} value={company.company_code}>{company.company_name}</option>
            ))}
          </select>
        </div>
      )}
      <div className="grid gap-1">
        <label htmlFor={windowId} className="text-xs font-semibold">Chart window</label>
        <select
          id={windowId}
          className={fieldClass}
          value={lookback}
          onChange={(event) => {
            const value = event.target.value;
            if (value === 'MAX' || value === '3Y' || value === '5Y') setLookback(value);
          }}
        >
          <option value="MAX">Workspace fiscal years</option>
          <option value="5Y">Last 5 fiscal years</option>
          <option value="3Y">Last 3 fiscal years</option>
        </select>
      </div>
      <div className="pb-2 text-xs text-slate-300">Annual · Statement basis and amounts as stored</div>
    </div>
  );
}

export function ChartNotice({ title, detail }: { title: string; detail: string }) {
  return (
    <section className="rounded-xl border border-slate-700/70 bg-slate-900 p-4 text-slate-100">
      <h3 className="text-sm font-semibold">{title}</h3>
      <p className="mt-1 text-xs leading-relaxed text-slate-300">{detail}</p>
    </section>
  );
}
