import { useState, useEffect } from 'react';
import type { VersionTelemetry } from '../types/version';

const DEFAULT_TELEMETRY: VersionTelemetry = {
  bundle: {
    release_id: import.meta.env.VITE_BUNDLE_VERSION || 'v2026.11.27-2315',
    revision_suffix: 'r20261127-231512-fcdc027e',
    built_at_utc: import.meta.env.VITE_BUNDLE_BUILT_AT || '2026-11-27T17:45:00Z',
    environment: (window.location.hostname === 'localhost' || window.location.hostname === '127.0.0.1') ? 'local' : 'production',
    region: 'us-east1',
  },
  modules: {
    profsur: {
      name: 'ProfSur CMIE Corporate Finance',
      version: import.meta.env.VITE_PROFSUR_VERSION || 'v4.2.0',
      released_at_utc: '2026-11-27T10:53:06Z',
      commit: import.meta.env.VITE_BUNDLE_COMMIT || 'fcdc027e',
      db_baseline: {
        tables: 34,
        sha256: '31bf487868d8d9a7',
      },
      capabilities: ['Panel Econometrics', 'Dickinson Life-Cycle', 'Covenant Headroom', 'Stata Studio'],
    },
    yash224: {
      name: 'Yash224 Pre-IPO Diligence Terminal',
      version: import.meta.env.VITE_YASH_VERSION || 'v3.5.2',
      released_at_utc: '2026-11-27T20:04:38Z',
      commit: '7b31a89c',
      market_feed: 'NSE Primary Feed & Bhavcopy',
      filing_basis: 'SEBI (RA) 2014 Statutory DRHP',
      capabilities: ['Valuation Football Field', 'EV Waterfall', 'Stress Heatmaps', 'Peer Multiples'],
    },
    kg: {
      name: 'FIBO Knowledge Graph & Ontology Workbench',
      version: import.meta.env.VITE_KG_VERSION || 'v2.4.0',
      released_at_utc: '2026-11-27T20:04:38Z',
      commit: import.meta.env.VITE_BUNDLE_COMMIT || 'fcdc027e',
      ontology_standard: 'FIBO 2.0 / SEBI DRHP Schema',
      formula_lineages: 84,
      cypher_queries: 25,
      shacl_validation: 'Strict W3C',
    },
  },
};

export function useVersionTelemetry(): { telemetry: VersionTelemetry; isLive: boolean } {
  const [telemetry, setTelemetry] = useState<VersionTelemetry>(DEFAULT_TELEMETRY);
  const [isLive, setIsLive] = useState<boolean>(false);

  useEffect(() => {
    let isMounted = true;
    fetch('/api/version')
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json();
      })
      .then((data: VersionTelemetry) => {
        if (isMounted && data?.bundle && data?.modules) {
          setTelemetry(data);
          setIsLive(true);
        }
      })
      .catch(() => {
        // Fallback silently to baked build constants
      });

    return () => {
      isMounted = false;
    };
  }, []);

  return { telemetry, isLive };
}
