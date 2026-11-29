import React, { useEffect, useState } from 'react';
import { ArrowUpRight, BookOpen, Database, Globe2, Landmark, Layers } from 'lucide-react';

interface PlatformOverviewProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
  lifeStageFilter: string;
  onNavigateStudio: (studioId: string) => void;
}

interface OverviewContext {
  n_obs: number;
  n_firms: number;
  year_min: number;
  year_max: number;
  active_vintage: string;
}

export const PlatformOverview: React.FC<PlatformOverviewProps> = ({
  activePanel,
  yearMin,
  yearMax,
  lifeStageFilter,
  onNavigateStudio,
}) => {
  const [ctx, setCtx] = useState<OverviewContext>({
    n_obs: 9031,
    n_firms: 400,
    year_min: yearMin,
    year_max: yearMax,
    active_vintage: activePanel.toUpperCase(),
  });

  useEffect(() => {
    const params = new URLSearchParams({
      panel: activePanel,
      year_min: String(yearMin),
      year_max: String(yearMax),
      life_stage: lifeStageFilter,
    });
    fetch(`/api/cmie/overview/context?${params.toString()}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (data && typeof data.n_obs === 'number') {
          setCtx(data);
        }
      })
      .catch(() => {});
  }, [activePanel, yearMin, yearMax, lifeStageFilter]);

  return (
    <div className="space-y-6">
      {/* Academic Masthead */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div>
            <span className="text-[11px] font-bold text-indigo-400 uppercase tracking-widest font-mono">
              Doctoral Research Foundation &middot; University of Delhi
            </span>
            <h2 className="text-2xl font-black text-white tracking-tight mt-1">
              Capital Structure Across Corporate Life Stages
            </h2>
            <p className="text-xs text-slate-400 mt-1.5 max-w-2xl leading-relaxed">
              An empirical econometrics and capital allocation platform linking firm life-cycle dynamics with debt structure theory, developed from the doctoral thesis of Prof. Surendra Kumar.
            </p>
          </div>
          <div className="shrink-0 bg-slate-900/90 border border-white/10 rounded-xl px-4 py-3 text-right font-mono">
            <div className="text-xs font-bold text-cyan-300">
              N = {ctx.n_obs.toLocaleString()} Firm-Years
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              {ctx.n_firms.toLocaleString()} Enterprises &middot; {ctx.year_min}&ndash;{ctx.year_max}
            </div>
          </div>
        </div>
      </div>

      {/* Active Panel Architecture & Context (4 KPIs) */}
      <div>
        <h3 className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-3 flex items-center gap-2">
          <Database className="w-3.5 h-3.5 text-cyan-400" />
          Active Panel Architecture &amp; Context
        </h3>
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Sample Size</div>
            <div className="text-2xl font-black text-white mt-1 font-mono">{ctx.n_obs.toLocaleString()}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">Filtered Firm-Years</div>
          </div>
          <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Covered Companies</div>
            <div className="text-2xl font-black text-cyan-300 mt-1 font-mono">{ctx.n_firms.toLocaleString()}</div>
            <div className="text-[11px] text-slate-500 mt-0.5">Unique Enterprises</div>
          </div>
          <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Panel Horizon</div>
            <div className="text-2xl font-black text-indigo-300 mt-1 font-mono">
              {ctx.year_min}&ndash;{ctx.year_max}
            </div>
            <div className="text-[11px] text-slate-500 mt-0.5">Fiscal Year Window</div>
          </div>
          <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
            <div className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Active Vintage</div>
            <div className="text-lg font-black text-emerald-300 mt-1.5 font-mono truncate" title={ctx.active_vintage}>
              {ctx.active_vintage}
            </div>
            <div className="text-[11px] text-slate-500 mt-0.5">CMIE ProwessIQ Snapshot</div>
          </div>
        </div>
      </div>

      {/* 3 Empirical Paradigm Bento Cards */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-indigo-400 uppercase mb-2">
              <Globe2 className="w-4 h-4" />
              Paradigm 1
            </div>
            <h4 className="text-base font-bold text-white mb-2">Global &amp; Western Paradigms</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Grounds leverage choices in Trade-Off Theory (Modigliani &amp; Miller 1958/1963), Pecking Order hierarchy (Myers 1984), Agency Costs (Jensen &amp; Meckling 1976), and Dickinson (2011) organic cash-flow life-stage vectors.
            </p>
          </div>
          <button
            onClick={() => onNavigateStudio('life_stage_dynamics')}
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-300 hover:text-indigo-200 cursor-pointer"
          >
            Open Life-Stage Dynamics <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-cyan-400 uppercase mb-2">
              <Layers className="w-4 h-4" />
              Paradigm 2
            </div>
            <h4 className="text-base font-bold text-white mb-2">The Asian Corporate Matrix</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Captures emerging-market institutional realities: concentrated promoter ownership, bank-dominated debt intermediation, business-group internal capital markets, and collateral sensitivity across growth stages.
            </p>
          </div>
          <button
            onClick={() => onNavigateStudio('interaction_effects')}
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 hover:text-cyan-200 cursor-pointer"
          >
            Open Interaction Effects <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>

        <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-bold text-amber-400 uppercase mb-2">
              <Landmark className="w-4 h-4" />
              Paradigm 3
            </div>
            <h4 className="text-base font-bold text-white mb-2">Indian Ecosystem &amp; IBC</h4>
            <p className="text-xs text-slate-400 leading-relaxed">
              Evaluates Indian manufacturing &amp; non-financial enterprises across macro regimes: Global Financial Crisis (2008&ndash;09), Insolvency &amp; Bankruptcy Code (IBC 2016+) creditor empowerment, and COVID-19 liquidity shocks.
            </p>
          </div>
          <button
            onClick={() => onNavigateStudio('econometrics')}
            className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-amber-300 hover:text-amber-200 cursor-pointer"
          >
            Open Econometrics Lab <ArrowUpRight className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Quick Reference Footer */}
      <div className="bg-slate-900/50 border border-white/5 rounded-xl px-4 py-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-400">
        <span className="flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-cyan-400" />
          <span>Dickinson (2011) Cash-Flow Vectors: Startup (-,-,+), Growth (+,-,+), Maturity (+,-,-), Shake-Out (+/+,+/+,-/-/-), Decline (-,+,-/+).</span>
        </span>
        <button
          onClick={() => onNavigateStudio('board_deck')}
          className="text-cyan-300 hover:text-cyan-200 font-semibold cursor-pointer"
        >
          Generate Board Deck &rarr;
        </button>
      </div>
    </div>
  );
};
