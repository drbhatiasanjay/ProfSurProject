import React, { useEffect, useState } from 'react';
import {
  Award,
  BarChart3,
  Cpu,
  Download,
  Info,
  Loader2,
  Play,
  Sliders,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface MLModelsStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
}

const ALL_PREDICTORS = [
  'profitability',
  'tangibility',
  'tax',
  'log_size',
  'tax_shield',
  'dividend',
  'interest',
  'cash_holdings',
  'promoter_share',
  'non_promoters',
];

const DEFAULT_PREDICTORS = ['profitability', 'tangibility', 'tax', 'log_size', 'tax_shield', 'dividend'];

const MODEL_COLORS: Record<string, string> = {
  'Random Forest': '#10B981',
  'Gradient Boosting (XGB-Class)': '#06B6D4',
  'HistGradientBoosting (LGBM-Class)': '#6366F1',
  OLS: '#F59E0B',
};

export const MLModelsStudio: React.FC<MLModelsStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
}) => {
  const [activeTab, setActiveTab] = useState<'compare' | 'importance' | 'predict'>('compare');
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>(DEFAULT_PREDICTORS);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [mlData, setMlData] = useState<any>(null);
  const [selectedModel, setSelectedModel] = useState<string>('');

  // Tab 3 Predict state
  const [sliderValues, setSliderValues] = useState<Record<string, number>>({});
  const [compareCompanyCode, setCompareCompanyCode] = useState<number | null>(null);
  const [predLoading, setPredLoading] = useState<boolean>(false);
  const [predResult, setPredResult] = useState<any>(null);

  const runTraining = () => {
    setLoading(true);
    setError(null);
    fetch('/api/cmie/ml/compare', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        panel: activePanel,
        year_min: yearMin,
        year_max: yearMax,
        features: selectedFeatures,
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
          setMlData(json);
          setSelectedModel(json.best_model || json.comparison?.[0]?.Model || '');
          const initSliders: Record<string, number> = {};
          (json.feature_stats || []).forEach((fs: any) => {
            initSliders[fs.name] = fs.mean;
          });
          setSliderValues(initSliders);
          if (json.companies?.length > 0) {
            setCompareCompanyCode(json.companies[0].code);
          }
        }
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message || 'ML training failed.');
        setLoading(false);
      });
  };

  useEffect(() => {
    runTraining();
  }, [activePanel, yearMin, yearMax]);

  const handlePredict = () => {
    setPredLoading(true);
    fetch('/api/cmie/ml/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        panel: activePanel,
        year_min: yearMin,
        year_max: yearMax,
        features: mlData?.features || selectedFeatures,
        feature_values: sliderValues,
        compare_company_code: compareCompanyCode,
      }),
    })
      .then((res) => res.json())
      .then((json) => {
        setPredResult(json);
        setPredLoading(false);
      })
      .catch(() => setPredLoading(false));
  };

  const toggleFeature = (feat: string) => {
    setSelectedFeatures((prev) => {
      if (prev.includes(feat)) {
        return prev.length > 2 ? prev.filter((f) => f !== feat) : prev;
      }
      return [...prev, feat];
    });
  };

  const handleDownloadCsv = () => {
    if (!mlData?.comparison) return;
    const headers = ['Model', 'R-squared', 'RMSE', 'Train Time (s)'];
    const rows = mlData.comparison.map((r: any) => [r.Model, r['R-squared'], r.RMSE, r['Train Time (s)']].join(','));
    const blob = new Blob([[headers.join(','), ...rows].join('\n')], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'ml_model_comparison.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const comparison: any[] = mlData?.comparison || [];
  const bestRow = comparison[0];
  const activeDetails = mlData?.model_details?.[selectedModel] || (bestRow ? mlData?.model_details?.[bestRow.Model] : null);
  const stageHeat = mlData?.stage_heatmap;

  return (
    <div className="space-y-6">
      {/* Header & Guardrail */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 09 &middot; Panel-Aware Cross-Validation &amp; SHAP
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <Cpu className="w-6 h-6 text-cyan-400" />
              ML Forecasters &amp; SHAP
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Train, compare, and interpret non-linear machine learning ensembles using 5-fold firm-grouped cross-validation (no data leakage).
            </p>
          </div>

          <button
            onClick={runTraining}
            disabled={loading}
            className="px-4 py-2 rounded-xl bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold flex items-center gap-2 shadow-lg cursor-pointer disabled:opacity-50 self-start"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
            <span>{loading ? 'Training 5-Fold Ensembles...' : 'Train All Models'}</span>
          </button>
        </div>

        <div className="p-3 rounded-xl bg-indigo-950/30 border border-indigo-500/25 flex items-start gap-2.5 text-xs text-indigo-200">
          <Info className="w-4 h-4 text-indigo-400 shrink-0 mt-0.5" />
          <span>
            <strong>Methodological Guardrail (SW-19):</strong> ML ensembles and SHAP attributions serve as non-causal predictive diagnostics and non-linear ranking tools alongside Entity Fixed Effects / IV estimation.
          </span>
        </div>

        {/* Predictor Feature Chips */}
        <div className="space-y-1.5">
          <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider font-mono">
            ML Predictors ({selectedFeatures.length} Selected)
          </span>
          <div className="flex flex-wrap gap-1.5">
            {ALL_PREDICTORS.map((feat) => {
              const active = selectedFeatures.includes(feat);
              return (
                <button
                  key={feat}
                  onClick={() => toggleFeature(feat)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-mono border transition-all cursor-pointer ${
                    active
                      ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300 font-semibold'
                      : 'bg-slate-900 border-white/10 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {feat}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      <CollapsibleInsightBox
        title="About These Models — Non-Linear Capital Structure Intelligence"
        findings={[
          '**Random Forest & Gradient Boosting:** Capture interaction thresholds (e.g., profitability drains debt differently for small vs large or high-tangibility firms).',
          '**Panel-Aware GroupKFold CV:** All 5 folds split strictly by firm (`company_code`), preventing future/same-firm leakage.',
        ]}
        actions={[
          'Compare ensemble R² against the linear OLS baseline to quantify genuine non-linear explanatory gains.',
        ]}
        defaultExpanded={false}
      />

      {/* 3-Way Tab Bar */}
      <div className="flex bg-slate-950 p-1.5 rounded-2xl border border-white/10">
        <button
          onClick={() => setActiveTab('compare')}
          className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all cursor-pointer ${
            activeTab === 'compare' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <Award className="w-3.5 h-3.5" />
          <span>1. Train &amp; Compare</span>
        </button>
        <button
          onClick={() => setActiveTab('importance')}
          className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all cursor-pointer ${
            activeTab === 'importance' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <BarChart3 className="w-3.5 h-3.5" />
          <span>2. Feature Importance &amp; SHAP</span>
        </button>
        <button
          onClick={() => setActiveTab('predict')}
          className={`flex-1 py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 transition-all cursor-pointer ${
            activeTab === 'predict' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <Sliders className="w-3.5 h-3.5" />
          <span>3. Multi-Model Predict</span>
        </button>
      </div>

      {loading && !mlData ? (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-12 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-xs font-mono text-slate-400">Running 5-fold panel-aware cross-validation across {selectedFeatures.length} predictors...</span>
        </div>
      ) : error ? (
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-xl p-4 text-xs text-rose-300">{error}</div>
      ) : mlData ? (
        <>
          {/* TAB 1: TRAIN & COMPARE */}
          {activeTab === 'compare' && (
            <div className="space-y-6">
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-4">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-white">5-Fold Panel-Aware Model Comparison</h3>
                    <p className="text-[11px] text-slate-400">
                      Sample: {mlData.n_firms?.toLocaleString()} firms &middot; {mlData.n_obs?.toLocaleString()} firm-year observations
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {bestRow && (
                      <span className="px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 text-xs font-bold">
                        Best: {bestRow.Model} (R² = {bestRow['R-squared'].toFixed(4)})
                      </span>
                    )}
                    <button
                      onClick={handleDownloadCsv}
                      className="px-3 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs text-slate-200 flex items-center gap-1 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" /> CSV
                    </button>
                  </div>
                </div>

                <div className="overflow-x-auto rounded-xl border border-white/10">
                  <table className="w-full text-xs">
                    <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                      <tr>
                        <th className="px-4 py-2.5 text-left">Model</th>
                        <th className="px-4 py-2.5 text-right">Cross-Validated R²</th>
                        <th className="px-4 py-2.5 text-right">RMSE (pp)</th>
                        <th className="px-4 py-2.5 text-right">Train Time (s)</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-white/5 font-mono">
                      {comparison.map((row, idx) => (
                        <tr key={row.Model} className={idx === 0 ? 'bg-cyan-950/25' : 'hover:bg-white/5'}>
                          <td className="px-4 py-2.5 font-sans font-semibold text-white">
                            {row.Model} {idx === 0 && <span className="text-cyan-400 text-[10px] ml-1">★ BEST</span>}
                          </td>
                          <td className="px-4 py-2.5 text-right text-emerald-300 font-bold">{row['R-squared'].toFixed(4)}</td>
                          <td className="px-4 py-2.5 text-right text-slate-200">{row.RMSE.toFixed(2)}</td>
                          <td className="px-4 py-2.5 text-right text-slate-400">{row['Train Time (s)'].toFixed(2)}s</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {/* R2 & RMSE Bar Charts */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[350px]">
                  <PlotlyChart
                    data={[
                      {
                        x: comparison.map((r) => r.Model),
                        y: comparison.map((r) => r['R-squared']),
                        type: 'bar',
                        marker: { color: comparison.map((r) => MODEL_COLORS[r.Model] || '#06B6D4') },
                      },
                    ]}
                    layout={{
                      title: { text: 'Model Cross-Validated R² Comparison', font: { size: 13, color: '#f8fafc' } },
                      paper_bgcolor: 'transparent',
                      plot_bgcolor: 'transparent',
                      font: { color: '#94a3b8', size: 10 },
                      margin: { t: 44, r: 16, b: 48, l: 48 },
                      yaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                      height: 320,
                    }}
                  />
                </div>

                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[350px]">
                  <PlotlyChart
                    data={[
                      {
                        x: comparison.map((r) => r.Model),
                        y: comparison.map((r) => r.RMSE),
                        type: 'bar',
                        marker: { color: comparison.map((r) => MODEL_COLORS[r.Model] || '#6366F1') },
                      },
                    ]}
                    layout={{
                      title: { text: 'Model Out-of-Sample RMSE Comparison', font: { size: 13, color: '#f8fafc' } },
                      paper_bgcolor: 'transparent',
                      plot_bgcolor: 'transparent',
                      font: { color: '#94a3b8', size: 10 },
                      margin: { t: 44, r: 16, b: 48, l: 48 },
                      yaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                      height: 320,
                    }}
                  />
                </div>
              </div>

              {/* Actual vs Predicted Scatter */}
              {activeDetails && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[380px]">
                  <PlotlyChart
                    data={[
                      {
                        x: activeDetails.actuals,
                        y: activeDetails.predictions,
                        type: 'scatter',
                        mode: 'markers',
                        name: 'Observations',
                        marker: { color: '#06B6D4', opacity: 0.45, size: 6 },
                      },
                      {
                        x: [0, 80],
                        y: [0, 80],
                        type: 'scatter',
                        mode: 'lines',
                        name: '45° Perfect Fit',
                        line: { color: '#9CA3AF', dash: 'dash', width: 1.5 },
                      },
                    ]}
                    layout={{
                      title: { text: `Actual vs Predicted Leverage (${bestRow?.Model || 'Best Model'})`, font: { size: 13, color: '#f8fafc' } },
                      paper_bgcolor: 'transparent',
                      plot_bgcolor: 'transparent',
                      font: { color: '#94a3b8', size: 11 },
                      xaxis: { title: 'Actual Leverage (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                      yaxis: { title: 'Predicted Leverage (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                      margin: { t: 44, r: 16, b: 44, l: 52 },
                      height: 350,
                    }}
                  />
                </div>
              )}

              <ResultsInterpretationPanel
                insights={mlData.interpretation?.insights || []}
                actions={mlData.interpretation?.actions || []}
                methodologyCitation="5-Fold Firm-Grouped Cross-Validation (GroupKFold) · Zero Intra-Firm Leakage"
              />
            </div>
          )}

          {/* TAB 2: FEATURE IMPORTANCE & SHAP */}
          {activeTab === 'importance' && (
            <div className="space-y-6">
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg flex items-center justify-between gap-4">
                <div>
                  <h3 className="text-sm font-bold text-white">Feature Importance &amp; Permutation SHAP Attribution</h3>
                  <p className="text-xs text-slate-400">Select an ensemble to compare native split importance against out-of-sample permutation SHAP impact.</p>
                </div>
                <select
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white"
                >
                  {comparison.map((r) => (
                    <option key={r.Model} value={r.Model}>{r.Model}</option>
                  ))}
                </select>
              </div>

              {activeDetails && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[360px]">
                    <PlotlyChart
                      data={[
                        {
                          y: [...activeDetails.native_importance].reverse().map((d: any) => d.Feature),
                          x: [...activeDetails.native_importance].reverse().map((d: any) => d.Importance_Pct),
                          type: 'bar',
                          orientation: 'h',
                          marker: { color: '#06B6D4' },
                        },
                      ]}
                      layout={{
                        title: { text: `${selectedModel} — Native Importance (%)`, font: { size: 13, color: '#f8fafc' } },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#94a3b8', size: 10 },
                        margin: { t: 42, r: 16, b: 36, l: 110 },
                        xaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                        height: 330,
                      }}
                    />
                  </div>

                  <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[360px]">
                    <PlotlyChart
                      data={[
                        {
                          y: [...activeDetails.shap_importance].reverse().map((d: any) => d.Feature),
                          x: [...activeDetails.shap_importance].reverse().map((d: any) => d.Mean_SHAP),
                          type: 'bar',
                          orientation: 'h',
                          marker: { color: '#F59E0B' },
                        },
                      ]}
                      layout={{
                        title: { text: 'Permutation SHAP Impact (Leverage pp)', font: { size: 13, color: '#f8fafc' } },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#94a3b8', size: 10 },
                        margin: { t: 42, r: 16, b: 36, l: 110 },
                        xaxis: { gridcolor: 'rgba(148,163,184,0.12)' },
                        height: 330,
                      }}
                    />
                  </div>
                </div>
              )}

              {/* Stage-Specific Importance Heatmap */}
              {stageHeat && stageHeat.stages?.length > 0 && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-4">
                  <div>
                    <h4 className="text-sm font-bold text-white">Feature Importance by Dickinson (2011) Life Stage</h4>
                    <p className="text-xs text-slate-400">How determinant importance shifts across corporate lifecycle stages.</p>
                  </div>
                  <div className="h-[380px]">
                    <PlotlyChart
                      data={[
                        {
                          z: stageHeat.matrix,
                          x: stageHeat.stages,
                          y: stageHeat.features,
                          type: 'heatmap',
                          colorscale: 'Teal',
                        },
                      ]}
                      layout={{
                        title: { text: 'Stage-Specific Determinant Importance (%)', font: { size: 13, color: '#f8fafc' } },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#94a3b8', size: 11 },
                        margin: { t: 42, r: 24, b: 42, l: 110 },
                        height: 360,
                      }}
                    />
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {stageHeat.top_by_stage?.map((item: any) => (
                      <div key={item.stage} className="bg-slate-950 border border-white/10 rounded-xl p-3">
                        <div className="text-[10px] font-bold text-cyan-400 uppercase">{item.stage}</div>
                        <div className="text-xs font-bold text-white mt-0.5 font-mono">{item.feature}</div>
                        <div className="text-[11px] text-emerald-400 font-mono">{item.importance_pct}% weight</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: MULTI-MODEL PREDICT */}
          {activeTab === 'predict' && (
            <div className="space-y-6">
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 shadow-lg space-y-5">
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                  <div>
                    <h3 className="text-sm font-bold text-white">Multi-Model What-If Leverage Prediction</h3>
                    <p className="text-xs text-slate-400">Adjust firm characteristics and compare predictions across all trained models against a real benchmark firm.</p>
                  </div>
                  <button
                    onClick={handlePredict}
                    disabled={predLoading}
                    className="px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-600 to-cyan-600 hover:from-emerald-500 hover:to-cyan-500 text-white text-xs font-bold flex items-center gap-2 cursor-pointer"
                  >
                    {predLoading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
                    <span>Predict Leverage</span>
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {(mlData.feature_stats || []).map((fs: any) => {
                    const val = sliderValues[fs.name] ?? fs.mean;
                    return (
                      <div key={fs.name} className="bg-slate-950 border border-white/10 rounded-xl p-3">
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-slate-300 font-semibold">{fs.label}</span>
                          <span className="font-mono text-cyan-400 font-bold">{Number(val).toFixed(2)}</span>
                        </div>
                        <input
                          type="range"
                          min={fs.min}
                          max={fs.max}
                          step={0.1}
                          value={val}
                          onChange={(e) => setSliderValues((prev) => ({ ...prev, [fs.name]: Number(e.target.value) }))}
                          className="w-full accent-cyan-400"
                        />
                      </div>
                    );
                  })}
                </div>

                <div className="pt-2 border-t border-white/10">
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Benchmark Against Real Company</label>
                  <select
                    value={compareCompanyCode ?? ''}
                    onChange={(e) => setCompareCompanyCode(Number(e.target.value))}
                    className="w-full max-w-md bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white"
                  >
                    {(mlData.companies || []).map((c: any) => (
                      <option key={c.code} value={c.code}>{c.name} ({c.code})</option>
                    ))}
                  </select>
                </div>
              </div>

              {predResult && (
                <div className="space-y-4">
                  <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                    {(predResult.predictions || []).map((p: any, idx: number) => (
                      <div key={p.model} className="bg-[#0d1527] border border-cyan-500/25 rounded-xl p-4">
                        <div className="text-[10px] text-slate-400 uppercase font-semibold">
                          {p.model} {idx === 0 && '★'}
                        </div>
                        <div className="text-2xl font-black text-cyan-400 font-mono mt-1">{p.predicted_leverage.toFixed(2)}%</div>
                      </div>
                    ))}
                  </div>

                  {predResult.company_benchmark && (
                    <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div>
                        <div className="text-[10px] text-slate-400 uppercase font-semibold">Best Model Prediction</div>
                        <div className="text-xl font-black text-cyan-400 font-mono">{predResult.company_benchmark.best_predicted}%</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-400 uppercase font-semibold">Actual ({predResult.company_benchmark.company_name})</div>
                        <div className="text-xl font-black text-white font-mono">{predResult.company_benchmark.actual_leverage}%</div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-400 uppercase font-semibold">Structural Gap</div>
                        <div className={`text-xl font-black font-mono ${predResult.company_benchmark.diff_pp >= 0 ? 'text-emerald-400' : 'text-amber-400'}`}>
                          {predResult.company_benchmark.diff_pp >= 0 ? `+${predResult.company_benchmark.diff_pp}` : predResult.company_benchmark.diff_pp} pp
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      ) : null}
    </div>
  );
};
