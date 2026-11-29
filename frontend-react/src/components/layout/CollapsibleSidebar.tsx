import React, { useState } from 'react';
import {
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  SlidersHorizontal,
  LayoutDashboard,
  BarChart3,
  GitFork,
  TrendingDown,
  Terminal,
  Cpu,
  Bot,
  FileSpreadsheet,
  Settings,
  Database,
  Building,
  ShieldCheck,
  Search,
} from 'lucide-react';

export type StudioCategory =
  | 'standalone_top'
  | 'core'
  | 'dynamics'
  | 'econometrics'
  | 'capital'
  | 'ml'
  | 'executive'
  | 'standalone_bottom';

export interface StudioNavItem {
  id: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  category: StudioCategory;
}

export const STUDIOS: StudioNavItem[] = [
  { id: 'overview', label: 'Platform Overview', icon: Building, category: 'standalone_top' },

  { id: 'dashboard', label: 'Executive Health Dashboard', icon: LayoutDashboard, category: 'core' },
  { id: 'data_explorer', label: 'Enterprise Data Explorer', icon: Database, category: 'core' },
  { id: 'benchmarks', label: 'Sector Peer Benchmarks', icon: BarChart3, category: 'core' },

  { id: 'life_stage_dynamics', label: 'Life-Stage Dynamics (Dickinson)', icon: GitFork, category: 'dynamics' },
  { id: 'transitions', label: 'Stage Transitions (Markov)', icon: TrendingDown, category: 'dynamics' },

  { id: 'econometrics', label: 'Econometrics Lab (XTREG / Panel)', icon: SlidersHorizontal, category: 'econometrics' },
  { id: 'advanced_econ', label: 'Advanced Econometrics (2SLS/GMM)', icon: SlidersHorizontal, category: 'econometrics' },
  { id: 'workbench', label: 'Econometrics Workbench', icon: SlidersHorizontal, category: 'econometrics' },
  { id: 'interaction_effects', label: 'Interaction Effects & Moderation', icon: SlidersHorizontal, category: 'econometrics' },
  { id: 'stata_studio', label: 'Stata Command Studio', icon: Terminal, category: 'econometrics' },

  { id: 'company_financing', label: 'Company Financing Profile', icon: Building, category: 'capital' },
  { id: 'covenant_headroom', label: 'Covenant Headroom Defense', icon: ShieldCheck, category: 'capital' },
  { id: 'scenarios', label: 'Scenario & Rate Shock Studio', icon: TrendingDown, category: 'capital' },

  { id: 'ml_models', label: 'ML Forecasters & SHAP', icon: Cpu, category: 'ml' },
  { id: 'forecasting', label: 'Leverage Forecaster', icon: BarChart3, category: 'ml' },
  { id: 'clustering', label: 'Enterprise Clusters', icon: GitFork, category: 'ml' },

  { id: 'board_deck', label: 'Board Deck Studio (PPTX/PDF)', icon: FileSpreadsheet, category: 'executive' },
  { id: 'company_navigator', label: 'Company Navigator', icon: Building, category: 'executive' },

  { id: 'ai_assistant', label: 'Executive AI Assistant', icon: Bot, category: 'standalone_bottom' },
  { id: 'workspace_admin_hub', label: 'Workspace & Admin Hub', icon: Settings, category: 'standalone_bottom' },
];

const COLLAPSIBLE_SECTIONS: { id: StudioCategory; title: string }[] = [
  { id: 'core', title: 'Core Analytics' },
  { id: 'dynamics', title: 'Life-Cycle Dynamics' },
  { id: 'econometrics', title: 'Econometrics & Stata' },
  { id: 'capital', title: 'Capital & Risk' },
  { id: 'ml', title: 'ML & Forecasting' },
  { id: 'executive', title: 'Executive Reporting' },
];

interface CollapsibleSidebarProps {
  activeStudio: string;
  onSelectStudio: (id: string) => void;
  activePanel: string;
  onChangePanel: (panel: string) => void;
  yearMin?: number;
  yearMax?: number;
  onChangeYearMax?: (val: number) => void;
  onSwitchWorkspace: () => void;
  lifeStageFilter?: string;
  onChangeLifeStageFilter?: (val: string) => void;
  eventPeriods?: { gfc: boolean; ibc: boolean; covid: boolean };
  onChangeEventPeriods?: (val: { gfc: boolean; ibc: boolean; covid: boolean }) => void;
  citationsOn?: boolean;
  onChangeCitationsOn?: (val: boolean) => void;
  theme?: 'dark' | 'light';
}

export const CollapsibleSidebar: React.FC<CollapsibleSidebarProps> = ({
  activeStudio,
  onSelectStudio,
  activePanel,
  onChangePanel,
  yearMin = 2001,
  yearMax = 2025,
  onChangeYearMax,
  onSwitchWorkspace,
  lifeStageFilter = 'All',
  onChangeLifeStageFilter,
  eventPeriods = { gfc: false, ibc: false, covid: false },
  onChangeEventPeriods,
  citationsOn = true,
  onChangeCitationsOn,
  theme = 'dark',
}) => {
  const [localYearMax, setLocalYearMax] = useState(yearMax);
  const [searchFilter, setSearchFilter] = useState('');
  const [openSections, setOpenSections] = useState<Record<string, boolean>>(() => {
    try {
      const saved = localStorage.getItem('profsur_sidebar_open_groups');
      if (saved) return JSON.parse(saved);
    } catch {
      // ignore storage errors
    }
    return { core: true, executive: true };
  });

  const toggleSection = (secId: string) => {
    setOpenSections((prev) => {
      const next = { ...prev, [secId]: !prev[secId] };
      try {
        localStorage.setItem('profsur_sidebar_open_groups', JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const currentYearMax = onChangeYearMax ? yearMax : localYearMax;
  const handleYearChange = (val: number) => {
    if (onChangeYearMax) {
      onChangeYearMax(val);
    } else {
      setLocalYearMax(val);
    }
  };

  const query = searchFilter.trim().toLowerCase();
  const filteredStudios = STUDIOS.filter((s) =>
    s.label.toLowerCase().includes(query)
  );
  const topStandalone = filteredStudios.filter((s) => s.category === 'standalone_top');
  const bottomStandalone = filteredStudios.filter((s) => s.category === 'standalone_bottom');

  const renderStudioButton = (item: StudioNavItem) => {
    const Icon = item.icon;
    const isActive = activeStudio === item.id;
    return (
      <button
        key={item.id}
        onClick={() => onSelectStudio(item.id)}
        className={`w-full text-left px-2.5 py-1.5 rounded-md text-xs font-medium transition-all flex items-center gap-2 cursor-pointer ${
          isActive
            ? 'bg-cyan-500/18 text-cyan-300 border border-cyan-500/35 font-semibold'
            : 'text-slate-400 hover:text-slate-200 hover:bg-white/5'
        }`}
      >
        <Icon className={`w-3.5 h-3.5 shrink-0 ${isActive ? 'text-cyan-400' : 'text-slate-500'}`} />
        <span className="truncate">{item.label}</span>
      </button>
    );
  };

  return (
    <aside className="w-72 bg-[#090d16] border-r border-white/10 p-4 flex flex-col gap-4 overflow-y-auto select-none">
      {/* Analytical Studios Navigation Tree */}
      <div className="space-y-2.5 flex flex-col">
        <div className="flex items-center justify-between">
          <h4 className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Analytical Studios</h4>
          <span className="text-[10px] text-slate-500 font-mono">{STUDIOS.length} views</span>
        </div>

        {/* Quick Studio Filter Input */}
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={searchFilter}
            onChange={(e) => setSearchFilter(e.target.value)}
            placeholder="Search studio..."
            className="w-full bg-slate-950 border border-slate-800 rounded-md pl-8 pr-2.5 py-1 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-cyan-400"
          />
        </div>

        {/* Standalone Top: Platform Overview (outside Core) */}
        {topStandalone.length > 0 && (
          <div className="space-y-0.5">{topStandalone.map(renderStudioButton)}</div>
        )}

        {/* 6 Collapsible Domain Sections */}
        <div className="space-y-1.5 pr-0.5">
          {COLLAPSIBLE_SECTIONS.map((sec) => {
            const items = filteredStudios.filter((s) => s.category === sec.id);
            if (items.length === 0) return null;
            const hasActive = items.some((i) => i.id === activeStudio);
            const isOpen = Boolean(query) || hasActive || Boolean(openSections[sec.id]);
            return (
              <div key={sec.id} className="space-y-1">
                <button
                  onClick={() => toggleSection(sec.id)}
                  className="w-full flex items-center justify-between px-1.5 py-1 text-[10px] font-bold uppercase tracking-wider text-slate-400 hover:text-slate-200 cursor-pointer"
                >
                  <span className="flex items-center gap-1.5">
                    <span>{sec.title}</span>
                    <span className="px-1.5 py-0.2 rounded bg-slate-800/80 text-slate-400 font-mono text-[9px]">
                      {items.length}
                    </span>
                  </span>
                  {isOpen ? (
                    <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
                  ) : (
                    <ChevronRight className="w-3.5 h-3.5 text-slate-500" />
                  )}
                </button>
                {isOpen && (
                  <div className="border-l border-slate-800/80 ml-2 pl-2 space-y-0.5">
                    {items.map(renderStudioButton)}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Standalone Bottom: AI Assistant & Workspace & Admin Hub */}
        {bottomStandalone.length > 0 && (
          <div className="space-y-0.5 pt-2 border-t border-slate-800/80">
            {bottomStandalone.map(renderStudioButton)}
          </div>
        )}
      </div>

      {/* Workspace Mode Card */}
      <div className="pt-2 border-t border-slate-800">
        <h4 className="text-[10px] font-bold text-slate-400 uppercase tracking-wider mb-2">Workspace Mode</h4>
        <div className="p-2.5 bg-slate-900 border border-cyan-500/35 rounded-lg text-xs font-semibold text-cyan-300 flex items-center justify-between shadow-sm">
          <span>Public Universe (8,600+ CMIE)</span>
          <CheckCircle2 className="w-4 h-4 text-cyan-400" />
        </div>
        <button
          onClick={onSwitchWorkspace}
          className="w-full mt-2 py-1.5 px-3 bg-white/5 hover:bg-white/10 border border-white/10 rounded-md text-[11px] font-semibold text-indigo-300 transition-all cursor-pointer flex items-center justify-center gap-1.5"
        >
          <span>⊞ Switch Workspace Gateway</span>
        </button>
      </div>

      {/* Global Filters Section */}
      <div className="space-y-3 pt-2 border-t border-slate-800">
        <h4 className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">Global Filters</h4>

        {/* Dataset Selectbox */}
        <div>
          <label className="block text-[11px] font-semibold text-slate-300 mb-1">Dataset Panel</label>
          <div className="relative">
            <select
              value={activePanel}
              onChange={(e) => onChangePanel(e.target.value)}
              className="w-full bg-slate-950 border border-slate-700/80 rounded-md px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-400 appearance-none font-sans"
            >
              <option value="bf2001-25_Sept26">bf2001-25_Sept26</option>
              <option value="(2001-25)_April26">(2001-25)_April26</option>
              <option value="Latest (2001–present)">Latest (2001–present)</option>
              <option value="Thesis (2001–2024)">Thesis (2001–2024)</option>
              <option value="cmie_2025">CMIE 2025</option>
              <option value="US S&P Sample">US S&P Sample</option>
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-slate-500 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
        </div>

        {/* Year Range Filter */}
        <div>
          <div className="flex justify-between items-center text-[11px] font-semibold text-slate-300 mb-1">
            <span>Fiscal Year Window</span>
            <span className="font-mono text-cyan-400 font-bold">{yearMin} – {currentYearMax}</span>
          </div>
          <div className="flex gap-2 items-center">
            <input
              type="range"
              min="2001"
              max={activePanel === "US S&P Sample" ? 2026 : 2025}
              value={currentYearMax}
              onChange={(e) => handleYearChange(Number(e.target.value))}
              className="w-full accent-cyan-400 cursor-pointer"
            />
          </div>
        </div>

        {/* Life Stages Filter */}
        <div>
          <label className="block text-[11px] font-semibold text-slate-300 mb-1">Life Stages</label>
          <select
            value={lifeStageFilter}
            onChange={(e) => onChangeLifeStageFilter?.(e.target.value)}
            className="w-full bg-slate-950 border border-slate-700/80 rounded-md px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-cyan-400"
          >
            <option value="All">All stages</option>
            <option value="Startup">Startup (-, -, +)</option>
            <option value="Growth">Growth (+, -, +)</option>
            <option value="Maturity">Maturity (+, -, -)</option>
            <option value="Shakeout1">Shakeout1 (-, -, -)</option>
            <option value="Shakeout2">Shakeout2 (+, +, +)</option>
            <option value="Shakeout3">Shakeout3 (+, +, -)</option>
            <option value="Decline">Decline (-, +, +)</option>
            <option value="Decay">Decay (-, +, -)</option>
          </select>
        </div>

        {/* Event Periods */}
        <div className="space-y-1">
          <div className="text-[11px] font-semibold text-slate-300">Event Periods</div>
          <div className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-slate-400">
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={eventPeriods.gfc}
                onChange={(e) => onChangeEventPeriods?.({ ...eventPeriods, gfc: e.target.checked })}
                className="accent-cyan-400"
              />
              <span>GFC (08-09)</span>
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={eventPeriods.ibc}
                onChange={(e) => onChangeEventPeriods?.({ ...eventPeriods, ibc: e.target.checked })}
                className="accent-cyan-400"
              />
              <span>IBC (2016+)</span>
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input
                type="checkbox"
                checked={eventPeriods.covid}
                onChange={(e) => onChangeEventPeriods?.({ ...eventPeriods, covid: e.target.checked })}
                className="accent-cyan-400"
              />
              <span>COVID (20-21)</span>
            </label>
          </div>
        </div>

        {/* AI Settings */}
        <label className="flex items-center gap-1.5 text-[11px] text-slate-300 cursor-pointer pt-0.5">
          <input
            type="checkbox"
            checked={citationsOn}
            onChange={(e) => onChangeCitationsOn?.(e.target.checked)}
            className="accent-cyan-400"
          />
          <span>Academic citations in AI</span>
        </label>
      </div>

      {/* Footer Telemetry */}
      <div className="pt-2 border-t border-slate-800 text-[10px] text-slate-500 space-y-0.5">
        <div className="font-mono">400 firms | 9,031 obs | {yearMin}–{currentYearMax}</div>
        <div>
          Theme: <span className="text-slate-300 font-semibold">{theme}</span> &middot;{' '}
          <button
            onClick={() => onSelectStudio('workspace_admin_hub')}
            className="text-cyan-400 hover:underline cursor-pointer"
          >
            change in Hub
          </button>
        </div>
      </div>
    </aside>
  );
};
