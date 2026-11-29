import { createContext, useContext, useState } from 'react';
import type { ReactNode } from 'react';

export type ChartTheme = 'dark' | 'light';
export type AnnualLedgerPoint = { panel: string; companyCode: number; year: number; vintage: string };
type Lookback = 'MAX' | '3Y' | '5Y';
export type AmountUnit = 'reported' | 'inr-crore' | 'inr-lakh' | 'inr-million';

interface ChartFilters {
  companyCode: number | null;
  setCompanyCode: (code: number | null) => void;
  lookback: Lookback;
  setLookback: (range: Lookback) => void;
  amountUnit: AmountUnit;
  setAmountUnit: (unit: AmountUnit) => void;
  ledgerPoint: AnnualLedgerPoint | null;
  setLedgerPoint: (point: AnnualLedgerPoint | null) => void;
}

const Context = createContext<ChartFilters | undefined>(undefined);

export function ChartFilterProvider({ children }: { children: ReactNode }) {
  const [companyCode, setCompanyCode] = useState<number | null>(null);
  const [lookback, setLookback] = useState<Lookback>('MAX');
  const [amountUnit, setAmountUnit] = useState<AmountUnit>('reported');
  const [ledgerPoint, setLedgerPoint] = useState<AnnualLedgerPoint | null>(null);
  return (
    <Context.Provider value={{ companyCode, setCompanyCode, lookback, setLookback, amountUnit, setAmountUnit, ledgerPoint, setLedgerPoint }}>
      {children}
    </Context.Provider>
  );
}

export function useChartFilters() {
  const context = useContext(Context);
  if (!context) throw new Error('Chart filter provider is required');
  return context;
}

export function useAnnualWindow(yearMin: number, yearMax: number) {
  const { lookback } = useChartFilters();
  if (lookback === 'MAX') return yearMin;
  return Math.max(yearMin, yearMax - (lookback === '3Y' ? 2 : 4));
}
