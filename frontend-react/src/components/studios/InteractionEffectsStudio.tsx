import React, { useEffect, useState } from 'react';
import { Check, Copy, Play, SlidersHorizontal, Sparkles } from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface InteractionEffectsStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
}

const STAGES = ['Introduction', 'Growth', 'Maturity', 'Shake-Out', 'Decline'];

export const InteractionEffectsStudio: React.FC<InteractionEffectsStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
}) => {
  const [activeTab, setActiveTab] = useState<'cross_term' | 'stage_mod'>('cross_term');
  const [panelScope, setPanelScope] = useState<'thesis' | 'full'>(
    activePanel.toLowerCase().includes('thesis') ? 'thesis' : 'thesis'
  );
  const [centerPredictors, setCenterPredictors] = useState<boolean>(true);
  const [referenceStage, setReferenceStage] = useState<string>('Maturity');

  const [crossData, setCrossData] = useState<any>(null);
  const [crossLoading, setCrossLoading] = useState<boolean>(false);
  const [crossError, setCrossError] = useState<string | null>(null);

  const [stageData, setStageData] = useState<any>(null);
  const [stageLoading, setStageLoading] = useState<boolean>(false);
  const [stageError, setStageError] = useState<string | null>(null);
  const [selectedVar, setSelectedVar] = useState<string>('');
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const runCrossTerm = async () => {
    setCrossLoading(true);
    setCrossError(null);
    try {
      const res = await fetch('/api/cmie/interaction/cross-term', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          panel: panelScope,
          center: centerPredictors,
          year_min: yearMin,
          year_max: yearMax,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setCrossData(await res.json());
    } catch (err: any) {
      setCrossError(err?.message || 'Failed to estimate cross-term OLS.');
    } finally {
      setCrossLoading(false);
    }
  };

  const runStageModeration = async () => {
    setStageLoading(true);
    setStageError(null);
    try {
      const res = await fetch('/api/cmie/interaction/stage-moderation', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          panel: panelScope,
          reference_stage: referenceStage,
          center: centerPredictors,
          year_min: yearMin,
          year_max: yearMax,
        }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const json = await res.json();
      setStageData(json);
      if (json.variables && json.variables.length > 0 && !selectedVar) {
        setSelectedVar(json.variables[0]);
      }
    } catch (err: any) {
      setStageError(err?.message || 'Failed to estimate stage moderation OLS.');
    } finally {
      setStageLoading(false);
    }
  };

  useEffect(() => {
    runCrossTerm();
  }, []);

  useEffect(() => {
    if (activeTab === 'stage_mod' && !stageData) {
      runStageModeration();
    }
  }, [activeTab]);

  const copyText = (key: string, txt: string) => {
    navigator.clipboard.writeText(txt).then(() => {
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    });
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
            Studio 15 &middot; Moderation &amp; Conditional Effects
          </span>
          <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
            <SlidersHorizontal className="w-6 h-6 text-cyan-400" />
            Interaction Effects &amp; Stage Moderation
          </h2>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            HC1-robust OLS moderation testing how asset tangibility conditions profitability effects and how Dickinson (2011) life stages moderate capital structure determinants.
          </p>
        </div>

        {/* Controls */}
        <div className="flex flex-wrap items-center gap-3 bg-slate-900/80 border border-white/10 rounded-xl p-3">
          <select
            value={panelScope}
            onChange={(e) => setPanelScope(e.target.value as 'thesis' | 'full')}
            className="bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="thesis">Thesis Sample (400 Firms)</option>
            <option value="full">Full Panel</option>
          </select>
          <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={centerPredictors}
              onChange={(e) => setCenterPredictors(e.target.checked)}
              className="accent-cyan-500"
            />
            Center Predictors
          </label>
          <button
            onClick={activeTab === 'cross_term' ? runCrossTerm : runStageModeration}
            disabled={crossLoading || stageLoading}
            className="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-semibold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" />
            {crossLoading || stageLoading ? 'Estimating...' : 'Run OLS'}
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 border-b border-white/10 pb-2">
        <button
          onClick={() => setActiveTab('cross_term')}
          className={`px-4 py-2 rounded-lg text-xs font-bold transition-all cursor-pointer ${
            activeTab === 'cross_term'
              ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/40'
              : 'text-slate-400 hover:text-white hover:bg-white/5'
          }`}
        >
          1. Cross-Term (Profitability &times; Tangibility)
        </button>
        <button
          onClick={() => setActiveTab('stage_mod')}
          className={`px-4 py-2 rounded-lg text-xs font-bold transition-all cursor-pointer ${
            activeTab === 'stage_mod'
              ? 'bg-indigo-500/15 text-indigo-300 border border-indigo-500/40'
              : 'text-slate-400 hover:text-white hover:bg-white/5'
          }`}
        >
          2. Stage Moderation (Life Stage &times; Determinants)
        </button>
      </div>

      {/* TAB 1: CROSS-TERM */}
      {activeTab === 'cross_term' && (
        <div className="space-y-6">
          {crossError && (
            <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
              {crossError}
            </div>
          )}

          {crossData && (
            <>
              {/* Bento KPIs */}
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Observations</div>
                  <div className="text-xl font-black text-white font-mono mt-1">
                    {crossData.kpis.n_obs.toLocaleString()}
                  </div>
                  <div className="text-[11px] text-slate-500">{crossData.kpis.n_firms} Firms</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">R-Squared</div>
                  <div className="text-xl font-black text-cyan-300 font-mono mt-1">
                    {crossData.kpis.r_squared !== null ? crossData.kpis.r_squared.toFixed(4) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Adj. R²: {crossData.kpis.adj_r_squared !== null ? crossData.kpis.adj_r_squared.toFixed(4) : '—'}
                  </div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">F-Statistic</div>
                  <div className="text-xl font-black text-indigo-300 font-mono mt-1">
                    {crossData.kpis.f_stat !== null ? crossData.kpis.f_stat.toFixed(2) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    p = {crossData.kpis.f_pvalue !== null ? crossData.kpis.f_pvalue.toFixed(4) : '—'}
                  </div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 col-span-2">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Interaction &beta; (Prof &times; Tang)</div>
                  <div className="text-xl font-black text-emerald-300 font-mono mt-1">
                    {crossData.kpis.interaction_coef !== null ? crossData.kpis.interaction_coef.toFixed(4) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-400">
                    HC1 p-value: {crossData.kpis.interaction_pval !== null ? crossData.kpis.interaction_pval.toFixed(4) : '—'}
                  </div>
                </div>
              </div>

              {/* Simple Slopes Plot */}
              {crossData.simple_slopes_fig && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-4">
                  <PlotlyChart
                    data={crossData.simple_slopes_fig.data}
                    layout={crossData.simple_slopes_fig.layout}
                    style={{ height: 400 }}
                  />
                </div>
              )}

              {/* HC1 Coefficient Table */}
              <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 overflow-x-auto">
                <h3 className="text-sm font-bold text-white mb-3">HC1 Robust OLS Coefficient Estimates</h3>
                <table className="w-full text-xs text-left">
                  <thead>
                    <tr className="border-b border-white/10 text-slate-400 uppercase text-[10px]">
                      <th className="py-2 pr-4">Term</th>
                      <th className="py-2 px-3">Coef</th>
                      <th className="py-2 px-3">Robust SE</th>
                      <th className="py-2 px-3">t-stat</th>
                      <th className="py-2 px-3">p-value</th>
                      <th className="py-2 pl-3">Sig</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 font-mono">
                    {(crossData.coefficients || []).map((row: any, i: number) => (
                      <tr key={i} className="hover:bg-white/5">
                        <td className="py-2 pr-4 font-sans font-semibold text-slate-200">{row.term}</td>
                        <td className="py-2 px-3 text-cyan-300">{row.coef !== null ? Number(row.coef).toFixed(4) : '—'}</td>
                        <td className="py-2 px-3 text-slate-300">{row.se !== null ? Number(row.se).toFixed(4) : '—'}</td>
                        <td className="py-2 px-3 text-slate-300">{row.t_stat !== null ? Number(row.t_stat).toFixed(2) : '—'}</td>
                        <td className="py-2 px-3 text-slate-300">{row.p_value !== null ? Number(row.p_value).toFixed(4) : '—'}</td>
                        <td className="py-2 pl-3 text-amber-300">{row.stars || ''}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* APA & LaTeX Citation Generator */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-bold text-cyan-300 uppercase flex items-center gap-1.5">
                      <Sparkles className="w-3.5 h-3.5" /> APA 7th Reporting Sentence
                    </span>
                    <button
                      onClick={() => copyText('apa', crossData.apa_citation)}
                      className="text-[11px] text-slate-300 hover:text-white flex items-center gap-1 cursor-pointer"
                    >
                      {copiedKey === 'apa' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      {copiedKey === 'apa' ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                  <p className="text-xs text-slate-300 leading-relaxed">{crossData.apa_citation}</p>
                </div>

                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-bold text-indigo-300 uppercase">LaTeX Specification</span>
                    <button
                      onClick={() => copyText('latex', crossData.latex_snippet)}
                      className="text-[11px] text-slate-300 hover:text-white flex items-center gap-1 cursor-pointer"
                    >
                      {copiedKey === 'latex' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                      {copiedKey === 'latex' ? 'Copied' : 'Copy'}
                    </button>
                  </div>
                  <pre className="text-[11px] text-slate-300 font-mono bg-slate-950/70 p-3 rounded-lg overflow-x-auto">
                    {crossData.latex_snippet}
                  </pre>
                </div>
              </div>

              <ResultsInterpretationPanel
                title="Cross-Term Moderation Interpretation"
                insights={crossData.interpretation?.insights}
                actions={crossData.interpretation?.actions}
              />
            </>
          )}
        </div>
      )}

      {/* TAB 2: STAGE MODERATION */}
      {activeTab === 'stage_mod' && (
        <div className="space-y-6">
          <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 flex flex-wrap items-center gap-4">
            <label className="text-xs text-slate-300 flex items-center gap-2">
              Reference Base Stage:
              <select
                value={referenceStage}
                onChange={(e) => setReferenceStage(e.target.value)}
                className="bg-slate-950 border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-white"
              >
                {STAGES.map((s) => (
                  <option key={s} value={s}>{s}</option>
                ))}
              </select>
            </label>
            <button
              onClick={runStageModeration}
              disabled={stageLoading}
              className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-semibold cursor-pointer disabled:opacity-50"
            >
              {stageLoading ? 'Updating...' : 'Update Reference Stage'}
            </button>
          </div>

          {stageError && (
            <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs">
              {stageError}
            </div>
          )}

          {stageData && (
            <>
              <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Sample Size</div>
                  <div className="text-xl font-black text-white font-mono mt-1">
                    {stageData.kpis.n_obs.toLocaleString()}
                  </div>
                  <div className="text-[11px] text-slate-500">{stageData.kpis.n_firms} Firms</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">R-Squared</div>
                  <div className="text-xl font-black text-cyan-300 font-mono mt-1">
                    {stageData.kpis.r_squared !== null ? stageData.kpis.r_squared.toFixed(4) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    Adj. R²: {stageData.kpis.adj_r_squared !== null ? stageData.kpis.adj_r_squared.toFixed(4) : '—'}
                  </div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">F-Statistic</div>
                  <div className="text-xl font-black text-indigo-300 font-mono mt-1">
                    {stageData.kpis.f_stat !== null ? stageData.kpis.f_stat.toFixed(2) : '—'}
                  </div>
                  <div className="text-[11px] text-slate-500">HC1 Robust</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] font-bold text-slate-400 uppercase">Base Stage</div>
                  <div className="text-xl font-black text-amber-300 mt-1">{stageData.kpis.reference_stage}</div>
                  <div className="text-[11px] text-slate-500">Delta-Method SEs</div>
                </div>
              </div>

              {/* Marginal Effects Heatmap */}
              {stageData.heatmap_fig && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-4">
                  <PlotlyChart
                    data={stageData.heatmap_fig.data}
                    layout={stageData.heatmap_fig.layout}
                    style={{ height: 420 }}
                  />
                </div>
              )}

              {/* Per-Variable Error Bar Chart (Zero Round-Trip Switching) */}
              {stageData.variables && stageData.variables.length > 0 && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3 className="text-sm font-bold text-white">Determinant Marginal Effect by Life Stage</h3>
                    <div className="flex flex-wrap gap-1.5">
                      {stageData.variables.map((v: string) => (
                        <button
                          key={v}
                          onClick={() => setSelectedVar(v)}
                          className={`px-3 py-1 rounded-lg text-xs font-semibold cursor-pointer ${
                            (selectedVar || stageData.variables[0]) === v
                              ? 'bg-cyan-600 text-white'
                              : 'bg-slate-900 text-slate-400 hover:text-white'
                          }`}
                        >
                          {v}
                        </button>
                      ))}
                    </div>
                  </div>
                  {stageData.error_bar_by_var[selectedVar || stageData.variables[0]] && (
                    <PlotlyChart
                      data={stageData.error_bar_by_var[selectedVar || stageData.variables[0]].data}
                      layout={stageData.error_bar_by_var[selectedVar || stageData.variables[0]].layout}
                      style={{ height: 360 }}
                    />
                  )}
                </div>
              )}

              <ResultsInterpretationPanel
                title="Stage Moderation Interpretation"
                insights={stageData.interpretation?.insights}
                actions={stageData.interpretation?.actions}
              />
            </>
          )}
        </div>
      )}
    </div>
  );
};
