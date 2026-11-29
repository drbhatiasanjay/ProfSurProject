/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_BUNDLE_VERSION?: string;
  readonly VITE_BUNDLE_BUILT_AT?: string;
  readonly VITE_BUNDLE_COMMIT?: string;
  readonly VITE_PROFSUR_VERSION?: string;
  readonly VITE_YASH_VERSION?: string;
  readonly VITE_KG_VERSION?: string;
  readonly VITE_GATEWAY_URL?: string;
  readonly VITE_PRE_IPO_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
