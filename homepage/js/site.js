/* The public homepage of the DSCC E-Rickshaw system (H1).
 *
 * One script for every page: it loads the runtime config and the content JSON, renders the shared
 * header/menu/footer, applies the language, and fills the page's own sections.
 *
 * Rules this file keeps to:
 * - **No framework and no build step.** Plain ES2020, the browser's own fetch.
 * - **Every internal link is relative or built from the base path**, so the same files work at "/" and
 *   under "/erickshaw/".
 * - **No third-party request**: the only things fetched are same-origin JSON and JS.
 * - **The page works without localStorage** (a private window or a blocked storage): the choice is
 *   simply not remembered.
 */
(function () {
  "use strict";

  var CONFIG = window.HOME_CONFIG || {};
  var BASE = normaliseBase(CONFIG.BASE_PATH);
  var LANGS = ["bn", "en"];
  var DEFAULT_LANG =
    LANGS.indexOf(CONFIG.DEFAULT_LANG) >= 0 ? CONFIG.DEFAULT_LANG : "bn";
  var STORAGE_KEY = "dscc.home.lang";

  var state = {
    lang: DEFAULT_LANG,
    content: {},
    config: CONFIG,
  };

  // ---------------------------------------------------------------- helpers

  /** A base path always starts and ends with a slash, so it can be joined safely. */
  function normaliseBase(path) {
    if (!path) return "/";
    var p = String(path);
    if (p.charAt(0) !== "/") p = "/" + p;
    if (p.charAt(p.length - 1) !== "/") p = p + "/";
    return p;
  }

  /** Join the base path with a relative path. */
  function base(path) {
    var p = String(path || "");
    if (p.charAt(0) === "/") return p; // an absolute path is used as it is
    return BASE + p;
  }

  /** Read a key out of the loaded content; Bangla is the fallback for a missing key. */
  function t(key) {
    var value = dig(state.content[state.lang], key);
    if (value === undefined || value === null || value === "") {
      value = dig(state.content.bn, key);
    }
    return value === undefined || value === null ? "" : String(value);
  }

  /** Read a dotted key out of an object. */
  function dig(obj, key) {
    if (!obj) return undefined;
    var parts = String(key).split(".");
    var cur = obj;
    for (var i = 0; i < parts.length; i += 1) {
      if (cur === null || typeof cur !== "object") return undefined;
      cur = cur[parts[i]];
    }
    return cur;
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (name) {
        var value = attrs[name];
        if (value === null || value === undefined || value === false) return;
        if (name === "class") node.className = value;
        else if (name === "html") node.innerHTML = value;
        else if (name === "text") node.textContent = value;
        else if (name.slice(0, 2) === "on")
          node.addEventListener(name.slice(2), value);
        else node.setAttribute(name, value === true ? name : String(value));
      });
    }
    (children || []).forEach(function (child) {
      if (child === null || child === undefined) return;
      node.appendChild(
        typeof child === "string" ? document.createTextNode(child) : child,
      );
    });
    return node;
  }

  /** Load a JSON file from the same origin. A failure gives an empty object, never an exception. */
  function loadJson(name) {
    return fetch(base("content/" + name), { credentials: "same-origin" })
      .then(function (resp) {
        if (!resp.ok) throw new Error(name + ": " + resp.status);
        return resp.json();
      })
      .catch(function () {
        return {};
      });
  }

  /** The stored language, if any. A blocked storage is not an error. */
  function storedLang() {
    try {
      var value = window.localStorage.getItem(STORAGE_KEY);
      return LANGS.indexOf(value) >= 0 ? value : null;
    } catch (err) {
      return null;
    }
  }

  function rememberLang(lang) {
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch (err) {
      /* storage is blocked: the page still works, the choice is simply not remembered */
    }
  }

  // ---------------------------------------------------------------- the icons

  /* The icons are inline SVG written for this site: no icon library and no third-party artwork. */
  var ICONS = {
    erickshaw:
      '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 16V9l3-3h9l3 4v6"/><path d="M4 9h16"/><circle cx="8" cy="17" r="2"/><circle cx="17" cy="17" r="2"/><path d="M10 17h5"/></svg>',
    driving:
      '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M7 9h4M7 13h2M13 10h4M13 14h4"/><circle cx="7" cy="16" r="1"/><circle cx="17" cy="16" r="1"/></svg>',
    manufacturer:
      '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 20V9l6 4V9l6 4V6h6v14z"/></svg>',
    garage:
      '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 20V9l9-5 9 5v11"/><path d="M7 20v-6h10v6"/><path d="M7 17h10"/></svg>',
    track:
      '<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/><path d="M8 11h6M11 8v6"/></svg>',
  };

  // ---------------------------------------------------------------- the shell

  var MENU = [
    { key: "home", href: "" },
    { key: "services", href: "pages/services.html" },
    { key: "fees", href: "pages/fees.html" },
    { key: "notices", href: "pages/notices.html" },
    { key: "faq", href: "pages/faq.html" },
    { key: "contact", href: "pages/contact.html" },
    { key: "address", href: "pages/address.html" },
  ];

  /** The header, the menu bar and the footer are built here so no page repeats the markup. */
  function buildShell() {
    var page = document.body.getAttribute("data-page") || "";

    // the top bar
    var topbar = el("div", { class: "topbar" }, [
      el("div", { class: "wrap" }, [
        el("span", { class: "topbar-date", "data-i18n": "topbar.date" }, [
          new Date().toLocaleDateString(
            state.lang === "bn" ? "bn-BD" : "en-GB",
            {
              year: "numeric",
              month: "long",
              day: "numeric",
            },
          ),
        ]),
        el(
          "a",
          { href: base("pages/contact.html"), "data-i18n": "topbar.help" },
          [],
        ),
        el(
          "button",
          {
            class: "lang-switch",
            type: "button",
            id: "lang-switch",
            "data-i18n": "topbar.language",
          },
          [],
        ),
      ]),
    ]);

    // the brand
    var brand = el("header", { class: "brand" }, [
      el("div", { class: "wrap" }, [
        el("img", {
          class: "brand-logo",
          src: base("assets/logo.png"),
          alt: "",
          "data-i18n-alt": "brand.logo_alt",
          width: "72",
          height: "72",
        }),
        el("div", { class: "brand-text" }, [
          el("h1", { "data-i18n": "brand.title" }, []),
          el("p", { "data-i18n": "brand.subtitle" }, []),
        ]),
      ]),
    ]);

    // the menu
    var items = MENU.map(function (item) {
      var current = page === item.key ? " page" : "";
      return el("li", { class: "menu-item" + current }, [
        el(
          "a",
          {
            href: base(item.href),
            "data-i18n": "menu." + item.key,
            "aria-current": page === item.key ? "page" : null,
          },
          [],
        ),
      ]);
    });
    items.push(
      el("li", { class: "menu-signin" }, [
        el(
          "a",
          { href: base("pages/signin.html"), "data-i18n": "menu.signin" },
          [],
        ),
      ]),
    );
    var menu = el("nav", { class: "menu", "aria-label": "Main menu" }, [
      el("div", { class: "wrap" }, [el("ul", {}, items)]),
    ]);

    // the footer
    var footer = el("footer", { class: "footer" }, [
      el("div", { class: "wrap" }, [
        el("div", { class: "footer-grid" }, [
          el("div", {}, [
            el("h2", { "data-i18n": "footer.quick_links" }, []),
            el("ul", {}, [
              el("li", {}, [
                el("a", { href: base(""), "data-i18n": "menu.home" }, []),
              ]),
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/services.html"),
                    "data-i18n": "menu.services",
                  },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  { href: base("pages/fees.html"), "data-i18n": "menu.fees" },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/notices.html"),
                    "data-i18n": "menu.notices",
                  },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  { href: base("pages/faq.html"), "data-i18n": "menu.faq" },
                  [],
                ),
              ]),
            ]),
          ]),
          el("div", {}, [
            el("h2", { "data-i18n": "footer.services_title" }, []),
            el("ul", {}, [
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/services.html#erickshaw"),
                    "data-i18n": "services.erickshaw_title",
                  },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/services.html#driving"),
                    "data-i18n": "services.driving_title",
                  },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/services.html#manufacturer"),
                    "data-i18n": "services.manufacturer_title",
                  },
                  [],
                ),
              ]),
              el("li", {}, [
                el(
                  "a",
                  {
                    href: base("pages/services.html#garage"),
                    "data-i18n": "services.garage_title",
                  },
                  [],
                ),
              ]),
            ]),
          ]),
          el("div", {}, [
            el("h2", { "data-i18n": "menu.contact" }, []),
            el(
              "address",
              { class: "footer-address", id: "footer-address" },
              [],
            ),
            el("p", { id: "footer-hotline" }, []),
            el("p", {}, [
              el(
                "a",
                {
                  href: base("pages/address.html"),
                  "data-i18n": "menu.address",
                },
                [],
              ),
            ]),
          ]),
        ]),
        el("div", { class: "footer-bottom" }, [
          el("p", { "data-i18n": "footer.copyright" }, []),
          el("p", { class: "footer-demo" }, [
            el("span", { "data-i18n": "footer.demo" }, []),
            el("span", {}, [document.createTextNode(" — ")]),
            el("span", { "data-i18n": "footer.demo_text" }, []),
          ]),
        ]),
      ]),
    ]);

    var host = document.getElementById("site-header");
    if (host) {
      host.appendChild(topbar);
      host.appendChild(brand);
      host.appendChild(menu);
    }
    var foot = document.getElementById("site-footer");
    if (foot) foot.appendChild(footer);
  }

  // ---------------------------------------------------------------- the pages

  /** The link to the citizen portal for a service. */
  function applyUrl(kind) {
    var template = CONFIG.APPLY_URL_TEMPLATE || "{citizen}apply?kind={kind}";
    var citizen = CONFIG.CITIZEN_URL || base("citizen/");
    return String(template)
      .replace("{citizen}", citizen)
      .replace("{kind}", kind);
  }

  /** The link to the citizen's own applications (the "track" card). */
  function trackUrl() {
    var citizen = CONFIG.CITIZEN_URL || base("citizen/");
    return citizen + "applications";
  }

  /** The citizen sign-up link. */
  function signupUrl() {
    var citizen = CONFIG.CITIZEN_URL || base("citizen/");
    return citizen + (CONFIG.SIGNUP_PATH || "register");
  }

  /** A service card: the icon, the title, one line of text and the two buttons. */
  function serviceCard(kind, title, text, small) {
    return el("li", { class: "card" + (small ? " card-small" : "") }, [
      el("div", { class: "card-icon", html: ICONS[kind] || ICONS.track }),
      el("h3", { text: title }),
      el("p", { text: text }),
      el("div", { class: "card-actions" }, [
        el("a", {
          class: "btn btn-green",
          // the track card opens the citizen's applications, not a new application
          href: kind === "track" ? trackUrl() : applyUrl(kind),
          text:
            kind === "track" ? t("services.track_open") : t("services.apply"),
        }),
        el("a", {
          class: "btn btn-quiet",
          href: base("pages/services.html#" + kind),
          text: t("services.details"),
        }),
      ]),
    ]);
  }

  /** The five cards of the home page and of the sign-in page. */
  function renderServiceCards(host) {
    if (!host) return;
    [
      [
        "erickshaw",
        t("services.erickshaw_title"),
        t("services.erickshaw_text"),
      ],
      ["driving", t("services.driving_title"), t("services.driving_text")],
      [
        "manufacturer",
        t("services.manufacturer_title"),
        t("services.manufacturer_text"),
      ],
      ["garage", t("services.garage_title"), t("services.garage_text")],
    ].forEach(function (row) {
      host.appendChild(serviceCard(row[0], row[1], row[2], false));
    });
    host.appendChild(
      serviceCard(
        "track",
        t("services.track_title"),
        t("services.track_text"),
        true,
      ),
    );
  }

  /** The notice board. The newest five on the home page, all of them on the notices page. */
  function renderNotices(host, limit) {
    if (!host) return;
    var notices = state.content.notices && state.content.notices[state.lang];
    if (!notices || !notices.length) {
      host.appendChild(
        el("p", { class: "board-empty", "data-i18n": "notices.none" }, []),
      );
      return;
    }
    var list = el("ul", {});
    notices.slice(0, limit || notices.length).forEach(function (notice) {
      var title = notice.file
        ? el("a", {
            href: base("assets/notices/" + notice.file),
            text: notice.title,
          })
        : document.createTextNode(notice.title);
      list.appendChild(
        el("li", {}, [
          el("span", { class: "notice-date", text: notice.date }),
          title,
        ]),
      );
    });
    host.appendChild(list);
  }

  /** The fees table. */
  function renderFees(host) {
    if (!host) return;
    var fees = state.content.fees && state.content.fees[state.lang];
    if (!fees || !fees.rows) return;
    var body = el("tbody", {});
    fees.rows.forEach(function (row) {
      body.appendChild(
        el("tr", {}, [
          el("td", { text: row.service }),
          el("td", { class: "amount", text: row.amount }),
          el("td", { class: "amount", text: row.renewal }),
        ]),
      );
    });
    host.appendChild(
      el("div", { class: "table-wrap" }, [
        el("table", {}, [
          el("caption", { text: fees.note }),
          el("thead", {}, [
            el("tr", {}, [
              el("th", { scope: "col", "data-i18n": "fees_page.service" }, []),
              el("th", { scope: "col", "data-i18n": "fees_page.amount" }, []),
              el("th", { scope: "col", "data-i18n": "fees_page.renewal" }, []),
            ]),
          ]),
          body,
        ]),
      ]),
    );
  }

  /** The FAQ accordion. */
  function renderFaq(host) {
    if (!host) return;
    var faq = state.content.faq && state.content.faq[state.lang];
    if (!faq || !faq.length) return;
    faq.forEach(function (item) {
      var details = el("details", {}, [
        el("summary", { text: item.q }),
        el("p", { text: item.a }),
      ]);
      host.appendChild(details);
    });
  }

  /** The services page: one section per service. */
  function renderServiceDetails(host) {
    if (!host) return;
    var services = state.content.services && state.content.services[state.lang];
    if (!services || !services.services) return;
    services.services.forEach(function (service) {
      var section = el("section", { class: "section", id: service.kind }, []);
      section.appendChild(
        el("div", { class: "section-head" }, [
          el("h2", { text: service.title }),
          el("p", { text: service.summary }),
        ]),
      );

      var prose = el("div", { class: "prose" }, []);

      prose.appendChild(el("h3", { "data-i18n": "services_page.who" }, []));
      prose.appendChild(el("p", { text: service.who }));

      prose.appendChild(
        el("h3", { "data-i18n": "services_page.documents" }, []),
      );
      var docList = el("ul", {});
      service.documents.forEach(function (doc) {
        docList.appendChild(el("li", { text: doc }));
      });
      prose.appendChild(docList);

      prose.appendChild(
        el("h3", { "data-i18n": "services_page.steps_title" }, []),
      );
      var stepList = el("ol", {});
      service.steps.forEach(function (step) {
        stepList.appendChild(el("li", { text: step }));
      });
      prose.appendChild(stepList);

      prose.appendChild(el("h3", { "data-i18n": "services_page.fee" }, []));
      prose.appendChild(el("p", { text: service.fee }));
      prose.appendChild(el("p", { text: t("services_page.fee_note") }));

      section.appendChild(prose);
      section.appendChild(
        el("p", { style: "margin-top:1rem" }, [
          el("a", {
            class: "btn btn-green",
            href: applyUrl(service.kind),
            text: t("services_page.apply_now"),
          }),
        ]),
      );
      host.appendChild(section);
    });
  }

  /** The sign-in page: the two big choices. */
  function renderSignin(host) {
    if (!host) return;
    var grid = el("div", { class: "signin-grid" }, []);

    var citizen = el("div", { class: "signin-card" }, [
      el("h2", { "data-i18n": "signin.citizen_title" }, []),
      el("p", { "data-i18n": "signin.citizen_text" }, []),
      el("a", {
        class: "btn btn-green",
        href: CONFIG.CITIZEN_URL || base("citizen/"),
        text: t("signin.go"),
      }),
      el("a", { href: signupUrl(), text: t("signin.sign_up") }),
    ]);

    var officer = el("div", { class: "signin-card" }, [
      el("h2", { "data-i18n": "signin.officer_title" }, []),
      el("p", { "data-i18n": "signin.officer_text" }, []),
      el("a", {
        class: "btn btn-green",
        href: CONFIG.OFFICER_URL || base("officer/"),
        text: t("signin.go"),
      }),
    ]);

    grid.appendChild(citizen);
    grid.appendChild(officer);
    host.appendChild(grid);
  }

  /** The contact and the address: the values come from the content JSON, never from the markup. */
  function renderContact(host) {
    if (!host) return;
    var contact = state.content.contact && state.content.contact[state.lang];
    if (!contact) return;

    var dl = el("dl", {});
    [
      ["contact_page.hotline", contact.hotline],
      ["contact_page.email", contact.email],
      ["contact_page.office", contact.hours],
    ].forEach(function (row) {
      dl.appendChild(el("dt", { "data-i18n": row[0] }, []));
      dl.appendChild(el("dd", { text: row[1] }));
    });
    host.appendChild(dl);
    host.appendChild(el("p", { text: t("contact_page.form_note") }));
  }

  function renderAddress(host) {
    if (!host) return;
    var contact = state.content.contact && state.content.contact[state.lang];
    if (!contact) return;
    host.appendChild(
      el("p", {
        class: "lead",
        style: "font-size:1.05rem",
        text: contact.address,
      }),
    );
    host.appendChild(
      el("p", {}, [
        el("a", {
          href: contact.map_url,
          rel: "noopener noreferrer",
          target: "_blank",
          text: t("address_page.map_link"),
        }),
      ]),
    );
    host.appendChild(
      el("dl", {}, [
        el("dt", { "data-i18n": "address_page.hours" }, []),
        el("dd", { text: contact.hours }),
      ]),
    );
  }

  /** The footer address and hotline. */
  function renderFooterContact() {
    var contact = state.content.contact && state.content.contact[state.lang];
    if (!contact) return;
    var address = document.getElementById("footer-address");
    if (address) address.textContent = contact.address;
    var hotline = document.getElementById("footer-hotline");
    if (hotline) hotline.textContent = contact.hotline;
  }

  // ---------------------------------------------------------------- the language

  /** Put the text of every ``data-i18n`` element from the content. */
  function applyI18n() {
    var nodes = document.querySelectorAll("[data-i18n]");
    for (var i = 0; i < nodes.length; i += 1) {
      var key = nodes[i].getAttribute("data-i18n");
      var text = t(key);
      if (text) nodes[i].textContent = text;
    }
    var images = document.querySelectorAll("[data-i18n-alt]");
    for (var k = 0; k < images.length; k += 1) {
      var alt = t(images[k].getAttribute("data-i18n-alt"));
      if (alt) images[k].setAttribute("alt", alt);
    }
    document.documentElement.setAttribute("lang", state.lang);
    var title = t("meta.title");
    if (title) document.title = title;
    var description = document.querySelector('meta[name="description"]');
    if (description) description.setAttribute("content", t("meta.description"));
  }

  /** The element with this id, emptied: the renderers append, so a language switch would
   * otherwise show the content twice (X10.3 audit, block A5). */
  function emptied(id) {
    var host = document.getElementById(id);
    if (host) {
      while (host.firstChild) host.removeChild(host.firstChild);
    }
    return host;
  }

  /** Rebuild the page's own content in the new language. */
  function renderPage() {
    var page = document.body.getAttribute("data-page") || "";
    if (page === "home") {
      renderServiceCards(emptied("service-cards"));
      renderNotices(emptied("notice-board"), 5);
    } else if (page === "services") {
      renderServiceDetails(emptied("service-details"));
    } else if (page === "fees") {
      renderFees(emptied("fee-table"));
    } else if (page === "notices") {
      renderNotices(emptied("notice-board"));
    } else if (page === "faq") {
      renderFaq(emptied("faq-list"));
    } else if (page === "signin") {
      renderSignin(emptied("signin-choices"));
    } else if (page === "contact") {
      renderContact(emptied("contact-details"));
    } else if (page === "address") {
      renderAddress(emptied("address-details"));
    }
    renderFooterContact();
    applyI18n();
  }

  function setLang(lang) {
    if (LANGS.indexOf(lang) < 0) lang = DEFAULT_LANG;
    state.lang = lang;
    rememberLang(lang);
    renderPage();
    document.dispatchEvent(
      new CustomEvent("home:language", { detail: { lang: lang } }),
    );
  }

  // ---------------------------------------------------------------- the help assistant

  /** What the help assistant's script (X10.5) may use: the language, the texts and the base path. */
  window.HomeSite = {
    lang: function () {
      return state.lang;
    },
    t: t,
    base: base,
    config: CONFIG,
  };

  /** The assistant is a separate same-origin script, loaded once the content is ready. */
  function loadAssistant() {
    if (document.getElementById("assistant-script")) return;
    var script = document.createElement("script");
    script.id = "assistant-script";
    script.src = base("js/assistant.js");
    document.body.appendChild(script);
  }

  // ---------------------------------------------------------------- the start

  function start() {
    state.lang = storedLang() || DEFAULT_LANG;

    // The shell is built in the current language and rebuilt on every switch.
    buildShell();

    var switchButton = document.getElementById("lang-switch");
    if (switchButton) {
      switchButton.addEventListener("click", function () {
        setLang(state.lang === "bn" ? "en" : "bn");
      });
    }

    Promise.all([
      loadJson("bn.json"),
      loadJson("en.json"),
      loadJson("faq.json"),
      loadJson("fees.json"),
      loadJson("notices.json"),
      loadJson("services.json"),
      loadJson("contact.json"),
    ])
      .then(function (results) {
        state.content.bn = results[0];
        state.content.en = results[1];
        state.content.faq = results[2];
        state.content.fees = results[3];
        state.content.notices = results[4];
        state.content.services = results[5];
        state.content.contact = results[6];
        renderPage();
        loadAssistant();
        document.body.setAttribute("data-ready", "true");
        document.dispatchEvent(new CustomEvent("home:ready"));
      })
      .catch(function () {
        // The content is missing: the page still shows the shell and the language works.
        renderPage();
        document.body.setAttribute("data-ready", "true");
        document.dispatchEvent(new CustomEvent("home:ready"));
      });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
