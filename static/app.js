(function () {
  "use strict";

  var SAMPLE =
    "Hi team,\n\nThis is Ravi Menon from Acme Analytics Pvt Ltd. We are setting up a new office " +
    "and need 25 business laptops, ten 24 inch monitors, 25 keyboard and mouse combos and 2 network switches. " +
    "Also 1 Wi-Fi router.\n\nPlease deliver to Pune and send a quotation to ravi.menon@acme-analytics.example. " +
    "You can reach me on +91 98765 43210.\n\nRegards,\nRavi Menon";

  var enquiry = document.getElementById("enquiry");
  var generate = document.getElementById("generate");
  var sampleBtn = document.getElementById("sample");
  var statusEl = document.getElementById("status");
  var sheet = document.getElementById("sheet");
  var empty = document.getElementById("empty");
  var recent = document.getElementById("recent");

  var inr = new Intl.NumberFormat("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  function money(value) { return inr.format(Number(value)); }
  function niceDate(iso) {
    return new Date(iso + "T00:00:00").toLocaleDateString("en-GB", { day: "2-digit", month: "short", year: "numeric" });
  }

  // Build elements with textContent only, so enquiry text can never inject markup.
  function el(tag, opts, children) {
    var node = document.createElement(tag);
    opts = opts || {};
    if (opts.cls) node.className = opts.cls;
    if (opts.text !== undefined) node.textContent = opts.text;
    if (opts.attrs) Object.keys(opts.attrs).forEach(function (k) { node.setAttribute(k, opts.attrs[k]); });
    (children || []).forEach(function (c) { if (c) node.appendChild(c); });
    return node;
  }

  function setStatus(message, isError) {
    statusEl.textContent = message || "";
    statusEl.className = "status" + (isError ? " error" : "");
  }

  function renderQuote(q) {
    var c = q.customer || {};
    var t = q.totals;

    var head = el("div", { cls: "sheet-head" }, [
      el("div", {}, [
        el("h3", { text: q.company.name }),
        el("p", { text: q.company.address }),
        el("p", { text: q.company.tagline })
      ]),
      el("div", { cls: "meta" }, [
        el("p", {}, [el("strong", { text: q.number })]),
        el("p", { text: "Date: " + niceDate(q.date) }),
        el("p", { text: "Valid until: " + niceDate(q.valid_until) })
      ])
    ]);

    var who = [];
    if (c.name) who.push(el("div", { cls: "who", text: c.name }));
    ["company", "city", "email", "phone"].forEach(function (k) { if (c[k]) who.push(el("div", { text: c[k] })); });
    if (!who.length) who.push(el("div", { cls: "muted", text: "Customer details not found in the enquiry" }));
    var customer = el("div", { cls: "customer" }, [el("div", { cls: "muted", text: "Prepared for" })].concat(who));

    var rows = q.lines.map(function (l) {
      var disc = Number(l.discount_percent) ? l.discount_percent + "%" : "-";
      return el("tr", {}, [
        el("td", {}, [document.createTextNode(l.name), el("span", { cls: "sku", text: l.sku })]),
        el("td", { cls: "num", text: String(l.qty) }),
        el("td", { cls: "num", text: money(l.unit_price) }),
        el("td", { cls: "num", text: disc }),
        el("td", { cls: "num", text: money(l.net) })
      ]);
    });
    var table = el("table", {}, [
      el("thead", {}, [el("tr", {}, [
        el("th", { text: "Item", attrs: { scope: "col" } }),
        el("th", { cls: "num", text: "Qty", attrs: { scope: "col" } }),
        el("th", { cls: "num", text: "Unit price (INR)", attrs: { scope: "col" } }),
        el("th", { cls: "num", text: "Disc.", attrs: { scope: "col" } }),
        el("th", { cls: "num", text: "Amount (INR)", attrs: { scope: "col" } })
      ])]),
      el("tbody", {}, rows)
    ]);

    function totalRow(label, value, cls) {
      return el("div", { cls: cls || "" }, [el("span", { text: label }), el("span", { text: value })]);
    }
    var totals = el("div", { cls: "totals" }, [
      Number(t.total_discount) ? totalRow("Volume discount applied", "- " + money(t.total_discount)) : null,
      totalRow("Subtotal", money(t.subtotal)),
      totalRow("Delivery", Number(t.delivery) ? money(t.delivery) : "Free"),
      totalRow("GST (" + t.gst_percent + "%)", money(t.gst)),
      totalRow("Total (INR)", money(t.total), "grand")
    ]);

    var notes = null;
    if (q.warnings && q.warnings.length) {
      notes = el("div", { cls: "notes", attrs: { role: "note" } }, [
        el("strong", { text: "Check before sending" }),
        el("ul", {}, q.warnings.map(function (w) { return el("li", { text: w }); }))
      ]);
    }

    var actions = el("div", { cls: "sheet-actions" }, [
      el("a", {
        cls: "btn", text: "Download PDF",
        attrs: { href: "/api/quotes/" + encodeURIComponent(q.number) + "/pdf", target: "_blank", rel: "noopener" }
      }),
      el("span", { cls: "muted", text: "Read by: " + (q.source === "claude" ? "Claude" : "built-in rules") })
    ]);

    var parts = [head, customer, el("div", { cls: "table-scroll" }, [table]), totals, notes, actions]
      .filter(Boolean);
    sheet.replaceChildren.apply(sheet, parts);
    sheet.hidden = false;
    empty.hidden = true;
  }

  function loadRecent() {
    fetch("/api/quotes").then(function (r) { return r.json(); }).then(function (list) {
      if (!list.length) { recent.replaceChildren(el("li", { cls: "muted", text: "Nothing yet." })); return; }
      recent.replaceChildren.apply(recent, list.map(function (item) {
        return el("li", {}, [
          el("span", {}, [
            el("a", { text: item.number, attrs: { href: "/api/quotes/" + encodeURIComponent(item.number) + "/pdf", target: "_blank", rel: "noopener" } }),
            document.createTextNode(item.customer_name ? " - " + item.customer_name : "")
          ]),
          el("span", { text: "INR " + money(item.total) })
        ]);
      }));
    }).catch(function () { /* the list is optional; ignore failures */ });
  }

  function run() {
    setStatus("");
    generate.disabled = true;
    generate.textContent = "Working...";
    fetch("/api/enquiry", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: enquiry.value })
    }).then(function (r) {
      return r.json().then(function (body) { return { ok: r.ok, body: body }; });
    }).then(function (res) {
      if (!res.ok) { setStatus(res.body.error || "Something went wrong.", true); return; }
      renderQuote(res.body);
      setStatus("Quotation " + res.body.number + " created.");
      loadRecent();
    }).catch(function () {
      setStatus("Could not reach the server. Is it running?", true);
    }).then(function () {
      generate.disabled = false;
      generate.textContent = "Generate quotation";
    });
  }

  generate.addEventListener("click", run);
  sampleBtn.addEventListener("click", function () { enquiry.value = SAMPLE; enquiry.focus(); });
  enquiry.addEventListener("keydown", function (e) { if ((e.ctrlKey || e.metaKey) && e.key === "Enter") run(); });
  loadRecent();
})();
