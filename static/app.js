/* Live Receptionist — plain JS frontend. No framework, no build step. */

async function api(path, method, body) {
  const res = await fetch(path, {
    method: method || "GET",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || ("Request failed: " + res.status));
  return data;
}

function esc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[c]));
}

/* ---------------- landing page ---------------- */

const bizForm = document.getElementById("bizForm");
if (bizForm) {
  const itemsBox = document.getElementById("items");
  const typeSel = document.getElementById("bizType");

  function itemRow(name, price, duration) {
    const row = document.createElement("div");
    row.className = "item-row";
    row.innerHTML =
      '<input class="it-name" placeholder="Item name" value="' + esc(name || "") + '">' +
      '<input class="it-price" placeholder="Price, e.g. £20" value="' + esc(price || "") + '">' +
      '<input class="it-dur" placeholder="Duration (optional)" value="' + esc(duration || "") + '">' +
      '<button type="button" title="Remove">✕</button>';
    row.querySelector("button").onclick = () => row.remove();
    itemsBox.appendChild(row);
  }
  // start with two blank rows
  itemRow("", "", "");
  itemRow("", "", "");

  document.getElementById("addItemBtn").onclick = () => itemRow("", "", "");

  document.getElementById("templateBtn").onclick = async () => {
    const note = document.getElementById("templateNote");
    try {
      const tpl = await api("/api/templates/" + typeSel.value);
      itemsBox.innerHTML = "";
      tpl.items.forEach((it) => itemRow(it.name, it.price, it.duration || ""));
      document.getElementById("hours").value = tpl.opening_hours;
      note.textContent = " Sample items filled in — change every name and price to your own real ones.";
    } catch (e) {
      note.textContent = " Could not load template: " + e.message;
    }
  };

  document.getElementById("demoBtn").onclick = async (e) => {
    e.preventDefault();
    const demo = await api("/api/demo");
    const session = await api("/api/sessions", "POST", { business_id: demo.id });
    location.href = "/chat?session=" + session.id;
  };

  bizForm.onsubmit = async (e) => {
    e.preventDefault();
    const err = document.getElementById("formError");
    err.textContent = "";
    const items = [];
    itemsBox.querySelectorAll(".item-row").forEach((row) => {
      const name = row.querySelector(".it-name").value.trim();
      const price = row.querySelector(".it-price").value.trim();
      const dur = row.querySelector(".it-dur").value.trim();
      if (name && price) items.push({ name, price, duration: dur });
    });
    const closed = Array.from(document.getElementById("closedDays").selectedOptions).map((o) => o.value);
    try {
      const biz = await api("/api/businesses", "POST", {
        name: document.getElementById("bizName").value.trim(),
        type: typeSel.value,
        items,
        opening_hours: document.getElementById("hours").value.trim(),
        open_time: document.getElementById("openTime").value,
        close_time: document.getElementById("closeTime").value,
        closed_days: closed,
        location: document.getElementById("location").value.trim(),
        owner_email: document.getElementById("ownerEmail").value.trim(),
        owner_phone: document.getElementById("ownerPhone").value.trim(),
        policies: document.getElementById("policies").value.trim(),
      });
      const session = await api("/api/sessions", "POST", { business_id: biz.id });
      location.href = "/chat?session=" + session.id;
    } catch (e2) {
      err.textContent = e2.message;
    }
  };
}

/* ---------------- chat page ---------------- */

const chatForm = document.getElementById("chatForm");
if (chatForm) {
  const params = new URLSearchParams(location.search);
  const sessionId = params.get("session");
  const box = document.getElementById("messages");
  const input = document.getElementById("chatText");

  function addMsg(text, who) {
    const div = document.createElement("div");
    div.className = "msg " + who;
    div.textContent = text;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function loadBusiness() {
    // find the business via the dashboard list is overkill; use session via a
    // lightweight trick: the demo endpoint only covers Dune. Instead, fetch
    // all businesses and match by trying messages history is empty, so we
    // store the business id on the session when creating it — simplest is to
    // ask the server for the session's business through the messages list
    // endpoint plus a small header. For now: load businesses and pick the one
    // whose id matches the session's business via the dashboard endpoint.
    const dash = await api("/api/dashboard");
    const session = dash.sessions.find((s) => s.id === sessionId);
    if (!session) { addMsg("Sorry — this chat session was not found. Please start again from the home page.", "bot"); return; }
    const biz = dash.businesses.find((b) => b.id === session.business_id);
    if (!biz) return;
    document.getElementById("bizName").textContent = biz.name + " — AI Receptionist";
    document.getElementById("bizSub").textContent =
      (biz.location ? biz.location + " · " : "") + (biz.opening_hours || "Ask me about services, prices and bookings.");
    document.getElementById("menuBox").innerHTML = "<b>What we offer</b><br>" +
      biz.items.map((it) => esc(it.name) + " — " + esc(it.price) + (it.duration ? " (" + esc(it.duration) + ")" : "")).join("<br>");
    addMsg("Hello! Welcome to " + biz.name + ". Ask me about our services and prices, our opening hours — or say 'book' or 'order' to get started. I understand English, Urdu, Roman Urdu and Punjabi.", "bot");
  }

  chatForm.onsubmit = async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    addMsg(text, "me");
    input.value = "";
    try {
      const res = await api("/api/sessions/" + sessionId + "/messages", "POST", { text });
      addMsg(res.reply, "bot");
    } catch (err) {
      addMsg("Sorry, something went wrong on my side. Please try again.", "bot");
    }
  };

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.onclick = () => { input.value = chip.dataset.say; input.focus(); };
  });

  loadBusiness();
}

/* ---------------- dashboard ---------------- */

if (document.getElementById("issues")) {
  function table(rows, cols) {
    if (!rows.length) return '<p class="empty">Nothing here yet.</p>';
    let html = "<table><tr>" + cols.map((c) => "<th>" + esc(c[0]) + "</th>").join("") + "</tr>";
    rows.forEach((r) => {
      html += "<tr>" + cols.map((c) => "<td>" + esc(c[1](r)) + "</td>").join("") + "</tr>";
    });
    return html + "</table>";
  }
  api("/api/dashboard").then((d) => {
    const bizById = {};
    d.businesses.forEach((b) => { bizById[b.id] = b.name; });
    const open = d.issues.filter((i) => i.status === "open");
    document.getElementById("issues").innerHTML =
      table(open, [
        ["Ref", (r) => r.reference], ["Problem", (r) => r.problem_type],
        ["What happened", (r) => r.summary], ["Customer", (r) => r.customer_name + " — " + r.customer_contact],
        ["Business", (r) => bizById[r.business_id] || ""], ["When", (r) => r.created_at],
      ]) + (open.length ? '<p><span class="badge open">needs callback</span> — call these customers back first.</p>' : "");
    document.getElementById("bookings").innerHTML = table(d.bookings, [
      ["Ref", (r) => r.reference], ["Service", (r) => r.service],
      ["When", (r) => r.date + " " + r.time], ["Customer", (r) => r.customer_name + " — " + r.customer_phone],
      ["Status", (r) => r.status], ["Business", (r) => bizById[r.business_id] || ""],
    ]);
    document.getElementById("orders").innerHTML = table(d.orders, [
      ["Ref", (r) => r.reference],
      ["Items", (r) => r.items.map((i) => i.quantity + " × " + i.name).join(", ")],
      ["Customer", (r) => r.customer_name + " — " + r.customer_phone],
      ["Status", (r) => r.status], ["Business", (r) => bizById[r.business_id] || ""],
    ]);
    document.getElementById("sessions").innerHTML = table(d.sessions, [
      ["Business", (r) => bizById[r.business_id] || ""],
      ["Started", (r) => r.created_at],
      ["Session", (r) => r.id],
    ]);
  }).catch((e) => {
    document.getElementById("issues").textContent = "Could not load dashboard: " + e.message;
  });
}
