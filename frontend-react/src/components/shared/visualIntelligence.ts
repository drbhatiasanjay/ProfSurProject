import { useEffect, useState } from 'react';

export interface CompanyOption {
  company_code: number;
  company_name: string;
}

export type AnnualField =
  | 'pbit' | 'pbt' | 'interest_amt' | 'borrowings' | 'cash_holdings'
  | 'leverage' | 'ncfo' | 'ncfi' | 'ncff';

export interface AnnualObservation {
  year: number;
  vintage: string;
  source_file: string | null;
  values: Record<AnnualField, number | null>;
  pbt_reconciliation: number | null;
}

export interface LagEstimate {
  lag: number;
  value: number | null;
  lower: number | null;
  upper: number | null;
}

export interface SerialDiagnostics {
  vintage: string;
  observations: { year: number; vintage: string; value: number }[];
  acf: LagEstimate[];
  pacf: LagEstimate[];
}

export interface LeverageDiagnostics extends SerialDiagnostics {
  forecast: {
    year: number;
    value: number | null;
    intervals: Record<'50' | '80' | '95', [number | null, number | null]>;
  }[];
}

export interface CompanyVisualResponse {
  company_code: number;
  dataset: string;
  rows: AnnualObservation[];
  leverage_diagnostics: LeverageDiagnostics | null;
}

export interface PeerObservation extends CompanyOption {
  value: number;
}

export interface PeerResponse {
  company_code: number;
  dataset: string;
  cohort: {
    industry_group: string;
    classification_source: string;
    vintage: string;
    year: number;
    focal: PeerObservation | null;
    peers: PeerObservation[];
    percentiles: number[];
    base_year: number | null;
    rebased: (CompanyOption & { values: (number | null)[] })[];
  } | null;
}

type RequestState<T> =
  | { kind: 'idle' | 'loading' | 'error' }
  | { kind: 'success'; data: T };

export function useVisualRequest<T>(url: string | null): RequestState<T> {
  const [settled, setSettled] = useState<{ url: string; state: RequestState<T> }>();
  useEffect(() => {
    if (url === null) return;
    const controller = new AbortController();
    fetch(url, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<T>;
      })
      .then((data) => {
        if (!controller.signal.aborted) setSettled({ url, state: { kind: 'success', data } });
      })
      .catch(() => {
        if (!controller.signal.aborted) setSettled({ url, state: { kind: 'error' } });
      });
    return () => controller.abort();
  }, [url]);
  if (url === null) return { kind: 'idle' };
  return settled?.url === url ? settled.state : { kind: 'loading' };
}

export function visualUrl(
  endpoint: 'company' | 'peers',
  panel: string,
  companyCode: number,
  yearMin: number,
  yearMax: number,
  diagnostics = false,
) {
  const query = new URLSearchParams({
    panel,
    company_code: String(companyCode),
    year_min: String(yearMin),
    year_max: String(yearMax),
  });
  if (diagnostics) query.set('diagnostics', 'true');
  return `/api/cmie/visual-intelligence/${endpoint}?${query}`;
}

export function exportVisualCsv(filename: string, headers: string[], rows: (string | number | null)[][]) {
  const csv = [headers, ...rows].map((row) => row.map((value) =>
    typeof value === 'string' ? `"${value.replaceAll('"', '""')}"` : value ?? ''
  ).join(',')).join('\n');
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
