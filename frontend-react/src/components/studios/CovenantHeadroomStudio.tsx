import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Loader2,
  Shield,
  ShieldCheck,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface CovenantHeadroomStudioProps {
  activePanel?: string;
}

const ENTITY_OPTIONS = [
  { key: 'tata-steel-fy2025', label: 'Tata Steel Ltd. (Consolidated Metals / Heavy Industrial)' },
  { key: 'indigo-fy2025', label: 'InterGlobe Aviation Ltd. (IndiGo) (Aviation / Capitalized Fleet Leases)' },
];

export const CovenantHeadroomStudio: React.FC<CovenantHeadroomStudioProps> = () => {
  const [companyKey, setCompanyKey] = useState<string>('tata-steel-fy2025');
  const [rateShockBps, setRateShockBps] = useState<number>(150);
  const [marginShockPct, setMarginShockPct] = useState<number>(-15);
  const [incrementalDebtCr, setIncrementalDebtCr] = useState<number>(5000);
  const [incrementalRatePct, setIncrementalRatePct] = useState<number>(9.0);
  const [minDscr, setMinDscr] = useState<number>(1.35);
  const [minIcr, setMinIcr] = useState<number>(2.0);
  const [maxTolTnw, setMaxTolTnw] = useState<number>(3.0);
  const [leaseInCoverage, setLeaseInCoverage] = useState<boolean>(true);

  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [simRes, setSimRes] = useState<any>(null);
  const [showSchedule, setShowSchedule] = useState<boolean>(false);

  const handleEntityChange = (newKey: string) => {
    setCompanyKey(newKey);
    setIncrementalDebtCr(newKey === 'tata-steel-fy2025' ? 5000 : 2000);
  };

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetch('/api/cmie/covenant-simulation', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company_key: companyKey,
        min_dscr: minDscr,
        min_icr: minIcr,
        max_tol_tnw: maxTolTnw,
        rate_shock_bps: rateShockBps,
        margin_shock_pct: marginShockPct,
        incremental_debt_cr: incrementalDebtCr,
        incremental_annual_rate: incrementalRatePct / 100.0,
        lease_in_coverage: leaseInCoverage,
      }),
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (!active) return;
        setSimRes(json);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Covenant simulation failed.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [
    companyKey,
    minDscr,
    minIcr,
    maxTolTnw,
    rateShockBps,
    marginShockPct,
    incrementalDebtCr,
    incrementalRatePct,
    leaseInCoverage,
  ]);

  const handleDownloadAuditMemo = () => {
    if (!simRes) return;
    const blob = new Blob([JSON.stringify(simRes, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `covenant_audit_${companyKey}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const baseline = simRes?.baseline;
  const stressed = simRes?.stressed;
  const snap = simRes?.snapshot_summary;
  const headroomCr: number | null = simRes?.additional_headroom_cr ?? null;
  const binding: string[] = simRes?.binding_constraints || [];
  const violationsCount: number = stressed?.violations?.length || 0;

  const quarters: any[] = stressed?.quarters || [];
  const baseQuarters: any[] = baseline?.quarters || [];
  const qLabels = quarters.map((q) => `Q${q.quarter}`);
  const stressedCfads = quarters.map((q) => q.cfads_cr);
  const stressedDebtService = quarters.map(
    (q) => q.debt_interest_cr + q.debt_principal_cr + (leaseInCoverage ? q.lease_cash_cr : 0)
  );
  const minStressedDscr = quarters.reduce((m, q) => (q.dscr !== null && q.dscr < m ? q.dscr : m), 999);
  const minStressedIcr = quarters.reduce((m, q) => (q.icr !== null && q.icr < m ? q.icr : m), 999);
  const q12Cash = quarters.length > 0 ? quarters[quarters.length - 1].closing_cash_cr : 0;
  const breachQuarters = Array.from(new Set((stressed?.violations || []).map((v: any) => v.quarter)));

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl">
        <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
          Studio 28 &middot; 12-Quarter Deterministic CFADS Engine
        </span>
        <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
          <Shield className="w-6 h-6 text-cyan-400" />
          Covenant Compliance &amp; Debt Headroom Engine
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          12-Quarter CFADS Stress Testing &middot; Dynamic Covenant Breach Diagnostics &middot; Deterministic Headroom Binary Search &middot; Audited Regulatory Anchors
        </p>

        {/* 1. The Credit Dilemma Banner */}
        <div className="mt-4 bg-slate-900/80 border border-white/10 border-l-4 border-l-rose-500 rounded-xl p-4 space-y-2">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-bold text-rose-400 uppercase tracking-wider">
              1. The Credit Dilemma &middot; Why Static Debt Multiples Fail
            </span>
            <span className="px-2 py-0.5 rounded bg-rose-500/15 text-rose-300 text-[10px] font-bold">
              Structural Default Risk
            </span>
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">
            Static backward-looking ratios (Debt/Equity, Debt/EBITDA) conceal quarterly principal repayment spikes, macro floating-rate shocks, capitalized Ind AS 116 lease liabilities, and covenant cliffs (DSCR &lt; {minDscr.toFixed(2)}x, TOL/TNW &gt; {maxTolTnw.toFixed(2)}x).
          </p>
        </div>
      </div>

      {/* 2. Methodological Background */}
      <CollapsibleInsightBox
        title="2. Solution Architecture & Methodological Background (CFADS, DSCR, Ind AS 116 & Bisection Search)"
        findings={[
          '**Pre-Financing CFADS Bridge:** CFADS_t = EBITDA_t * (1 + Margin Shock) - Cash Taxes - Maint Capex - Delta WC.',
          '**Debt Service Coverage Ratio (DSCR):** DSCR_t = CFADS_t / [Interest_t + Principal_t + Lease Cash_t] tested quarterly against bank floors.',
          '**Deterministic Binary Headroom Search:** 60-iteration bisection search over [0, 1,000,000 Cr] computes exact maximum sustainable incremental debt.',
        ]}
        actions={[
          'Toggle "Include Leases in Debt Service" to evaluate bank-only covenants versus comprehensive Ind AS 116 economic leverage.',
        ]}
        defaultExpanded={false}
      />

      {/* 3. Entity Selector & Stress Parameters */}
      <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 shadow-lg space-y-5">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          <div className="lg:col-span-5">
            <label className="block text-[11px] font-bold text-slate-300 uppercase tracking-wider mb-1">
              Select Borrower Entity Archetype
            </label>
            <select
              value={companyKey}
              onChange={(e) => handleEntityChange(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-cyan-400"
            >
              {ENTITY_OPTIONS.map((opt) => (
                <option key={opt.key} value={opt.key}>{opt.label}</option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-7 bg-slate-950/80 border border-white/10 rounded-xl p-3 text-xs text-slate-300">
            <strong className="text-cyan-400">Audited Regulatory Baseline ({snap?.as_of || 'FY2025'}):</strong>{' '}
            Perimeter: <code className="text-slate-200">{snap?.perimeter || 'Consolidated'}</code> &middot;{' '}
            Annual Base Earnings: <code className="text-emerald-300">₹{(snap?.annual_base_earnings_cr || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr</code> &middot;{' '}
            Opening Cash: <code className="text-cyan-300">₹{(snap?.opening_cash_cr || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr</code> &middot;{' '}
            TNW: <code className="text-amber-300">₹{(snap?.tangible_net_worth_cr || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr</code>
          </div>
        </div>

        {/* 4-column Controls */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2 border-t border-white/10">
          <div className="space-y-3">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-300">Macro Rate Shock (bps)</span>
                <span className="font-mono text-cyan-400 font-bold">{rateShockBps > 0 ? `+${rateShockBps}` : rateShockBps} bps</span>
              </div>
              <input type="range" min={-200} max={400} step={25} value={rateShockBps} onChange={(e) => setRateShockBps(Number(e.target.value))} className="w-full accent-cyan-400" />
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-slate-300">Operating Margin Shock (%)</span>
                <span className="font-mono text-amber-400 font-bold">{marginShockPct}%</span>
              </div>
              <input type="range" min={-50} max={30} step={5} value={marginShockPct} onChange={(e) => setMarginShockPct(Number(e.target.value))} className="w-full accent-amber-400" />
            </div>
          </div>

          <div className="space-y-3">
            <div>
              <label className="block text-xs text-slate-300 mb-1">New Debt Capex Raise (₹ Cr)</label>
              <input type="number" step={500} min={0} max={100000} value={incrementalDebtCr} onChange={(e) => setIncrementalDebtCr(Number(e.target.value))} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white font-mono" />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Incremental Borrowing Rate (%)</label>
              <input type="number" step={0.25} min={1} max={25} value={incrementalRatePct} onChange={(e) => setIncrementalRatePct(Number(e.target.value))} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white font-mono" />
            </div>
          </div>

          <div className="space-y-3">
            <div>
              <label className="block text-xs text-slate-300 mb-1">Minimum DSCR Floor (x)</label>
              <input type="number" step={0.05} min={1} max={3} value={minDscr} onChange={(e) => setMinDscr(Number(e.target.value))} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white font-mono" />
            </div>
            <div>
              <label className="block text-xs text-slate-300 mb-1">Minimum ICR Floor (x)</label>
              <input type="number" step={0.25} min={1} max={5} value={minIcr} onChange={(e) => setMinIcr(Number(e.target.value))} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white font-mono" />
            </div>
          </div>

          <div className="space-y-3">
            <div>
              <label className="block text-xs text-slate-300 mb-1">Max TOL / TNW Ceiling (x)</label>
              <input type="number" step={0.25} min={1} max={10} value={maxTolTnw} onChange={(e) => setMaxTolTnw(Number(e.target.value))} className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white font-mono" />
            </div>
            <label className="flex items-center gap-2 text-xs text-slate-300 pt-2 cursor-pointer">
              <input type="checkbox" checked={leaseInCoverage} onChange={(e) => setLeaseInCoverage(e.target.checked)} className="accent-cyan-400" />
              <span>Include Ind AS 116 Leases in Debt Service</span>
            </label>
          </div>
        </div>
      </div>

      {loading && !simRes ? (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-10 flex items-center justify-center gap-3">
          <Loader2 className="w-6 h-6 text-cyan-400 animate-spin" />
          <span className="text-xs font-mono text-slate-400">Running 12-Quarter Covenant Simulation &amp; Bisection Headroom Search...</span>
        </div>
      ) : error ? (
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-xl p-4 text-xs text-rose-300">{error}</div>
      ) : (
        <>
          {/* 5 KPI Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Additional Debt Headroom</div>
              <div className={`text-xl font-black font-mono mt-1 ${(headroomCr || 0) > 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                {headroomCr !== null ? `₹${headroomCr.toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr` : 'N/A'}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">{(headroomCr || 0) > 0 ? 'Feasible Cushion' : 'Capacity Exhausted'}</div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Stressed Minimum DSCR</div>
              <div className={`text-xl font-black font-mono mt-1 ${minStressedDscr >= minDscr ? 'text-emerald-400' : 'text-rose-400'}`}>
                {minStressedDscr < 900 ? `${minStressedDscr.toFixed(2)}x` : 'N/A'}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">
                {minStressedDscr < 900 ? `${(minStressedDscr - minDscr) >= 0 ? '+' : ''}${(minStressedDscr - minDscr).toFixed(2)}x vs floor` : '—'}
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Stressed Minimum ICR</div>
              <div className={`text-xl font-black font-mono mt-1 ${minStressedIcr >= minIcr ? 'text-emerald-400' : 'text-rose-400'}`}>
                {minStressedIcr < 900 ? `${minStressedIcr.toFixed(2)}x` : 'N/A'}
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">
                {minStressedIcr < 900 ? `${(minStressedIcr - minIcr) >= 0 ? '+' : ''}${(minStressedIcr - minIcr).toFixed(2)}x vs floor` : '—'}
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Covenant Violations</div>
              <div className={`text-xl font-black font-mono mt-1 ${violationsCount === 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                {violationsCount} Breaches
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">{violationsCount === 0 ? 'Zero Violations' : `${breachQuarters.length} Quarters Breached`}</div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Ending Liquidity (Q12)</div>
              <div className={`text-xl font-black font-mono mt-1 ${q12Cash >= 500 ? 'text-cyan-400' : 'text-rose-400'}`}>
                ₹{Number(q12Cash).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr
              </div>
              <div className="text-[11px] text-slate-400 mt-0.5">{q12Cash >= 500 ? 'Adequate Cash' : 'Critical Deficit'}</div>
            </div>
          </div>

          {/* 2 Side-by-Side 12-Quarter Trajectory Charts */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg">
              <div className="h-[340px]">
                <PlotlyChart
                  data={[
                    { x: qLabels, y: stressedCfads, type: 'bar', name: 'Stressed CFADS', marker: { color: '#10B981', opacity: 0.85 } },
                    { x: qLabels, y: stressedDebtService, type: 'bar', name: 'Total Debt Service', marker: { color: '#F43F5E', opacity: 0.85 } },
                  ]}
                  layout={{
                    title: { text: 'Quarterly CFADS vs. Debt Service (₹ Cr)', font: { size: 13, color: '#f8fafc' } },
                    barmode: 'group',
                    paper_bgcolor: 'transparent',
                    plot_bgcolor: 'transparent',
                    font: { color: '#94a3b8', size: 11 },
                    legend: { orientation: 'h', y: 1.12, x: 1, xanchor: 'right' },
                    margin: { t: 48, r: 16, b: 32, l: 48 },
                    yaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                    height: 330,
                  }}
                />
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg">
              <div className="h-[340px]">
                <PlotlyChart
                  data={[
                    {
                      x: qLabels,
                      y: baseQuarters.map((q) => q.dscr),
                      type: 'scatter',
                      mode: 'lines+markers',
                      name: 'Baseline DSCR',
                      line: { color: '#38BDF8', width: 2.5, dash: 'dash' },
                    },
                    {
                      x: qLabels,
                      y: quarters.map((q) => q.dscr),
                      type: 'scatter',
                      mode: 'lines+markers',
                      name: 'Stressed DSCR',
                      line: { color: violationsCount > 0 ? '#F43F5E' : '#10B981', width: 3 },
                    },
                  ]}
                  layout={{
                    title: { text: 'DSCR Trajectory vs. Covenant Floor (x)', font: { size: 13, color: '#f8fafc' } },
                    paper_bgcolor: 'transparent',
                    plot_bgcolor: 'transparent',
                    font: { color: '#94a3b8', size: 11 },
                    legend: { orientation: 'h', y: 1.12, x: 1, xanchor: 'right' },
                    margin: { t: 48, r: 16, b: 32, l: 48 },
                    yaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                    shapes: [
                      {
                        type: 'line',
                        x0: qLabels[0] || 'Q1',
                        x1: qLabels[qLabels.length - 1] || 'Q12',
                        y0: minDscr,
                        y1: minDscr,
                        line: { color: '#EF4444', width: 2, dash: 'dot' },
                      },
                    ],
                    height: 330,
                  }}
                />
              </div>
            </div>
          </div>

          {/* 12-Quarter Detailed Audit Schedule */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-3">
            <div className="flex items-center justify-between">
              <button
                onClick={() => setShowSchedule(!showSchedule)}
                className="text-xs font-bold text-cyan-400 hover:text-cyan-300 uppercase tracking-wider cursor-pointer"
              >
                {showSchedule ? '▼' : '▶'} Detailed 12-Quarter Audit Schedule &amp; Violations Log ({quarters.length} Quarters)
              </button>
              <button
                onClick={handleDownloadAuditMemo}
                className="px-3 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs text-slate-200 flex items-center gap-1.5 cursor-pointer"
              >
                <Download className="w-3.5 h-3.5" /> Download Audit Memo (JSON)
              </button>
            </div>

            {showSchedule && (
              <div className="overflow-x-auto rounded-xl border border-white/10">
                <table className="w-full text-[11px] font-mono">
                  <thead className="bg-slate-900 text-slate-400 uppercase">
                    <tr>
                      <th className="px-2.5 py-2 text-left">Qtr</th>
                      <th className="px-2.5 py-2 text-right">CFADS</th>
                      <th className="px-2.5 py-2 text-right">Interest</th>
                      <th className="px-2.5 py-2 text-right">Principal</th>
                      <th className="px-2.5 py-2 text-right">Lease</th>
                      <th className="px-2.5 py-2 text-right">Closing Cash</th>
                      <th className="px-2.5 py-2 text-right">DSCR</th>
                      <th className="px-2.5 py-2 text-right">ICR</th>
                      <th className="px-2.5 py-2 text-right">TOL/TNW</th>
                      <th className="px-2.5 py-2 text-left">Breaches</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5">
                    {quarters.map((q) => (
                      <tr key={q.quarter} className={q.breaches?.length ? 'bg-rose-950/20' : 'hover:bg-white/5'}>
                        <td className="px-2.5 py-1.5 font-bold text-white">Q{q.quarter}</td>
                        <td className="px-2.5 py-1.5 text-right text-emerald-300">{Number(q.cfads_cr).toFixed(1)}</td>
                        <td className="px-2.5 py-1.5 text-right text-slate-300">{Number(q.debt_interest_cr).toFixed(1)}</td>
                        <td className="px-2.5 py-1.5 text-right text-slate-300">{Number(q.debt_principal_cr).toFixed(1)}</td>
                        <td className="px-2.5 py-1.5 text-right text-slate-300">{Number(q.lease_cash_cr).toFixed(1)}</td>
                        <td className="px-2.5 py-1.5 text-right text-cyan-300">{Number(q.closing_cash_cr).toFixed(1)}</td>
                        <td className="px-2.5 py-1.5 text-right text-white">{q.dscr !== null ? `${Number(q.dscr).toFixed(2)}x` : 'N/A'}</td>
                        <td className="px-2.5 py-1.5 text-right text-white">{q.icr !== null ? `${Number(q.icr).toFixed(2)}x` : 'N/A'}</td>
                        <td className="px-2.5 py-1.5 text-right text-white">{q.tol_tnw !== null ? `${Number(q.tol_tnw).toFixed(2)}x` : 'N/A'}</td>
                        <td className="px-2.5 py-1.5 text-rose-400">{q.breaches?.length ? q.breaches.join(', ') : 'None'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>

          {/* 4. Dynamic Interpretation & 5. Strategic Call for Action */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className={`bg-[#0d1527] border rounded-2xl p-5 space-y-2 ${violationsCount > 0 ? 'border-rose-500/30' : 'border-emerald-500/30'}`}>
              <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider">
                {violationsCount > 0 ? (
                  <span className="text-rose-400 flex items-center gap-1.5"><AlertTriangle className="w-4 h-4" /> Pre-emptive Debt Restructuring Playbook</span>
                ) : (
                  <span className="text-emerald-400 flex items-center gap-1.5"><CheckCircle2 className="w-4 h-4" /> Capital Allocation &amp; Borrowing Clearance</span>
                )}
              </div>
              {violationsCount > 0 ? (
                <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4 leading-relaxed">
                  <li><strong>Tenor Reprofiling:</strong> Extend scheduled debt repayments from linear amortization to a 7-year balloon schedule.</li>
                  <li><strong>Interest Rate Cap / Swaps:</strong> Hedge floating-rate exposure against the +{rateShockBps} bps sensitivity.</li>
                  <li><strong>Capex Phase-Gating:</strong> Defer non-committed capex (₹{incrementalDebtCr.toLocaleString()} Cr) until DSCR &gt; 1.50x.</li>
                </ul>
              ) : (
                <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4 leading-relaxed">
                  <li><strong>Approved Borrowing Envelope:</strong> Cleared to execute up to ₹{(headroomCr || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr incremental debt.</li>
                  <li><strong>Syndicate Pricing Target:</strong> Target all-in borrowing cost below {incrementalRatePct.toFixed(2)}% to preserve liquidity cushions.</li>
                  <li><strong>Liquidity Escrow:</strong> Maintain a 1-quarter DSRA covering ₹{(stressedDebtService[0] || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr.</li>
                </ul>
              )}
            </div>

            <div className="bg-[#0d1527] border border-cyan-500/25 rounded-2xl p-5 space-y-2">
              <div className="text-xs font-bold text-cyan-400 uppercase tracking-wider flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4" /> Credit Committee Sanction Conditions (Lender Mandate)
              </div>
              <ul className="text-xs text-slate-300 space-y-1.5 list-disc pl-4 leading-relaxed">
                <li><strong>Covenant Definition Standardization:</strong> Enforce inclusion of Ind AS 116 lease obligations in Total Economic Indebtedness.</li>
                <li><strong>Monitoring Agency Oversight:</strong> Mandate quarterly compliance certificates with verified CFADS reconciliations.</li>
                <li><strong>Cash Sweep Mechanism:</strong> Activate 50% excess cash sweep if rolling 4-quarter DSCR drops below {(minDscr + 0.15).toFixed(2)}x.</li>
              </ul>
            </div>
          </div>

          <ResultsInterpretationPanel
            insights={[
              violationsCount > 0
                ? `Under +${rateShockBps} bps rate shock and ${marginShockPct}% margin compression, **${snap?.company || companyKey}** breaches covenants across **${breachQuarters.length} quarters** (${breachQuarters.map((q) => `Q${q}`).join(', ')}). Binding constraints: ${binding.join(', ') || 'DSCR'}.`
                : `Under +${rateShockBps} bps rate shock and ${marginShockPct}% margin compression, **${snap?.company || companyKey}** preserves full compliance across all 12 quarters with **₹${(headroomCr || 0).toLocaleString(undefined, { maximumFractionDigits: 1 })} Cr** additional debt headroom.`,
            ]}
            actions={[
              'Export the deterministic Audit Memo JSON (stamped with simulation ID) for Credit Committee documentation.',
            ]}
            methodologyCitation={`Simulation Fingerprint: ${simRes?.simulation_id || 'deterministic-12q'}`}
          />
        </>
      )}
    </div>
  );
};
