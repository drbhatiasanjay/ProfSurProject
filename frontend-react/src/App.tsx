import React, { useState, useEffect, useRef } from 'react';
import { peerReviewReturnPath } from './peerReviewReturn';
import { AuthUser, validateSession, logout as apiLogout } from './services/authService';
import { AuthCard } from './components/auth/AuthCard';
import { WorkspaceGateway } from './components/gateway/WorkspaceGateway';
import { UnifiedTopHeader } from './components/layout/UnifiedTopHeader';
import { CollapsibleSidebar } from './components/layout/CollapsibleSidebar';
import { ExecutiveHealthDashboard } from './components/studios/ExecutiveHealthDashboard';
import { AnnualCompanyCharts } from './components/charts/AnnualCompanyCharts';
import { AnnualPeerCharts } from './components/charts/AnnualPeerCharts';
import { AnnualLeverageDiagnostics } from './components/charts/SerialDiagnosticCharts';
import { AnnualChartControls, ChartNotice } from './components/shared/AnnualChartControls';
import { useChartFilters } from './components/shared/ChartFilterContext';
import { EnterpriseDataExplorer } from './components/studios/EnterpriseDataExplorer';
import { SectorPeerBenchmarks } from './components/studios/SectorPeerBenchmarks';
import { LifeStageDynamics } from './components/studios/LifeStageDynamics';
import { StageTransitions } from './components/studios/StageTransitions';
import { PanelEconometricsStudio } from './components/studios/PanelEconometricsStudio';
import { AdvancedEconometricsStudio } from './components/studios/AdvancedEconometricsStudio';
import { EconometricsWorkbenchStudio } from './components/studios/EconometricsWorkbenchStudio';
import { ScenarioStudio } from './components/studios/ScenarioStudio';
import { StataStudio } from './components/studios/StataStudio';
import { CompanyFinancingStudio } from './components/studios/CompanyFinancingStudio';
import { CovenantHeadroomStudio } from './components/studios/CovenantHeadroomStudio';
import { MLModelsStudio } from './components/studios/MLModelsStudio';
import { ForecastingStudio } from './components/studios/ForecastingStudio';
import { ClusteringStudio } from './components/studios/ClusteringStudio';
import { AIAssistantStudio } from './components/studios/AIAssistantStudio';
import { WorkspaceAdminHub } from './components/studios/WorkspaceAdminHub';
import { PlatformOverview } from './components/studios/PlatformOverview';
import { InteractionEffectsStudio } from './components/studios/InteractionEffectsStudio';
import { BoardDeckStudio } from './components/studios/BoardDeckStudio';
import { CompanyNavigatorStudio } from './components/studios/CompanyNavigatorStudio';
import {
  TrendingUp,
  Shield,
  Layers,
  Award,
  BookOpen,
  ArrowUpRight,
} from 'lucide-react';

export default function App() {
  const [authUser, setAuthUser] = useState<AuthUser | null>(() => {
    const saved = localStorage.getItem('profsur_auth_user');
    if (saved) {
      try {
        return JSON.parse(saved);
      } catch {
        return null;
      }
    }
    return null;
  });

  const [sessionToken, setSessionToken] = useState<string | null>(() => {
    return localStorage.getItem('profsur_session_token');
  });

  const [workspace, setWorkspace] = useState<'gateway' | 'cmie' | 'pre_ipo'>('gateway');
  const [activeStudio, setActiveStudio] = useState<string>('dashboard');
  const [activePanel, setActivePanel] = useState<string>('bf2001-25_Sept26');
  const [yearMin, setYearMin] = useState<number>(2001);
  const [yearMax, setYearMax] = useState<number>(2025);
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [lifeStageFilter, setLifeStageFilter] = useState<string>('All');
  const [eventPeriods, setEventPeriods] = useState<{ gfc: boolean; ibc: boolean; covid: boolean }>({
    gfc: false,
    ibc: false,
    covid: false,
  });
  const [citationsOn, setCitationsOn] = useState<boolean>(true);
  const [selectedBoardCompany, setSelectedBoardCompany] = useState<string | null>(null);
  const { companyCode: chartCompanyCode } = useChartFilters();

  const peerReviewReturn = peerReviewReturnPath(window.location.search);
  const sessionAttempt = useRef(0);

  // Validate session on load
  useEffect(() => {
    const attempt = sessionAttempt.current;
    let active = true;
    validateSession(localStorage.getItem('profsur_session_token')).then((res) => {
      if (!active || sessionAttempt.current !== attempt) return;
      if (res.authenticated && res.user) {
        setAuthUser(res.user);
        localStorage.setItem('profsur_auth_user', JSON.stringify(res.user));
        if (peerReviewReturn) window.location.replace(peerReviewReturn);
      } else {
        // Token expired or invalid
        setAuthUser(null);
        setSessionToken(null);
        localStorage.removeItem('profsur_auth_user');
        localStorage.removeItem('profsur_session_token');
      }
    });
    return () => { active = false; };
  }, [peerReviewReturn]);

  const handleLoginSuccess = (user: AuthUser, token: string) => {
    sessionAttempt.current += 1;
    setAuthUser(user);
    setSessionToken(token);
    localStorage.setItem('profsur_auth_user', JSON.stringify(user));
    localStorage.setItem('profsur_session_token', token);
    if (peerReviewReturn) {
      window.location.replace(peerReviewReturn);
      return;
    }
    setWorkspace('gateway');
  };

  const handleLogout = async () => {
    const attempt = ++sessionAttempt.current;
    await apiLogout(sessionToken);
    if (sessionAttempt.current !== attempt) return;
    setAuthUser(null);
    setSessionToken(null);
    localStorage.removeItem('profsur_auth_user');
    localStorage.removeItem('profsur_session_token');
    setWorkspace('gateway');
  };

  // ── 1. LOGIN SCREEN ──
  if (!authUser) {
    return (
      <div className="min-h-screen bg-[#060b13] flex items-center justify-center p-4 relative overflow-hidden select-none">
        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[800px] h-[400px] bg-cyan-500/10 blur-[120px] rounded-full pointer-events-none" />
        <div className="absolute bottom-0 right-0 w-[500px] h-[400px] bg-indigo-500/10 blur-[100px] rounded-full pointer-events-none" />
        <div className="absolute bottom-0 left-0 w-[500px] h-[400px] bg-emerald-500/8 blur-[100px] rounded-full pointer-events-none" />

        <AuthCard onLoginSuccess={handleLoginSuccess} />
      </div>
    );
  }

  // ── 2. OPERATIONAL WORKSPACE GATEWAY ──
  if (workspace === 'gateway') {
    return (
      <div className="min-h-screen bg-[#060b13] text-slate-100 flex flex-col">
        <UnifiedTopHeader
          user={authUser}
          activePanel={activePanel}
          onChangePanel={setActivePanel}
          theme={theme}
          onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
          onSwitchWorkspace={() => setWorkspace('gateway')}
          onLogout={handleLogout}
        />
        <WorkspaceGateway
          user={authUser}
          onSelectCMIE={() => setWorkspace('cmie')}
          onLogout={handleLogout}
        />
      </div>
    );
  }

  // ── 3. CMIE PUBLIC UNIVERSE WORKSPACE (OPTION A) ──
  return (
    <div className="min-h-screen bg-[#060b13] text-slate-100 flex flex-col pt-16">
      <UnifiedTopHeader
        user={authUser}
        activePanel={activePanel}
        onChangePanel={setActivePanel}
        theme={theme}
        onToggleTheme={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
        onSwitchWorkspace={() => setWorkspace('gateway')}
        onLogout={handleLogout}
      />

      <div className="flex-1 flex overflow-hidden">
        {/* Left Sidebar */}
        <CollapsibleSidebar
          activeStudio={activeStudio}
          onSelectStudio={setActiveStudio}
          activePanel={activePanel}
          onChangePanel={setActivePanel}
          yearMin={yearMin}
          yearMax={yearMax}
          onChangeYearMax={setYearMax}
          onSwitchWorkspace={() => setWorkspace('gateway')}
          lifeStageFilter={lifeStageFilter}
          onChangeLifeStageFilter={setLifeStageFilter}
          eventPeriods={eventPeriods}
          onChangeEventPeriods={setEventPeriods}
          citationsOn={citationsOn}
          onChangeCitationsOn={setCitationsOn}
          theme={theme}
        />

        {/* Main Content Area */}
        <main className="flex-1 bg-[#060b13] p-6 overflow-y-auto">
          {/* Top Macro Telemetry KPI Strip */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 shadow-sm hover:border-cyan-500/30 transition-all">
              <div className="flex items-center justify-between text-slate-400 text-xs font-semibold uppercase tracking-wider">
                <span>Total Listed Universe</span>
                <Layers className="w-4 h-4 text-cyan-400" />
              </div>
              <div className="text-2xl font-black text-white font-mono mt-1">8,677</div>
              <div className="flex items-center gap-1.5 mt-1 text-[11px] text-emerald-400 font-semibold">
                <ArrowUpRight className="w-3.5 h-3.5" />
                <span>Prowess Indian Equities (2001–2025)</span>
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 shadow-sm hover:border-cyan-500/30 transition-all">
              <div className="flex items-center justify-between text-slate-400 text-xs font-semibold uppercase tracking-wider">
                <span>Mean Book Leverage</span>
                <TrendingUp className="w-4 h-4 text-indigo-400" />
              </div>
              <div className="text-2xl font-black text-white font-mono mt-1">20.7%</div>
              <div className="text-[11px] text-slate-400 mt-1">
                <span>Total Debt / Total Assets (SD = 38.6%)</span>
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 shadow-sm hover:border-cyan-500/30 transition-all">
              <div className="flex items-center justify-between text-slate-400 text-xs font-semibold uppercase tracking-wider">
                <span>Median Leverage</span>
                <Shield className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-2xl font-black text-cyan-400 font-mono mt-1">15.1%</div>
              <div className="text-[11px] text-emerald-400 mt-1 flex items-center gap-1">
                <span>50th Percentile (Right-Skewed)</span>
              </div>
            </div>

            <div className="bg-[#0d1527] border border-white/10 rounded-xl p-4 shadow-sm hover:border-cyan-500/30 transition-all">
              <div className="flex items-center justify-between text-slate-400 text-xs font-semibold uppercase tracking-wider">
                <span>Mature Cash Cows</span>
                <Award className="w-4 h-4 text-amber-400" />
              </div>
              <div className="text-2xl font-black text-amber-400 font-mono mt-1">52.4%</div>
              <div className="text-[11px] text-amber-500/80 mt-1">
                <span>Dickinson (+, -, -) cash flow vector</span>
              </div>
            </div>
          </div>

          {/* Dynamic Analytical Studio Canvas */}
          {activeStudio === 'dashboard' && (
            <>
            <ExecutiveHealthDashboard
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
            <section aria-label="Annual company financial bridges" className="space-y-4">
              <h3 className="text-lg font-semibold">Annual company financial bridges</h3>
              <AnnualChartControls panel={activePanel} showCompany />
              <AnnualCompanyCharts panel={activePanel} companyCode={chartCompanyCode} yearMin={yearMin} yearMax={yearMax} theme={theme} view="dashboard" />
              <ChartNotice title="Revenue-to-margin bridge" detail="The full bridge requires verified revenue, operating expenses and margin inputs on the same statement basis." />
              <ChartNotice title="Capital allocation flows" detail="An allocation Sankey requires reported source-to-use flows. Annual financials supply net cash flows by activity." />
            </section>
            </>
          )}

          {activeStudio === 'data_explorer' && (
            <EnterpriseDataExplorer
              key={activePanel}
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'benchmarks' && (
            <>
            <SectorPeerBenchmarks
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
            <AnnualPeerCharts panel={activePanel} yearMin={yearMin} yearMax={yearMax} theme={theme} />
            </>
          )}

          {activeStudio === 'life_stage_dynamics' && (
            <LifeStageDynamics
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'transitions' && (
            <StageTransitions
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'econometrics' && (
            <PanelEconometricsStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'advanced_econ' && (
            <AdvancedEconometricsStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'workbench' && (
            <EconometricsWorkbenchStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'scenarios' && (
            <ScenarioStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'stata_studio' && (
            <StataStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'company_financing' && (
            <CompanyFinancingStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
            />
          )}

          {activeStudio === 'covenant_headroom' && (
            <CovenantHeadroomStudio activePanel={activePanel} />
          )}

          {activeStudio === 'ml_models' && (
            <MLModelsStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'forecasting' && (
            <>
            <AnnualLeverageDiagnostics panel={activePanel} yearMin={yearMin} yearMax={yearMax} theme={theme} />
            <ForecastingStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
            </>
          )}

          {activeStudio === 'clustering' && (
            <ClusteringStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'ai_assistant' && (
            <AIAssistantStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              username={authUser?.username}
              userRole={authUser?.role}
            />
          )}

          {(activeStudio === 'workspace_admin_hub' || activeStudio === 'admin_activity' || activeStudio === 'settings') && (
            <WorkspaceAdminHub
              activePanel={activePanel}
              username={authUser?.username}
              userRole={authUser?.role}
              theme={theme}
              onChangeTheme={setTheme}
              citationsOn={citationsOn}
              onChangeCitationsOn={setCitationsOn}
              onSwitchWorkspaceGateway={() => setWorkspace('gateway')}
              onLaunchPromptInAI={() => setActiveStudio('ai_assistant')}
            />
          )}

          {activeStudio === 'interaction_effects' && (
            <InteractionEffectsStudio
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
            />
          )}

          {activeStudio === 'board_deck' && (
            <BoardDeckStudio
              username={authUser?.username}
              initialCompanyCode={selectedBoardCompany}
            />
          )}

          {activeStudio === 'company_navigator' && (
            <CompanyNavigatorStudio
              initialCompanyCode={selectedBoardCompany}
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              theme={theme}
              onOpenAnnualLedger={() => setActiveStudio('data_explorer')}
              onOpenBoardDeck={(code) => {
                setSelectedBoardCompany(code);
                setActiveStudio('board_deck');
              }}
            />
          )}

          {activeStudio === 'overview' && (
            <PlatformOverview
              activePanel={activePanel}
              yearMin={yearMin}
              yearMax={yearMax}
              lifeStageFilter={lifeStageFilter}
              onNavigateStudio={(studioId) => setActiveStudio(studioId)}
            />
          )}

          {activeStudio !== 'dashboard' &&
            activeStudio !== 'overview' &&
            activeStudio !== 'data_explorer' &&
            activeStudio !== 'benchmarks' &&
            activeStudio !== 'life_stage_dynamics' &&
            activeStudio !== 'transitions' &&
            activeStudio !== 'econometrics' &&
            activeStudio !== 'advanced_econ' &&
            activeStudio !== 'workbench' &&
            activeStudio !== 'interaction_effects' &&
            activeStudio !== 'scenarios' &&
            activeStudio !== 'stata_studio' &&
            activeStudio !== 'company_financing' &&
            activeStudio !== 'covenant_headroom' &&
            activeStudio !== 'ml_models' &&
            activeStudio !== 'forecasting' &&
            activeStudio !== 'clustering' &&
            activeStudio !== 'ai_assistant' &&
            activeStudio !== 'board_deck' &&
            activeStudio !== 'company_navigator' &&
            activeStudio !== 'workspace_admin_hub' &&
            activeStudio !== 'admin_activity' &&
            activeStudio !== 'settings' && (
            <div className="bg-[#0d1527] border border-white/10 rounded-2xl p-8 shadow-xl text-center">
              <BookOpen className="w-10 h-10 text-cyan-400 mx-auto mb-3" />
              <h3 className="text-xl font-bold text-white mb-1 capitalize">
                {activeStudio.replace(/_/g, ' ')} Studio
              </h3>
              <p className="text-xs text-slate-400 max-w-md mx-auto mb-4">
                This studio is scheduled for Phase-by-Phase porting from Streamlit into React 19 on Port 5175.
              </p>
              <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-indigo-500/10 border border-indigo-500/30 text-indigo-300 text-xs font-mono">
                <span>Phase Roadmap Active &middot; Backend Connected to Port 8000</span>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
}
