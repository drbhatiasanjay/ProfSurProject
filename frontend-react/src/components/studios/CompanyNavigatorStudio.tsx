import React, { useEffect, useState } from 'react';
import { ArrowUpRight, Compass, Loader2, Network } from 'lucide-react';
import { ShareholdingEvolutionChart } from '../charts/ShareholdingEvolutionChart';
import { AnnualCompanyCharts } from '../charts/AnnualCompanyCharts';
import { AnnualChartControls, ChartNotice } from '../shared/AnnualChartControls';
import { useAnnualWindow, useChartFilters } from '../shared/ChartFilterContext';
import { PlotlyChart } from '../shared/PlotlyChart';

interface CompanyNavigatorStudioProps {
  initialCompanyCode?: string | null;
  activePanel: string;
  yearMin: number;
  yearMax: number;
  theme: 'dark' | 'light';
  onOpenBoardDeck: (companyCode: string) => void;
  onOpenAnnualLedger: () => void;
}

interface CompanyOption {
  company_code: string;
  company_name: string;
  industry: string;
  current_stage: string;
}

export const CompanyNavigatorStudio: React.FC<CompanyNavigatorStudioProps> = ({
  initialCompanyCode,
  activePanel,
  yearMin,
  yearMax,
  theme,
  onOpenBoardDeck,
  onOpenAnnualLedger,
}) => {
  const { companyCode, setCompanyCode, setLedgerPoint } = useChartFilters();
  const firstYear = useAnnualWindow(yearMin, yearMax);
  const [companies, setCompanies] = useState<CompanyOption[]>([]);
  const [selectedCode, setSelectedCode] = useState<string>(initialCompanyCode || (companyCode === null ? '' : String(companyCode)));
  const [viewMode, setViewMode] = useState<'ego' | 'peer_cluster' | 'stage_map' | 'timeline'>('ego');
  const [year, setYear] = useState<number>(2024);
  const [stats, setStats] = useState<any>(null);
  const [graphData, setGraphData] = useState<any>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  useEffect(() => {
    fetch('/api/cmie/navigator/stats')
      .then((r) => r.json())
      .then((d) => setStats(d))
      .catch(() => {});

    fetch('/api/cmie/board-deck/companies')
      .then((r) => r.json())
      .then((d) => {
        const list: CompanyOption[] = d.companies || [];
        setCompanies(list);
        setSelectedCode((code) => list.some((item) => String(item.company_code) === String(code))
          ? code : (list[0] ? String(list[0].company_code) : ''));
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!selectedCode) return;
    const controller = new AbortController();
    setLoading(true);
    fetch('/api/cmie/navigator/graph', {
      method: 'POST',
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        company_code: selectedCode,
        view_mode: viewMode,
        year,
      }),
    })
      .then((r) => {
        if (!r.ok) throw new Error(`HTTP ${r.status}`);
        return r.json();
      })
      .then((d) => {
        if (controller.signal.aborted) return;
        setGraphData(d);
        setSelectedNodeId(d.default_node_id || null);
      })
      .catch(() => {
        if (!controller.signal.aborted) setGraphData(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [selectedCode, viewMode, year]);

  const nodes: any[] = graphData?.nodes || [];
  const edges: any[] = graphData?.edges || [];
  const selectedNode = nodes.find((n) => n.id === selectedNodeId) || nodes[0] || null;

  // Map spring_layout (-1..1) into SVG (80..720 x 60..440)
  const toSvg = (x: number, y: number) => ({
    cx: 400 + x * 300,
    cy: 250 - y * 180,
  });

  const nodeMap = new Map(nodes.map((n) => [n.id, n]));

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl space-y-4">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
              Studio 18 &middot; Knowledge Graph &amp; Peer Topology
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
              <Compass className="w-6 h-6 text-cyan-400" />
              Company Navigator
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              Interactive native knowledge graph linking enterprises, Dickinson life stages, sector peers, and macro event shocks.
            </p>
          </div>

          {stats && (
            <div className="flex gap-3 font-mono text-xs">
              <div className="bg-slate-900/90 border border-white/10 rounded-xl px-3 py-2">
                <div className="text-[10px] text-slate-400 uppercase">Nodes</div>
                <div className="text-cyan-300 font-bold">{stats.total_nodes ?? stats.nodes ?? '—'}</div>
              </div>
              <div className="bg-slate-900/90 border border-white/10 rounded-xl px-3 py-2">
                <div className="text-[10px] text-slate-400 uppercase">Edges</div>
                <div className="text-indigo-300 font-bold">{stats.total_edges ?? stats.edges ?? '—'}</div>
              </div>
            </div>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 pt-3 border-t border-white/10">
          <div>
            <label htmlFor="navigator-company" className="text-[10px] font-bold text-slate-400 uppercase block mb-1">Company</label>
            <select
              id="navigator-company"
              value={selectedCode}
              onChange={(e) => {
                setSelectedCode(e.target.value);
                setCompanyCode(Number(e.target.value));
                setLedgerPoint(null);
              }}
              className="w-full bg-slate-950 border border-white/10 rounded-xl px-3 py-2 text-xs text-white"
            >
              {companies.map((c) => (
                <option key={c.company_code} value={c.company_code}>
                  {c.company_name} ({c.company_code})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-[10px] font-bold text-slate-400 uppercase block mb-1">View Mode</label>
            <div className="grid grid-cols-4 gap-1.5">
              {[
                { id: 'ego', label: 'Ego Graph' },
                { id: 'peer_cluster', label: 'Peers' },
                { id: 'stage_map', label: 'Stage Map' },
                { id: 'timeline', label: 'Timeline' },
              ].map((m) => (
                <button
                  key={m.id}
                  onClick={() => setViewMode(m.id as any)}
                  className={`py-2 px-2 rounded-lg text-[11px] font-bold border cursor-pointer ${
                    viewMode === m.id
                      ? 'bg-cyan-500/15 border-cyan-500/50 text-cyan-300'
                      : 'bg-slate-950 border-white/10 text-slate-400 hover:text-white'
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="text-[10px] font-bold text-slate-400 uppercase block mb-1">
              Snapshot Horizon: <span className="text-cyan-300 font-mono">{year}</span>
            </label>
            <input
              type="range"
              min={2005}
              max={2025}
              value={year}
              onChange={(e) => setYear(Number(e.target.value))}
              className="w-full accent-cyan-500 mt-2"
            />
          </div>
        </div>
      </div>

      <nav aria-label="Company chart sections" className="sticky top-16 z-20 flex gap-2 overflow-x-auto rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100">
        {['Price', 'Financials', 'Multiples', 'Life-Cycle', 'Shareholding', 'Working Capital'].map((section) => (
          <a className="whitespace-nowrap rounded px-2 py-1 hover:bg-slate-800" key={section} href={`#navigator-${section.toLowerCase().replace(' ', '-')}`}>{section}</a>
        ))}
      </nav>
      <AnnualChartControls panel={activePanel} />
      <div id="navigator-financials" className="scroll-mt-32">
        <AnnualCompanyCharts
          panel={activePanel}
          companyCode={selectedCode ? Number(selectedCode) : null}
          yearMin={yearMin}
          yearMax={yearMax}
          theme={theme}
          onLedgerPoint={(point) => {
            setCompanyCode(point.companyCode);
            setLedgerPoint(point);
            onOpenAnnualLedger();
          }}
        />
      </div>
      <div id="navigator-price" className="scroll-mt-32">
        <ChartNotice title="Company price, volume and moving averages" detail="Security-level OHLCV and corporate actions by listing and trade date are needed. The verified T623 extract contains index closes." />
      </div>
      <div id="navigator-multiples" className="scroll-mt-32">
        <ChartNotice title="Valuation multiples" detail="Company-level price and valuation history with comparable earnings, book, EBITDA and sales denominators is unavailable." />
      </div>
      {selectedCode && <div id="navigator-shareholding" className="scroll-mt-32">
        <ShareholdingEvolutionChart
          companyCode={selectedCode}
          companyName={companies.find((company) => String(company.company_code) === String(selectedCode))?.company_name}
          panel={activePanel}
          yearMin={firstYear}
          yearMax={yearMax}
          theme={theme}
        />
      </div>}
      <div id="navigator-working-capital" className="scroll-mt-32">
        <ChartNotice title="Working capital and cash conversion" detail="Comparable receivables, inventory, payables, sales and cost of goods sold are required." />
      </div>

      {/* Main Content */}
      <div id="navigator-life-cycle" className="scroll-mt-32">
      {loading ? (
        <div className="p-12 text-center text-xs text-slate-400 flex items-center justify-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin text-cyan-400" /> Building knowledge graph view...
        </div>
      ) : viewMode === 'timeline' && graphData?.fig ? (
        <div className="space-y-6">
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-4">
            <PlotlyChart data={graphData.fig.data} layout={graphData.fig.layout} style={{ height: 400 }} />
          </div>

          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-bold text-white">Dickinson Life-Stage Transitions</h3>
              <button
                onClick={() => onOpenBoardDeck(selectedCode)}
                className="px-3 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center gap-1 cursor-pointer"
              >
                View Full Analysis <ArrowUpRight className="w-3.5 h-3.5" />
              </button>
            </div>
            {graphData.transitions && graphData.transitions.length > 0 ? (
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-white/10 text-slate-400 text-[10px] uppercase">
                    <th className="py-2 pr-4">Year</th>
                    <th className="py-2 px-3">From Stage</th>
                    <th className="py-2 px-3">To Stage</th>
                    <th className="py-2 px-3">Leverage</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5 font-mono">
                  {graphData.transitions.map((t: any, i: number) => (
                    <tr key={i}>
                      <td className="py-2 pr-4 text-cyan-300">{t.year}</td>
                      <td className="py-2 px-3 font-sans text-slate-300">{t.from_stage}</td>
                      <td className="py-2 px-3 font-sans text-emerald-300 font-semibold">{t.to_stage}</td>
                      <td className="py-2 px-3 text-slate-300">
                        {t.leverage !== null ? `${(t.leverage * 100).toFixed(1)}%` : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="text-xs text-slate-400">No stage transitions detected in this horizon.</p>
            )}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Native Interactive SVG Graph */}
          <div className="lg:col-span-2 bg-[#0d1527] border border-white/10 rounded-2xl p-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-xs font-bold text-slate-300 flex items-center gap-1.5">
                <Network className="w-4 h-4 text-cyan-400" />
                Interactive Topology ({nodes.length} nodes, {edges.length} edges) — Click any node to inspect
              </span>
            </div>
            <svg viewBox="0 0 800 500" className="w-full h-[460px] bg-slate-950/60 rounded-xl border border-white/5">
              {edges.map((e, idx) => {
                const s = nodeMap.get(e.source);
                const t = nodeMap.get(e.target);
                if (!s || !t) return null;
                const p1 = toSvg(s.x, s.y);
                const p2 = toSvg(t.x, t.y);
                return (
                  <line
                    key={idx}
                    x1={p1.cx}
                    y1={p1.cy}
                    x2={p2.cx}
                    y2={p2.cy}
                    stroke="rgba(148, 163, 184, 0.25)"
                    strokeWidth={1.2}
                  />
                );
              })}
              {nodes.map((n) => {
                const { cx, cy } = toSvg(n.x, n.y);
                const isSelected = selectedNode?.id === n.id;
                const radius = Math.max(8, Math.min(20, (n.size || 14) * 0.7));
                return (
                  <g
                    key={n.id}
                    onClick={() => setSelectedNodeId(n.id)}
                    className="cursor-pointer"
                  >
                    <circle
                      cx={cx}
                      cy={cy}
                      r={isSelected ? radius + 4 : radius}
                      fill={n.color || '#38BDF8'}
                      stroke={isSelected ? '#FFFFFF' : '#0F172A'}
                      strokeWidth={isSelected ? 2.5 : 1.5}
                      opacity={0.92}
                    />
                    <text
                      x={cx}
                      y={cy + radius + 12}
                      textAnchor="middle"
                      fill="#CBD5E1"
                      fontSize="10"
                      fontFamily="sans-serif"
                    >
                      {String(n.label).slice(0, 18)}
                    </text>
                  </g>
                );
              })}
            </svg>
          </div>

          {/* Right-hand Node Detail Panel */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 flex flex-col justify-between space-y-4">
            {selectedNode ? (
              <div className="space-y-3">
                <div>
                  <span className="text-[10px] font-bold text-cyan-400 uppercase font-mono">
                    {selectedNode.node_type} Node
                  </span>
                  <h3 className="text-lg font-black text-white mt-0.5">{selectedNode.label}</h3>
                </div>
                <div className="bg-slate-900/70 border border-white/10 rounded-xl p-3 space-y-1.5 text-xs">
                  {Object.entries(selectedNode.detail || {}).map(([k, v]) => (
                    <div key={k} className="flex justify-between gap-2">
                      <span className="text-slate-400 capitalize">{k.replace(/_/g, ' ')}</span>
                      <span className="text-slate-100 font-mono text-right truncate max-w-[180px]">
                        {v !== null && v !== undefined ? String(v) : '—'}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">Select a node in the graph to inspect details.</p>
            )}

            <button
              onClick={() => onOpenBoardDeck(selectedCode)}
              className="w-full py-2.5 px-4 rounded-xl bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer"
            >
              View Full Analysis in Board Deck <ArrowUpRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      )}
      </div>
    </div>
  );
};
