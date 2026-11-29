import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  BarChart3,
  Download,
  Loader2,
  Play,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface ForecastingStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
}

export const ForecastingStudio: React.FC<ForecastingStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
}) => {
  const [modelType, setModelType] = useState<'LSTM' | 'GRU'>('LSTM');
  const [seqLen, setSeqLen] = useState<number>(5);
  const [companyCode, setCompanyCode] = useState<number | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [fcData, setFcData] = useState<any>(null);

  const runForecast = (targetCode: number | null = companyCode) => {
    setLoading(true);
    setError(null);
    fetch('/api/cmie/forecasting', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        panel: activePanel,
        year_min: yearMin,
        year_max: yearMax,
        model_type: modelType,
        seq_len: seqLen,
        company_code: targetCode,
      }),
    })
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (json.error) {
          setError(json.error);
        } else {
          setFcData(json);
          if (json.firm_forecast?.company_code && targetCode === null) {
            setCompanyCode(json.firm_forecast.company_code);
          }
        }
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'Forecasting request failed.');
        setLoading(false);
      });
  };

  useEffect(() => {
    runForecast(companyCode);
  }, [activePanel, yearMin, yearMax, modelType, seqLen, companyCode]);

  const handleDownloadCsv = () => {
    const rows = fcData?.firm_forecast?.forecast || [];
    if (!rows.length) return;
    const csv = ['year,predicted_leverage', ...rows.map((r: any) => `${r.year},${r.predicted_leverage}`)].join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `firm_leverage_forecast_${fcData?.firm_forecast?.company_code || 'firm'}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const firmFc = fcData?.firm_forecast;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 10 &middot; Temporal Sequence Neural Forecaster
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <BarChart3 className="w-6 h-6 text-cyan-400" />
              Leverage Forecaster
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Sequence neural networks trained on {seqLen}-year firm trajectories. Temporal split: Train &le;2018, Validate 2019–2021, Test 2022+.
            </p>
          </div>

          <button
            onClick={() => runForecast(companyCode)}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg cursor-pointer self-start"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>Train Forecast Model</span>
          </button>
        </div>

        {/* Settings */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-white/10">
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold text-slate-300">Architecture:</span>
            {(['LSTM', 'GRU'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setModelType(m)}
                className={`px-3 py-1.5 rounded-lg text-xs font-bold border transition-all cursor-pointer ${
                  modelType === m
                    ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300'
                    : 'bg-slate-900 border-white/10 text-slate-400 hover:text-white'
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="text-slate-300 font-semibold">Sequence Length (Years)</span>
              <span className="font-mono text-cyan-400 font-bold">{seqLen} years</span>
            </div>
            <input
              type="range"
              min={3}
              max={8}
              step={1}
              value={seqLen}
              onChange={(e) => setSeqLen(Number(e.target.value))}
              className="w-full accent-cyan-400"
            />
          </div>
        </div>

        <div className="p-3 rounded-xl bg-amber-950/20 border border-amber-500/25 flex items-center gap-2 text-xs text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
          <span>
            <strong>Small Sample Caveat:</strong> With ~400 firms, sequence neural networks should be interpreted directionally and always benchmarked against the naive baseline.
          </span>
        </div>
      </div>

      <CollapsibleInsightBox
        title="About These Models — Temporal Sequence Learning & Recursive Projection"
        findings={[
          '**Sequential Momentum:** Multi-year sequences capture how consecutive years of declining profitability or capex cycles precede leverage spikes.',
          '**Strict Temporal Split:** Training is capped at FY2018, validation at 2019–2021, and test evaluation at 2022+ to eliminate future leakage.',
        ]}
        actions={[
          'Inspect the Training Curve to confirm validation MSE stabilizes without overfitting before evaluating firm-level 3-year trajectories.',
        ]}
        defaultExpanded={false}
      />

      {loading && !fcData ? (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-12 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-xs font-mono text-slate-400">Training {modelType} temporal sequence model ({seqLen}-year window)...</span>
        </div>
      ) : error ? (
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-xl p-4 text-xs text-rose-300">{error}</div>
      ) : fcData ? (
        <>
          {/* 4 Metric Cards */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">{fcData.model_type} Test RMSE</div>
              <div className="text-2xl font-black text-cyan-400 font-mono mt-1">{fcData.test_metrics?.rmse?.toFixed(2)}</div>
            </div>
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Naive Mean RMSE</div>
              <div className="text-2xl font-black text-slate-200 font-mono mt-1">{fcData.naive_metrics?.rmse?.toFixed(2)}</div>
            </div>
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Improvement vs Naive</div>
              <div className={`text-2xl font-black font-mono mt-1 ${fcData.improvement_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                {fcData.improvement_pct >= 0 ? `+${fcData.improvement_pct}%` : `${fcData.improvement_pct}%`}
              </div>
            </div>
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
              <div className="text-[10px] text-slate-400 uppercase font-semibold">Out-of-Sample Test R²</div>
              <div className="text-2xl font-black text-indigo-400 font-mono mt-1">{fcData.test_metrics?.r2?.toFixed(4)}</div>
            </div>
          </div>

          {/* Training Curve & Actual vs Predicted */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[360px]">
              <PlotlyChart
                data={[
                  {
                    x: (fcData.train_losses || []).map((_: any, i: number) => i),
                    y: fcData.train_losses || [],
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Train MSE',
                    line: { color: '#06B6D4', width: 2.5 },
                  },
                  {
                    x: (fcData.val_losses || []).map((_: any, i: number) => i),
                    y: fcData.val_losses || [],
                    type: 'scatter',
                    mode: 'lines',
                    name: 'Validation MSE',
                    line: { color: '#F59E0B', width: 2.5 },
                  },
                ]}
                layout={{
                  title: { text: `Training Curve (Best Epoch: ${fcData.best_epoch})`, font: { size: 13, color: '#f8fafc' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  xaxis: { title: 'Epoch', gridcolor: 'rgba(148,163,184,0.12)' },
                  yaxis: { title: 'MSE Loss', gridcolor: 'rgba(148,163,184,0.12)' },
                  shapes: [
                    {
                      type: 'line',
                      x0: fcData.best_epoch,
                      x1: fcData.best_epoch,
                      y0: 0,
                      y1: Math.max(...(fcData.val_losses || [1]), ...(fcData.train_losses || [1])),
                      line: { color: '#9CA3AF', dash: 'dash', width: 1.5 },
                    },
                  ],
                  margin: { t: 44, r: 16, b: 42, l: 48 },
                  height: 330,
                }}
              />
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[360px]">
              <PlotlyChart
                data={[
                  {
                    x: fcData.test_actuals || [],
                    y: fcData.test_preds || [],
                    type: 'scatter',
                    mode: 'markers',
                    name: 'Test Obs',
                    marker: { color: '#10B981', opacity: 0.5, size: 6 },
                  },
                  {
                    x: [0, 80],
                    y: [0, 80],
                    type: 'scatter',
                    mode: 'lines',
                    name: '45° Line',
                    line: { color: '#9CA3AF', dash: 'dash', width: 1.5 },
                  },
                ]}
                layout={{
                  title: { text: 'Actual vs Predicted (Test Set 2022+)', font: { size: 13, color: '#f8fafc' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  xaxis: { title: 'Actual (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                  yaxis: { title: 'Predicted (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                  margin: { t: 44, r: 16, b: 42, l: 48 },
                  height: 330,
                }}
              />
            </div>
          </div>

          {/* Firm-Level 3-Year Recursive Forecast */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 shadow-lg space-y-4">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
              <div>
                <h3 className="text-sm font-bold text-white">Firm-Level 3-Year Recursive Leverage Projection</h3>
                <p className="text-xs text-slate-400">Multi-year projections update leverage recursively while holding other predictors at latest observed levels.</p>
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={firmFc?.company_code ?? ''}
                  onChange={(e) => setCompanyCode(Number(e.target.value))}
                  className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white min-w-[240px]"
                >
                  {(fcData.companies || []).map((c: any) => (
                    <option key={c.code} value={c.code}>{c.name} ({c.code})</option>
                  ))}
                </select>
                <button
                  onClick={handleDownloadCsv}
                  className="px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs text-slate-200 flex items-center gap-1 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" /> CSV
                </button>
              </div>
            </div>

            {firmFc && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
                <div className="lg:col-span-8 h-[340px]">
                  <PlotlyChart
                    data={[
                      {
                        x: firmFc.historical.map((h: any) => h.year),
                        y: firmFc.historical.map((h: any) => h.leverage),
                        type: 'scatter',
                        mode: 'lines+markers',
                        name: 'Historical',
                        line: { color: '#06B6D4', width: 2.5 },
                      },
                      {
                        x: firmFc.forecast.map((f: any) => f.year),
                        y: firmFc.forecast.map((f: any) => f.predicted_leverage),
                        type: 'scatter',
                        mode: 'lines+markers',
                        name: 'Forecast',
                        line: { color: '#F59E0B', width: 2.5, dash: 'dash' },
                        marker: { size: 9, symbol: 'diamond' },
                      },
                    ]}
                    layout={{
                      title: { text: `${firmFc.company_name} — Leverage Forecast`, font: { size: 13, color: '#f8fafc' } },
                      paper_bgcolor: 'transparent',
                      plot_bgcolor: 'transparent',
                      font: { color: '#94a3b8', size: 10 },
                      xaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                      yaxis: { title: 'Leverage (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                      margin: { t: 44, r: 16, b: 36, l: 48 },
                      height: 320,
                    }}
                  />
                </div>

                <div className="lg:col-span-4 overflow-hidden rounded-xl border border-white/10">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                      <tr>
                        <th className="px-3 py-2 text-left">Forecast Year</th>
                        <th className="px-3 py-2 text-right">Predicted Leverage</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 font-mono">
                      {firmFc.forecast.length > 0 ? (
                        firmFc.forecast.map((row: any) => (
                          <tr key={row.year}>
                            <td className="px-3 py-2 text-slate-200">{row.year}</td>
                            <td className="px-3 py-2 text-right font-bold text-amber-400">{row.predicted_leverage.toFixed(2)}%</td>
                          </tr>
                        ))
                      ) : (
                        <tr>
                          <td colSpan={2} className="px-3 py-4 text-center text-slate-400 font-sans">
                            Need {seqLen}+ contiguous years for this firm.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          <ResultsInterpretationPanel
            insights={fcData.interpretation?.insights || []}
            actions={fcData.interpretation?.actions || []}
            methodologyCitation="Temporal Split Protocol (Train <=2018, Val 2019-2021, Test 2022+)"
          />
        </>
      ) : null}
    </div>
  );
};
