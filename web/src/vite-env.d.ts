/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Cesium ion access token for the 3D globe view, from web/.env.local (git-ignored). Read-only
   *  scope, restricted to the site's URLs in the ion dashboard: it ships inside the page. */
  readonly VITE_CESIUM_ION_TOKEN?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
