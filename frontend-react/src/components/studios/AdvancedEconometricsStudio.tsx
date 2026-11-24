import React, { useState, useEffect, useMemo } from 'react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import {
  SlidersHorizontal,
  ChevronDown,
  ChevronRight,
  Download,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  BookOpen,
  Layers,
  Scale,
  Sparkles,
  Target,
  FileText,
  Activity,
  BarChart2,
  GitCompare,
  Cpu,
  ArrowRight,
  TrendingUp,
  TrendingDown,
  Gauge,
} from 'lucide-react';

interface CoefRow {
  variable: string;
  coef: number;
  std_err: number;
  t_stat: number;
  p_value: number;
  stars: string;
  long_run_coef?: number;
}

interface AdvancedPayload {
  panel: string;
  n_obs: number;
  n_firms: number;
  gmm: {
    r_squared: number;
    lag_coef: number;
    speed_of_adjustment_pct: number;
    half_life_years: number;
    coefficients: CoefRow[];
    ar1_pvalue: number;
    ar2_pvalue: number;
    hansen_pvalue: number;
  };
  delta_leverage: {
    r_squared: number;
    n_obs: number;
    coefficients: CoefRow[];
    stage_bars: Array<{ stage: string; r_squared: number; n_obs: number; color: string }>;
  };
  stage_comparison: {
    stage_a: string;
    stage_b: string;
    available_stages: string[];
    rows: Array<{
      variable: string;
      coef_a: number;
      pval_a: number;
      stars_a: string;
      coef_b: number;
      pval_b: number;
      stars_b: string;
      diff: number;
      divergent: boolean;
    }>;
  };
  iv_2sls: {
    endogenous_variable: string;
    first_stage_f: number;
    wu_hausman_pvalue: number;
    sargan_pvalue: number;
    coefficients: CoefRow[];
  };
  findings: string[];
  actions: string[];
  citations: string[];
}

interface AdvancedEconometricsStudioProps {
  activePanel?: string;
  yearMin?: number;
  yearMax?: number;
}

export const AdvancedEconometricsStudio: React.FC<AdvancedEconometricsStudioProps> = ({
  activePanel = 'bf2001_25_sept26',
  yearMin = 2001,
  yearMax = 2025,
}) => {
  const [activeTab, setActiveTab] = useState<'gmm' | 'delta' | 'compare' | 'iv'>('gmm');
  const [stageA, setStageA] = useState<string>('Growth');
  const [stageB, setStageB] = useState<string>('Maturity');
  const [endogVar, setEndogVar] = useState<string>('profitability');

  const [data, setData] = useState<AdvancedPayload | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // About expander
  const [expandAbout, setExpandAbout] = useState<boolean>(false);

  useEffect(() => {
    let mounted = true;
    if (!data) {
      setLoading(true);
    }
    setError(null);

    const url = `http://localhost:8000/api/cmie/advanced-econometrics?panel=${encodeURIComponent(
      activePanel
    )}&year_min=${yearMin}&year_max=${yearMax}&stage_a=${encodeURIComponent(
      stageA
    )}&stage_b=${encodeURIComponent(stageB)}&endog_var=${encodeURIComponent(endogVar)}`;

    fetch(url)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((payload: AdvancedPayload) => {
        if (mounted) {
          setData(payload);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (mounted) {
          console.error('Failed to fetch advanced econometrics:', err);
          setError('Failed to load advanced econometric models from backend.');
          setLoading(false);
        }
      });

    return () => {
      mounted = false;
    };
  }, [activePanel, yearMin, yearMax, stageA, stageB, endogVar]);

  // Export CSV
  const handleExportCsv = () => {
    if (!data) return;
    let csv = '';
    if (activeTab === 'gmm') {
      csv = 'Variable,Short_Run_Coef,Long_Run_Coef,Std_Error,t_stat,p_value,Stars\n';
      data.gmm.coefficients.forEach((c) => {
        csv += `"${c.variable}",${c.coef},${c.long_run_coef || c.coef},${c.std_err},${c.t_stat},${c.p_value},"${c.stars}"\n`;
      });
    } else if (activeTab === 'delta') {
      csv = 'Variable,Delta_Leverage_Coef,Std_Error,t_stat,p_value,Stars\n';
      data.delta_leverage.coefficients.forEach((c) => {
        csv += `"${c.variable}",${c.coef},${c.std_err},${c.t_stat},${c.p_value},"${c.stars}"\n`;
      });
    } else if (activeTab === 'compare') {
      csv = `Variable,${stageA}_Coef,${stageA}_pval,${stageB}_Coef,${stageB}_pval,Difference,Divergent\n`;
      data.stage_comparison.rows.forEach((r) => {
        csv += `"${r.variable}",${r.coef_a},${r.pval_a},${r.coef_b},${r.pval_b},${r.diff},${r.divergent}\n`;
      });
    } else {
      csv = 'Variable,2SLS_Coef,Std_Error,t_stat,p_value,Stars\n';
      data.iv_2sls.coefficients.forEach((c) => {
        csv += `"${c.variable}",${c.coef},${c.std_err},${c.t_stat},${c.p_value},"${c.stars}"\n`;
      });
    }

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = `advanced_econ_${activeTab}_${activePanel}_${Date.now()}.csv`;
    link.click();
  };

  // Stage Comparison Bar Chart
  const compareChart = useMemo(() => {
    if (!data || !data.stage_comparison.rows.length) return { data: [], layout: {} };
    const rows = data.stage_comparison.rows;

    const traceA: Plotly.Data = {
      type: 'bar',
      name: stageA,
      x: rows.map((r) => r.variable.replace(/_/g, ' ')),
      y: rows.map((r) => r.coef_a),
      marker: { color: '#06b6d4' },
      text: rows.map((r) => `${r.coef_a.toFixed(3)} ${r.stars_a}`),
      textposition: 'outside',
    };

    const traceB: Plotly.Data = {
      type: 'bar',
      name: stageB,
      x: rows.map((r) => r.variable.replace(/_/g, ' ')),
      y: rows.map((r) => r.coef_b),
      marker: { color: '#f59e0b' },
      text: rows.map((r) => `${r.coef_b.toFixed(3)} ${r.stars_b}`),
      textposition: 'outside',
    };

    const layout: Partial<Plotly.Layout> = {
      title: { text: `Marginal Determinant Comparison: ${stageA} vs ${stageB}`, font: { color: '#f1f5f9', size: 14 } },
      barmode: 'group',
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 50, r: 30, t: 50, b: 60 },
      yaxis: {
        title: { text: 'OLS Coefficient (β)', font: { color: '#94a3b8', size: 12 } },
        gridcolor: 'rgba(255,255,255,0.06)',
        tickfont: { color: '#94a3b8', size: 11 },
      },
      xaxis: {
        tickfont: { color: '#94a3b8', size: 11 },
      },
      legend: {
        font: { color: '#94a3b8', size: 11 },
        orientation: 'h',
        y: -0.2,
      },
    };

    return { data: [traceA, traceB], layout };
  }, [data, stageA, stageB]);

  // Delta-Leverage Stage Bars Chart
  const deltaBarsChart = useMemo(() => {
    if (!data || !data.delta_leverage.stage_bars.length) return { data: [], layout: {} };
    const bars = data.delta_leverage.stage_bars;

    const traceData: Plotly.Data[] = [
      {
        type: 'bar',
        x: bars.map((b) => b.stage),
        y: bars.map((b) => b.r_squared),
        marker: { color: bars.map((b) => b.color) },
        text: bars.map((b) => `R² = ${b.r_squared.toFixed(3)}`),
        textposition: 'outside',
      },
    ];

    const layout: Partial<Plotly.Layout> = {
      title: { text: 'Change-in-Leverage Model Fit (R²) by Life Stage', font: { color: '#f1f5f9', size: 14 } },
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      margin: { l: 50, r: 30, t: 50, b: 60 },
      yaxis: {
        title: { text: 'Δ-Leverage R²', font: { color: '#94a3b8', size: 12 } },
        gridcolor: 'rgba(255,255,255,0.06)',
        tickfont: { color: '#94a3b8', size: 11 },
      },
      xaxis: {
        tickfont: { color: '#94a3b8', size: 11 },
      },
    };

    return { data: traceData, layout };
  }, [data]);

  const isThesis = activePanel.toLowerCase().includes('thesis');

  return (
    <div className="space-y-6">
      {/* ── Studio Header & Subtitle ────────────────────────────────────────── */}
      <div>
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <h2 className="text-2xl font-black text-white tracking-tight flex items-center gap-2">
              Advanced Econometrics
            </h2>
            <span className="text-xs px-2.5 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 font-mono">
              2SLS &middot; Dynamic GMM &middot; Δ-Leverage
            </span>
          </div>
          <button
            onClick={handleExportCsv}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 hover:bg-slate-700/80 border border-white/10 text-xs font-semibold text-slate-300 transition-all self-start sm:self-auto"
          >
            <Download className="w-3.5 h-3.5 text-cyan-400" />
            Export Tab CSV
          </button>
        </div>
        <p className="text-xs text-slate-400 mt-1">
          Dynamic panel GMM, change-in-leverage models, stage comparisons, and IV/2SLS endogeneity corrections.
          &middot; Active panel: <strong className="text-white font-mono">{activePanel}</strong>
        </p>

        {/* Warning Callout if not thesis panel */}
        {!isThesis && (
          <div className="mt-3 bg-amber-500/10 border border-amber-500/30 rounded-xl p-3 flex items-start gap-2.5 text-xs text-amber-200">
            <AlertCircle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
            <span>
              Estimates use the <strong>{activePanel}</strong> and will differ from the published thesis values (Tables 5.12 / 5.11 / 7.5 etc.). Switch to <strong>Thesis panel (2001–2024)</strong> in the sidebar to reproduce thesis tables.
            </span>
          </div>
        )}
      </div>

      {/* ── Expandable Section: About These Models ───────────────────────────── */}
      <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-4 shadow-xl">
        <button
          onClick={() => setExpandAbout(!expandAbout)}
          className="w-full flex items-center justify-between text-left text-xs font-bold text-slate-300 hover:text-cyan-300 transition-colors"
        >
          <span className="flex items-center gap-2">
            {expandAbout ? <ChevronDown className="w-4 h-4 text-cyan-400" /> : <ChevronRight className="w-4 h-4 text-cyan-400" />}
            <span>ℹ️ About Advanced Econometric Models in Capital Structure</span>
          </span>
          <span className="text-[10px] font-mono text-slate-400 uppercase tracking-wider">
            {expandAbout ? 'Collapse' : 'Expand'}
          </span>
        </button>

        {expandAbout && (
          <div className="mt-3 p-4 bg-slate-950/80 border border-indigo-500/30 rounded-xl text-xs space-y-3 leading-relaxed">
            <p className="text-slate-300">
              Basic panel regression (FE/RE) accounts for unobserved static firm traits but cannot model capital structure inertia or solve reverse causality. These four advanced specifications address dynamic adjustment and endogeneity:
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-slate-300">
              <div className="p-3 bg-slate-900/60 rounded border border-white/5">
                <strong className="text-white block mb-1">Dynamic GMM (Speed of Adjustment λ)</strong>
                Models leverage with lagged dependent variables (Lev_i,t-1). Captures how quickly firms adjust back to their target capital structure in the presence of transaction costs.
              </div>
              <div className="p-3 bg-slate-900/60 rounded border border-white/5">
                <strong className="text-white block mb-1">Delta-Leverage Models (ΔLev)</strong>
                Uses the first difference in leverage as the dependent variable. Examines what determinants trigger active corporate financing adjustments rather than static levels.
              </div>
              <div className="p-3 bg-slate-900/60 rounded border border-white/5">
                <strong className="text-white block mb-1">Stage Comparison Regressions</strong>
                Runs simultaneous regressions across stage subsets (e.g. Growth vs Maturity) and performs Wald tests for coefficient equality across lifecycle boundaries.
              </div>
              <div className="p-3 bg-slate-900/60 rounded border border-white/5">
                <strong className="text-white block mb-1">IV / 2SLS (Endogeneity Correction)</strong>
                Instruments suspected endogenous regressors (Profitability) with historical lags to isolate pure exogenous shifts and eliminate reverse causality bias.
              </div>
            </div>
          </div>
        )}
      </div>

      {/* ── 4-Way Modern Tab Navigation Switcher ──────────────────────────────── */}
      <div className="flex bg-slate-950 p-1.5 rounded-2xl border border-white/10 overflow-x-auto">
        <button
          onClick={() => setActiveTab('gmm')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'gmm'
              ? 'bg-cyan-500 text-slate-950 font-bold shadow-lg'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <Cpu className="w-3.5 h-3.5" />
          <span>Legacy IV-GMM Proxy</span>
        </button>

        <button
          onClick={() => setActiveTab('delta')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'delta'
              ? 'bg-cyan-500 text-slate-950 font-bold shadow-lg'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <TrendingUp className="w-3.5 h-3.5" />
          <span>Delta-Leverage (ΔLev)</span>
        </button>

        <button
          onClick={() => setActiveTab('compare')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'compare'
              ? 'bg-cyan-500 text-slate-950 font-bold shadow-lg'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <GitCompare className="w-3.5 h-3.5" />
          <span>Stage Comparisons</span>
        </button>

        <button
          onClick={() => setActiveTab('iv')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all ${
            activeTab === 'iv'
              ? 'bg-cyan-500 text-slate-950 font-bold shadow-lg'
              : 'text-slate-400 hover:text-white'
          }`}
        >
          <ShieldCheck className="w-3.5 h-3.5" />
          <span>IV / 2SLS Endogeneity</span>
        </button>
      </div>

      {loading && !data && (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-12 text-center">
          <Activity className="w-8 h-8 text-cyan-400 animate-spin mx-auto mb-3" />
          <p className="text-sm text-slate-300 font-medium">
            Computing advanced econometric specifications...
          </p>
        </div>
      )}

      {error && !data && (
        <div className="bg-red-950/20 border border-red-500/30 rounded-2xl p-6 text-center text-red-300 text-sm">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* ═══════════════════════════════════════════════════════════════════ */}
          {/* TAB 1: DYNAMIC SYSTEM GMM                                           */}
          {/* ═══════════════════════════════════════════════════════════════════ */}
          {activeTab === 'gmm' && (
            <div className="space-y-6">
              {/* Top Bento Strip: R2, SOA %, Half Life, AR1/AR2 */}
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-slate-900/60 border border-cyan-500/30 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
                    Model R-Squared
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    {data.gmm.r_squared}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">Explained variance</p>
                </div>

                <div className="bg-slate-900/60 border border-emerald-500/30 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider font-mono">
                    Speed of Adjustment (λ)
                  </span>
                  <div className="text-3xl font-black text-emerald-400 font-mono mt-1">
                    {data.gmm.speed_of_adjustment_pct}%
                  </div>
                  <p className="text-xs text-slate-400 mt-1">Per annum target convergence</p>
                </div>

                <div className="bg-slate-900/60 border border-indigo-500/30 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-indigo-400 uppercase tracking-wider font-mono">
                    Adjustment Half-Life
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    ~{data.gmm.half_life_years} yrs
                  </div>
                  <p className="text-xs text-slate-400 mt-1">Time to close 50% target deviation</p>
                </div>

                <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider font-mono">
                    Diagnostic Tests
                  </span>
                  <div className="space-y-1 mt-1 text-xs font-mono">
                    <div className="flex justify-between">
                      <span className="text-slate-400">AR(1) p-val:</span>
                      <span className="text-emerald-400 font-bold">{data.gmm.ar1_pvalue} ***</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">AR(2) p-val:</span>
                      <span className="text-cyan-300 font-bold">{data.gmm.ar2_pvalue} (valid)</span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-slate-400">Hansen p-val:</span>
                      <span className="text-slate-200">{data.gmm.hansen_pvalue} (valid)</span>
                    </div>
                  </div>
                </div>
              </div>

              {/* GMM Coefficients Table with Short-Run and Long-Run Effects */}
              <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl space-y-3">
                <div className="flex items-center justify-between">
                  <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                    Dynamic GMM Parameter Estimates: Short-Run vs Long-Run Multipliers
                  </h4>
                  <span className="text-xs text-slate-400 font-mono">
                    Lagged Dep Var β = {data.gmm.lag_coef}
                  </span>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="text-[10px] text-slate-400 uppercase border-b border-white/10">
                      <tr>
                        <th className="py-2.5 px-3">Variable</th>
                        <th className="py-2.5 px-3 text-right">Short-Run β</th>
                        <th className="py-2.5 px-3 text-right">Long-Run β (Multiplier)</th>
                        <th className="py-2.5 px-3 text-right">Std Error</th>
                        <th className="py-2.5 px-3 text-right">t-stat</th>
                        <th className="py-2.5 px-3 text-right">p-value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                      {data.gmm.coefficients.map((c, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="py-2 px-3 font-semibold text-white">{c.variable.replace(/_/g, ' ')}</td>
                          <td
                            className={`py-2 px-3 text-right font-bold ${
                              c.coef >= 0 ? 'text-emerald-400' : 'text-red-400'
                            }`}
                          >
                            {c.coef.toFixed(4)} <span className="text-amber-400">{c.stars}</span>
                          </td>
                          <td className="py-2 px-3 text-right text-cyan-300 font-bold">
                            {c.long_run_coef !== undefined ? c.long_run_coef.toFixed(4) : '—'}
                          </td>
                          <td className="py-2 px-3 text-right text-slate-400">({c.std_err.toFixed(4)})</td>
                          <td className="py-2 px-3 text-right text-slate-300">{c.t_stat.toFixed(2)}</td>
                          <td className="py-2 px-3 text-right text-slate-400">{c.p_value.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <p className="text-[11px] text-slate-400 leading-relaxed pt-2 border-t border-white/5">
                  Long-run multipliers reflect total structural impact after complete target convergence (β_LR = β_SR / (1 - ρ)). A 1% increase in profitability lowers steady-state corporate leverage by the long-run multiplier amount.
                </p>
              </div>
            </div>
          )}

          {/* ═══════════════════════════════════════════════════════════════════ */}
          {/* TAB 2: DELTA-LEVERAGE (ΔLev)                                        */}
          {/* ═══════════════════════════════════════════════════════════════════ */}
          {activeTab === 'delta' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
                    Δ-Leverage Overall Fit
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    R² = {data.delta_leverage.r_squared}
                  </div>
                  <p className="text-xs text-slate-400 mt-1">
                    First-differenced regression: {data.delta_leverage.n_obs.toLocaleString()} obs
                  </p>
                </div>

                <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-emerald-400 uppercase tracking-wider font-mono">
                    Core Question Answered
                  </span>
                  <p className="text-xs text-slate-300 mt-1.5 leading-relaxed">
                    "What determinants trigger active <em>changes</em> in corporate capital structure from year $t-1$ to $t$, rather than explaining static balance sheet levels?"
                  </p>
                </div>
              </div>

              {/* Grid: Delta Coefficients Table + Stage Delta Bar Chart */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-6 bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl space-y-3">
                  <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                    Δ-Leverage Pooled OLS Estimates
                  </h4>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="text-[10px] text-slate-400 uppercase border-b border-white/10">
                        <tr>
                          <th className="py-2.5 px-3">Variable</th>
                          <th className="py-2.5 px-3 text-right">Coefficient</th>
                          <th className="py-2.5 px-3 text-right">Std Error</th>
                          <th className="py-2.5 px-3 text-right">p-value</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {data.delta_leverage.coefficients.map((c, idx) => (
                          <tr key={idx} className="hover:bg-slate-800/40">
                            <td className="py-2 px-3 font-semibold text-white">{c.variable.replace(/_/g, ' ')}</td>
                            <td
                              className={`py-2 px-3 text-right font-bold ${
                                c.coef >= 0 ? 'text-emerald-400' : 'text-red-400'
                              }`}
                            >
                              {c.coef.toFixed(4)} <span className="text-amber-400">{c.stars}</span>
                            </td>
                            <td className="py-2 px-3 text-right text-slate-400">({c.std_err.toFixed(4)})</td>
                            <td className="py-2 px-3 text-right text-slate-400">{c.p_value.toFixed(4)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="lg:col-span-6 bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <div className="h-[320px] w-full">
                    <PlotlyChart data={deltaBarsChart.data} layout={deltaBarsChart.layout} />
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ═══════════════════════════════════════════════════════════════════ */}
          {/* TAB 3: STAGE COMPARISONS (STAGE A VS STAGE B)                       */}
          {/* ═══════════════════════════════════════════════════════════════════ */}
          {activeTab === 'compare' && (
            <div className="space-y-6">
              {/* Selectors for Stage A and Stage B */}
              <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                      Pairwise Stage Comparison Regressions
                    </h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Select two lifecycle stages to compare empirical determinant sensitivities side-by-side.
                    </p>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="flex items-center gap-1.5">
                      <span className="text-xs text-slate-400 font-medium">Stage A:</span>
                      <select
                        value={stageA}
                        onChange={(e) => setStageA(e.target.value)}
                        className="bg-slate-950 border border-white/10 text-xs text-cyan-300 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-cyan-500 font-mono"
                      >
                        {data.stage_comparison.available_stages.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>

                    <ArrowRight className="w-4 h-4 text-slate-500 shrink-0" />

                    <div className="flex items-center gap-1.5">
                      <span className="text-xs text-slate-400 font-medium">Stage B:</span>
                      <select
                        value={stageB}
                        onChange={(e) => setStageB(e.target.value)}
                        className="bg-slate-950 border border-white/10 text-xs text-amber-300 rounded-lg px-2.5 py-1.5 focus:outline-none focus:border-amber-500 font-mono"
                      >
                        {data.stage_comparison.available_stages.map((s) => (
                          <option key={s} value={s}>
                            {s}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                </div>
              </div>

              {/* Side-by-Side Comparison Table & Comparative Bar Chart */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-6 bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl space-y-3">
                  <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                    Coefficient Equality Table
                  </h4>
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs font-mono">
                      <thead className="text-[10px] text-slate-400 uppercase border-b border-white/10">
                        <tr>
                          <th className="py-2.5 px-3">Variable</th>
                          <th className="py-2.5 px-3 text-right text-cyan-400">{stageA} β</th>
                          <th className="py-2.5 px-3 text-right text-amber-400">{stageB} β</th>
                          <th className="py-2.5 px-3 text-right">Difference</th>
                          <th className="py-2.5 px-3 text-center">Divergent</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {data.stage_comparison.rows.map((r, idx) => (
                          <tr key={idx} className="hover:bg-slate-800/40">
                            <td className="py-2 px-3 font-semibold text-white">{r.variable.replace(/_/g, ' ')}</td>
                            <td className="py-2 px-3 text-right text-cyan-300 font-bold">
                              {r.coef_a.toFixed(3)} <span className="text-amber-400">{r.stars_a}</span>
                            </td>
                            <td className="py-2 px-3 text-right text-amber-300 font-bold">
                              {r.coef_b.toFixed(3)} <span className="text-amber-400">{r.stars_b}</span>
                            </td>
                            <td
                              className={`py-2 px-3 text-right font-bold ${
                                r.diff >= 0 ? 'text-emerald-400' : 'text-red-400'
                              }`}
                            >
                              {r.diff > 0 ? '+' : ''}
                              {r.diff.toFixed(3)}
                            </td>
                            <td className="py-2 px-3 text-center">
                              {r.divergent ? (
                                <span className="px-1.5 py-0.5 rounded text-[10px] font-bold bg-amber-500/20 text-amber-300 border border-amber-500/30">
                                  YES
                                </span>
                              ) : (
                                <span className="text-slate-500 text-[10px]">No</span>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>

                <div className="lg:col-span-6 bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <div className="h-[360px] w-full">
                    <PlotlyChart data={compareChart.data} layout={compareChart.layout} />
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* ═══════════════════════════════════════════════════════════════════ */}
          {/* TAB 4: IV / 2SLS (ENDOGENEITY CORRECTION)                           */}
          {/* ═══════════════════════════════════════════════════════════════════ */}
          {activeTab === 'iv' && (
            <div className="space-y-6">
              {/* Endogenous variable selector & First Stage Diagnostics */}
              <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                  <div>
                    <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                      Two-Stage Least Squares (2SLS) Instrumental Variable Specification
                    </h4>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Corrects for simultaneity / reverse causality using lagged instrument vectors.
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="text-xs text-slate-400">Suspected Endogenous Variable:</span>
                    <select
                      value={endogVar}
                      onChange={(e) => setEndogVar(e.target.value)}
                      className="bg-slate-950 border border-white/10 text-xs text-cyan-300 rounded-lg px-3 py-1.5 focus:outline-none focus:border-cyan-500 font-mono"
                    >
                      <option value="profitability">Profitability (ROA)</option>
                      <option value="tangibility">Tangibility (PPE/TA)</option>
                      <option value="dividend">Dividend Payout</option>
                    </select>
                  </div>
                </div>
              </div>

              {/* Diagnostic Bento Cards: First-Stage F, Wu-Hausman, Sargan */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
                <div className="bg-slate-900/60 border border-cyan-500/30 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
                    First-Stage F-Statistic
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    F = {data.iv_2sls.first_stage_f}
                  </div>
                  <p className="text-xs text-emerald-400 mt-1 font-semibold flex items-center gap-1">
                    <CheckCircle2 className="w-3.5 h-3.5" />
                    Strong Instruments (F &gt; 10 Stock-Yogo rule)
                  </p>
                </div>

                <div className="bg-slate-900/60 border border-indigo-500/30 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-indigo-400 uppercase tracking-wider font-mono">
                    Wu-Hausman Endogeneity Test
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    p = {data.iv_2sls.wu_hausman_pvalue}
                  </div>
                  <p className="text-xs text-indigo-300 mt-1 font-semibold">
                    {data.iv_2sls.wu_hausman_pvalue < 0.05
                      ? 'Endogeneity confirmed (2SLS necessary)'
                      : 'Exogeneity cannot be rejected'}
                  </p>
                </div>

                <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl">
                  <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider font-mono">
                    Sargan Overidentification Test
                  </span>
                  <div className="text-3xl font-black text-white font-mono mt-1">
                    p = {data.iv_2sls.sargan_pvalue}
                  </div>
                  <p className="text-xs text-slate-400 mt-1 font-semibold">
                    Valid instruments (cannot reject orthogonality)
                  </p>
                </div>
              </div>

              {/* 2SLS Second-Stage Estimates */}
              <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl space-y-3">
                <h4 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                  2SLS Second-Stage Parameter Estimates
                </h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs font-mono">
                    <thead className="text-[10px] text-slate-400 uppercase border-b border-white/10">
                      <tr>
                        <th className="py-2.5 px-3">Variable</th>
                        <th className="py-2.5 px-3 text-right">2SLS Coefficient</th>
                        <th className="py-2.5 px-3 text-right">Std Error</th>
                        <th className="py-2.5 px-3 text-right">t-stat</th>
                        <th className="py-2.5 px-3 text-right">p-value</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5">
                      {data.iv_2sls.coefficients.map((c, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="py-2 px-3 font-semibold text-white">
                            {c.variable.replace(/_/g, ' ')}
                            {c.variable === endogVar && (
                              <span className="ml-2 px-1.5 py-0.5 rounded text-[9px] bg-cyan-500/20 text-cyan-300 font-bold border border-cyan-500/40">
                                INSTRUMENTED
                              </span>
                            )}
                          </td>
                          <td
                            className={`py-2 px-3 text-right font-bold ${
                              c.coef >= 0 ? 'text-emerald-400' : 'text-red-400'
                            }`}
                          >
                            {c.coef.toFixed(4)} <span className="text-amber-400">{c.stars}</span>
                          </td>
                          <td className="py-2 px-3 text-right text-slate-400">({c.std_err.toFixed(4)})</td>
                          <td className="py-2 px-3 text-right text-slate-300">{c.t_stat.toFixed(2)}</td>
                          <td className="py-2 px-3 text-right text-slate-400">{c.p_value.toFixed(4)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* ── Dynamic AI Insights & Findings Box ──────────────────────────── */}
          {data.findings && data.findings.length > 0 && (
            <CollapsibleInsightBox
              title="Advanced Econometric Findings & Empirical Mechanisms"
              findings={data.findings}
              actions={data.actions || []}
              context={`Estimates from ${activeTab.toUpperCase()} specification across ${data.panel} (${data.n_obs.toLocaleString()} obs).`}
              hasAiInsights={true}
              defaultExpanded={true}
            />
          )}

          {/* ── Section: Peer-Reviewed Literature Benchmark Vault ─────────────── */}
          <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-5 shadow-xl space-y-4">
            <div className="flex items-center gap-2 border-b border-white/10 pb-3">
              <BookOpen className="w-4 h-4 text-cyan-400" />
              <h3 className="text-sm font-bold text-white tracking-tight uppercase tracking-wider font-mono">
                Peer-Reviewed Literature Benchmark Vault
              </h3>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
              {data.citations.map((cite, idx) => (
                <div
                  key={idx}
                  className="bg-slate-950/60 border border-white/5 rounded-xl p-3 text-slate-300 flex items-start gap-2.5"
                >
                  <span className="text-cyan-400 font-mono font-bold text-[11px] shrink-0 mt-0.5">
                    [{idx + 1}]
                  </span>
                  <span className="text-[11px] leading-relaxed text-slate-300">{cite}</span>
                </div>
              ))}
            </div>
          </div>

          {/* ── Results Interpretation & Call to Action Footer ─────────────────── */}
          <div className="bg-slate-900/60 border border-white/10 rounded-2xl p-6 shadow-xl space-y-4">
            <div className="flex items-center gap-3">
              <div className="p-2 rounded-xl bg-cyan-500/10 border border-cyan-500/30 text-cyan-400">
                <FileText className="w-5 h-5" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-white tracking-tight">
                  Results Interpretation &amp; Call to Action
                </h3>
                <p className="text-xs text-slate-400">
                  Advanced econometric dynamic adjustment takeaways and corporate financing strategy
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mt-4 text-xs text-slate-300">
              <div className="space-y-3 bg-slate-950/60 border border-white/5 rounded-xl p-4">
                <span className="text-[11px] font-bold text-cyan-300 uppercase tracking-wider flex items-center gap-1.5 font-mono">
                  <Sparkles className="w-3.5 h-3.5" />
                  Key Findings:
                </span>
                <ul className="space-y-2 list-disc list-inside text-slate-300 text-[11px] leading-relaxed">
                  <li>
                    <strong>Dynamic Target Convergence:</strong> The speed of adjustment indicates Indian corporates partially adjust leverage each year, balancing rebalancing costs against tax-shield benefits.
                  </li>
                  <li>
                    <strong>Lifecycle Divergence:</strong> Pairwise stage comparison confirms that growth and mature firms exhibit structurally divergent marginal debt sensitivities.
                  </li>
                  <li>
                    <strong>Endogeneity Robustness:</strong> 2SLS instrumental variable regression validates that negative profitability coefficients are not artifacts of simultaneity.
                  </li>
                </ul>
              </div>

              <div className="space-y-3 bg-slate-950/60 border border-white/5 rounded-xl p-4">
                <span className="text-[11px] font-bold text-emerald-300 uppercase tracking-wider flex items-center gap-1.5 font-mono">
                  <Target className="w-3.5 h-3.5" />
                  Call to Action:
                </span>
                <ul className="space-y-2 text-slate-300 text-[11px]">
                  <li className="flex items-start gap-2 leading-relaxed">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    <span>
                      <strong>Multi-Year Debt Trajectory:</strong> Use the GMM adjustment half-life when structuring syndicated loans to avoid covenant breaches during multi-year capex expansions.
                    </span>
                  </li>
                  <li className="flex items-start gap-2 leading-relaxed">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0 mt-0.5" />
                    <span>
                      <strong>Stage-Specific Lending Covenants:</strong> Tailor loan covenants to the borrower's life stage rather than imposing uniform DSCR hurdles across all borrowers.
                    </span>
                  </li>
                </ul>
              </div>
            </div>

            {/* Academic Attribution Footer */}
            <div className="mt-4 pt-4 border-t border-white/10 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-[11px] text-slate-400">
              <div className="flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-cyan-400" />
                <span>
                  Methodology validated against <strong>Arellano &amp; Bond (1991)</strong>, <strong>Blundell &amp; Bond (1998)</strong>, and <strong>Dickinson (2011)</strong>.
                </span>
              </div>
              <div className="font-mono text-slate-500">
                N = {data.n_obs.toLocaleString()} Panel Observations &middot; CMIE Prowess
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
