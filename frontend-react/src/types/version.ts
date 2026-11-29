/**
 * Multi-Module Version Telemetry Contracts
 * Conforms to ARCH-PLAN-2026-VER-02
 */

export interface BundleTelemetry {
  release_id: string;
  revision_suffix: string;
  built_at_utc: string;
  environment: 'local' | 'production';
  region: string;
}

export interface ProfSurModuleTelemetry {
  name: string;
  version: string;
  released_at_utc: string;
  commit: string;
  db_baseline: {
    tables: number;
    sha256: string;
  };
  capabilities: string[];
}

export interface Yash224ModuleTelemetry {
  name: string;
  version: string;
  released_at_utc: string;
  commit: string;
  market_feed: string;
  filing_basis: string;
  capabilities: string[];
}

export interface KGModuleTelemetry {
  name: string;
  version: string;
  released_at_utc: string;
  commit: string;
  ontology_standard: string;
  formula_lineages: number;
  cypher_queries: number;
  shacl_validation: string;
}

export interface VersionTelemetry {
  bundle: BundleTelemetry;
  modules: {
    profsur: ProfSurModuleTelemetry;
    yash224: Yash224ModuleTelemetry;
    kg: KGModuleTelemetry;
  };
}
