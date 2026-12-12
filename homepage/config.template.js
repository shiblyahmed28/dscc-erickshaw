/* Runtime configuration for the public homepage (H1).
 *
 * This file is a **template**: the container renders it with envsubst when it starts, so one build
 * works in development (the citizen portal's root) and in production
 * (https://spectrumbd.net/erickshaw/). It is **never** edited by hand — the generated `config.js`
 * is what the browser reads.
 *
 * Every internal link in the homepage is relative or built from HOME_BASE_PATH, so the same files
 * work under any prefix.
 */
window.HOME_CONFIG = {
  /** The prefix the homepage is served under: "/" in dev, "/erickshaw/" in production. */
  BASE_PATH: "${HOME_BASE_PATH}",
  /** The citizen portal: the dev origin, or the prefix-relative path in production. */
  CITIZEN_URL: "${HOME_CITIZEN_URL}",
  /** The officer portal. */
  OFFICER_URL: "${HOME_OFFICER_URL}",
  /** The citizen sign-up page, relative to the citizen portal. */
  SIGNUP_PATH: "${HOME_SIGNUP_PATH}",
  /** The apply link, with "{citizen}" and "{kind}" replaced. */
  APPLY_URL_TEMPLATE: "${HOME_APPLY_URL_TEMPLATE}",
  /** The language the page starts in when the visitor has no stored choice. */
  DEFAULT_LANG: "${HOME_DEFAULT_LANG}",
  /** The style the page starts in: classic, nothi or poth. `?ui=` and the administrator's choice
   * (the appearance API) override it; js/ui.js reads it. */
  UI: "${HOME_UI}",
};
