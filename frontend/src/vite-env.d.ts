/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_API_BASE?: string
  readonly VITE_KEYCLOAK_URL?: string
  readonly VITE_KEYCLOAK_REALM?: string
  readonly VITE_MAP_TILE_URL?: string
  readonly VITE_APP_VERSION?: string
  readonly VITE_FILE_MAX_MB?: string
  /** H1: the prefix the apps are served under, e.g. "/erickshaw" in production. */
  readonly VITE_BASE_PATH?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
