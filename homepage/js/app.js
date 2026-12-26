/* The public homepage (X10.8): a static shell that shows what Homepage management published.
 *
 * No framework, no build step, no third-party request (ADR-X67). The pages, blocks, notices, fees,
 * phone, address and hours come from `GET api/v1/public/homepage/?lang=`; this file only draws
 * them. Its own words (menu labels, the status form, the sign-in page) are in content/bn.json and
 * content/en.json. Routes are hash routes, so the same files work at "/" and at "/erickshaw/":
 *
 *   #/            the home page          #/p/<slug>   any other page      #/signin   the sign-in page
 *
 * Rules this file keeps to: text goes in with textContent; the only innerHTML is a static icon
 * string and the server's already-cleaned rich text (cleaned again here); no inline style (the
 * Content-Security-Policy forbids it): colours are classes.
 */
(function () {
  "use strict";

  var CONFIG = window.HOME_CONFIG || {};
  var ICONS = window.HOME_ICONS || {};
  var LANGS = ["bn", "en"];
  var STORAGE_KEY = "dscc.home.lang";
  var BASE = normaliseBase(CONFIG.BASE_PATH);
  var BN_DIGITS = "০১২৩৪৫৬৭৮৯";

  var state = {
    lang: LANGS.indexOf(CONFIG.DEFAULT_LANG) >= 0 ? CONFIG.DEFAULT_LANG : "bn",
    strings: { bn: {}, en: {} },
    data: null, // the published (or preview) content in the current language
    failed: false,
    preview: previewToken(),
    speaking: false,
  };

  // ---------------------------------------------------------------- helpers

  function normaliseBase(path) {
    var p = String(path || "/");
    if (p.charAt(0) !== "/") p = "/" + p;
    if (p.charAt(p.length - 1) !== "/") p += "/";
    return p;
  }

  function base(path) {
    var p = String(path || "");
    return p.charAt(0) === "/" ? p : BASE + p;
  }

  function previewToken() {
    try {
      return new URLSearchParams(window.location.search).get("preview") || "";
    } catch (e) {
      return "";
    }
  }

  function dig(obj, key) {
    var cur = obj;
    var parts = String(key).split(".");
    for (var i = 0; i < parts.length; i += 1) {
      if (cur === null || typeof cur !== "object") return undefined;
      cur = cur[parts[i]];
    }
    return cur;
  }

  /** A word of the shell, in the current language (Bangla when a key is missing in English). */
  function t(key) {
    var v = dig(state.strings[state.lang], key);
    if (v === undefined || v === null || v === "")
      v = dig(state.strings.bn, key);
    return v === undefined || v === null ? "" : String(v);
  }

  function pick(bn, en) {
    return state.lang === "bn" ? bn : en;
  }

  /** Digits in the language of the page (Bangla digits when the page is Bangla). */
  function d(value) {
    var s = String(value);
    if (state.lang !== "bn") return s;
    return s.replace(/[0-9]/g, function (c) {
      return BN_DIGITS.charAt(Number(c));
    });
  }

  /** "8000" -> "8,000" (or "৮,০০০"), Indian grouping as taka are written in Bangladesh. */
  function money(amount) {
    var n = Number(amount);
    if (!isFinite(n)) return "";
    var text = n.toLocaleString("en-IN", { maximumFractionDigits: 2 });
    return d(text);
  }

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (name) {
      var value = attrs[name];
      if (value === null || value === undefined || value === false) return;
      if (name === "class") node.className = value;
      else if (name === "text") node.textContent = value;
      else if (name.slice(0, 2) === "on")
        node.addEventListener(name.slice(2), value);
      else node.setAttribute(name, value === true ? name : String(value));
    });
    (children || []).forEach(function (child) {
      if (child === null || child === undefined || child === false) return;
      node.appendChild(
        typeof child === "string" ? document.createTextNode(child) : child,
      );
    });
    return node;
  }

  function icon(name, cls) {
    var span = el("span", { class: cls || "ic", "aria-hidden": "true" });
    span.innerHTML = ICONS[name] || ICONS.info || "";
    return span;
  }

  function storedLang() {
    try {
      var v = window.localStorage.getItem(STORAGE_KEY);
      return LANGS.indexOf(v) >= 0 ? v : null;
    } catch (e) {
      return null;
    }
  }

  function rememberLang(lang) {
    try {
      window.localStorage.setItem(STORAGE_KEY, lang);
    } catch (e) {
      /* a blocked store only means the choice is not kept */
    }
  }

  function citizenUrl() {
    var u = String(CONFIG.CITIZEN_URL || base("citizen/"));
    return u.charAt(u.length - 1) === "/" ? u : u + "/";
  }

  /** A link from the content: a route, a web address, a path, or "{citizen}" / "{signup}". */
  function href(raw) {
    var h = String(raw || "");
    if (!h) return "#/";
    if (h.indexOf("{citizen}") === 0) return citizenUrl() + h.slice(9);
    if (h.indexOf("{signup}") === 0)
      return citizenUrl() + String(CONFIG.SIGNUP_PATH || "register");
    if (
      h.charAt(0) === "#" ||
      /^(https?:|mailto:|tel:)/i.test(h) ||
      h.charAt(0) === "/"
    )
      return h;
    return base(h);
  }

  function isExternal(h) {
    return /^https?:/i.test(h);
  }

  function mediaSrc(ref) {
    return ref && ref.url ? base("api/v1/public/homepage/") + ref.url : "";
  }

  // ---------------------------------------------------------------- rich text (cleaned again)

  var RICH_OK = {
    P: 1,
    BR: 1,
    B: 1,
    STRONG: 1,
    I: 1,
    EM: 1,
    UL: 1,
    OL: 1,
    LI: 1,
    H3: 1,
    H4: 1,
    A: 1,
  };

  function cleanInto(source, target) {
    Array.prototype.forEach.call(source.childNodes, function (node) {
      if (node.nodeType === 3) {
        target.appendChild(document.createTextNode(node.nodeValue));
      } else if (node.nodeType === 1 && RICH_OK[node.tagName]) {
        var copy = document.createElement(node.tagName);
        if (node.tagName === "A") {
          var link = node.getAttribute("href") || "";
          if (
            !/^(https?:|mailto:|tel:|\/(?!\/)|#|\{)|^[A-Za-z0-9_\-./?=&%#]+$/i.test(
              link,
            )
          ) {
            cleanInto(node, target);
            return;
          }
          copy.setAttribute("href", href(link));
          copy.setAttribute("rel", "noopener");
        }
        cleanInto(node, copy);
        target.appendChild(copy);
      }
    });
  }

  function rich(html, cls) {
    var box = el("div", { class: cls || "rich" });
    var doc = new DOMParser().parseFromString(String(html || ""), "text/html");
    cleanInto(doc.body, box);
    return box;
  }

  // ---------------------------------------------------------------- loading

  function loadJson(path) {
    return fetch(base(path), { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error(path + " " + r.status);
        return r.json();
      })
      .catch(function () {
        return {};
      });
  }

  /** The published content; "empty" when nothing is published yet, "failed" when the API is down. */
  function loadContent() {
    var query =
      "?lang=" +
      state.lang +
      (state.preview ? "&preview=" + encodeURIComponent(state.preview) : "");
    return fetch(base("api/v1/public/homepage/") + query, {
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    })
      .then(function (r) {
        if (r.status === 404) return { empty: true };
        if (!r.ok) throw new Error("status " + r.status);
        return r.json();
      })
      .then(function (data) {
        state.data = data;
        state.failed = false;
      })
      .catch(function () {
        state.data = null;
        state.failed = true;
      });
  }

  // ---------------------------------------------------------------- the shell (header, menu, footer)

  function pageUrl(slug, kind) {
    return kind === "HOME" || slug === "home" ? "#/" : "#/p/" + slug;
  }

  function currentRoute() {
    var hash = window.location.hash || "#/";
    var m = /^#\/p\/([a-z0-9-]+)\/?$/.exec(hash);
    if (m) return { name: "page", slug: m[1] };
    if (/^#\/signin\/?$/.test(hash)) return { name: "signin" };
    if (hash === "#/" || hash === "#" || hash === "")
      return { name: "page", slug: "home" };
    return { name: "notfound" };
  }

  function applyStaticText() {
    document.documentElement.setAttribute("lang", state.lang);
    Array.prototype.forEach.call(
      document.querySelectorAll("[data-i18n]"),
      function (node) {
        var v = t(node.getAttribute("data-i18n"));
        if (v) node.textContent = v;
      },
    );
    var nav = document.getElementById("nav");
    if (nav) nav.setAttribute("aria-label", t("nav_label"));
    var menuBtn = document.getElementById("menu-btn");
    if (menuBtn) menuBtn.setAttribute("aria-label", t("menu"));
    Array.prototype.forEach.call(
      document.querySelectorAll("#lang-switch button"),
      function (b) {
        b.setAttribute(
          "aria-pressed",
          b.getAttribute("data-lang") === state.lang ? "true" : "false",
        );
      },
    );
    var today = document.getElementById("today");
    if (today) {
      var now = new Date();
      try {
        today.textContent = now.toLocaleDateString(
          state.lang === "bn" ? "bn-BD" : "en-GB",
          {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
          },
        );
      } catch (e) {
        today.textContent = "";
      }
    }
  }

  function hotline() {
    return state.data && state.data.site ? state.data.site.hotline || "" : "";
  }

  function fallbackHotline() {
    return hotline() || String(CONFIG.HOTLINE || "");
  }

  function renderShell() {
    applyStaticText();
    var site = state.data && state.data.site;
    var name = (site && site.name) || "";
    if (name) {
      document.getElementById("brand-name").textContent = name;
      document.getElementById("footer-name").textContent = name;
    }
    var portal = document.getElementById("brand-portal");
    portal.textContent = pick(
      "ই-রিকশা নিবন্ধন ও লাইসেন্স সেবা",
      "E-rickshaw registration and licence services",
    );
    var logo = document.getElementById("brand-logo");
    var logoSrc = site && site.logo ? mediaSrc(site.logo) : "";
    if (logoSrc) {
      logo.setAttribute("src", logoSrc);
      logo.setAttribute("alt", site.logo.alt || "");
    }
    var line = document.getElementById("strip-hotline");
    var number = fallbackHotline();
    if (number) {
      var link = document.getElementById("strip-hotline-link");
      link.textContent = d(number);
      link.setAttribute("href", "tel:" + number.replace(/[^0-9+]/g, ""));
      line.hidden = false;
    } else {
      line.hidden = true;
    }
    document.getElementById("footer-address").textContent =
      (site && site.address) || "";
    document.getElementById("footer-hours").textContent =
      (site && site.hours) || "";
    document.getElementById("footer-rights").textContent =
      "© " + d(new Date().getFullYear()) + " " + name;
    document.title = name ? t("home") + " — " + name : document.title;

    var route = currentRoute();
    var nav = document.getElementById("nav");
    nav.textContent = "";
    var top = state.data && state.data.menu ? state.data.menu.top : [];
    top.forEach(function (item) {
      var url = pageUrl(item.slug, item.kind);
      var a = el("a", {
        href: url,
        text: item.slug === "home" ? t("home") : item.title,
      });
      var active =
        (route.name === "page" && route.slug === item.slug) ||
        (item.slug === "home" &&
          route.name === "page" &&
          route.slug === "home");
      if (active) a.setAttribute("aria-current", "page");
      nav.appendChild(a);
    });
    var services = document.getElementById("footer-services");
    var help = document.getElementById("footer-help");
    services.textContent = "";
    help.textContent = "";
    var footer = state.data && state.data.menu ? state.data.menu.footer : [];
    footer.forEach(function (item) {
      (item.kind === "SERVICE" ? services : help).appendChild(
        el("a", { href: pageUrl(item.slug, item.kind), text: item.title }),
      );
    });
    help.appendChild(el("a", { href: "#/signin", text: t("footer.signin") }));

    var banner = document.getElementById("preview-banner");
    if (state.preview) {
      banner.textContent = t("preview.banner");
      banner.hidden = false;
    } else {
      banner.hidden = true;
    }
  }

  // ---------------------------------------------------------------- fees, steps, checklists

  function feeText(fee) {
    if (!fee) return null;
    var known = fee.amounts.filter(function (a) {
      return a !== null && a !== undefined;
    });
    if (!known.length) return t("svc.feeUnknown");
    var text = known.map(money).join(" / ") + " " + t("svc.taka");
    return fee.vat ? text + " " + t("svc.vat") : text;
  }

  function stepsBlock(block, colourClass) {
    var items = block.items || [];
    if (block.layout === "three") {
      var ol = el("ol", {});
      items.forEach(function (it, i) {
        ol.appendChild(
          el("li", {}, [
            el("span", { class: "num", text: d(i + 1) }),
            el("div", {}, [
              el("b", { text: it.title }),
              it.text ? el("span", { text: it.text }) : null,
            ]),
          ]),
        );
      });
      return el("section", { class: "three" }, [
        block.title ? el("h2", { text: block.title }) : null,
        ol,
      ]);
    }
    var list = el("ol", { class: "timeline " + colourClass });
    items.forEach(function (it, i) {
      var pay = feeText(it.fee);
      list.appendChild(
        el("li", {}, [
          el("span", { class: "num", text: d(i + 1) }),
          el("div", { class: "step" }, [
            el("span", {
              class: "who " + (it.actor || "you"),
              text: t("actor." + (it.actor || "you")),
            }),
            el("b", { text: it.title }),
            it.text ? el("p", { text: it.text }) : null,
            pay ? el("span", { class: "pay", text: pay }) : null,
          ]),
        ]),
      );
    });
    return el("section", { class: "block-steps" }, [
      block.title ? el("h2", { text: block.title }) : null,
      list,
    ]);
  }

  function checklistBlock(block) {
    var ul = el("ul", { class: "checklist" });
    (block.items || []).forEach(function (it) {
      var ck = icon("check", "ck");
      ul.appendChild(
        el("li", {}, [
          ck,
          el("span", {}, [
            it.text,
            it.optional
              ? el("span", { class: "opt", text: t("svc.optional") })
              : null,
          ]),
        ]),
      );
    });
    return el("section", { class: "box" }, [
      block.title ? el("h2", { text: block.title }) : null,
      ul,
    ]);
  }

  function feeTableBlock(block) {
    var tbody = el("tbody", {});
    (block.items || []).forEach(function (it) {
      var cell = feeText(it.fee) || "";
      tbody.appendChild(
        el("tr", {}, [
          el("td", {}, [
            it.label,
            it.when ? el("small", { text: it.when }) : null,
          ]),
          el("td", { text: cell }),
        ]),
      );
    });
    return el("section", { class: "box" }, [
      block.title ? el("h2", { text: block.title }) : null,
      el("table", { class: "fee" }, [tbody]),
      block.note ? el("p", { class: "fine", text: block.note }) : null,
    ]);
  }

  // ---------------------------------------------------------------- the picture guide

  function screens() {
    if (!window.HOME_SCREENS) return {};
    return window.HOME_SCREENS({
      pick: pick,
      d: d,
      icons: ICONS,
      taka: t("svc.taka"),
    });
  }

  function guideBlock(block, colourClass) {
    var draw = screens();
    var wrap = el("section", { class: "guide " + colourClass }, [
      block.title ? el("h2", { text: block.title }) : null,
    ]);
    (block.steps || []).forEach(function (s, i) {
      var shot;
      if (s.image) {
        shot = el("div", { class: "phone" }, [
          el("img", {
            class: "shot",
            src: mediaSrc(s.image),
            alt: s.image.alt || s.title,
            loading: "lazy",
          }),
        ]);
      } else {
        shot = el("div", {});
        var make = draw[s.screen || "form"];
        shot.innerHTML = make ? make() : "";
      }
      var points = el("ul", {});
      (s.points || []).forEach(function (p) {
        points.appendChild(el("li", { text: p }));
      });
      wrap.appendChild(
        el("div", { class: "mstep" }, [
          shot,
          el("div", {}, [
            el("div", { class: "bignum", text: d(i + 1) }),
            el("h3", { text: s.title }),
            points,
            s.tip
              ? el("div", { class: "tip" }, [
                  el("b", { text: t("guide.tip") + ": " }),
                  s.tip,
                ])
              : null,
          ]),
        ]),
      );
    });
    return wrap;
  }

  // ---------------------------------------------------------------- the other blocks

  function faqBlock(block) {
    var box = el("div", { class: "faq" }, [
      block.title ? el("h2", { text: block.title }) : null,
    ]);
    (block.items || []).forEach(function (q) {
      box.appendChild(
        el("details", {}, [
          el("summary", { text: q.q }),
          rich(q.a, "rich ans"),
        ]),
      );
    });
    return box;
  }

  /** "2026-12-26" as a written date; the text itself when it is not a date. */
  function writtenDate(iso) {
    var when = new Date(iso + "T00:00:00");
    if (isNaN(when.getTime())) return d(iso);
    try {
      return when.toLocaleDateString(state.lang === "bn" ? "bn-BD" : "en-GB", {
        day: "numeric",
        month: "long",
        year: "numeric",
      });
    } catch (e) {
      return d(iso);
    }
  }

  function noticesBlock(block, more) {
    var ul = el("ul", { class: "notice" });
    var items = block.items || [];
    items.forEach(function (n) {
      var when = new Date(n.date + "T00:00:00");
      var month = "";
      try {
        month = when.toLocaleDateString(
          state.lang === "bn" ? "bn-BD" : "en-GB",
          { month: "short" },
        );
      } catch (e) {
        month = "";
      }
      var title = el("span", {}, [n.title]);
      if (n.is_new)
        title.appendChild(
          el("span", { class: "tag-new", text: t("notice.new") }),
        );
      if (n.file && n.file.url) {
        title.appendChild(
          el("a", {
            class: "pdf",
            href: mediaSrc(n.file),
            target: "_blank",
            rel: "noopener",
            text: t("notice.open"),
          }),
        );
      }
      ul.appendChild(
        el("li", {}, [
          el("span", { class: "date" }, [
            el("b", { text: d(when.getDate()) }),
            month,
          ]),
          title,
        ]),
      );
    });
    if (!items.length)
      ul.appendChild(el("li", { class: "hint", text: t("notice.none") }));
    return el("section", { class: "box" }, [
      el("h2", { text: block.title || t("notice.title") }),
      ul,
      more
        ? el("p", {}, [el("a", { href: "#/p/notices", text: t("notice.all") })])
        : null,
    ]);
  }

  function contactBlock(block) {
    var cards = el("div", { class: "cards3" });
    var head = el("section", { class: "box" }, [
      el("h3", { text: pick("প্রধান কার্যালয়", "Head office") }),
    ]);
    if (block.address) head.appendChild(el("p", { text: block.address }));
    if (block.hours) head.appendChild(el("p", { text: block.hours }));
    if (block.hotline) {
      head.appendChild(
        el("p", {}, [
          t("contact.phone") + ": ",
          el("a", {
            href: "tel:" + String(block.hotline).replace(/[^0-9+]/g, ""),
            text: d(block.hotline),
          }),
        ]),
      );
    }
    cards.appendChild(head);
    (block.lines || []).forEach(function (l) {
      cards.appendChild(
        el("section", { class: "box" }, [
          el("h3", { text: l.label }),
          el("p", { text: l.value }),
        ]),
      );
    });
    return el("div", {}, [
      block.title ? el("h2", { text: block.title }) : null,
      cards,
    ]);
  }

  function ctaBlock(block) {
    var h = href(block.href);
    var a = el("a", {
      class: "btn btn-" + (block.style || "primary"),
      href: h,
      rel: isExternal(h) ? "noopener" : null,
    });
    a.appendChild(el("span", { text: block.label }));
    return el("p", {}, [a]);
  }

  function helpBlock(block) {
    var number = block.hotline || "";
    return el("section", { class: "help" }, [
      icon("phone", "phone-ic"),
      el("div", {}, [
        el("h2", { text: block.title || t("help.title") }),
        el("p", { class: "flush", text: block.text || t("help.text") }),
      ]),
      number
        ? el("a", {
            class: "bigcall",
            href: "tel:" + String(number).replace(/[^0-9+]/g, ""),
            text: d(number),
          })
        : null,
    ]);
  }

  function serviceCards(cards) {
    var grid = el("div", { class: "svc-grid" });
    cards.forEach(function (c) {
      grid.appendChild(
        el("a", { class: "svc c-" + c.colour, href: "#/p/" + c.slug }, [
          icon(c.icon),
          el("b", { text: c.title }),
          c.summary ? el("small", { text: c.summary }) : null,
          el("span", { class: "go" }, [
            t("svc.seeSteps"),
            icon("arrow", "go-ic"),
          ]),
        ]),
      );
    });
    return grid;
  }

  function heroBlock(block, cardsBlock) {
    var site = state.data.site || {};
    var photo = el("figure", { class: "photo" });
    if (site.hero && site.hero.url) {
      photo.appendChild(
        el("img", {
          src: mediaSrc(site.hero),
          alt: site.hero.alt || "",
          width: "800",
          height: "600",
        }),
      );
      if (block.caption)
        photo.appendChild(el("figcaption", { text: block.caption }));
    } else {
      photo.className = "photo missing";
      photo.appendChild(icon("erickshaw", "ph"));
    }
    var quick = el("div", { class: "quick" });
    (block.quick || []).forEach(function (q) {
      var h = href(q.href);
      quick.appendChild(
        el(
          "a",
          {
            class: "btn btn-" + (q.style || "line"),
            href: h,
            rel: isExternal(h) ? "noopener" : null,
          },
          [el("span", { text: q.label })],
        ),
      );
    });
    return el("section", { class: "ask" }, [
      el("div", { class: "wrap" }, [
        el("div", { class: "hero" }, [
          el("div", {}, [
            el("h1", { text: block.heading }),
            block.lead ? el("p", { class: "lead", text: block.lead }) : null,
          ]),
          photo,
        ]),
        cardsBlock ? serviceCards(cardsBlock.cards || []) : null,
        quick,
      ]),
    ]);
  }

  // ---------------------------------------------------------------- the status check

  function statusBlock() {
    var result = el("div", {
      class: "status-result",
      id: "status-result",
      role: "status",
      "aria-live": "polite",
    });
    var number = el("input", {
      id: "an",
      type: "text",
      inputmode: "text",
      autocomplete: "off",
      maxlength: "40",
      placeholder: "APP-2026-004512",
    });
    var mobile = el("input", {
      id: "mn",
      type: "tel",
      inputmode: "numeric",
      autocomplete: "off",
      maxlength: "30",
      placeholder: "01XXXXXXXXX",
    });
    var button = el("button", { class: "btn btn-primary", type: "submit" }, [
      icon("search", "btn-ic"),
      el("span", { text: t("status.show") }),
    ]);
    var form = el("form", { novalidate: "novalidate" }, [
      el("div", { class: "row2" }, [
        el("div", {}, [
          el("label", { for: "an" }, [
            t("status.appNo") + " ",
            el("span", { class: "hint", text: "— " + t("status.appNoHint") }),
          ]),
          number,
        ]),
        el("div", {}, [
          el("label", { for: "mn", text: t("status.mobile") }),
          mobile,
        ]),
      ]),
      el("p", { class: "gap" }, [button]),
    ]);
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      result.className = "status-result show";
      result.textContent = "…";
      button.disabled = true;
      fetch(base("api/v1/public/application-status/"), {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          application_no: number.value,
          mobile: mobile.value,
          lang: state.lang,
        }),
      })
        .then(function (r) {
          if (r.status === 429) throw new Error("busy");
          if (!r.ok) throw new Error("error");
          return r.json();
        })
        .then(function (answer) {
          showStatus(result, answer);
        })
        .catch(function (e) {
          result.textContent = "";
          result.appendChild(
            el("p", {
              class: "nextbox",
              text: e.message === "busy" ? t("status.busy") : t("status.error"),
            }),
          );
        })
        .then(function () {
          button.disabled = false;
        });
    });
    return el("section", { class: "box", id: "status" }, [
      el("h2", { text: t("status.title") }),
      form,
      result,
    ]);
  }

  function showStatus(host, answer) {
    host.textContent = "";
    if (!answer || !answer.found) {
      host.appendChild(
        el("p", { class: "nextbox", text: t("status.notFound") }),
      );
      return;
    }
    var list = el("ul", { class: "trk" });
    (answer.timeline || []).forEach(function (row) {
      list.appendChild(
        el("li", { class: "d" }, [
          el("b", {}),
          row.title + " · " + writtenDate(row.date),
        ]),
      );
    });
    host.appendChild(list);
    var next = answer.next || {};
    host.appendChild(
      el("p", { class: "nextbox" }, [
        el("b", {
          text:
            (next.party === "CITIZEN"
              ? t("status.next")
              : t("status.waiting")) + ": ",
        }),
        [next.title, next.text].filter(Boolean).join(" — "),
      ]),
    );
    if (next.party === "CITIZEN") {
      host.appendChild(
        el("p", {}, [
          el("a", {
            class: "btn btn-line",
            href: citizenUrl(),
            text: t("status.login"),
          }),
        ]),
      );
    }
  }

  // ---------------------------------------------------------------- the fare box (RD1.1)

  /** The landmarks of the fare box, asked once; none while DSCC Ride is off or cannot be read. */
  function loadFarePlaces() {
    if (!state.farePlaces) {
      state.farePlaces = fetch(base("api/v1/public/ride/places/"), {
        credentials: "same-origin",
        headers: { Accept: "application/json" },
      })
        .then(function (r) {
          if (!r.ok) throw new Error("not read");
          return r.json();
        })
        .then(function (box) {
          return (box.enabled && box.places) || [];
        })
        .catch(function () {
          state.farePlaces = null; // asked again when the page is drawn again
          return [];
        });
    }
    return state.farePlaces;
  }

  function fareBlock(places) {
    var result = el("div", {
      class: "status-result fare-result",
      role: "status",
      "aria-live": "polite",
    });
    function chooser(id, label) {
      var select = el("select", { id: id }, [
        el("option", { value: "", text: t("fare.choose") }),
      ]);
      places.forEach(function (p) {
        select.appendChild(
          el("option", { value: p.id, text: pick(p.name_bn, p.name_en) }),
        );
      });
      select.addEventListener("change", function () {
        result.className = "status-result fare-result"; // the old fare is not of these places
      });
      return {
        select: select,
        node: el("div", {}, [el("label", { for: id, text: label }), select]),
      };
    }
    var from = chooser("fare-from", t("fare.from"));
    var to = chooser("fare-to", t("fare.to"));
    var button = el("button", { class: "btn btn-primary", type: "submit" }, [
      icon("search", "btn-ic"),
      el("span", { text: t("fare.show") }),
    ]);
    var form = el("form", { novalidate: "novalidate" }, [
      el("div", { class: "row2" }, [from.node, to.node]),
      el("p", { class: "gap" }, [button]),
    ]);
    function say(nodes) {
      result.textContent = "";
      result.className = "status-result fare-result show";
      nodes.forEach(function (n) {
        result.appendChild(n);
      });
    }
    function note(text) {
      say([el("p", { class: "nextbox", text: text })]);
    }
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      if (!from.select.value || !to.select.value) {
        note(t("fare.pickBoth"));
        return;
      }
      button.disabled = true;
      fetch(
        base("api/v1/public/ride/fare/") +
          "?from_place=" +
          encodeURIComponent(from.select.value) +
          "&to_place=" +
          encodeURIComponent(to.select.value),
        {
          credentials: "same-origin",
          headers: { Accept: "application/json" },
        },
      )
        .then(function (r) {
          if (r.status === 429) throw new Error("busy");
          return r.json().then(function (body) {
            // a refusal (too near, too far, …) comes with its own words in both languages
            if (r.ok) return showFare(say, body);
            if (r.status !== 422) throw new Error("error");
            return note(pick(body.message_bn, body.message_en));
          });
        })
        .catch(function (e) {
          note(e.message === "busy" ? t("fare.busy") : t("fare.error"));
        })
        .then(function () {
          button.disabled = false;
        });
    });
    return el("div", { class: "wrap block" }, [
      el("section", { class: "box", id: "fare" }, [
        el("h2", { text: t("fare.title") }),
        form,
        result,
      ]),
    ]);
  }

  function showFare(say, answer) {
    var km = (answer.distance_m / 1000).toFixed(1);
    var parts = [
      d(km) + " " + t("fare.km"),
      t("fare.about") +
        " " +
        d(Math.ceil(answer.duration_s / 60)) +
        " " +
        t("fare.minutes"),
    ];
    if (answer.approximate) parts.push(t("fare.approximate"));
    if (answer.night) parts.push(t("fare.night"));
    say([
      el("p", { class: "fare-amount", text: "৳ " + money(answer.fare) }),
      el("p", { text: parts.join(" · ") }),
      el("p", { class: "nextbox", text: t("fare.setBy") }),
    ]);
  }

  // ---------------------------------------------------------------- pages

  function colourClass(page) {
    return "c-" + (page.colour || "green");
  }

  function renderBlocks(page) {
    var blocks = page.blocks || [];
    var out = document.createDocumentFragment();
    var i = 0;
    var cls = colourClass(page);
    var cards = blocks.filter(function (b) {
      return b.type === "SERVICE_CARDS";
    })[0];
    var usedCards = false;
    while (i < blocks.length) {
      var b = blocks[i];
      var node = null;
      if (b.type === "HERO") {
        // the cards sit under the hero photo, as in the mockup, when they follow it
        var follows =
          blocks[i + 1] && blocks[i + 1].type === "SERVICE_CARDS"
            ? blocks[i + 1]
            : null;
        node = heroBlock(b, follows);
        if (follows) {
          usedCards = true;
          i += 1;
        }
        out.appendChild(node);
      } else if (
        b.type === "STATUS_CHECK" &&
        blocks[i + 1] &&
        blocks[i + 1].type === "NOTICES"
      ) {
        node = el("div", { class: "wrap" }, [
          el("div", { class: "split" }, [
            statusBlock(),
            noticesBlock(blocks[i + 1], page.slug === "home"),
          ]),
        ]);
        i += 1;
        out.appendChild(node);
      } else if (b.type === "SERVICE_CARDS") {
        if (!usedCards)
          out.appendChild(
            el("div", { class: "wrap page" }, [serviceCards(b.cards || [])]),
          );
      } else {
        node = renderOne(b, page, cls);
        if (node)
          out.appendChild(
            el(
              "div",
              { class: "wrap" + (page.kind === "HOME" ? " block" : "") },
              [node],
            ),
          );
      }
      i += 1;
    }
    return { fragment: out, cards: cards };
  }

  function renderOne(b, page, cls) {
    switch (b.type) {
      case "TEXT":
        return el(
          "section",
          { class: page.kind === "SERVICE" ? "callout" : "box" },
          [b.title ? el("h2", { text: b.title }) : null, rich(b.body)],
        );
      case "STEPS":
        return stepsBlock(b, cls);
      case "CHECKLIST":
        return checklistBlock(b);
      case "FEE_TABLE":
        return feeTableBlock(b);
      case "PICTURE_GUIDE":
        return guideBlock(b, cls);
      case "FAQ":
        return faqBlock(b);
      case "NOTICES":
        return noticesBlock(b, false);
      case "CONTACT":
        return contactBlock(b);
      case "CTA":
        return ctaBlock(b);
      case "STATUS_CHECK":
        return el("div", { class: "narrow" }, [statusBlock()]);
      case "HELP_BAND":
        return helpBlock(b);
      default:
        return null;
    }
  }

  function pageHead(page) {
    var home = el("a", { href: "#/", text: t("crumb.home") });
    var actions = el("div", { class: "actions" });
    if (page.kind === "SERVICE") {
      var apply = href(page.apply_path || "{citizen}");
      actions.appendChild(
        el("a", { class: "btn btn-primary", href: apply }, [
          icon("arrow", "btn-ic"),
          el("span", { text: t("svc.apply") }),
        ]),
      );
      if ("speechSynthesis" in window) {
        var listen = el(
          "button",
          { class: "listen", type: "button", "aria-pressed": "false" },
          [icon("speaker", "btn-ic"), el("span", { text: t("svc.listen") })],
        );
        listen.addEventListener("click", function () {
          toggleListen(listen, page);
        });
        actions.appendChild(listen);
      }
    }
    return el("section", { class: "pagehead " + colourClass(page) }, [
      el("div", { class: "wrap" }, [
        el("div", { class: "crumbs" }, [home, " / " + page.title]),
        el("div", { class: "row" }, [
          page.kind === "SERVICE" ? icon(page.icon, "ic big") : null,
          el("div", {}, [
            el("h1", { text: page.title }),
            page.summary ? el("p", { text: page.summary }) : null,
          ]),
          actions,
        ]),
      ]),
    ]);
  }

  function toggleListen(button, page) {
    var synth = window.speechSynthesis;
    if (state.speaking) {
      synth.cancel();
      state.speaking = false;
      button.setAttribute("aria-pressed", "false");
      button.querySelector("span:last-child").textContent = t("svc.listen");
      return;
    }
    var parts = [page.title, page.summary];
    (page.blocks || []).forEach(function (b) {
      if (b.title) parts.push(b.title);
      (b.items || []).forEach(function (it) {
        parts.push(it.title || it.text || "");
        if (it.title && it.text) parts.push(it.text);
      });
    });
    var u = new SpeechSynthesisUtterance(parts.filter(Boolean).join(". "));
    u.lang = state.lang === "bn" ? "bn-BD" : "en-GB";
    u.onend = function () {
      state.speaking = false;
      button.setAttribute("aria-pressed", "false");
      button.querySelector("span:last-child").textContent = t("svc.listen");
    };
    state.speaking = true;
    button.setAttribute("aria-pressed", "true");
    button.querySelector("span:last-child").textContent = t("svc.stop");
    synth.speak(u);
  }

  function servicePage(page) {
    var main = el("div", {});
    var side = el("div", { class: "side" });
    var cls = colourClass(page);
    (page.blocks || []).forEach(function (b) {
      var node = renderOne(b, page, cls);
      if (!node) return;
      (b.type === "CHECKLIST" || b.type === "FEE_TABLE"
        ? side
        : main
      ).appendChild(node);
    });
    var apply = href(page.apply_path || "{citizen}");
    return el("div", { class: cls }, [
      pageHead(page),
      el("div", { class: "wrap" }, [
        el("div", { class: "svcpage" }, [main, side]),
      ]),
      el("div", { class: "sticky-apply" }, [
        el("a", { class: "btn btn-primary", href: apply }, [
          icon("arrow", "btn-ic"),
          el("span", { text: t("svc.apply") }),
        ]),
      ]),
    ]);
  }

  function genericPage(page) {
    var rendered = renderBlocks(page);
    var body = el("div", { class: "page-body" });
    // fee tables next to each other sit in a two-column board
    body.appendChild(rendered.fragment);
    var fees = body.querySelectorAll(".box > table.fee");
    if (fees.length > 1) body.className += " feeboard-host";
    return el("div", { class: colourClass(page) }, [
      pageHead(page),
      el("div", { class: "page" }, [body]),
    ]);
  }

  function homePage(page) {
    var root = el("div", {}, [renderBlocks(page).fragment]);
    // the fare box goes under the opening picture; it stays away while DSCC Ride is off
    var slot = el("div", {});
    root.insertBefore(slot, root.children[1] || null);
    loadFarePlaces().then(function (places) {
      if (places.length > 1) slot.appendChild(fareBlock(places));
    });
    return root;
  }

  function signinPage() {
    var card = function (title, sub, url, cls) {
      return el("a", { class: "box signin-card " + cls, href: url }, [
        el("h2", { text: title }),
        el("p", { text: sub }),
        el("span", { class: "btn btn-primary", text: t("signin.go") }),
      ]);
    };
    return el("div", {}, [
      el("section", { class: "pagehead c-green" }, [
        el("div", { class: "wrap" }, [
          el("div", { class: "crumbs" }, [
            el("a", { href: "#/", text: t("crumb.home") }),
          ]),
          el("h1", { text: t("signin.title") }),
          el("p", { text: t("signin.lead") }),
        ]),
      ]),
      el("div", { class: "wrap page" }, [
        el("div", { class: "cards3 two" }, [
          card(
            t("signin.citizen"),
            t("signin.citizenSub"),
            citizenUrl(),
            "c-green",
          ),
          card(
            t("signin.officer"),
            t("signin.officerSub"),
            String(CONFIG.OFFICER_URL || base("officer/")),
            "c-blue",
          ),
        ]),
        el("p", {}, [
          el("a", {
            class: "btn btn-line",
            href: href("{signup}"),
            text: t("signin.new"),
          }),
        ]),
      ]),
    ]);
  }

  function messagePage(title, text, extra) {
    return el("div", { class: "wrap page" }, [
      el("h1", { text: title }),
      text ? el("p", { text: text }) : null,
      extra,
    ]);
  }

  function unavailablePage() {
    var number = fallbackHotline();
    var retry = el("button", {
      class: "btn btn-primary",
      type: "button",
      text: t("unavailable.retry"),
    });
    retry.addEventListener("click", function () {
      start(true);
    });
    return messagePage(
      t("unavailable.title"),
      t("unavailable.text"),
      el("div", {}, [
        number
          ? el("p", {}, [
              t("unavailable.call") + " ",
              el("a", {
                href: "tel:" + number.replace(/[^0-9+]/g, ""),
                text: d(number),
              }),
            ])
          : null,
        el("p", {}, [retry]),
      ]),
    );
  }

  function renderPage() {
    var main = document.getElementById("main");
    main.textContent = "";
    var route = currentRoute();
    var node;
    if (state.failed) {
      node = unavailablePage();
    } else if (state.data && state.data.empty) {
      node = messagePage(t("empty.title"), t("empty.text"), null);
    } else if (route.name === "signin") {
      node = signinPage();
    } else if (route.name === "page") {
      var pages = (state.data && state.data.pages) || [];
      var page = pages.filter(function (p) {
        return p.slug === route.slug;
      })[0];
      if (!page) node = notFound();
      else if (page.kind === "HOME") node = homePage(page);
      else if (page.kind === "SERVICE") node = servicePage(page);
      else node = genericPage(page);
      if (page)
        document.title =
          page.title +
          " — " +
          ((state.data.site && state.data.site.name) || "");
    } else {
      node = notFound();
    }
    main.appendChild(node);
    document.body.setAttribute(
      "data-page",
      route.name === "page" ? route.slug : route.name,
    );
    renderShell();
  }

  function notFound() {
    return messagePage(
      t("page.notfound"),
      "",
      el("p", {}, [
        el("a", {
          class: "btn btn-primary",
          href: "#/",
          text: t("page.backhome"),
        }),
      ]),
    );
  }

  // ---------------------------------------------------------------- the language and the start

  function setLang(lang) {
    if (lang === state.lang || LANGS.indexOf(lang) < 0) return;
    state.lang = lang;
    rememberLang(lang);
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    state.speaking = false;
    loadContent().then(function () {
      renderPage();
    });
  }

  /** What the help assistant (assistant.js) may use: the language, the words and the base path. */
  window.HomeSite = {
    lang: function () {
      return state.lang;
    },
    t: t,
    base: base,
    config: CONFIG,
  };

  function loadAssistant() {
    if (document.getElementById("assistant-script")) return;
    var script = document.createElement("script");
    script.id = "assistant-script";
    script.src = base("js/assistant.js");
    document.body.appendChild(script);
  }

  function start(reload) {
    if (!reload) {
      state.lang = storedLang() || state.lang;
      Array.prototype.forEach.call(
        document.querySelectorAll("#lang-switch button"),
        function (b) {
          b.addEventListener("click", function () {
            setLang(b.getAttribute("data-lang"));
          });
        },
      );
      var menuBtn = document.getElementById("menu-btn");
      var nav = document.getElementById("nav");
      menuBtn.addEventListener("click", function () {
        var open = nav.className.indexOf("open") < 0;
        nav.className = open ? "main open" : "main";
        menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });
      nav.addEventListener("click", function () {
        nav.className = "main";
        menuBtn.setAttribute("aria-expanded", "false");
      });
      window.addEventListener("hashchange", function () {
        renderPage();
        window.scrollTo(0, 0);
        var main = document.getElementById("main");
        if (main) main.focus({ preventScroll: true });
      });
    }
    Promise.all([
      loadJson("content/bn.json"),
      loadJson("content/en.json"),
    ]).then(function (res) {
      state.strings.bn = res[0];
      state.strings.en = res[1];
      applyStaticText();
      loadContent().then(function () {
        renderPage();
        loadAssistant();
        document.body.setAttribute("data-ready", "true");
        document.dispatchEvent(new CustomEvent("home:ready"));
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", function () {
      start(false);
    });
  } else {
    start(false);
  }
})();
