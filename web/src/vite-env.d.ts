/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Cesium ion access token for the 3D globe view, from web/.env.local (git-ignored). Read-only
   *  scope, restricted to the site's URLs in the ion dashboard: it ships inside the page. */
  readonly VITE_CESIUM_ION_TOKEN?: string;
  /** "1" builds the Ask the atlas panel in; unset leaves it out and adds no network call. */
  readonly VITE_ASK?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}
