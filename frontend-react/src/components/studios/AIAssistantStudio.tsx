import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  BookOpen,
  Bot,
  Check,
  ChevronDown,
  ChevronRight,
  Copy,
  Download,
  Loader2,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  RotateCcw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Square,
  ThumbsUp,
  Trash2,
} from 'lucide-react';
import { PlotlyChart } from '../shared/PlotlyChart';

interface AIAssistantStudioProps {
  activePanel: string;
  yearMin: number;
  yearMax: number;
  username?: string;
  userRole?: string;
}

interface ChatTurn {
  id?: number;
  role: 'user' | 'assistant';
  content: string;
  model_used?: string;
  elapsed_s?: number;
  followups?: string[];
  chart_spec?: any;
  stata_command?: string;
  stata_output?: string;
  theory_scorecard?: any;
  literature_citations?: any[];
  result_envelope?: any;
  feedback?: string;
}

function buildPlotlyFromSpec(spec: any): { data: any[]; layout: any } | null {
  if (!spec) return null;
  if (Array.isArray(spec.data) && spec.data.length > 0) {
    return {
      data: spec.data,
      layout: {
        paper_bgcolor: 'transparent',
        plot_bgcolor: 'transparent',
        font: { color: '#cbd5e1', size: 11 },
        margin: { t: 42, r: 18, b: 40, l: 48 },
        ...(spec.layout || {}),
        height: 320,
      },
    };
  }
  const cats = spec.categories || [];
  const series = spec.series || [];
  if (!cats.length || !series.length) return null;

  const palette = ['#06B6D4', '#10B981', '#F59E0B', '#6366F1', '#F43F5E'];
  const chartType = (spec.chart_type || 'line').toLowerCase();

  const traces = series.map((s: any, idx: number) => ({
    x: cats,
    y: s.values || [],
    name: s.name || `Series ${idx + 1}`,
    type: chartType === 'bar' ? 'bar' : 'scatter',
    mode: chartType === 'scatter' ? 'markers' : 'lines+markers',
    line: { color: palette[idx % palette.length], width: 2.5 },
    marker: { color: palette[idx % palette.length] },
  }));

  return {
    data: traces,
    layout: {
      title: { text: spec.title || 'AI Analytical Visualization', font: { size: 13, color: '#f8fafc' } },
      paper_bgcolor: 'transparent',
      plot_bgcolor: 'transparent',
      font: { color: '#94a3b8', size: 10 },
      xaxis: { title: spec.x_axis_label || '', gridcolor: 'rgba(148,163,184,0.12)' },
      yaxis: { title: spec.y_axis_label || '', gridcolor: 'rgba(148,163,184,0.12)' },
      margin: { t: 44, r: 16, b: 42, l: 50 },
      height: 320,
    },
  };
}

function renderFormattedText(text: string): React.ReactNode {
  if (!text) return null;
  // Extract ```stata ... ``` blocks if present
  const parts = text.split(/```stata\s*([\s\S]*?)```/g);
  return parts.map((part, idx) => {
    if (idx % 2 === 1) {
      const lines = part.trim().split('\n');
      const cmdLine = lines[0]?.trim() || '';
      const body = lines.slice(1).join('\n');
      return (
        <div key={idx} className="my-3 bg-[#0b0f19] border border-white/10 rounded-xl overflow-hidden shadow-lg">
          <div className="bg-slate-900/90 px-3.5 py-2 border-b border-white/10 flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-red-500 inline-block" />
            <span className="w-2.5 h-2.5 rounded-full bg-amber-500 inline-block" />
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" />
            <span className="text-[11px] font-mono font-bold text-cyan-400 ml-1">
              Stata 18 SE &middot; {cmdLine}
            </span>
          </div>
          <pre className="p-3.5 text-xs font-mono text-slate-100 overflow-x-auto whitespace-pre leading-relaxed">
            {body || part.trim()}
          </pre>
        </div>
      );
    }

    // Remove raw JSON chart blocks from prose display
    const cleaned = part.replace(/```json\s*\{[\s\S]*?\}\s*```/g, '').trim();
    if (!cleaned) return null;

    return (
      <div key={idx} className="space-y-2 text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">
        {cleaned.split('\n').map((line, lIdx) => {
          const trim = line.trim();
          if (trim.startsWith('🟢') || trim.startsWith('🟡') || trim.startsWith('🔴')) {
            const isGreen = trim.startsWith('🟢');
            const isAmber = trim.startsWith('🟡');
            return (
              <div
                key={lIdx}
                className={`px-3.5 py-2 rounded-lg border-l-4 font-bold text-xs my-1.5 ${
                  isGreen
                    ? 'bg-emerald-500/10 border-emerald-500 text-emerald-300'
                    : isAmber
                    ? 'bg-amber-500/10 border-amber-500 text-amber-300'
                    : 'bg-rose-500/10 border-rose-500 text-rose-300'
                }`}
              >
                {trim.replace(/\*\*/g, '')}
              </div>
            );
          }
          return <div key={lIdx}>{line}</div>;
        })}
      </div>
    );
  });
}

export const AIAssistantStudio: React.FC<AIAssistantStudioProps> = ({
  activePanel,
  yearMin,
  yearMax,
  username = 'drbhatia',
  userRole = 'admin',
}) => {
  const [drawerOpen, setDrawerOpen] = useState<boolean>(true);
  const [drawerTab, setDrawerTab] = useState<'sessions' | 'prompts'>('sessions');
  const [mode, setMode] = useState<'Researcher' | 'CFO'>('Researcher');
  const [backend, setBackend] = useState<'gemini' | 'anthropic' | 'ollama'>('gemini');
  const [citationsOn, setCitationsOn] = useState<boolean>(true);

  const [bootstrap, setBootstrap] = useState<any>(null);
  const [companyCode, setCompanyCode] = useState<number>(100632);
  const [sessions, setSessions] = useState<any[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string>('');
  const [messages, setMessages] = useState<ChatTurn[]>([]);
  const [sessionSearch, setSessionSearch] = useState<string>('');
  const [promptSearch, setPromptSearch] = useState<string>('');

  const [inputVal, setInputVal] = useState<string>('');
  const [isStreaming, setIsStreaming] = useState<boolean>(false);
  const [streamStatus, setStreamStatus] = useState<string>('');
  const [streamingText, setStreamingText] = useState<string>('');
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null);
  const [expandedCitations, setExpandedCitations] = useState<Record<number, boolean>>({});
  const [expandedScope, setExpandedScope] = useState<Record<number, boolean>>({});

  const abortRef = useRef<AbortController | null>(null);
  const scrollBottomRef = useRef<HTMLDivElement>(null);

  // 1. Load Bootstrap (companies, bento starters, CFO ladder, prompt library, provider health)
  useEffect(() => {
    fetch(`/api/cmie/ai/bootstrap?panel=${encodeURIComponent(activePanel)}&company_code=${companyCode}`)
      .then((r) => r.json())
      .then((json) => {
        setBootstrap(json);
        if (json.provider_status?.default_backend) {
          setBackend(json.provider_status.default_backend);
        }
      })
      .catch(() => {});
  }, [activePanel, companyCode]);

  // 2. Load Sessions & Restore Latest Session Messages
  const refreshSessions = async (selectFirst = false) => {
    try {
      const res = await fetch(`/api/cmie/ai/sessions?username=${encodeURIComponent(username)}`);
      const json = await res.json();
      const list = json.sessions || [];
      setSessions(list);
      if (selectFirst) {
        if (list.length > 0) {
          const sid = list[0].chat_session_id;
          setActiveSessionId(sid);
          const mRes = await fetch(`/api/cmie/ai/sessions/${sid}/messages`);
          const mJson = await mRes.json();
          setMessages(mJson.messages || []);
        } else {
          await handleNewChat();
        }
      }
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    refreshSessions(true);
  }, [username]);

  useEffect(() => {
    scrollBottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streamingText]);

  const handleNewChat = async () => {
    try {
      const res = await fetch('/api/cmie/ai/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, role: userRole, panel: activePanel, mode, company_code: mode === 'CFO' ? companyCode : null }),
      });
      const json = await res.json();
      if (json.chat_session_id) {
        setActiveSessionId(json.chat_session_id);
        setMessages([]);
        await refreshSessions(false);
      }
    } catch {
      // ignore
    }
  };

  const handleSelectSession = async (sid: string) => {
    setActiveSessionId(sid);
    try {
      const mRes = await fetch(`/api/cmie/ai/sessions/${sid}/messages`);
      const mJson = await mRes.json();
      setMessages(mJson.messages || []);
    } catch {
      setMessages([]);
    }
  };

  const handleDeleteSession = async (sid: string, e: React.MouseEvent) => {
    e.stopPropagation();
    await fetch(`/api/cmie/ai/sessions/${sid}`, { method: 'DELETE' });
    if (sid === activeSessionId) {
      await handleNewChat();
    } else {
      await refreshSessions(false);
    }
  };

  const handleSend = async (overrideQuery?: string) => {
    const query = (overrideQuery ?? inputVal).trim();
    if (!query || isStreaming) return;

    let sid = activeSessionId;
    if (!sid) {
      const sRes = await fetch('/api/cmie/ai/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, role: userRole, panel: activePanel, mode, company_code: mode === 'CFO' ? companyCode : null }),
      });
      const sJson = await sRes.json();
      sid = sJson.chat_session_id;
      setActiveSessionId(sid);
    }

    if (!overrideQuery) setInputVal('');
    setMessages((prev) => [...prev, { role: 'user', content: query }]);
    setIsStreaming(true);
    setStreamStatus('Initializing econometric & financial context...');
    setStreamingText('');

    const ctrl = new AbortController();
    abortRef.current = ctrl;

    try {
      const resp = await fetch('/api/cmie/ai/chat/stream', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          session_id: sid,
          username,
          role: userRole,
          query,
          mode,
          backend,
          panel: activePanel,
          year_min: yearMin,
          year_max: yearMax,
          company_code: mode === 'CFO' ? companyCode : null,
          citations_on: citationsOn,
        }),
        signal: ctrl.signal,
      });

      const reader = resp.body?.getReader();
      const decoder = new TextDecoder();
      let buffer = '';
      let accumulatedText = '';

      if (reader) {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n\n');
          buffer = lines.pop() || '';

          for (const block of lines) {
            const trimmed = block.trim();
            if (!trimmed.startsWith('data:')) continue;
            try {
              const evt = JSON.parse(trimmed.slice(5).trim());
              if (evt.type === 'status') {
                setStreamStatus(evt.message || '');
              } else if (evt.type === 'token') {
                accumulatedText += evt.text || '';
                setStreamingText(accumulatedText);
              } else if (evt.type === 'done' && evt.turn) {
                setMessages((prev) => [...prev, evt.turn]);
                setStreamingText('');
                setStreamStatus('');
              } else if (evt.type === 'error') {
                setMessages((prev) => [...prev, { role: 'assistant', content: `Error: ${evt.message}` }]);
              }
            } catch {
              // ignore partial JSON
            }
          }
        }
      }
    } catch (err: any) {
      if (err.name !== 'AbortError') {
        setMessages((prev) => [
          ...prev,
          { role: 'assistant', content: 'Connection interrupted. Try a `.` Stata command or retry your query.' },
        ]);
      }
    } finally {
      setIsStreaming(false);
      setStreamStatus('');
      setStreamingText('');
      abortRef.current = null;
      refreshSessions(false);
    }
  };

  const handleStop = () => {
    abortRef.current?.abort();
    setIsStreaming(false);
  };

  const handleFeedback = async (idx: number, msgId?: number) => {
    setMessages((prev) => prev.map((m, i) => (i === idx ? { ...m, feedback: 'useful' } : m)));
    if (msgId) {
      await fetch('/api/cmie/ai/feedback', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message_id: msgId, feedback: 'useful' }),
      }).catch(() => {});
    }
  };

  const handleExportChat = () => {
    const md = messages.map((m) => `**${m.role === 'user' ? 'You' : 'AI'}:**\n${m.content}\n`).join('\n---\n\n');
    const blob = new Blob([`# AI Financial Assistant Export\n\n${md}`], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `ai_chat_${activeSessionId || 'session'}.md`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const activeFollowups = useMemo(() => {
    for (let i = messages.length - 1; i >= 0; i--) {
      if (messages[i].role === 'assistant' && messages[i].followups?.length) {
        return messages[i].followups!.slice(0, 3);
      }
    }
    return mode === 'CFO'
      ? [
          'Run +150 bps rate hike stress test on ICR covenant headroom',
          'Benchmark debt ratio & tangibility against top sector peers',
          'Formulate actionable capital structure plan to defend credit rating',
        ]
      : [
          '. xtreg leverage profitability tangibility log_size, fe cluster(company_code)',
          'Compare Pecking Order vs Trade-Off Theory across Dickinson life stages',
          'Analyze leverage response during GFC 2008 vs COVID-19 2020 regimes',
        ];
  }, [messages, mode]);

  const tokenEstimate = useMemo(
    () => messages.reduce((acc, m) => acc + Math.round((m.content?.length || 0) / 4), 0),
    [messages]
  );
  const contextTurns = Math.min(messages.length, 6);

  const filteredSessions = sessions.filter((s) =>
    (s.title || 'New chat').toLowerCase().includes(sessionSearch.toLowerCase())
  );
  const filteredPrompts = (bootstrap?.prompt_library || []).filter(
    (p: any) =>
      p.title.toLowerCase().includes(promptSearch.toLowerCase()) ||
      p.category.toLowerCase().includes(promptSearch.toLowerCase()) ||
      p.query.toLowerCase().includes(promptSearch.toLowerCase())
  );

  return (
    <div className="space-y-4">
      {/* ── Top AI HUD Bar ── */}
      <div className="bg-[#0d1527] border border-cyan-500/20 rounded-2xl p-4 shadow-xl flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-wrap">
          <button
            onClick={() => setDrawerOpen(!drawerOpen)}
            className="p-2 rounded-lg bg-slate-900 border border-white/10 text-slate-300 hover:text-cyan-400 cursor-pointer"
            title="Toggle Sessions & Prompt Encyclopedia Drawer"
          >
            {drawerOpen ? <PanelLeftClose className="w-4 h-4" /> : <PanelLeftOpen className="w-4 h-4" />}
          </button>

          <div>
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5 text-cyan-400" />
              <h2 className="text-base font-extrabold text-white tracking-tight">AI Financial Assistant</h2>
              <span className="px-2 py-0.5 rounded bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 text-[10px] font-bold">
                {activePanel}
              </span>
            </div>
          </div>

          {/* Mode Toggle */}
          <div className="flex bg-slate-950 p-1 rounded-lg border border-white/10">
            {(['Researcher', 'CFO'] as const).map((m) => (
              <button
                key={m}
                onClick={() => setMode(m)}
                className={`px-3 py-1 rounded-md text-xs font-bold transition-all cursor-pointer ${
                  mode === m ? 'bg-cyan-500 text-slate-950 shadow' : 'text-slate-400 hover:text-white'
                }`}
              >
                {m}
              </button>
            ))}
          </div>

          {/* LLM Backend Selector */}
          <select
            value={backend}
            onChange={(e) => setBackend(e.target.value as any)}
            className="bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-cyan-300 font-semibold"
          >
            <option value="gemini">Gemini 2.5 Flash {bootstrap?.provider_status?.gemini_configured ? '✓' : '(No Key)'}</option>
            <option value="anthropic">Claude Sonnet {bootstrap?.provider_status?.anthropic_configured ? '✓' : '(Fallback)'}</option>
            <option value="ollama">Local Quant / Ollama</option>
          </select>

          <label className="flex items-center gap-1.5 text-xs text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={citationsOn}
              onChange={(e) => setCitationsOn(e.target.checked)}
              className="accent-cyan-400"
            />
            <span>Citations</span>
          </label>
        </div>

        {/* Context Gauge */}
        <div className="flex items-center gap-3 text-xs font-mono">
          <div className="flex items-center gap-2 bg-slate-950 border border-white/10 px-3 py-1.5 rounded-lg">
            <span
              className={`w-2 h-2 rounded-full ${
                contextTurns <= 2 ? 'bg-emerald-400' : contextTurns <= 4 ? 'bg-amber-400' : 'bg-rose-400'
              }`}
            />
            <span className="text-slate-300">{contextTurns}/6 Turns</span>
            <span className="text-slate-600">&middot;</span>
            <span className="text-cyan-400">{tokenEstimate.toLocaleString()} Tok</span>
          </div>
          {messages.length > 0 && (
            <button
              onClick={handleExportChat}
              className="px-2.5 py-1.5 rounded-lg bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-200 flex items-center gap-1.5 cursor-pointer"
            >
              <Download className="w-3.5 h-3.5" />
              <span>Export</span>
            </button>
          )}
        </div>
      </div>

      {/* ── Main Two-Pane Studio Workspace ── */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        {/* Left Collapsible Drawer: Sessions & Prompt Guide */}
        {drawerOpen && (
          <div className="lg:col-span-3 bg-[#0d1527] border border-white/10 rounded-2xl p-4 shadow-xl space-y-4 max-h-[760px] flex flex-col">
            {mode === 'CFO' && (
              <div className="space-y-1.5 pb-3 border-b border-white/10">
                <label className="block text-[10px] font-bold text-cyan-400 uppercase tracking-wider">
                  CFO Target Entity
                </label>
                <select
                  value={companyCode}
                  onChange={(e) => setCompanyCode(Number(e.target.value))}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-white"
                >
                  {(bootstrap?.companies || []).map((c: any) => (
                    <option key={c.code} value={c.code}>
                      {c.featured ? '★ ' : ''}{c.name} ({c.industry || c.code})
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex bg-slate-950 p-1 rounded-lg border border-white/10">
              <button
                onClick={() => setDrawerTab('sessions')}
                className={`flex-1 py-1.5 text-[11px] font-bold rounded-md cursor-pointer ${
                  drawerTab === 'sessions' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
                }`}
              >
                Conversations
              </button>
              <button
                onClick={() => setDrawerTab('prompts')}
                className={`flex-1 py-1.5 text-[11px] font-bold rounded-md cursor-pointer ${
                  drawerTab === 'prompts' ? 'bg-cyan-500/20 text-cyan-300' : 'text-slate-400 hover:text-white'
                }`}
              >
                Prompt Guide ({bootstrap?.prompt_library?.length || 0})
              </button>
            </div>

            {drawerTab === 'sessions' ? (
              <div className="flex-1 flex flex-col gap-2.5 overflow-hidden">
                <button
                  onClick={handleNewChat}
                  className="w-full py-2 px-3 rounded-xl bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold flex items-center justify-center gap-1.5 cursor-pointer"
                >
                  <MessageSquarePlus className="w-3.5 h-3.5" /> New Conversation
                </button>

                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    value={sessionSearch}
                    onChange={(e) => setSessionSearch(e.target.value)}
                    placeholder="Search chats..."
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-2.5 py-1.5 text-xs text-slate-200"
                  />
                </div>

                <div className="flex-1 overflow-y-auto space-y-1 pr-1">
                  {filteredSessions.map((s) => {
                    const isAct = s.chat_session_id === activeSessionId;
                    return (
                      <div
                        key={s.chat_session_id}
                        onClick={() => handleSelectSession(s.chat_session_id)}
                        className={`group flex items-center justify-between px-2.5 py-2 rounded-lg text-xs cursor-pointer transition-all ${
                          isAct
                            ? 'bg-cyan-500/15 border border-cyan-500/35 text-cyan-300 font-semibold'
                            : 'text-slate-400 hover:bg-white/5 hover:text-slate-200'
                        }`}
                      >
                        <span className="truncate pr-2">{s.title || 'New chat'}</span>
                        <button
                          onClick={(e) => handleDeleteSession(s.chat_session_id, e)}
                          className="opacity-0 group-hover:opacity-100 text-rose-400 hover:text-rose-300 p-0.5"
                          title="Delete"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            ) : (
              <div className="flex-1 flex flex-col gap-2.5 overflow-hidden">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    value={promptSearch}
                    onChange={(e) => setPromptSearch(e.target.value)}
                    placeholder="Search prompt library..."
                    className="w-full bg-slate-950 border border-slate-800 rounded-lg pl-8 pr-2.5 py-1.5 text-xs text-slate-200"
                  />
                </div>

                <div className="flex-1 overflow-y-auto space-y-2 pr-1">
                  {filteredPrompts.map((p: any) => (
                    <div
                      key={p.id}
                      onClick={() => handleSend(p.query)}
                      className="p-2.5 rounded-xl bg-slate-950 border border-white/10 hover:border-cyan-500/40 cursor-pointer transition-all space-y-1"
                    >
                      <div className="text-[10px] font-bold text-cyan-400 uppercase">{p.category}</div>
                      <div className="text-xs font-bold text-white leading-snug">{p.title}</div>
                      {p.stata_cmd && (
                        <div className="text-[10px] font-mono text-emerald-400 truncate">. {p.stata_cmd}</div>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {/* Right Interactive Chat Canvas */}
        <div
          className={`${
            drawerOpen ? 'lg:col-span-9' : 'lg:col-span-12'
          } bg-[#0d1527] border border-white/10 rounded-2xl shadow-xl flex flex-col min-h-[720px] max-h-[760px]`}
        >
          {/* Scrollable Message Stream */}
          <div className="flex-1 overflow-y-auto p-6 space-y-5">
            {messages.length === 0 && !isStreaming && (
              <div className="space-y-5">
                <div className="text-center max-w-2xl mx-auto space-y-1.5">
                  <div className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full bg-cyan-500/10 border border-cyan-500/30 text-cyan-400 text-[11px] font-bold uppercase tracking-wider">
                    <Sparkles className="w-3.5 h-3.5" />
                    {mode === 'CFO'
                      ? `CFO Executive Copilot · ${bootstrap?.selected_company?.name || 'Corporate Entity'}`
                      : 'Researcher Econometric Copilot · CMIE Panel'}
                  </div>
                  <h3 className="text-lg font-extrabold text-white">
                    {mode === 'CFO'
                      ? '4-Tier Progressive Corporate Financing Ladder'
                      : 'Select an Empirical Inquiry or Type Any Stata / Financial Prompt'}
                  </h3>
                </div>

                {mode === 'Researcher' ? (
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                    {(bootstrap?.bento_starters || []).map((card: any, idx: number) => (
                      <div
                        key={idx}
                        style={{ borderTopColor: card.accent }}
                        className="bg-slate-950 border border-white/10 border-t-4 rounded-xl p-4 flex flex-col justify-between gap-4 hover:border-cyan-500/40 transition-all"
                      >
                        <div>
                          <div className="flex items-center justify-between text-[10px] font-bold uppercase mb-1.5">
                            <span style={{ color: card.accent }}>{card.pillar}</span>
                            <span className="text-slate-400 font-mono">{card.tag}</span>
                          </div>
                          <h4 className="text-sm font-bold text-white mb-1">{card.title}</h4>
                          <p className="text-xs text-slate-400 leading-relaxed">{card.desc}</p>
                        </div>
                        <button
                          onClick={() => handleSend(card.query)}
                          className="w-full py-2 rounded-lg bg-slate-900 hover:bg-cyan-500/20 border border-white/10 hover:border-cyan-500/40 text-xs font-bold text-cyan-300 cursor-pointer transition-all"
                        >
                          Launch Inquiry &rarr;
                        </button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {(bootstrap?.cfo_ladder || []).map((tier: any, idx: number) => (
                      <div
                        key={idx}
                        className="bg-slate-950 border border-white/10 hover:border-cyan-500/40 rounded-xl p-4 flex flex-col justify-between gap-3 transition-all"
                      >
                        <div>
                          <span className="inline-block px-2 py-0.5 rounded bg-indigo-500/15 border border-indigo-500/30 text-indigo-300 text-[10px] font-bold uppercase mb-1.5">
                            {tier.tier}
                          </span>
                          <h4 className="text-sm font-bold text-white mb-1">{tier.title}</h4>
                          <p className="text-xs text-slate-400 leading-relaxed">{tier.desc}</p>
                        </div>
                        <button
                          onClick={() => handleSend(tier.query)}
                          className="w-full py-1.5 rounded-lg bg-slate-900 hover:bg-cyan-500/20 border border-white/10 text-xs font-bold text-cyan-300 cursor-pointer"
                        >
                          Execute {tier.badge} &rarr;
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            {/* Message History */}
            {messages.map((turn, idx) => {
              if (turn.role === 'user') {
                return (
                  <div key={idx} className="flex justify-end">
                    <div className="max-w-3xl bg-gradient-to-r from-cyan-600/25 to-indigo-600/25 border border-cyan-500/30 rounded-2xl rounded-tr-sm px-4 py-3 text-xs text-white font-medium shadow">
                      {turn.content}
                    </div>
                  </div>
                );
              }

              const plotlySpec = buildPlotlyFromSpec(turn.chart_spec);
              const prevUserQ = idx > 0 && messages[idx - 1].role === 'user' ? messages[idx - 1].content : '';
              const isCovenantDraft = turn.result_envelope?.capability === 'covenant_pilot' && turn.result_envelope?.draft;

              return (
                <div key={idx} className="bg-slate-950/80 border border-white/10 rounded-2xl p-5 space-y-4 shadow-lg">
                  {/* Prose + Embedded Stata Terminals */}
                  {renderFormattedText(turn.content)}

                  {/* Covenant Pilot Confirmation Action Buttons */}
                  {isCovenantDraft && (
                    <div className="flex items-center gap-2 pt-1">
                      <button
                        onClick={() => handleSend('confirm scenario')}
                        className="px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold cursor-pointer"
                      >
                        Run Confirmed Scenario
                      </button>
                      <button
                        onClick={() => handleSend('cancel scenario')}
                        className="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-semibold cursor-pointer"
                      >
                        Cancel Scenario
                      </button>
                    </div>
                  )}

                  {/* Theory Scorecard (when Stata fast-path ran a regression) */}
                  {turn.theory_scorecard && (
                    <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 pt-1">
                      <div className="bg-slate-900 border border-white/5 rounded-lg p-2.5 text-center">
                        <div className={`text-xs font-bold ${turn.theory_scorecard.pecking_order === 'Supported' ? 'text-emerald-400' : 'text-amber-400'}`}>
                          {turn.theory_scorecard.pecking_order}
                        </div>
                        <div className="text-[10px] text-slate-400">Pecking Order (Prof &lt; 0)</div>
                      </div>
                      <div className="bg-slate-900 border border-white/5 rounded-lg p-2.5 text-center">
                        <div className={`text-xs font-bold ${turn.theory_scorecard.trade_off === 'Supported' ? 'text-emerald-400' : 'text-amber-400'}`}>
                          {turn.theory_scorecard.trade_off}
                        </div>
                        <div className="text-[10px] text-slate-400">Trade-Off (Tang &gt; 0)</div>
                      </div>
                      <div className="bg-slate-900 border border-white/5 rounded-lg p-2.5 text-center">
                        <div className="text-xs font-bold text-indigo-400">{turn.theory_scorecard.lifecycle_dynamic}</div>
                        <div className="text-[10px] text-slate-400">Life Stage Dynamic</div>
                      </div>
                      <div className="bg-slate-900 border border-white/5 rounded-lg p-2.5 text-center">
                        <div className="text-xs font-bold text-cyan-400 font-mono">
                          {turn.theory_scorecard.r_squared !== null && turn.theory_scorecard.r_squared !== undefined
                            ? `R² = ${Number(turn.theory_scorecard.r_squared).toFixed(3)}`
                            : '—'}
                        </div>
                        <div className="text-[10px] text-slate-400">Model Fit</div>
                      </div>
                    </div>
                  )}

                  {/* Interactive Plotly Chart */}
                  {plotlySpec && (
                    <div className="bg-[#090d16] border border-white/10 rounded-xl p-3">
                      <div className="h-[320px]">
                        <PlotlyChart data={plotlySpec.data} layout={plotlySpec.layout} />
                      </div>
                    </div>
                  )}

                  {/* Collapsible Literature Vault */}
                  {turn.literature_citations && turn.literature_citations.length > 0 && (
                    <div className="border border-white/10 rounded-xl bg-slate-900/50">
                      <button
                        onClick={() => setExpandedCitations((p) => ({ ...p, [idx]: !p[idx] }))}
                        className="w-full px-3.5 py-2 flex items-center justify-between text-[11px] font-bold text-cyan-400 cursor-pointer"
                      >
                        <span className="flex items-center gap-1.5">
                          <BookOpen className="w-3.5 h-3.5" />
                          Peer-Reviewed Literature &amp; Benchmark Vault ({turn.literature_citations.length} verified citations)
                        </span>
                        {expandedCitations[idx] ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
                      </button>
                      {expandedCitations[idx] && (
                        <div className="px-3.5 pb-3 grid grid-cols-1 md:grid-cols-2 gap-2">
                          {turn.literature_citations.map((c: any, cIdx: number) => (
                            <div key={cIdx} className="bg-slate-950 border border-white/5 rounded-lg p-2 text-[11px] text-slate-300">
                              {typeof c === 'string' ? c : `${c.author || ''} (${c.year || ''}) — ${c.title || c.finding || JSON.stringify(c)}`}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {/* Data Scope & Provenance */}
                  <div className="border border-white/5 rounded-lg bg-slate-900/30">
                    <button
                      onClick={() => setExpandedScope((p) => ({ ...p, [idx]: !p[idx] }))}
                      className="w-full px-3 py-1.5 flex items-center justify-between text-[10px] text-slate-400 cursor-pointer"
                    >
                      <span className="flex items-center gap-1.5">
                        <ShieldCheck className="w-3 h-3 text-emerald-400" /> Data Scope &amp; Provenance
                      </span>
                      {expandedScope[idx] ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
                    </button>
                    {expandedScope[idx] && (
                      <div className="px-3 pb-2 text-[10px] font-mono text-slate-400">
                        Panel: {activePanel} | Years: {yearMin}–{yearMax} | Mode: {mode} | Engine: {turn.model_used || backend}
                      </div>
                    )}
                  </div>

                  {/* Action Dock */}
                  <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-white/5 text-[11px]">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => {
                          navigator.clipboard.writeText(turn.content || '');
                          setCopiedIdx(idx);
                          setTimeout(() => setCopiedIdx(null), 1500);
                        }}
                        className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 flex items-center gap-1 cursor-pointer"
                      >
                        {copiedIdx === idx ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                        <span>{copiedIdx === idx ? 'Copied' : 'Copy'}</span>
                      </button>

                      {prevUserQ && (
                        <button
                          onClick={() => handleSend(prevUserQ)}
                          className="px-2.5 py-1 rounded-md bg-slate-900 hover:bg-slate-800 border border-white/10 text-slate-300 flex items-center gap-1 cursor-pointer"
                        >
                          <RotateCcw className="w-3 h-3" /> Retry
                        </button>
                      )}

                      <button
                        onClick={() => handleFeedback(idx, turn.id)}
                        className={`px-2.5 py-1 rounded-md border flex items-center gap-1 cursor-pointer ${
                          turn.feedback === 'useful'
                            ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                            : 'bg-slate-900 hover:bg-slate-800 border-white/10 text-slate-300'
                        }`}
                      >
                        <ThumbsUp className="w-3 h-3" /> {turn.feedback === 'useful' ? 'Saved ✓' : 'Helpful'}
                      </button>
                    </div>

                    <div className="text-slate-400 font-mono">
                      ⚡ {turn.model_used || backend} {turn.elapsed_s ? `· ${turn.elapsed_s}s` : ''}
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Live Streaming Bubble */}
            {isStreaming && (
              <div className="bg-slate-950/90 border border-cyan-500/30 rounded-2xl p-5 space-y-3 shadow-lg">
                <div className="flex items-center gap-2 text-xs font-mono text-cyan-400">
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>{streamStatus || 'Synthesizing financial analysis...'}</span>
                </div>
                {streamingText && renderFormattedText(streamingText)}
              </div>
            )}

            <div ref={scrollBottomRef} />
          </div>

          {/* Sticky Bottom Composer + Intelligent Drill-Down Suggestions */}
          <div className="p-4 border-t border-white/10 bg-[#090e1a] rounded-b-2xl space-y-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-[10px] font-bold text-cyan-400 uppercase tracking-wider">Explore Next:</span>
              {activeFollowups.map((fq, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSend(fq)}
                  disabled={isStreaming}
                  className="px-2.5 py-1 rounded-full bg-slate-900 hover:bg-cyan-500/15 border border-white/10 hover:border-cyan-500/35 text-[11px] text-slate-300 hover:text-cyan-300 transition-all cursor-pointer truncate max-w-[320px]"
                >
                  {fq} &rarr;
                </button>
              ))}
            </div>

            <div className="flex items-center gap-2">
              <input
                type="text"
                value={inputVal}
                onChange={(e) => setInputVal(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault();
                    handleSend();
                  }
                }}
                placeholder="Ask about panel data, run a . stata command (e.g. . xtreg leverage profitability, fe), or ask for 'covenant pilot for Tata Steel'..."
                className="flex-1 bg-slate-950 border border-slate-700 focus:border-cyan-400 rounded-xl px-4 py-2.5 text-xs text-white placeholder:text-slate-500 focus:outline-none"
              />
              {isStreaming ? (
                <button
                  onClick={handleStop}
                  className="px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer"
                >
                  <Square className="w-3.5 h-3.5" /> Stop
                </button>
              ) : (
                <button
                  onClick={() => handleSend()}
                  disabled={!inputVal.trim()}
                  className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-cyan-600 to-indigo-600 hover:from-cyan-500 hover:to-indigo-500 text-white text-xs font-bold flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" /> Send
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
