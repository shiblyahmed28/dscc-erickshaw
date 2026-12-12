/* The style of the public homepage (X12.6): classic (site.css only), City File (nothi) or Path
 * (poth). Loaded synchronously in the head so the page never shows the wrong style first.
 *
 * Which one: `?ui=` (kept for this tab), else the one chosen by the administrator
 * (`GET api/v1/core/appearance/`, same origin), else `HOME_UI` of config.js, else classic. The
 * published colours of the style come from `api/v1/public/appearance.css` and are linked after the
 * style's own stylesheet. No third-party request. A failure of the API leaves the configured style.
 */
(function () {
  "use strict";

  var CONFIG = window.HOME_CONFIG || {};
  var STYLES = ["classic", "nothi", "poth"];
  var KEY = "dscc.home.ui";
  var script = document.currentScript;
  var root =
    script && script.src ? script.src.replace(/js\/ui\.js(\?.*)?$/, "") : "";
  var apiBase = String(CONFIG.BASE_PATH || "/");
  if (apiBase.charAt(apiBase.length - 1) !== "/") apiBase += "/";

  function known(value) {
    return STYLES.indexOf(value) >= 0;
  }

  function remembered() {
    try {
      return window.sessionStorage.getItem(KEY);
    } catch (e) {
      return null;
    }
  }

  function remember(value) {
    try {
      window.sessionStorage.setItem(KEY, value);
    } catch (e) {
      /* a blocked store only means the choice is not kept */
    }
  }

  function apply(style) {
    var html = document.documentElement;
    html.setAttribute("data-ui", style);
    var old = document.querySelectorAll("link[data-ui-css]");
    for (var i = 0; i < old.length; i += 1)
      old[i].parentNode.removeChild(old[i]);
    if (style === "classic") return;
    var own = document.createElement("link");
    own.rel = "stylesheet";
    own.href = root + "css/" + style + ".css";
    own.setAttribute("data-ui-css", "");
    document.head.appendChild(own);
    var published = document.createElement("link");
    published.rel = "stylesheet";
    published.href = apiBase + "api/v1/public/appearance.css";
    published.setAttribute("data-ui-css", "");
    document.head.appendChild(published);
  }

  var asked = null;
  try {
    asked = new URLSearchParams(window.location.search).get("ui");
  } catch (e) {
    asked = null;
  }
  var chosen = known(asked) ? asked : known(remembered()) ? remembered() : null;
  if (known(asked)) remember(asked);

  apply(chosen || (known(CONFIG.UI) ? CONFIG.UI : "classic"));

  if (!chosen && window.fetch) {
    window
      .fetch(apiBase + "api/v1/core/appearance/", {
        headers: { Accept: "application/json" },
      })
      .then(function (r) {
        return r.ok ? r.json() : null;
      })
      .then(function (data) {
        // the same style again would reload its sheets and flash
        if (
          data &&
          known(data.default) &&
          data.default !== document.documentElement.getAttribute("data-ui")
        )
          apply(data.default);
      })
      .catch(function () {
        /* the configured style stays */
      });
  }
})();
