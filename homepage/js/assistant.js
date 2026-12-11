/* The help assistant on the public homepage (X10.5): a button at the corner and a small chat window.
 *
 * FAQ mode only: a visitor who is not signed in gets the public answers (fees, documents, steps,
 * contact), never a record. The answers come from the rule engine on the server, no AI model.
 *
 * Rules this file keeps to (same as site.js): no framework, no third-party request (the only call
 * is a same-origin POST to the API), every link built from the base path, every text put in with
 * textContent (the reply is never parsed as markup), nothing stored in the browser.
 */
(function () {
  "use strict";

  var SITE = window.HomeSite;
  if (!SITE || document.getElementById("assistant-widget")) return;

  var MAX_CHARS = 300;
  var STARTERS = [
    "assistant.starter_1",
    "assistant.starter_2",
    "assistant.starter_3",
  ];
  var state = { open: false, busy: false, started: false };
  var ui = {};

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      node.setAttribute(k, attrs[k]);
    });
    (children || []).forEach(function (c) {
      node.appendChild(typeof c === "string" ? document.createTextNode(c) : c);
    });
    return node;
  }

  /** A link from the API: a page of this site, or a path in the citizen portal. Nothing else. */
  function hrefOf(path) {
    if (
      typeof path !== "string" ||
      path.charAt(0) !== "/" ||
      path.indexOf("//") === 0
    )
      return null;
    if (path.indexOf("/pages/") === 0) return SITE.base(path.slice(1));
    var citizen = (SITE.config.CITIZEN_URL || SITE.base("citizen/")).replace(
      /\/*$/,
      "/",
    );
    return citizen + path.slice(1);
  }

  function bubble(text, mine) {
    var p = el("p", {
      class: "assistant-bubble" + (mine ? " assistant-mine" : ""),
    });
    p.textContent = text;
    ui.log.appendChild(p);
    return p;
  }

  function chips(items) {
    var old = ui.log.querySelector(".assistant-chips");
    if (old) old.remove();
    if (!items || !items.length) return;
    var row = el("div", { class: "assistant-chips" });
    items.forEach(function (q) {
      var b = el("button", { type: "button", class: "assistant-chip" });
      b.textContent = q;
      b.addEventListener("click", function () {
        send(q);
      });
      row.appendChild(b);
    });
    ui.log.appendChild(row);
  }

  function links(items) {
    var row = el("div", { class: "assistant-links" });
    (items || []).forEach(function (l) {
      var href = hrefOf(l.path);
      if (!href) return;
      var a = el("a", { class: "assistant-link", href: href });
      a.textContent = l.label;
      row.appendChild(a);
    });
    if (row.childNodes.length) ui.log.appendChild(row);
  }

  function scroll() {
    ui.log.scrollTop = ui.log.scrollHeight;
  }

  function setBusy(on) {
    state.busy = on;
    ui.typing.hidden = !on;
    ui.send.disabled = on;
    scroll();
  }

  function send(raw) {
    var message = String(raw || "")
      .trim()
      .slice(0, MAX_CHARS);
    if (!message || state.busy) return;
    chips([]);
    bubble(message, true);
    ui.field.value = "";
    setBusy(true);
    fetch(SITE.base("api/v1/assistant/citizen/message/"), {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify({ message: message, lang: SITE.lang() }),
    })
      .then(function (res) {
        if (res.status === 429) throw new Error("too_many");
        if (!res.ok) throw new Error("failed");
        return res.json();
      })
      .then(function (reply) {
        bubble(String(reply.text || ""), false);
        links(reply.links);
        chips(reply.quick_replies);
      })
      .catch(function (err) {
        bubble(
          SITE.t(
            "assistant." +
              (err && err.message === "too_many" ? "too_many" : "failed"),
          ),
          false,
        );
      })
      .then(function () {
        setBusy(false);
      });
  }

  function labels() {
    ui.button.setAttribute(
      "aria-label",
      SITE.t(state.open ? "assistant.close" : "assistant.open"),
    );
    ui.title.textContent = SITE.t("assistant.title");
    ui.closeButton.setAttribute("aria-label", SITE.t("assistant.close"));
    ui.log.setAttribute("aria-label", SITE.t("assistant.log"));
    ui.label.textContent = SITE.t("assistant.field");
    ui.field.setAttribute("placeholder", SITE.t("assistant.placeholder"));
    ui.send.setAttribute("aria-label", SITE.t("assistant.send"));
    ui.typingText.textContent = SITE.t("assistant.typing");
    if (ui.welcome) ui.welcome.textContent = SITE.t("assistant.welcome");
    if (ui.starters) {
      Array.prototype.forEach.call(ui.starters.children, function (b, i) {
        b.textContent = SITE.t(STARTERS[i]);
      });
    }
  }

  function toggle(open) {
    state.open = open;
    ui.panel.hidden = !open;
    ui.button.setAttribute("aria-expanded", open ? "true" : "false");
    labels();
    if (open) {
      if (!state.started) {
        state.started = true;
        ui.welcome = bubble(SITE.t("assistant.welcome"), false);
        ui.starters = el("div", { class: "assistant-chips" });
        STARTERS.forEach(function (key) {
          var b = el("button", { type: "button", class: "assistant-chip" });
          b.textContent = SITE.t(key);
          b.addEventListener("click", function () {
            ui.starters.remove();
            ui.starters = null;
            send(b.textContent);
          });
          ui.starters.appendChild(b);
        });
        ui.log.appendChild(ui.starters);
      }
      ui.field.focus();
    } else {
      ui.button.focus();
    }
  }

  function build() {
    ui.button = el("button", {
      type: "button",
      class: "assistant-button",
      "aria-expanded": "false",
      "aria-controls": "assistant-panel",
    });
    ui.button.appendChild(el("span", { "aria-hidden": "true" }, ["?"]));
    ui.title = el("strong", { id: "assistant-title" });
    ui.closeButton = el(
      "button",
      { type: "button", class: "assistant-close" },
      [el("span", { "aria-hidden": "true" }, ["×"])],
    );
    ui.log = el("div", {
      class: "assistant-log",
      role: "log",
      "aria-live": "polite",
    });
    ui.typingText = el("span", { class: "sr-only" });
    ui.typing = el(
      "div",
      { class: "assistant-typing", role: "status", hidden: "" },
      [
        ui.typingText,
        el("span", { "aria-hidden": "true" }),
        el("span", { "aria-hidden": "true" }),
        el("span", { "aria-hidden": "true" }),
      ],
    );
    ui.label = el("label", { class: "sr-only", for: "assistant-field" });
    ui.field = el("input", {
      id: "assistant-field",
      type: "text",
      maxlength: String(MAX_CHARS),
      autocomplete: "off",
    });
    ui.send = el("button", { type: "submit", class: "assistant-send" }, [
      el("span", { "aria-hidden": "true" }, ["➤"]),
    ]);
    var form = el("form", { class: "assistant-form" }, [
      ui.label,
      ui.field,
      ui.send,
    ]);
    ui.panel = el(
      "div",
      {
        id: "assistant-panel",
        class: "assistant-panel",
        role: "dialog",
        "aria-labelledby": "assistant-title",
        hidden: "",
      },
      [
        el("div", { class: "assistant-head" }, [ui.title, ui.closeButton]),
        ui.log,
        ui.typing,
        form,
      ],
    );
    var root = el(
      "div",
      { id: "assistant-widget", "data-testid": "assistant-widget" },
      [ui.panel, ui.button],
    );
    document.body.appendChild(root);

    ui.button.addEventListener("click", function () {
      toggle(!state.open);
    });
    ui.closeButton.addEventListener("click", function () {
      toggle(false);
    });
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      send(ui.field.value);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && state.open) toggle(false);
    });
    document.addEventListener("home:language", labels);
    labels();
  }

  build();
})();
