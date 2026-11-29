import React, { useEffect, useState } from 'react';
import {
  Download,
  GitFork,
  Loader2,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';
import { CollapsibleInsightBox } from '../shared/CollapsibleInsightBox';
import { ResultsInterpretationPanel } from '../shared/ResultsInterpretationPanel';

interface ClusteringStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
}

const CLUSTER_COLORS = [
  '#06B6D4',
  '#10B981',
  '#F59E0B',
  '#6366F1',
  '#F43F5E',
  '#EC4899',
  '#8B5CF6',
  '#14B8A6',
  '#84CC16',
  '#FB923C',
  '#38BDF8',
  '#A855F7',
];

export const ClusteringStudio: React.FC<ClusteringStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
}) => {
  const [k, setK] = useState<number | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [clData, setClData] = useState<any>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    const kParam = k !== null ? `&k=${k}` : '';
    fetch(`/api/cmie/clustering?panel=${encodeURIComponent(activePanel)}&year_min=${yearMin}&year_max=${yearMax}${kParam}`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((json) => {
        if (!active) return;
        if (json.error) {
          setError(json.error);
        } else {
          setClData(json);
          if (k === null && json.k) {
            setK(json.k);
          }
        }
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message || 'Clustering failed.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activePanel, yearMin, yearMax, k]);

  const handleDownloadSummary = () => {
    const rows = clData?.summary || [];
    if (!rows.length) return;
    const headers = ['cluster_label', 'n_firms', 'avg_leverage', 'avg_profitability', 'avg_tangibility'];
    const csv = [headers.join(','), ...rows.map((r: any) => headers.map((h) => r[h]).join(','))].join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'cluster_summary.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  // Group scatter points by cluster_label for colored Plotly traces
  const scatterTraces = React.useMemo(() => {
    const pts: any[] = clData?.scatter || [];
    const grouped: Record<string, any[]> = {};
    pts.forEach((p) => {
      if (!grouped[p.cluster_label]) grouped[p.cluster_label] = [];
      grouped[p.cluster_label].push(p);
    });
    return Object.entries(grouped).map(([label, items], idx) => ({
      x: items.map((i) => i.profitability),
      y: items.map((i) => i.leverage),
      text: items.map((i) => `${i.company_name} (${i.dominant_stage})`),
      type: 'scatter',
      mode: 'markers',
      name: label,
      marker: { color: CLUSTER_COLORS[idx % CLUSTER_COLORS.length], opacity: 0.72, size: 7 },
    }));
  }, [clData]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 11 &middot; Unsupervised Financial DNA Segmentation
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <GitFork className="w-6 h-6 text-cyan-400" />
              Enterprise Clusters (K-Means vs Dickinson)
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Discover natural corporate capital structure archetypes using unsupervised K-Means and benchmark against Dickinson (2011) life stages.
            </p>
          </div>

          {clData && (
            <div className="flex flex-wrap gap-2 text-xs font-mono">
              <span className="px-3 py-1 rounded-full bg-cyan-500/15 border border-cyan-500/30 text-cyan-300 font-bold">
                {clData.n_firms} Firms &middot; {clData.n_features} Features
              </span>
              <span className="px-3 py-1 rounded-full bg-emerald-500/15 border border-emerald-500/30 text-emerald-300 font-bold">
                Optimal K = {clData.auto_k}
              </span>
            </div>
          )}
        </div>
      </div>

      <CollapsibleInsightBox
        title="About This Model — Standardized Financial DNA & Adjusted Rand Index"
        findings={[
          '**K-Means Standardization:** Firm-level averages across leverage, profitability, tangibility, tax, size, tax shield, cash holdings, and stage transitions are standardized to zero mean and unit variance.',
          '**Adjusted Rand Index (ARI):** ARI = 1.0 indicates perfect alignment with Dickinson (2011) cash-flow stages; ARI < 0.1 reveals hidden balance-sheet groupings that cross-cut cash flow signs.',
        ]}
        actions={[
          'Adjust the K slider to inspect silhouette stability and isolate high-leverage, low-profitability outlier clusters.',
        ]}
        defaultExpanded={false}
      />

      {loading && !clData ? (
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-12 flex flex-col items-center justify-center gap-3">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <span className="text-xs font-mono text-slate-400">Optimizing K-Means clusters &amp; computing silhouette diagnostics...</span>
        </div>
      ) : error ? (
        <div className="bg-rose-950/20 border border-rose-500/30 rounded-xl p-4 text-xs text-rose-300">{error}</div>
      ) : clData ? (
        <>
          {/* K Slider + Silhouette Chart */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
            <div className="lg:col-span-4 space-y-4">
              <div className="grid grid-cols-2 gap-3">
                <div className="bg-slate-950 border border-white/10 rounded-xl p-3">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Optimal K (Auto)</div>
                  <div className="text-2xl font-black text-emerald-400 font-mono mt-0.5">{clData.auto_k}</div>
                </div>
                <div className="bg-slate-950 border border-white/10 rounded-xl p-3">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Silhouette Score</div>
                  <div className="text-2xl font-black text-cyan-400 font-mono mt-0.5">{clData.silhouette}</div>
                </div>
              </div>

              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-300 font-semibold">Number of Clusters (K)</span>
                  <span className="font-mono text-cyan-400 font-bold">K = {clData.k}</span>
                </div>
                <input
                  type="range"
                  min={3}
                  max={12}
                  step={1}
                  value={clData.k}
                  onChange={(e) => setK(Number(e.target.value))}
                  className="w-full accent-cyan-400"
                />
              </div>
            </div>

            <div className="lg:col-span-8 h-[260px]">
              <PlotlyChart
                data={[
                  {
                    x: (clData.scores || []).map((s: any) => s.k),
                    y: (clData.scores || []).map((s: any) => s.silhouette),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Silhouette',
                    line: { color: '#06B6D4', width: 2.5 },
                  },
                ]}
                layout={{
                  title: { text: 'Silhouette Score by K', font: { size: 13, color: '#f8fafc' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  xaxis: { title: 'K', gridcolor: 'rgba(148,163,184,0.12)' },
                  yaxis: { title: 'Silhouette Score', gridcolor: 'rgba(148,163,184,0.12)' },
                  shapes: [
                    {
                      type: 'line',
                      x0: clData.k,
                      x1: clData.k,
                      y0: 0,
                      y1: Math.max(...(clData.scores || []).map((s: any) => s.silhouette), 0.3),
                      line: { color: '#F59E0B', dash: 'dash', width: 2 },
                    },
                  ],
                  margin: { t: 40, r: 16, b: 36, l: 48 },
                  height: 250,
                }}
              />
            </div>
          </div>

          {/* Cluster Profiles Table & Size Bar Chart */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            <div className="lg:col-span-6 bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold text-white">Cluster Profiles</h3>
                <button
                  onClick={handleDownloadSummary}
                  className="px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs text-slate-200 flex items-center gap-1 cursor-pointer"
                >
                  <Download className="w-3.5 h-3.5" /> CSV
                </button>
              </div>
              <div className="overflow-x-auto rounded-xl border border-white/10">
                <table className="w-full text-xs">
                  <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                    <tr>
                      <th className="px-3 py-2 text-left">Cluster</th>
                      <th className="px-3 py-2 text-right">Firms</th>
                      <th className="px-3 py-2 text-right">Avg Lev (%)</th>
                      <th className="px-3 py-2 text-right">Avg Prof (%)</th>
                      <th className="px-3 py-2 text-right">Avg Tang (%)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/5 font-mono">
                    {(clData.summary || []).map((r: any) => (
                      <tr key={r.cluster_label} className="hover:bg-white/5">
                        <td className="px-3 py-2 font-sans font-semibold text-white">{r.cluster_label}</td>
                        <td className="px-3 py-2 text-right text-cyan-300">{r.n_firms}</td>
                        <td className="px-3 py-2 text-right text-amber-300">{r.avg_leverage.toFixed(1)}%</td>
                        <td className="px-3 py-2 text-right text-emerald-300">{r.avg_profitability.toFixed(1)}%</td>
                        <td className="px-3 py-2 text-right text-slate-300">{r.avg_tangibility.toFixed(1)}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="lg:col-span-6 bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[330px]">
              <PlotlyChart
                data={[
                  {
                    x: (clData.summary || []).map((r: any) => r.cluster_label),
                    y: (clData.summary || []).map((r: any) => r.n_firms),
                    type: 'bar',
                    marker: {
                      color: (clData.summary || []).map((r: any) => r.avg_leverage),
                      colorscale: [
                        [0, '#06B6D4'],
                        [1, '#F59E0B'],
                      ],
                      showscale: true,
                      colorbar: { title: 'Avg Lev', thickness: 12 },
                    },
                  },
                ]}
                layout={{
                  title: { text: 'Cluster Sizes (Colored by Avg Leverage)', font: { size: 13, color: '#f8fafc' } },
                  paper_bgcolor: 'transparent',
                  plot_bgcolor: 'transparent',
                  font: { color: '#94a3b8', size: 10 },
                  margin: { t: 44, r: 24, b: 56, l: 44 },
                  yaxis: { title: 'Firms', gridcolor: 'rgba(148,163,184,0.12)' },
                  height: 300,
                }}
              />
            </div>
          </div>

          {/* Cluster Scatter Plot */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg h-[420px]">
            <PlotlyChart
              data={scatterTraces}
              layout={{
                title: { text: 'Cluster Visualization: Avg Leverage vs Avg Profitability', font: { size: 13, color: '#f8fafc' } },
                paper_bgcolor: 'transparent',
                plot_bgcolor: 'transparent',
                font: { color: '#94a3b8', size: 10 },
                xaxis: { title: 'Avg Profitability', gridcolor: 'rgba(148,163,184,0.12)' },
                yaxis: { title: 'Avg Leverage (%)', gridcolor: 'rgba(148,163,184,0.12)' },
                margin: { t: 44, r: 16, b: 44, l: 52 },
                height: 390,
              }}
            />
          </div>

          {/* Comparison with Dickinson Life Stages */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 shadow-lg grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-4 space-y-3">
              <h3 className="text-sm font-bold text-white">Comparison with Dickinson Stages</h3>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Adjusted Rand Index (ARI)</div>
                <div className="text-3xl font-black text-cyan-400 font-mono mt-1">{clData.ari}</div>
              </div>
              <div className="p-3 rounded-xl bg-amber-950/20 border border-amber-500/25 text-xs text-amber-200">
                {clData.ari_verdict}
              </div>
            </div>

            <div className="lg:col-span-8 overflow-x-auto rounded-xl border border-white/10">
              <table className="w-full text-xs">
                <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                  <tr>
                    <th className="px-3 py-2 text-left">Cluster</th>
                    {(clData.crosstab?.columns || []).map((col: string) => (
                      <th key={col} className="px-3 py-2 text-right">{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono">
                  {(clData.crosstab?.rows || []).map((row: any) => (
                    <tr key={row.cluster} className="hover:bg-white/5">
                      <td className="px-3 py-2 font-sans font-semibold text-white">{row.cluster}</td>
                      {(clData.crosstab?.columns || []).map((col: string) => (
                        <td key={col} className="px-3 py-2 text-right text-slate-300">{row[col]}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <ResultsInterpretationPanel
            insights={clData.interpretation?.insights || []}
            actions={clData.interpretation?.actions || []}
            methodologyCitation="Unsupervised K-Means (Standardized DNA) vs Dickinson (2011) Cash Flow Vector"
          />
        </>
      ) : null}
    </div>
  );
};
