import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  BookOpen,
  CheckCircle2,
  Database,
  Download,
  ExternalLink,
  FileSpreadsheet,
  Layers,
  Loader2,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Terminal,
  Trash2,
  Upload,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';

interface WorkspaceAdminHubProps {
  activePanel: string;
  username?: string;
  userRole?: string;
  theme: 'dark' | 'light';
  onChangeTheme: (t: 'dark' | 'light') => void;
  citationsOn: boolean;
  onChangeCitationsOn: (v: boolean) => void;
  onSwitchWorkspaceGateway: () => void;
  onLaunchPromptInAI?: (prompt: string) => void;
}

const DICKINSON_RULES = [
  { stage: 'Startup', ncfo: '-', ncfi: '-', ncff: '+', desc: 'Negative operating cash, investing heavily, funded by external financing' },
  { stage: 'Growth', ncfo: '+', ncfi: '-', ncff: '+', desc: 'Generating cash from operations, heavy investment, supplemented by financing' },
  { stage: 'Maturity', ncfo: '+', ncfi: '-', ncff: '-', desc: 'Positive operations, still investing, repaying debt' },
  { stage: 'Shakeout1', ncfo: '-', ncfi: '-', ncff: '-', desc: 'All cash flows negative — distress' },
  { stage: 'Shakeout2', ncfo: '+', ncfi: '+', ncff: '+', desc: 'All positive — liquidating assets' },
  { stage: 'Shakeout3', ncfo: '+', ncfi: '+', ncff: '-', desc: 'Divesting and repaying debt' },
  { stage: 'Decline', ncfo: '-', ncfi: '+', ncff: '+', desc: 'Selling assets, raising new financing' },
  { stage: 'Decay', ncfo: '-', ncfi: '+', ncff: '-', desc: 'Selling assets, repaying obligations' },
];

export const WorkspaceAdminHub: React.FC<WorkspaceAdminHubProps> = ({
  activePanel,
  username = 'drbhatia',
  userRole = 'admin',
  theme,
  onChangeTheme,
  citationsOn,
  onChangeCitationsOn,
  onSwitchWorkspaceGateway,
  onLaunchPromptInAI,
}) => {
  const isAdmin = userRole.toLowerCase() === 'admin';
  const canIngest = isAdmin || userRole.toLowerCase() === 'researcher';

  const [activeTab, setActiveTab] = useState<'workspace' | 'bulk_upload' | 'preferences' | 'observability' | 'guide'>('workspace');

  // Tab 1: Overview & Research Slice
  const [overview, setOverview] = useState<any>(null);
  const [sliceLoading, setSliceLoading] = useState<boolean>(false);

  // Tab 2: Bulk Upload (3 sub-tabs)
  const [uploadSubTab, setUploadSubTab] = useState<'classify' | 'ingest' | 'cmie'>('classify');
  const [classifyRes, setClassifyRes] = useState<any>(null);
  const [classifyLoading, setClassifyLoading] = useState<boolean>(false);
  const [ingestRes, setIngestRes] = useState<any>(null);
  const [ingestLoading, setIngestLoading] = useState<boolean>(false);
  const [ingestName, setIngestName] = useState<string>('');
  const [datasets, setDatasets] = useState<any[]>([]);
  const [cmieKey, setCmieKey] = useState<string>('');
  const [cmieCode, setCmieCode] = useState<string>('100123');
  const [cmieMock, setCmieMock] = useState<boolean>(true);
  const [cmieRes, setCmieRes] = useState<any>(null);
  const [cmieLoading, setCmieLoading] = useState<boolean>(false);

  // Tab 3: Preferences saved notice
  const [prefSavedMsg, setPrefSavedMsg] = useState<string | null>(null);

  // Tab 4: Observability (4 sub-tabs)
  const [obsSubTab, setObsSubTab] = useState<'macro' | 'cohort' | 'waterfall' | 'ux'>('macro');
  const [obsData, setObsData] = useState<any>(null);
  const [obsLoading, setObsLoading] = useState<boolean>(false);
  const [obsUserFilter, setObsUserFilter] = useState<string>('All Users');
  const [obsSessionId, setObsSessionId] = useState<string>('');

  // Tab 5: AI Chat & Stata Operational Guide (5 sub-tabs + 2 CFO sub-tabs)
  const [guideData, setGuideData] = useState<any>(null);
  const [guideSubTab, setGuideSubTab] = useState<'chatbot' | 'stata' | 'cfo' | 'gallery' | 'library'>('chatbot');
  const [promptTier, setPromptTier] = useState<'all' | 'simple' | 'medium' | 'complex'>('all');
  const [cfoSubTab, setCfoSubTab] = useState<'macro' | 'operational'>('macro');
  const [librarySearch, setLibrarySearch] = useState<string>('');

  // Fetch Overview + Datasets
  useEffect(() => {
    fetch(`/api/cmie/admin/workspace-overview?panel=${encodeURIComponent(activePanel)}&role=${encodeURIComponent(userRole)}`)
      .then((r) => r.json())
      .then((j) => setOverview(j))
      .catch(() => {});

    fetch('/api/cmie/admin/datasets')
      .then((r) => r.json())
      .then((j) => setDatasets(j.datasets || []))
      .catch(() => {});
  }, [activePanel, userRole]);

  // Fetch Observability when Tab 4 opened
  useEffect(() => {
    if (activeTab !== 'observability' || !isAdmin) return;
    setObsLoading(true);
    const sParam = obsSessionId ? `&session_id=${encodeURIComponent(obsSessionId)}` : '';
    fetch(`/api/cmie/admin/observability?user_filter=${encodeURIComponent(obsUserFilter)}${sParam}`)
      .then((r) => r.json())
      .then((j) => {
        setObsData(j);
        if (!obsSessionId && j.active_session?.session_id) {
          setObsSessionId(j.active_session.session_id);
        }
        setObsLoading(false);
      })
      .catch(() => setObsLoading(false));
  }, [activeTab, obsUserFilter, obsSessionId, isAdmin]);

  // Fetch Guide Data when Tab 5 opened
  useEffect(() => {
    if (activeTab !== 'guide' || guideData) return;
    fetch('/api/cmie/admin/guide-data')
      .then((r) => r.json())
      .then((j) => setGuideData(j))
      .catch(() => {});
  }, [activeTab, guideData]);

  const handleResearchSliceAction = (action: 'reproduce' | 'challenge') => {
    setSliceLoading(true);
    fetch('/api/cmie/admin/research-slice', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ panel: activePanel, role: userRole, action }),
    })
      .then((r) => r.json())
      .then((j) => {
        setOverview(j);
        setSliceLoading(false);
      })
      .catch(() => setSliceLoading(false));
  };

  const handleDownloadSampleTemplate = () => {
    const csv = [
      'company_name,year,ncfo,ncfi,ncff,profitability,tangibility,leverage',
      'Acme Corp,2023,150.0,-80.0,-60.0,12.5,35.0,25.0',
      'Beta Ltd,2023,-50.0,-30.0,100.0,-3.2,22.0,55.0',
      'Gamma Inc,2023,200.0,-120.0,-40.0,18.0,45.0,15.0',
    ].join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'lifecycle_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleClassifyUpload = async (file: File) => {
    setClassifyLoading(true);
    const fd = new FormData();
    fd.append('file', file);
    try {
      const res = await fetch('/api/cmie/admin/classify-upload', { method: 'POST', body: fd });
      setClassifyRes(await res.json());
    } finally {
      setClassifyLoading(false);
    }
  };

  const handleIngestUpload = async (file: File) => {
    setIngestLoading(true);
    const fd = new FormData();
    fd.append('file', file);
    if (ingestName.trim()) fd.append('dataset_name', ingestName.trim());
    try {
      const res = await fetch('/api/cmie/admin/ingest-dataset', { method: 'POST', body: fd });
      const j = await res.json();
      setIngestRes(j);
      if (j.datasets) setDatasets(j.datasets);
    } finally {
      setIngestLoading(false);
    }
  };

  const handleRemoveDataset = async (name: string) => {
    const res = await fetch(`/api/cmie/admin/datasets/${encodeURIComponent(name)}`, { method: 'DELETE' });
    const j = await res.json();
    if (j.datasets) setDatasets(j.datasets);
  };

  const handleCmieSync = async () => {
    setCmieLoading(true);
    try {
      const res = await fetch('/api/cmie/admin/cmie-sync', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: cmieKey, company_code: cmieCode, use_mock: cmieMock }),
      });
      setCmieRes(await res.json());
    } finally {
      setCmieLoading(false);
    }
  };

  const handleSavePrefs = async (newTheme: 'dark' | 'light', newCit: boolean) => {
    onChangeTheme(newTheme);
    onChangeCitationsOn(newCit);
    await fetch('/api/cmie/admin/preferences', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, theme: newTheme, citations_on: newCit }),
    }).catch(() => {});
    setPrefSavedMsg('Preferences saved for session & persisted to user profile.');
    setTimeout(() => setPrefSavedMsg(null), 2500);
  };

  const combinedLibraryItems = useMemo(() => {
    if (!guideData) return [];
    const items: any[] = [];
    (guideData.ai_prompts || []).forEach((p: any) =>
      items.push({ category: `AI Assistant (${p.category})`, prompt: p.query, stata: p.stata_cmd, fn: p.real_trend })
    );
    (guideData.stata_commands || []).forEach((s: any) =>
      items.push({ category: 'Stata Studio CLI', prompt: s.cmd, stata: s.cmd, fn: s.desc })
    );
    (guideData.cfo_scenarios || []).forEach((c: any) =>
      items.push({ category: `CFO Scenario (${c.type})`, prompt: c.title, stata: 'Simulation Matrix', fn: c.recommendation })
    );
    if (!librarySearch.trim()) return items;
    const q = librarySearch.toLowerCase();
    return items.filter(
      (i) =>
        i.category.toLowerCase().includes(q) ||
        i.prompt.toLowerCase().includes(q) ||
        i.stata.toLowerCase().includes(q) ||
        i.fn.toLowerCase().includes(q)
    );
  }, [guideData, librarySearch]);

  const dbMeta = overview?.db_metadata;
  const rsSlice = overview?.research_slice;

  return (
    <div className="space-y-6">
      {/* ── Hub Header ── */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-6 shadow-xl">
        <span className="text-[11px] font-bold text-cyan-400 uppercase tracking-wider font-mono">
          Unified Control Center &middot; Workspace &amp; Admin Tools
        </span>
        <h2 className="text-2xl font-black text-white tracking-tight mt-0.5 flex items-center gap-2">
          <Settings className="w-6 h-6 text-cyan-400" />
          Workspace &amp; Admin Hub
        </h2>
        <p className="text-xs text-slate-400 mt-1">
          Centralized workspace switching, CSV/Excel/CMIE bulk ingestion, appearance &amp; thesis reference, behavioral observability, and the official AI/Stata operational manual.
        </p>
      </div>

      {/* ── 5-Way Top Tab Navigation ── */}
      <div className="flex bg-slate-950 p-1.5 rounded-2xl border border-white/10 overflow-x-auto gap-1">
        <button
          onClick={() => setActiveTab('workspace')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
            activeTab === 'workspace' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <Layers className="w-3.5 h-3.5" />
          <span>1. Workspaces &amp; Scope</span>
        </button>

        {canIngest && (
          <button
            onClick={() => setActiveTab('bulk_upload')}
            className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
              activeTab === 'bulk_upload' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Upload className="w-3.5 h-3.5" />
            <span>2. Bulk Upload &amp; CMIE</span>
          </button>
        )}

        <button
          onClick={() => setActiveTab('preferences')}
          className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
            activeTab === 'preferences' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <Settings className="w-3.5 h-3.5" />
          <span>3. Preferences &amp; Thesis</span>
        </button>

        {isAdmin && (
          <button
            onClick={() => setActiveTab('observability')}
            className={`flex-1 min-w-[170px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
              activeTab === 'observability' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
            }`}
          >
            <Activity className="w-3.5 h-3.5" />
            <span>4. Audit &amp; Observability</span>
          </button>
        )}

        <button
          onClick={() => setActiveTab('guide')}
          className={`flex-1 min-w-[180px] py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 cursor-pointer ${
            activeTab === 'guide' ? 'bg-cyan-500 text-slate-950 font-bold shadow' : 'text-slate-400 hover:text-white'
          }`}
        >
          <BookOpen className="w-3.5 h-3.5" />
          <span>5. AI &amp; Stata Guide</span>
        </button>
      </div>

      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {/* TAB 1: WORKSPACES & PANEL SCOPE                                         */}
      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'workspace' && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <div className="bg-[#0d1527] border border-cyan-500/35 rounded-2xl p-6 space-y-3">
              <div className="flex items-center justify-between">
                <span className="px-2.5 py-0.5 rounded bg-indigo-500/20 text-indigo-300 text-[10px] font-bold uppercase">
                  Option A &middot; Active Workspace
                </span>
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              </div>
              <h3 className="text-lg font-bold text-white">CMIE Public Universe (8,600+ Firms)</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Longitudinal panel analytics across Indian listed equities (2001–2025), Stata Studio, ML Forecasters, and AI Assistant.
              </p>
              <button
                onClick={onSwitchWorkspaceGateway}
                className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-semibold text-cyan-300 cursor-pointer"
              >
                Open Fullscreen Workspace Gateway
              </button>
            </div>

            <div className="bg-[#0d1527] border border-emerald-500/30 rounded-2xl p-6 space-y-3">
              <span className="px-2.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 text-[10px] font-bold uppercase">
                Option B &middot; Pre-IPO Cockpit
              </span>
              <h3 className="text-lg font-bold text-white">Pre-IPO Terminal &amp; FIBO Knowledge Graph</h3>
              <p className="text-xs text-slate-400 leading-relaxed">
                Standalone quantitative diligence and FIBO Knowledge Graph for prospective public offerings (HCCB, NTPC Green, Swiggy).
              </p>
              <a
                href="http://localhost:5174/"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-emerald-600/20 hover:bg-emerald-600/30 border border-emerald-500/35 text-xs font-bold text-emerald-300"
              >
                <span>Launch Pre-IPO Terminal (localhost:5174)</span>
                <ExternalLink className="w-3.5 h-3.5" />
              </a>
            </div>
          </div>

          {/* Database Info */}
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 space-y-4">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Database className="w-4 h-4 text-cyan-400" />
              Database Metadata ({overview?.panel_mode || activePanel})
            </h3>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Total Firms</div>
                <div className="text-2xl font-black text-cyan-400 font-mono mt-1">{dbMeta?.total_firms ?? '—'}</div>
              </div>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Observations</div>
                <div className="text-2xl font-black text-white font-mono mt-1">{dbMeta?.total_obs?.toLocaleString() ?? '—'}</div>
              </div>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Year Range</div>
                <div className="text-2xl font-black text-emerald-400 font-mono mt-1">
                  {dbMeta ? `${dbMeta.year_min}–${dbMeta.year_max}` : '—'}
                </div>
              </div>
              <div className="bg-slate-950 border border-white/10 rounded-xl p-4">
                <div className="text-[10px] text-slate-400 uppercase font-semibold">Industries</div>
                <div className="text-2xl font-black text-amber-400 font-mono mt-1">{dbMeta?.industries ?? '—'}</div>
              </div>
            </div>
          </div>

          {/* Research Evidence Controls */}
          {canIngest && rsSlice && (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 space-y-3">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-white flex items-center gap-2">
                    <ShieldCheck className="w-4 h-4 text-indigo-400" />
                    Research Evidence Controls
                  </h3>
                  <p className="text-xs text-slate-400">
                    Read-only audit context for reproducing or challenging a panel run.
                  </p>
                </div>
                <span className="px-3 py-1 rounded-full bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-xs font-mono font-bold">
                  Status: {rsSlice.release_status}
                </span>
              </div>

              <div className="flex flex-wrap items-center gap-3">
                <button
                  onClick={() => handleResearchSliceAction('reproduce')}
                  disabled={sliceLoading}
                  className="px-4 py-1.5 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold cursor-pointer"
                >
                  Reproduce Slice
                </button>
                <button
                  onClick={() => handleResearchSliceAction('challenge')}
                  disabled={sliceLoading}
                  className="px-4 py-1.5 rounded-lg bg-amber-600/20 hover:bg-amber-600/30 border border-amber-500/40 text-amber-300 text-xs font-bold cursor-pointer"
                >
                  Challenge Result
                </button>
                <span className="text-xs font-mono text-slate-400">
                  Workspace: {rsSlice.workspace_id} &middot; Run: {rsSlice.analysis_run_id} &middot; Action: {rsSlice.action}
                </span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {/* TAB 2: BULK UPLOAD & INGESTION (3 SUB-TABS)                             */}
      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'bulk_upload' && canIngest && (
        <div className="space-y-5">
          <div className="flex bg-slate-950 p-1 rounded-xl border border-white/10 max-w-2xl">
            <button
              onClick={() => setUploadSubTab('classify')}
              className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-bold cursor-pointer ${
                uploadSubTab === 'classify' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
              }`}
            >
              1. Life Stage Classification
            </button>
            <button
              onClick={() => setUploadSubTab('ingest')}
              className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-bold cursor-pointer ${
                uploadSubTab === 'ingest' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
              }`}
            >
              2. Ingest for Analysis
            </button>
            <button
              onClick={() => setUploadSubTab('cmie')}
              className={`flex-1 py-1.5 px-3 rounded-lg text-xs font-bold cursor-pointer ${
                uploadSubTab === 'cmie' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
              }`}
            >
              3. CMIE API Sync
            </button>
          </div>

          {uploadSubTab === 'classify' && (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-5">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h3 className="text-sm font-bold text-white">Required &amp; Optional Columns</h3>
                  <code className="text-xs text-cyan-300 font-mono">company_name, year, ncfo, ncfi, ncff</code>
                  <p className="text-[11px] text-slate-400 mt-0.5">Optional: profitability, tangibility, tax, firm_size, leverage, borrowings</p>
                </div>
                <button
                  onClick={handleDownloadSampleTemplate}
                  className="px-3.5 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 border border-white/10 text-xs font-semibold text-white flex items-center gap-1.5 cursor-pointer self-start"
                >
                  <Download className="w-3.5 h-3.5" /> Download Sample Template (CSV)
                </button>
              </div>

              <label className="block border-2 border-dashed border-cyan-500/30 hover:border-cyan-400 rounded-xl p-6 text-center cursor-pointer bg-slate-950/60">
                <Upload className="w-7 h-7 text-cyan-400 mx-auto mb-2" />
                <div className="text-xs font-semibold text-white">Click to upload CSV or Excel (.csv, .xlsx)</div>
                <input
                  type="file"
                  accept=".csv,.xlsx"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) handleClassifyUpload(f);
                  }}
                />
              </label>

              {classifyLoading && (
                <div className="flex items-center gap-2 text-xs text-cyan-400">
                  <Loader2 className="w-4 h-4 animate-spin" /> Validating &amp; classifying Dickinson life stages...
                </div>
              )}

              {classifyRes?.error && (
                <div className="p-3 rounded-lg bg-rose-950/30 border border-rose-500/30 text-xs text-rose-300">{classifyRes.error}</div>
              )}

              {classifyRes && !classifyRes.error && (
                <div className="space-y-4">
                  <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 font-semibold">
                    {classifyRes.valid_rows} of {classifyRes.n_rows} rows valid and classified into Dickinson (2011) stages.
                  </div>

                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                    {(classifyRes.distribution || []).map((d: any) => (
                      <div key={d.stage} className="bg-slate-950 border border-white/10 rounded-xl p-3">
                        <div className="text-[10px] text-slate-400 uppercase font-bold">{d.stage}</div>
                        <div className="text-xl font-black text-cyan-400 font-mono">{d.count}</div>
                      </div>
                    ))}
                  </div>

                  <div className="flex justify-end">
                    <button
                      onClick={() => {
                        const blob = new Blob([classifyRes.csv_content || ''], { type: 'text/csv' });
                        const url = URL.createObjectURL(blob);
                        const a = document.createElement('a');
                        a.href = url;
                        a.download = 'classified_results.csv';
                        a.click();
                        URL.revokeObjectURL(url);
                      }}
                      className="px-3.5 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
                    >
                      <Download className="w-3.5 h-3.5" /> Download Classified CSV
                    </button>
                  </div>

                  <div className="overflow-x-auto rounded-xl border border-white/10 max-h-[300px]">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase sticky top-0">
                        <tr>
                          {(classifyRes.columns || []).map((c: string) => (
                            <th key={c} className="px-3 py-2 text-left">{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5 font-mono">
                        {(classifyRes.preview || []).map((row: any, idx: number) => (
                          <tr key={idx} className="hover:bg-white/5">
                            {(classifyRes.columns || []).map((c: string) => (
                              <td key={c} className="px-3 py-1.5 text-slate-200">{String(row[c] ?? '')}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {uploadSubTab === 'ingest' && (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-5">
              <div>
                <h3 className="text-sm font-bold text-white">Ingest External Data for Statistical Workbench</h3>
                <p className="text-xs text-slate-400 mt-0.5">
                  Upload .csv, .xlsx, or .dta panel datasets. Auto-detects columns, standardizes names, and classifies Dickinson life stages.
                </p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 items-end">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">Dataset Name (Optional)</label>
                  <input
                    type="text"
                    value={ingestName}
                    onChange={(e) => setIngestName(e.target.value)}
                    placeholder="e.g. Custom_Manufacturing_2025"
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white"
                  />
                </div>
                <label className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold text-center cursor-pointer">
                  {ingestLoading ? 'Ingesting...' : 'Upload & Standardize Dataset (.csv, .xlsx, .dta)'}
                  <input
                    type="file"
                    accept=".csv,.xlsx,.dta"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleIngestUpload(f);
                    }}
                  />
                </label>
              </div>

              {ingestRes?.error && (
                <div className="p-3 rounded-lg bg-rose-950/30 border border-rose-500/30 text-xs text-rose-300">{ingestRes.error}</div>
              )}
              {ingestRes && ingestRes.valid === false && (
                <div className="p-3 rounded-lg bg-rose-950/30 border border-rose-500/30 text-xs text-rose-300">
                  Validation errors: {(ingestRes.errors || []).join('; ')}
                </div>
              )}
              {ingestRes && ingestRes.valid && (
                <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">
                  Stored <strong>{ingestRes.dataset_name}</strong> ({ingestRes.n_rows?.toLocaleString()} rows, {ingestRes.n_firms} firms). Matched columns: {(ingestRes.matched_columns || []).join(', ')}
                </div>
              )}

              <div className="pt-3 border-t border-white/10 space-y-2">
                <h4 className="text-xs font-bold text-white uppercase tracking-wider">Active Datasets</h4>
                {datasets.map((ds) => (
                  <div key={ds.name} className="flex items-center justify-between bg-slate-950 border border-white/10 rounded-xl px-4 py-2.5 text-xs">
                    <div>
                      <span className="font-bold text-white">{ds.name}</span>{' '}
                      <span className="text-slate-400 font-mono">({ds.source})</span>
                    </div>
                    <div className="flex items-center gap-3">
                      <span className="text-cyan-300 font-mono">{ds.n_rows?.toLocaleString()} rows &middot; {ds.n_firms} firms</span>
                      {ds.source === 'upload' && (
                        <button
                          onClick={() => handleRemoveDataset(ds.name)}
                          className="text-rose-400 hover:text-rose-300 cursor-pointer"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {uploadSubTab === 'cmie' && (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-5">
              <div>
                <h3 className="text-sm font-bold text-white">CMIE Economy API Integration</h3>
                <p className="text-xs text-slate-400">Fetch live firm data directly from CMIE or run pipeline test mode.</p>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">CMIE API Key</label>
                  <input
                    type="password"
                    value={cmieKey}
                    onChange={(e) => setCmieKey(e.target.value)}
                    placeholder="Optional in Test Mode"
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">CMIE Company Code</label>
                  <input
                    type="text"
                    value={cmieCode}
                    onChange={(e) => setCmieCode(e.target.value)}
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white font-mono"
                  />
                </div>
                <div className="flex items-center justify-between gap-3">
                  <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                    <input type="checkbox" checked={cmieMock} onChange={(e) => setCmieMock(e.target.checked)} className="accent-cyan-400" />
                    <span>Test Mode (Mock)</span>
                  </label>
                  <button
                    onClick={handleCmieSync}
                    disabled={cmieLoading}
                    className="px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold cursor-pointer"
                  >
                    {cmieLoading ? 'Fetching...' : 'Fetch & Analyze'}
                  </button>
                </div>
              </div>

              {cmieRes?.error && (
                <div className="p-3 rounded-lg bg-rose-950/30 border border-rose-500/30 text-xs text-rose-300">{cmieRes.error}</div>
              )}

              {cmieRes && !cmieRes.error && (
                <div className="space-y-3">
                  <div className="p-3 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300">
                    Fetched {cmieRes.n_rows} rows. Life stages: {JSON.stringify(cmieRes.stage_distribution)}
                  </div>
                  <div className="overflow-x-auto rounded-xl border border-white/10">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                        <tr>
                          {(cmieRes.columns || []).map((c: string) => (
                            <th key={c} className="px-2.5 py-2 text-left">{c}</th>
                          ))}
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5 font-mono">
                        {(cmieRes.preview || []).map((row: any, idx: number) => (
                          <tr key={idx}>
                            {(cmieRes.columns || []).map((c: string) => (
                              <td key={c} className="px-2.5 py-1.5 text-slate-200">{String(row[c] ?? '')}</td>
                            ))}
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {/* TAB 3: PREFERENCES, THESIS & REFERENCE                                  */}
      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'preferences' && (
        <div className="space-y-6">
          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-4">
            <h3 className="text-sm font-bold text-white">Appearance &amp; AI Preferences</h3>
            <div className="flex flex-wrap items-center gap-6">
              <div className="flex items-center gap-2">
                <span className="text-xs text-slate-300 font-semibold">Theme:</span>
                {(['dark', 'light'] as const).map((t) => (
                  <button
                    key={t}
                    onClick={() => handleSavePrefs(t, citationsOn)}
                    className={`px-3 py-1.5 rounded-lg text-xs font-bold capitalize border cursor-pointer ${
                      theme === t ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300' : 'bg-slate-900 border-white/10 text-slate-400'
                    }`}
                  >
                    {t}
                  </button>
                ))}
              </div>

              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                <input
                  type="checkbox"
                  checked={citationsOn}
                  onChange={(e) => handleSavePrefs(theme, e.target.checked)}
                  className="accent-cyan-400"
                />
                <span>Academic citations in AI responses</span>
              </label>

              <span className="text-xs font-mono text-slate-400">
                CMIE Economy API Lab: <strong className="text-cyan-400">{overview?.cmie_lab_enabled ? 'ENABLED' : 'DISABLED'}</strong>
              </span>
            </div>
            {prefSavedMsg && (
              <div className="text-xs text-emerald-400 font-semibold">{prefSavedMsg}</div>
            )}
          </div>

          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-3">
            <h3 className="text-sm font-bold text-white">Dickinson (2011) Life Stage Classification Reference</h3>
            <div className="overflow-x-auto rounded-xl border border-white/10">
              <table className="w-full text-xs">
                <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                  <tr>
                    <th className="px-3 py-2 text-left">Stage</th>
                    <th className="px-3 py-2 text-center">NCFo</th>
                    <th className="px-3 py-2 text-center">NCFi</th>
                    <th className="px-3 py-2 text-center">NCFf</th>
                    <th className="px-3 py-2 text-left">Economic Pattern Description</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/5">
                  {DICKINSON_RULES.map((r) => (
                    <tr key={r.stage} className="hover:bg-white/5">
                      <td className="px-3 py-2 font-bold text-cyan-300">{r.stage}</td>
                      <td className="px-3 py-2 text-center font-mono text-white">{r.ncfo}</td>
                      <td className="px-3 py-2 text-center font-mono text-white">{r.ncfi}</td>
                      <td className="px-3 py-2 text-center font-mono text-white">{r.ncff}</td>
                      <td className="px-3 py-2 text-slate-300">{r.desc}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 grid grid-cols-1 md:grid-cols-2 gap-6 text-xs text-slate-300">
            <div className="space-y-2">
              <h4 className="text-sm font-bold text-white">About LifeCycle Leverage Platform</h4>
              <p>Based on doctoral research by <strong>Surendra Kumar</strong> (University of Delhi, 2025): <em>Determinants of Capital Structure over Corporate Life Stages: A Study of Indian Corporates</em>.</p>
              <p><strong>Supervisors:</strong> Dr. Varun Dawar &amp; Dr. Chandra Prakash Gupta</p>
              <p className="font-mono text-cyan-400">Version: {overview?.app_version || '4.0.0'} (React 19 Modernized)</p>
            </div>
            <div className="space-y-2">
              <h4 className="text-sm font-bold text-white">Authoritative Data Sources</h4>
              <ul className="list-disc pl-4 space-y-1">
                <li><strong>Financial Data:</strong> CMIE Prowess database (2001–2025)</li>
                <li><strong>Market Index:</strong> S&amp;P BSE data</li>
                <li><strong>Interest Rates:</strong> Reserve Bank of India</li>
                <li><strong>Shareholding:</strong> NSE/BSE quarterly filings</li>
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {/* TAB 4: OBSERVABILITY & AUDIT LOG (ADMIN ONLY — 4 LEVELS)                */}
      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'observability' && isAdmin && (
        <div className="space-y-6">
          {obsLoading && !obsData ? (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-10 flex items-center justify-center gap-2 text-xs text-cyan-400">
              <Loader2 className="w-5 h-5 animate-spin" /> Loading 4-tier platform telemetry...
            </div>
          ) : obsData?.empty ? (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-8 text-xs text-slate-400 text-center">
              No user telemetry events recorded yet.
            </div>
          ) : obsData ? (
            <>
              {/* 5 Macro KPIs */}
              <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Total Events</div>
                  <div className="text-2xl font-black text-cyan-400 font-mono mt-1">{obsData.kpis?.total_events?.toLocaleString()}</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Active Sessions</div>
                  <div className="text-2xl font-black text-white font-mono mt-1">{obsData.kpis?.active_sessions?.toLocaleString()}</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Distinct Users</div>
                  <div className="text-2xl font-black text-emerald-400 font-mono mt-1">{obsData.kpis?.distinct_users}</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Total Logins</div>
                  <div className="text-2xl font-black text-indigo-400 font-mono mt-1">{obsData.kpis?.total_logins}</div>
                </div>
                <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4">
                  <div className="text-[10px] text-slate-400 uppercase font-semibold">Top Page</div>
                  <div className="text-sm font-bold text-amber-400 mt-1.5 truncate">{obsData.kpis?.top_page}</div>
                </div>
              </div>

              {/* 4-Level Sub-Tabs */}
              <div className="flex bg-slate-950 p-1 rounded-xl border border-white/10 overflow-x-auto gap-1">
                {[
                  { id: 'macro', label: 'Level 1: Macro Funnel & Heatmap' },
                  { id: 'cohort', label: 'Level 2: User Cohort Profiler' },
                  { id: 'waterfall', label: 'Level 3: Session Waterfall' },
                  { id: 'ux', label: 'Level 4: UX Inference Matrix' },
                ].map((st) => (
                  <button
                    key={st.id}
                    onClick={() => setObsSubTab(st.id as any)}
                    className={`flex-1 min-w-[160px] py-1.5 px-3 rounded-lg text-xs font-bold cursor-pointer ${
                      obsSubTab === st.id ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    {st.label}
                  </button>
                ))}
              </div>

              {obsSubTab === 'macro' && (
                <div className="space-y-6">
                  {obsData.sankey?.nodes?.length > 0 && (
                    <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 h-[400px]">
                      <PlotlyChart
                        data={[
                          {
                            type: 'sankey',
                            node: { pad: 15, thickness: 18, label: obsData.sankey.nodes, color: '#6366F1' },
                            link: {
                              source: obsData.sankey.sources,
                              target: obsData.sankey.targets,
                              value: obsData.sankey.values,
                              color: 'rgba(99,102,241,0.28)',
                            },
                          },
                        ]}
                        layout={{
                          title: { text: 'Platform Navigation Sankey Funnel', font: { size: 13, color: '#f8fafc' } },
                          paper_bgcolor: 'transparent',
                          font: { color: '#cbd5e1', size: 10 },
                          margin: { t: 40, r: 16, b: 16, l: 16 },
                          height: 370,
                        }}
                      />
                    </div>
                  )}

                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 h-[330px]">
                      <PlotlyChart
                        data={[
                          {
                            y: [...(obsData.page_distribution || [])].reverse().map((p: any) => p.page),
                            x: [...(obsData.page_distribution || [])].reverse().map((p: any) => p.visits),
                            type: 'bar',
                            orientation: 'h',
                            marker: { color: '#06B6D4' },
                          },
                        ]}
                        layout={{
                          title: { text: 'Top 10 Page Visit Distribution', font: { size: 13, color: '#f8fafc' } },
                          paper_bgcolor: 'transparent',
                          plot_bgcolor: 'transparent',
                          font: { color: '#94a3b8', size: 10 },
                          margin: { t: 40, r: 16, b: 36, l: 130 },
                          height: 300,
                        }}
                      />
                    </div>

                    <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 h-[330px]">
                      <PlotlyChart
                        data={[
                          {
                            x: (obsData.hourly_traffic || []).map((h: any) => h.hour),
                            y: (obsData.hourly_traffic || []).map((h: any) => h.events),
                            type: 'scatter',
                            mode: 'lines+markers',
                            fill: 'tozeroy',
                            line: { color: '#38BDF8', width: 2.5 },
                          },
                        ]}
                        layout={{
                          title: { text: 'Hourly Traffic Density (UTC)', font: { size: 13, color: '#f8fafc' } },
                          paper_bgcolor: 'transparent',
                          plot_bgcolor: 'transparent',
                          font: { color: '#94a3b8', size: 10 },
                          margin: { t: 40, r: 16, b: 36, l: 44 },
                          height: 300,
                        }}
                      />
                    </div>
                  </div>
                </div>
              )}

              {obsSubTab === 'cohort' && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-4">
                  <div className="flex items-center justify-between gap-4">
                    <h4 className="text-sm font-bold text-white">User Activity &amp; Cohort Profiler</h4>
                    <select
                      value={obsUserFilter}
                      onChange={(e) => setObsUserFilter(e.target.value)}
                      className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-white"
                    >
                      {(obsData.users_list || []).map((u: string) => (
                        <option key={u} value={u}>{u}</option>
                      ))}
                    </select>
                  </div>
                  <div className="grid grid-cols-3 gap-4">
                    <div className="bg-slate-950 border border-white/10 rounded-xl p-3">
                      <div className="text-[10px] text-slate-400 uppercase">User Events</div>
                      <div className="text-xl font-black text-cyan-400 font-mono">{obsData.cohort_kpis?.events}</div>
                    </div>
                    <div className="bg-slate-950 border border-white/10 rounded-xl p-3">
                      <div className="text-[10px] text-slate-400 uppercase">Sessions Logged</div>
                      <div className="text-xl font-black text-white font-mono">{obsData.cohort_kpis?.sessions}</div>
                    </div>
                    <div className="bg-slate-950 border border-white/10 rounded-xl p-3">
                      <div className="text-[10px] text-slate-400 uppercase">Distinct Modules</div>
                      <div className="text-xl font-black text-emerald-400 font-mono">{obsData.cohort_kpis?.modules}</div>
                    </div>
                  </div>
                </div>
              )}

              {obsSubTab === 'waterfall' && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-4">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                    <select
                      value={obsSessionId}
                      onChange={(e) => setObsSessionId(e.target.value)}
                      className="bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white font-mono max-w-md"
                    >
                      {(obsData.sessions || []).map((s: any) => (
                        <option key={s.session_id} value={s.session_id}>
                          {s.user} · {s.start_time} ({s.event_count} events)
                        </option>
                      ))}
                    </select>
                    {obsData.active_session && (
                      <div className="text-xs font-mono text-cyan-300">
                        Duration: {obsData.active_session.duration_sec}s &middot; Events: {obsData.active_session.event_count}
                      </div>
                    )}
                  </div>

                  <div className="overflow-x-auto rounded-xl border border-white/10 max-h-[340px]">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase sticky top-0">
                        <tr>
                          <th className="px-3 py-2 text-left">Timestamp (UTC)</th>
                          <th className="px-3 py-2 text-left">Action</th>
                          <th className="px-3 py-2 text-left">Page / Target</th>
                          <th className="px-3 py-2 text-left">Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5 font-mono">
                        {(obsData.waterfall || []).map((w: any, idx: number) => (
                          <tr key={idx} className="hover:bg-white/5">
                            <td className="px-3 py-1.5 text-cyan-300">{w.timestamp}</td>
                            <td className="px-3 py-1.5 text-emerald-300">{w.action_type}</td>
                            <td className="px-3 py-1.5 text-white">{w.page_name}</td>
                            <td className="px-3 py-1.5 text-slate-400 truncate max-w-xs">{w.details}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}

              {obsSubTab === 'ux' && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-6 space-y-4">
                  <h4 className="text-sm font-bold text-white">Automated Heuristic Recommendations Matrix</h4>
                  <div className="overflow-x-auto rounded-xl border border-white/10">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase">
                        <tr>
                          <th className="px-3 py-2 text-left">Category</th>
                          <th className="px-3 py-2 text-left">Finding</th>
                          <th className="px-3 py-2 text-left">Action Applied</th>
                          <th className="px-3 py-2 text-left">Priority</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {(obsData.recommendations || []).map((r: any, idx: number) => (
                          <tr key={idx} className="hover:bg-white/5">
                            <td className="px-3 py-2 font-bold text-cyan-300">{r.Category}</td>
                            <td className="px-3 py-2 text-slate-200">{r.Finding}</td>
                            <td className="px-3 py-2 text-slate-300">{r.Action}</td>
                            <td className="px-3 py-2 font-mono text-emerald-400">{r.Priority}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          ) : null}
        </div>
      )}

      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {/* TAB 5: AI CHAT & STATA OPERATIONAL GUIDE (5 SUB-TABS + CFO SUB-TABS)    */}
      {/* ═══════════════════════════════════════════════════════════════════════ */}
      {activeTab === 'guide' && (
        <div className="space-y-5">
          {/* Guide Banner + Offline HTML Download */}
          <div className="bg-gradient-to-r from-indigo-950/60 to-cyan-950/40 border border-indigo-500/30 rounded-2xl p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div>
              <span className="text-[10px] font-bold text-indigo-300 uppercase tracking-wider">
                Admin &amp; Tools &middot; Official Reference Manual
              </span>
              <h3 className="text-xl font-black text-white mt-0.5">
                AI Financial Chat &amp; Stata Studio Operational Guide
              </h3>
              <p className="text-xs text-slate-300 mt-1 max-w-2xl">
                Exhaustive operational manual, prompt encyclopedia, and econometric reference grounded on 8,677 firm-year observations across 401 Indian manufacturing firms (2001–2025).
              </p>
            </div>
            <a
              href="/api/cmie/admin/manual-html"
              className="px-4 py-2.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/15 text-xs font-bold text-cyan-300 flex items-center gap-2 self-start shrink-0"
            >
              <Download className="w-4 h-4" /> Download Guide (.html)
            </a>
          </div>

          {/* 5 Stats Strip */}
          <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
            {[
              { val: '8,677', lbl: 'Firm-Year Obs' },
              { val: '401', lbl: 'Manufacturing Firms' },
              { val: '2001–2025', lbl: 'Panel Horizon' },
              { val: '25+', lbl: 'Stata Verbs Supported' },
              { val: 'Dual Engine', lbl: 'LLM + Stata 18 SE' },
            ].map((s) => (
              <div key={s.lbl} className="bg-[#0d1527] border border-white/10 rounded-xl p-3 text-center">
                <div className="text-lg font-black text-cyan-400 font-mono">{s.val}</div>
                <div className="text-[10px] text-slate-400 uppercase font-semibold">{s.lbl}</div>
              </div>
            ))}
          </div>

          {/* 5 Guide Sub-Tabs */}
          <div className="flex bg-slate-950 p-1 rounded-xl border border-white/10 overflow-x-auto gap-1">
            {[
              { id: 'chatbot', label: '1. AI Assistant (30)' },
              { id: 'stata', label: '2. Stata CLI (18)' },
              { id: 'cfo', label: '3. CFO Scenarios (16)' },
              { id: 'gallery', label: '4. Stata Gallery' },
              { id: 'library', label: '5. Search Library (64)' },
            ].map((gt) => (
              <button
                key={gt.id}
                onClick={() => setGuideSubTab(gt.id as any)}
                className={`flex-1 min-w-[140px] py-1.5 px-3 rounded-lg text-xs font-bold cursor-pointer ${
                  guideSubTab === gt.id ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
                }`}
              >
                {gt.label}
              </button>
            ))}
          </div>

          {!guideData ? (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-8 flex items-center justify-center gap-2 text-xs text-cyan-400">
              <Loader2 className="w-4 h-4 animate-spin" /> Loading guide encyclopedia...
            </div>
          ) : (
            <>
              {guideSubTab === 'chatbot' && (
                <div className="space-y-4">
                  <div className="flex flex-wrap gap-2">
                    {(['all', 'simple', 'medium', 'complex'] as const).map((tier) => (
                      <button
                        key={tier}
                        onClick={() => setPromptTier(tier)}
                        className={`px-3 py-1 rounded-lg text-xs font-bold capitalize border cursor-pointer ${
                          promptTier === tier ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300' : 'bg-slate-900 border-white/10 text-slate-400'
                        }`}
                      >
                        {tier}
                      </button>
                    ))}
                  </div>

                  <div className="space-y-3">
                    {(guideData.ai_prompts || [])
                      .filter((p: any) => promptTier === 'all' || p.category === promptTier)
                      .slice(0, 12)
                      .map((p: any) => (
                        <div key={p.id} className="bg-[#0d1527] border border-white/10 rounded-xl p-4 space-y-2">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-bold text-white">
                              Prompt {p.id}: {p.query}
                            </span>
                            {onLaunchPromptInAI && (
                              <button
                                onClick={() => onLaunchPromptInAI(p.query)}
                                className="px-2.5 py-1 rounded bg-cyan-500/15 hover:bg-cyan-500/25 text-cyan-300 text-[11px] font-bold shrink-0 cursor-pointer"
                              >
                                Run in AI &rarr;
                              </button>
                            )}
                          </div>
                          <div className="text-[11px] font-mono text-emerald-400">. {p.stata_cmd}</div>
                          <pre className="bg-[#0b0f19] border border-white/10 rounded-lg p-3 text-[11px] font-mono text-slate-200 overflow-x-auto whitespace-pre">
                            {p.ascii_output}
                          </pre>
                          <div className="text-xs text-slate-300">
                            <strong>Empirical Trend:</strong> {p.real_trend} &middot; <strong>CFO Takeaway:</strong> {p.cfo_takeaway}
                          </div>
                        </div>
                      ))}
                  </div>
                </div>
              )}

              {guideSubTab === 'stata' && (
                <div className="space-y-3">
                  {(guideData.stata_commands || []).map((sc: any) => (
                    <div key={sc.id} className="bg-[#0d1527] border border-white/10 rounded-xl p-4 space-y-2">
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-mono font-bold text-cyan-300">. {sc.cmd}</span>
                        <span className="text-[10px] text-slate-400">{sc.subtitle}</span>
                      </div>
                      <pre className="bg-[#0b0f19] border border-white/10 rounded-lg p-3 text-[11px] font-mono text-slate-200 overflow-x-auto whitespace-pre">
                        {sc.ascii_output}
                      </pre>
                      <div className="text-xs text-slate-300">
                        <strong>Function:</strong> {sc.desc}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {guideSubTab === 'cfo' && (
                <div className="space-y-4">
                  <div className="flex gap-2">
                    <button
                      onClick={() => setCfoSubTab('macro')}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border cursor-pointer ${
                        cfoSubTab === 'macro' ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300' : 'bg-slate-900 border-white/10 text-slate-400'
                      }`}
                    >
                      ⚡ Macroeconomic &amp; Policy Shocks (8)
                    </button>
                    <button
                      onClick={() => setCfoSubTab('operational')}
                      className={`px-3 py-1.5 rounded-lg text-xs font-bold border cursor-pointer ${
                        cfoSubTab === 'operational' ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300' : 'bg-slate-900 border-white/10 text-slate-400'
                      }`}
                    >
                      🏭 Internal Operating &amp; Capital Decisions (8)
                    </button>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {(guideData.cfo_scenarios || [])
                      .filter((s: any) => s.type === cfoSubTab)
                      .map((s: any) => (
                        <div key={s.id} className="bg-[#0d1527] border border-white/10 rounded-xl p-4 space-y-2.5">
                          <div className="text-xs font-bold text-white">Scenario {s.id}: {s.title}</div>
                          <div className="text-[11px] text-slate-400">Trigger: {s.trigger}</div>
                          <div className="grid grid-cols-2 gap-2 text-[11px] font-mono bg-slate-950 p-2.5 rounded-lg border border-white/5">
                            <div>Lev: {s.base_lev} &rarr; <span className="text-rose-400">{s.stress_lev}</span></div>
                            <div>ICR: {s.base_icr} &rarr; <span className="text-rose-400">{s.stress_icr}</span></div>
                            <div>EBITDA: ₹{s.base_ebitda} &rarr; ₹{s.stress_ebitda}</div>
                            <div>Breach: {s.breach_base} &rarr; <span className="text-rose-400">{s.breach_stress}</span></div>
                          </div>
                          <div className="text-xs text-emerald-300">{s.recommendation}</div>
                        </div>
                      ))}
                  </div>
                </div>
              )}

              {guideSubTab === 'gallery' && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 h-[340px]">
                    <PlotlyChart
                      data={[
                        {
                          x: Array.from({ length: 24 }, (_, i) => 2001 + i),
                          y: [29.25, 28.1, 27.4, 26.5, 25.41, 24.8, 24.2, 23.84, 23.1, 22.9, 22.85, 22.81, 22.4, 21.9, 21.4, 20.84, 19.8, 18.9, 17.5, 19.09, 17.8, 16.9, 16.4, 16.03],
                          type: 'scatter',
                          mode: 'lines+markers',
                          name: 'Mean Leverage (%)',
                          line: { color: '#38BDF8', width: 3 },
                        },
                      ]}
                      layout={{
                        title: { text: 'Longitudinal Deleveraging (2001–2024)', font: { size: 13, color: '#f8fafc' } },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#94a3b8', size: 10 },
                        margin: { t: 40, r: 16, b: 36, l: 44 },
                        height: 310,
                      }}
                    />
                  </div>

                  <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 h-[340px]">
                    <PlotlyChart
                      data={[
                        {
                          x: ['Startup', 'Growth', 'Maturity', 'Shakeout2', 'Decline', 'Decay'],
                          y: [18.4, 28.5, 16.9, 23.2, 19.4, 8.2],
                          type: 'bar',
                          marker: { color: '#6366F1' },
                        },
                      ]}
                      layout={{
                        title: { text: 'Median Leverage (%) by Life Stage', font: { size: 13, color: '#f8fafc' } },
                        paper_bgcolor: 'transparent',
                        plot_bgcolor: 'transparent',
                        font: { color: '#94a3b8', size: 10 },
                        margin: { t: 40, r: 16, b: 36, l: 44 },
                        height: 310,
                      }}
                    />
                  </div>
                </div>
              )}

              {guideSubTab === 'library' && (
                <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-5 space-y-4">
                  <div className="relative max-w-md">
                    <Search className="w-4 h-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      value={librarySearch}
                      onChange={(e) => setLibrarySearch(e.target.value)}
                      placeholder="Search across all 64 prompts, Stata commands, and CFO scenarios..."
                      className="w-full bg-slate-950 border border-slate-700 rounded-lg pl-9 pr-3 py-2 text-xs text-white"
                    />
                  </div>

                  <div className="overflow-x-auto rounded-xl border border-white/10 max-h-[380px]">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-900 text-slate-400 text-[10px] uppercase sticky top-0">
                        <tr>
                          <th className="px-3 py-2 text-left">Category</th>
                          <th className="px-3 py-2 text-left">Prompt / Command</th>
                          <th className="px-3 py-2 text-left">Stata Equivalent</th>
                          <th className="px-3 py-2 text-left">Research Function</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-white/5">
                        {combinedLibraryItems.map((item, idx) => (
                          <tr key={idx} className="hover:bg-white/5">
                            <td className="px-3 py-2 text-cyan-300 font-semibold whitespace-nowrap">{item.category}</td>
                            <td className="px-3 py-2 text-white">{item.prompt}</td>
                            <td className="px-3 py-2 font-mono text-emerald-400">{item.stata}</td>
                            <td className="px-3 py-2 text-slate-400">{item.fn}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
};
