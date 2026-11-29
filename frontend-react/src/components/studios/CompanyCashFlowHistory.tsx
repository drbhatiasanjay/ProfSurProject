import { useEffect, useId, useState } from 'react';
import { DickinsonLifeCycleMatrix } from '../charts/DickinsonLifeCycleMatrix';
import type { CashFlowYearRecord } from '../charts/DickinsonLifeCycleMatrix';

interface Company {
  company_code: number;
  company_name: string;
}

interface HistoryResponse extends Company {
  dataset: { effective_id: string };
  history: CashFlowYearRecord[];
}

interface Props {
  panel: string;
  yearMin: number;
  yearMax: number;
  theme: 'dark' | 'light';
}

export function CompanyCashFlowHistory({ panel, yearMin, yearMax, theme }: Props) {
  const selectorId = useId();
  const [companies, setCompanies] = useState<Company[]>();
  const [companyCode, setCompanyCode] = useState<number>();
  const [result, setResult] = useState<{ code: number; data: HistoryResponse | null }>();
  const [listError, setListError] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    async function loadCompanies() {
      try {
        const response = await fetch(`/api/cmie/companies?${new URLSearchParams({ panel })}`, { signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const { companies: options }: { companies: Company[] } = await response.json();
        if (signal.aborted) return;
        setCompanies(options);
        setCompanyCode(options.find((company) => company.company_code === 248093)?.company_code ?? options[0]?.company_code);
      } catch {
        if (!signal.aborted) setListError(true);
      }
    }
    void loadCompanies();
    return () => controller.abort();
  }, [panel]);

  useEffect(() => {
    if (companyCode === undefined) return;
    const controller = new AbortController();
    const { signal } = controller;
    const query = new URLSearchParams({ vintage: panel, company_code: String(companyCode) });
    async function loadHistory(code: number) {
      try {
        const response = await fetch(`/api/cmie/company-financing?${query}`, { signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data: HistoryResponse = await response.json();
        if (!signal.aborted) setResult({ code, data });
      } catch {
        if (!signal.aborted) setResult({ code, data: null });
      }
    }
    void loadHistory(companyCode);
    return () => controller.abort();
  }, [companyCode, panel]);

  if (listError) return <p role="alert">Could not load companies for this dataset.</p>;
  if (!companies) return <p role="status">Loading companies…</p>;
  if (!companies.length) return <p role="status">No companies in this dataset.</p>;

  const current = result?.code === companyCode ? result : undefined;
  return (
    <section aria-label="Company cash flows" className="space-y-4">
      <div className="flex max-w-md flex-col gap-1 text-sm font-semibold">
        <label htmlFor={selectorId}>Company</label>
        <select
          id={selectorId}
          value={companyCode}
          onChange={(event) => {
            const nextCode = Number(event.target.value);
            if (nextCode === companyCode) return;
            setResult(undefined);
            setCompanyCode(nextCode);
          }}
          className={`w-full rounded-lg border px-3 py-2 text-sm ${
            theme === 'light' ? 'border-slate-300 bg-white text-slate-900' : 'border-slate-700 bg-slate-900 text-slate-100'
          }`}
        >
          {companies.map((company) => (
            <option key={company.company_code} value={company.company_code}>
              {company.company_name} ({company.company_code})
            </option>
          ))}
        </select>
      </div>
      {current === undefined ? (
        <p role="status">Loading annual cash flows…</p>
      ) : current.data === null ? (
        <p role="alert">Could not load annual cash flows for this company.</p>
      ) : (
        <DickinsonLifeCycleMatrix
          key={`${companyCode}:${yearMin}:${yearMax}`}
          companyCode={current.data.company_code}
          companyName={current.data.company_name}
          dataset={current.data.dataset.effective_id}
          history={current.data.history}
          yearMin={yearMin}
          yearMax={yearMax}
          theme={theme}
        />
      )}
    </section>
  );
}
