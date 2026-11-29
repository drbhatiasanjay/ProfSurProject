import React, { useEffect, useRef, useState, useMemo } from 'react';
import Plotly from 'plotly.js-dist-min';
import {
  Maximize2,
  Minimize2,
  Download,
  Calendar,
  Layers,
  HelpCircle,
  FileSpreadsheet,
  FileCode,
  Info,
  X,
  Database,
} from 'lucide-react';
import { getPlotlyThemeLayout, STANDARD_PLOTLY_CONFIG } from '../../utils/plotlyThemes';
import { getCrisisEventBands } from '../../utils/crisisBands';
import { FiscalInsightBox } from './FiscalInsightBox';

export interface AuditPointInfo {
  x: any;
  y: any;
  seriesName: string;
  pointIndex: number;
  customdata?: any;
}

export type UnitScale = 'raw' | 'cr' | 'lakh' | 'pct';

export interface FinancialChartFrameProps {
  title: string;
  subtitle?: string;
  data: Plotly.Data[];
  layoutOverrides?: Partial<Plotly.Layout>;
  height?: number;
  yearRange?: [number, number];
  theme?: 'dark' | 'light';
  showEventBands?: boolean;
  allowEventBandToggle?: boolean;
  allowUnitScaling?: boolean;
  unitScale?: UnitScale;
  onUnitScaleChange?: (scale: UnitScale) => void;
  findings?: string[];
  implications?: string[];
  methodologyCitation?: string;
  onExportCsv?: () => void;
  onPointClick?: (point: AuditPointInfo) => void;
  renderPointSource?: (point: AuditPointInfo) => React.ReactNode;
  sourceFilingInfo?: string;
  className?: string;
}

export const FinancialChartFrame: React.FC<FinancialChartFrameProps> = ({
  title,
  subtitle,
  data,
  layoutOverrides = {},
  height = 400,
  yearRange,
  theme = 'dark',
  showEventBands: initialEventBands = true,
  allowEventBandToggle = true,
  allowUnitScaling = false,
  unitScale = 'raw',
  onUnitScaleChange,
  findings = [],
  implications = [],
  methodologyCitation,
  onExportCsv,
  onPointClick,
  renderPointSource,
  sourceFilingInfo,
  className = '',
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [eventBandsActive, setEventBandsActive] = useState(initialEventBands);
  const [showInsights, setShowInsights] = useState(true);
  const [selectedPoint, setSelectedPoint] = useState<AuditPointInfo | null>(null);
  const [activeUnit, setActiveUnit] = useState<UnitScale>(unitScale);

  // Sync external unitScale prop if controlled
  useEffect(() => {
    setActiveUnit(unitScale);
  }, [unitScale]);

  // Scaled data generator if allowUnitScaling is enabled
  const processedData = useMemo(() => {
    if (!allowUnitScaling || activeUnit === 'raw') return data;

    return data.map((trace: any) => {
      if (!trace.y || !Array.isArray(trace.y)) return trace;
      const factor = activeUnit === 'cr' ? 1 / 10000000 : activeUnit === 'lakh' ? 1 / 100000 : 1;
      return {
        ...trace,
        y: trace.y.map((v: any) => (typeof v === 'number' ? v * factor : v)),
      };
    });
  }, [data, allowUnitScaling, activeUnit]);

  // Render / Update Plotly Chart with ResizeObserver and Point Click
  useEffect(() => {
    if (!containerRef.current) return;

    const baseLayout = getPlotlyThemeLayout({
      title: '', // Handled in frame header
      height: isFullscreen ? window.innerHeight - 180 : height,
      yearRange,
      theme,
    });

    const { shapes: eventShapes, annotations: eventAnnotations } = getCrisisEventBands(eventBandsActive);

    const mergedLayout: Partial<Plotly.Layout> = {
      ...baseLayout,
      ...layoutOverrides,
      shapes: [
        ...(baseLayout.shapes || []),
        ...eventShapes,
        ...((layoutOverrides as any).shapes || []),
      ],
      annotations: [
        ...(baseLayout.annotations || []),
        ...eventAnnotations,
        ...((layoutOverrides as any).annotations || []),
      ],
    };

    // Attach click handler for Fiscal.ai / Screener audit drawer
    const plotEl = containerRef.current as any;
    const handleClick = (eventData: any) => {
      if (eventData && eventData.points && eventData.points.length > 0) {
        const pt = eventData.points[0];
        const pointInfo: AuditPointInfo = {
          x: pt.x,
          y: pt.y,
          seriesName: pt.data?.name || `Series ${pt.curveNumber + 1}`,
          pointIndex: pt.pointIndex,
          customdata: pt.customdata,
        };
        setSelectedPoint(pointInfo);
        if (onPointClick) {
          onPointClick(pointInfo);
        }
      }
    };

    let active = true;
    void Plotly.react(plotEl, processedData, mergedLayout, { ...STANDARD_PLOTLY_CONFIG, responsive: false }).then(() => {
      if (active) plotEl.on('plotly_click', handleClick);
    });

    // High-precision ResizeObserver for robust layout reflow
    const resizeObserver = new ResizeObserver(() => {
      if (active && plotEl.isConnected && plotEl._fullLayout && plotEl.offsetWidth > 0 && plotEl.offsetHeight > 0) {
        void Plotly.Plots.resize(plotEl);
      }
    });

    resizeObserver.observe(containerRef.current);

    return () => {
      active = false;
      resizeObserver.disconnect();
      plotEl.removeListener?.('plotly_click', handleClick);
    };
  }, [processedData, layoutOverrides, height, yearRange, theme, eventBandsActive, isFullscreen, onPointClick]);

  // Fullscreen toggle handler
  const toggleFullscreen = () => {
    setIsFullscreen(!isFullscreen);
  };

  const fileSlug = title.toLowerCase().replace(/[^a-z0-9]/g, '_');
  const toolbarButton = `p-1.5 border rounded-lg transition-all cursor-pointer ${theme === 'dark'
    ? 'bg-white/5 hover:bg-white/10 border-white/10 text-slate-300'
    : 'bg-slate-50 hover:bg-slate-100 border-slate-300 text-slate-700'}`;

  // Direct PNG export trigger
  const handleDownloadPng = () => {
    if (containerRef.current) {
      Plotly.downloadImage(containerRef.current, {
        format: 'png',
        width: 1600,
        height: 900,
        filename: fileSlug,
      });
    }
  };

  // Direct SVG vector export trigger (Institutional benchmark)
  const handleDownloadSvg = () => {
    if (containerRef.current) {
      Plotly.downloadImage(containerRef.current, {
        format: 'svg',
        width: 1600,
        height: 900,
        filename: fileSlug,
      });
    }
  };

  // Default CSV Export implementation
  const handleExportCsv = () => {
    if (onExportCsv) {
      onExportCsv();
      return;
    }

    if (!processedData || processedData.length === 0) return;

    const headers = ['Series', 'X', 'Y', 'Unit'];
    const rows: string[] = [headers.join(',')];

    processedData.forEach((trace: any) => {
      const traceName = trace.name || 'Value';
      const xs = trace.x || [];
      const ys = trace.y || [];
      const len = Math.max(xs.length, ys.length);
      for (let i = 0; i < len; i++) {
        const xVal = xs[i] !== undefined ? `"${String(xs[i]).replace(/"/g, '""')}"` : '';
        const yVal = ys[i] !== undefined ? `"${String(ys[i]).replace(/"/g, '""')}"` : '';
        rows.push(`"${traceName}",${xVal},${yVal},"${activeUnit}"`);
      }
    });

    const blob = new Blob([rows.join('\n')], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = `${fileSlug}_data.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  const handleUnitToggle = (scale: UnitScale) => {
    setActiveUnit(scale);
    if (onUnitScaleChange) {
      onUnitScaleChange(scale);
    }
  };

  return (
    <div
      role="region"
      aria-label={title}
      className={`rounded-2xl border transition-all duration-150 relative ${
        theme === 'dark'
          ? 'bg-[#0d1527] border-white/10 shadow-lg text-slate-100'
          : 'bg-white border-slate-200 shadow-md text-slate-900'
      } ${
        isFullscreen
          ? 'fixed inset-0 z-50 p-6 overflow-y-auto flex flex-col bg-[#060b13]'
          : 'p-5 mb-6'
      } ${className}`}
    >
      {/* ── Frame Top Bar ── */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-white/5 pb-3.5 mb-2">
        <div>
          <h3 className="text-base font-bold tracking-tight flex items-center gap-2">
            <span>{title}</span>
            {allowUnitScaling && (
              <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 uppercase">
                {activeUnit}
              </span>
            )}
          </h3>
          {subtitle && (
            <p className={`text-xs mt-0.5 leading-relaxed font-normal ${theme === 'dark' ? 'text-slate-400' : 'text-slate-600'}`}>
              {subtitle}
            </p>
          )}
        </div>

        {/* ── Action Toolbar (Koyfin / Screener Companion) ── */}
        <div className="flex items-center gap-2 self-end sm:self-auto flex-wrap">
          {/* Unit Scale Selector */}
          {allowUnitScaling && (
            <div className="flex items-center bg-white/5 rounded-lg border border-white/10 p-0.5 text-[11px] font-mono">
              <button
                type="button"
                onClick={() => handleUnitToggle('raw')}
                className={`px-2 py-0.5 rounded ${activeUnit === 'raw' ? 'bg-cyan-500/30 text-cyan-300 font-bold' : 'text-slate-400 hover:text-white'}`}
                title="Raw values"
              >
                Raw
              </button>
              <button
                type="button"
                onClick={() => handleUnitToggle('cr')}
                className={`px-2 py-0.5 rounded ${activeUnit === 'cr' ? 'bg-cyan-500/30 text-cyan-300 font-bold' : 'text-slate-400 hover:text-white'}`}
                title="Scaled to ₹ Crores (10^7)"
              >
                ₹ Cr
              </button>
              <button
                type="button"
                onClick={() => handleUnitToggle('lakh')}
                className={`px-2 py-0.5 rounded ${activeUnit === 'lakh' ? 'bg-cyan-500/30 text-cyan-300 font-bold' : 'text-slate-400 hover:text-white'}`}
                title="Scaled to ₹ Lakhs (10^5)"
              >
                ₹ Lakh
              </button>
            </div>
          )}

          {allowEventBandToggle && (
            <button
              onClick={() => setEventBandsActive(!eventBandsActive)}
              title="Toggle Crisis Overlays (GFC, IBC, COVID)"
              className={`px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition-all flex items-center gap-1.5 cursor-pointer ${
                eventBandsActive
                  ? 'bg-indigo-500/20 border-indigo-500/40 text-indigo-300'
                  : 'bg-white/5 border-white/10 text-slate-400 hover:bg-white/10'
              }`}
            >
              <Calendar className="w-3.5 h-3.5" />
              <span>Crisis Bands</span>
            </button>
          )}

          {findings.length > 0 && (
            <button
              onClick={() => setShowInsights(!showInsights)}
              title="Toggle Fiscal Insight Box"
              className={`px-2.5 py-1 text-[11px] font-semibold rounded-lg border transition-all flex items-center gap-1.5 cursor-pointer ${
                showInsights
                  ? 'bg-cyan-500/20 border-cyan-500/40 text-cyan-300'
                  : 'bg-white/5 border-white/10 text-slate-400 hover:bg-white/10'
              }`}
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span>Insights</span>
            </button>
          )}

          <button
            onClick={handleExportCsv}
            title="Export Underlying Data to CSV"
            className={toolbarButton}
          >
            <FileSpreadsheet className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={handleDownloadSvg}
            title="Download Vector Graphic as SVG"
            className={toolbarButton}
          >
            <FileCode className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={handleDownloadPng}
            title="Download Chart as PNG"
            className={toolbarButton}
          >
            <Download className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={toggleFullscreen}
            title={isFullscreen ? 'Exit Fullscreen' : 'View Fullscreen'}
            className={toolbarButton}
          >
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* ── Plotly Canvas Mount Point ── */}
      <div className="relative w-full flex-1 min-h-[300px]">
        <div ref={containerRef} className="w-full h-full" />

        {/* ── Interactive Fiscal.ai Audit Drawer ── */}
        {selectedPoint && (
          <div className="absolute bottom-3 right-3 max-w-sm bg-slate-900/95 border border-cyan-500/40 backdrop-blur-md rounded-xl p-3 shadow-2xl z-20 text-xs text-slate-200 animate-in fade-in slide-in-from-bottom-2">
            <div className="flex items-center justify-between border-b border-white/10 pb-1.5 mb-2">
              <span className="font-bold text-cyan-400 flex items-center gap-1.5 font-mono">
                <Database className="w-3.5 h-3.5" />
                Data Point Audit
              </span>
              <button
                onClick={() => setSelectedPoint(null)}
                aria-label="Close data point audit"
                className="text-slate-400 hover:text-white p-0.5 rounded cursor-pointer"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
            <div className="space-y-1 font-mono text-[11px]">
              <div className="flex justify-between">
                <span className="text-slate-400">Series:</span>
                <span className="text-white font-semibold">{selectedPoint.seriesName}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Period / X:</span>
                <span className="text-cyan-300">{String(selectedPoint.x)}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-slate-400">Value / Y:</span>
                <span className="text-emerald-400 font-bold">
                  {typeof selectedPoint.y === 'number'
                    ? selectedPoint.y.toLocaleString(undefined, { maximumFractionDigits: 4 })
                    : String(selectedPoint.y)}
                </span>
              </div>
              {sourceFilingInfo && (
                <div className="border-t border-white/5 pt-1 mt-1 text-[10px] text-slate-400 font-sans">
                  <span className="text-slate-400">Source: </span>
                  {sourceFilingInfo}
                </div>
              )}
              {renderPointSource?.(selectedPoint)}
            </div>
          </div>
        )}
      </div>

      {/* ── Fiscal.ai / Academic Insights Drawer ── */}
      {showInsights && findings.length > 0 && (
        <FiscalInsightBox
          findings={findings}
          implications={implications}
          methodologyCitation={methodologyCitation}
        />
      )}
    </div>
  );
};
