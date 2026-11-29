import React, { useRef, useEffect } from 'react';
import Plotly from 'plotly.js-dist-min';

export interface PlotlyChartProps {
  data: any[];
  layout: any;
  config?: any;
  style?: React.CSSProperties;
  className?: string;
}

export const PlotlyChart: React.FC<PlotlyChartProps> = ({
  data,
  layout,
  config,
  style,
  className,
}) => {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!chartRef.current) return;
    Plotly.react(chartRef.current, data, layout, {
      responsive: true,
      displayModeBar: true,
      displaylogo: false,
      modeBarButtonsToRemove: ['lasso2d', 'select2d'],
      ...config,
    });

    const onResize = () => {
      const chart = chartRef.current;
      if (chart?.isConnected && chart.offsetWidth > 0 && chart.offsetHeight > 0) {
        void Plotly.Plots.resize(chart);
      }
    };
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, [data, layout, config]);

  return <div ref={chartRef} style={{ width: '100%', ...style }} className={className} />;
};
