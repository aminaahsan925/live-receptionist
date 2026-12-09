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

/* ---------------- demo picker (landing page) ---------------- */

const demoPicker = document.getElementById("demoPicker");
if (demoPicker) {
  api("/api/demos").then((demos) => {
    demoPicker.innerHTML = "";
    demos.forEach((d) => {
      const card = document.createElement("div");
      card.className = "demo-card" + (d.is_sample ? "" : " real");
      const badge = d.is_sample
        ? '<span class="badge info">SAMPLE — fictional prices</span>'
        : '<span class="badge ok">REAL BUSINESS — real prices</span>';
      const preview = d.items.slice(0, 3).map((it) => esc(it.name) + " — " + esc(it.price)).join("<br>");
      card.innerHTML =
        '<div class="demo-head"><span class="demo-mark" aria-hidden="true">' + esc(d.name.trim().charAt(0)) + '</span>' +
        "<div><h3>" + esc(d.name) + "</h3>" +
        "<p class='type-line'>" + badge + " · " + esc(d.type) + "</p></div></div>" +
        "<p class='items-preview'>" + preview + (d.items.length > 3 ? "<br><span class='muted'>+" + (d.items.length - 3) + " more…</span>" : "") + "</p>";
      const btn = document.createElement("button");
      btn.className = "btn small";
      btn.textContent = "Chat with this receptionist →";
      btn.onclick = async () => {
        btn.disabled = true;
        btn.textContent = "Starting chat…";
        try {
          const session = await api("/api/sessions", "POST", { business_id: d.id });
          location.href = "/chat?session=" + session.id;
        } catch (e) {
          document.getElementById("demoError").textContent = "Could not start the chat: " + e.message;
          btn.disabled = false;
          btn.textContent = "Chat with this receptionist →";
        }
      };
      card.appendChild(btn);
      demoPicker.appendChild(card);
    });
  }).catch((e) => {
    demoPicker.innerHTML = '<p class="muted">Could not load demos: ' + esc(e.message) + "</p>";
  });
}

/* ---------------- voice output (listen-only) ---------------- */
/* Browser SpeechSynthesis only — the visitor listens to the agent's
   replies instead of reading them. No microphone, no speech recognition,
   no permissions prompt, no API key, no server cost. */
const voiceSupported = typeof window !== "undefined" &&
  "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
let voiceEnabled = false;   // "Read aloud" toggle in the chat header
let voiceList = [];
let speakingBtn = null;     // the Listen button currently speaking

function loadVoices() {
  if (!voiceSupported) return;
  voiceList = window.speechSynthesis.getVoices();
}
if (voiceSupported) {
  loadVoices();
  if (typeof window.speechSynthesis.addEventListener === "function") {
    window.speechSynthesis.addEventListener("voiceschanged", loadVoices);
  }
  window.speechSynthesis.onvoiceschanged = loadVoices;
}

/* Pick a voice for a reply language ("en" | "ur" | "ro-ur" | "pa-ro").
   Roman Urdu is Urdu spoken in Latin letters, so it gets the Urdu voice
   when one exists — that is what makes it sound right. Falls back
   gracefully when the device has no matching voice. */
function pickVoice(langCode) {
  const prefs = {
    "ur": ["ur"],
    "ro-ur": ["ur", "hi"],
    "pa-ro": ["pa", "ur"],
    "en": ["en"],
  }[langCode] || ["en"];
  for (const prefix of prefs) {
    const v = voiceList.find((voice) => voice.lang && voice.lang.toLowerCase().startsWith(prefix));
    if (v) return { voice: v, lang: v.lang };
  }
  return {
    voice: null,
    lang: { "ur": "ur-PK", "ro-ur": "ur-PK", "pa-ro": "pa-IN", "en": "en-GB" }[langCode] || "en-GB",
  };
}

function stopSpeaking() {
  if (!voiceSupported) return;
  window.speechSynthesis.cancel();
  if (speakingBtn) {
    speakingBtn.textContent = "🔊 Listen";
    speakingBtn.classList.remove("speaking");
    speakingBtn = null;
  }
}

/* Read one reply aloud. Tapping the same button again stops it; tapping
   another reply's button stops the first and reads the new one. */
function speakText(text, langCode, btn) {
  if (!voiceSupported) return;
  if (speakingBtn === btn) { stopSpeaking(); return; }
  stopSpeaking();
  const picked = pickVoice(langCode || "en");
  const utter = new SpeechSynthesisUtterance(text);
  utter.lang = picked.lang;
  if (picked.voice) utter.voice = picked.voice;
  utter.onend = utter.onerror = () => {
    if (speakingBtn === btn) {
      btn.textContent = "🔊 Listen";
      btn.classList.remove("speaking");
      speakingBtn = null;
    }
  };
  speakingBtn = btn;
  btn.textContent = "■ Stop";
  btn.classList.add("speaking");
  window.speechSynthesis.speak(utter);
}

/* ---------------- chat page ---------------- */

const chatForm = document.getElementById("chatForm");
if (chatForm) {
  const params = new URLSearchParams(location.search);
  const sessionId = params.get("session");
  const box = document.getElementById("messages");
  const input = document.getElementById("chatText");

  /* "Read aloud" toggle — when on, every new receptionist reply is
     spoken automatically. Hidden entirely where speech is unsupported. */
  const readAloudBtn = document.getElementById("readAloudBtn");
  const voiceNote = document.getElementById("voiceNote");
  if (voiceSupported) {
    readAloudBtn.hidden = false;
    readAloudBtn.onclick = () => {
      voiceEnabled = !voiceEnabled;
      readAloudBtn.setAttribute("aria-pressed", String(voiceEnabled));
      readAloudBtn.textContent = voiceEnabled ? "🔊 Read aloud: on" : "🔊 Read aloud: off";
      if (!voiceEnabled) stopSpeaking();
    };
  } else if (voiceNote) {
    voiceNote.hidden = false;
  }

  function addMsg(text, who, lang) {
    const div = document.createElement("div");
    div.className = "msg " + who;
    const span = document.createElement("span");
    span.textContent = text;
    div.appendChild(span);
    if (who === "bot" && voiceSupported) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "speak-btn";
      btn.textContent = "🔊 Listen";
      btn.onclick = () => speakText(text, lang || "en", btn);
      div.appendChild(btn);
      if (voiceEnabled) speakText(text, lang || "en", btn);
    }
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function loadBusiness() {
    const dash = await api("/api/dashboard");
    const session = dash.sessions.find((s) => s.id === sessionId);
    if (!session) { addMsg("Sorry — this chat session was not found. Please start again from the home page.", "bot", "en"); return; }
    const biz = dash.businesses.find((b) => b.id === session.business_id);
    if (!biz) return;
    document.getElementById("bizName").textContent = biz.name + " — AI Receptionist";
    document.getElementById("bizSub").textContent =
      (biz.location ? biz.location + " · " : "") + (biz.opening_hours || "Ask me about services, prices and bookings.");
    document.getElementById("menuBox").innerHTML = "<b>What we offer</b>" +
      '<div class="menu-items">' +
      biz.items.map((it) => '<span class="menu-item">' + esc(it.name) + " — " + esc(it.price) + (it.duration ? " (" + esc(it.duration) + ")" : "") + "</span>").join("") +
      "</div>";
    addMsg("Hello! Welcome to " + biz.name + ". Ask me about our services and prices, our opening hours — or say 'book' or 'order' to get started. I understand English, Urdu, Roman Urdu and Punjabi.", "bot", "en");
  }

  /* Typing indicator — shown while the receptionist is replying. */
  function showTyping() {
    const div = document.createElement("div");
    div.className = "msg bot typing";
    div.id = "typingRow";
    div.innerHTML = "<i></i><i></i><i></i>";
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }
  function hideTyping() {
    const row = document.getElementById("typingRow");
    if (row) row.remove();
  }

  chatForm.onsubmit = async (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    addMsg(text, "me");
    input.value = "";
    showTyping();
    try {
      const res = await api("/api/sessions/" + sessionId + "/messages", "POST", { text });
      hideTyping();
      addMsg(res.reply, "bot", res.language);
    } catch (err) {
      hideTyping();
      addMsg("Sorry, something went wrong on my side. Please try again.", "bot", "en");
    }
  };

  document.querySelectorAll(".chip").forEach((chip) => {
    chip.onclick = () => { input.value = chip.dataset.say; input.focus(); };
  });

  loadBusiness();
}

/* ---------------- dashboard ---------------- */

if (document.getElementById("issues")) {
  // cols: [header, fn(row), rawHtml?]
  function table(rows, cols) {
    if (!rows.length) return '<p class="empty">Nothing here yet.</p>';
    let html = "<table><tr>" + cols.map((c) => "<th>" + esc(c[0]) + "</th>").join("") + "</tr>";
    rows.forEach((r) => {
      html += "<tr>" + cols.map((c) => "<td>" + (c[2] ? c[1](r) : esc(c[1](r))) + "</td>").join("") + "</tr>";
    });
    return html + "</table>";
  }

  // target is "resolve-issue:<id>", "confirm-booking:<id>" or
  // "decline-booking:<id>". The button carries data-act + data-id; the
  // document click handler below does the API call.
  function actionBtn(label, cls, target) {
    const parts = target.split(":");
    const kind = parts[0];
    const id = parts[1];
    const act = kind === "resolve-issue" ? "Resolve"
      : kind === "confirm-booking" ? "Confirm" : "Decline";
    return '<button class="btn small ' + cls + '" data-act="' + act +
      '" data-id="' + esc(id) + '">' + label + "</button>";
  }

  async function loadDashboard() {
    const d = await api("/api/dashboard");
    const bizById = {};
    d.businesses.forEach((b) => { bizById[b.id] = b.name; });
    const a = d.analytics || {};
    const c = a.counts || {};
    document.getElementById("stats").innerHTML =
      '<div class="stats">' +
      statCard(c.sessions || 0, "chats started") +
      statCard(c.bookings || 0, "bookings", "hl") +
      statCard(c.orders || 0, "orders", "hl") +
      statCard(c.open_issues || 0, "open issues", (c.open_issues || 0) > 0 ? "alert" : "") +
      statCard((a.conversion_percent || 0) + "%", "chats → booking/order", "hl") +
      "</div>" +
      '<p class="muted">' + (a.converted_sessions || 0) + " of " + (c.sessions || 0) +
      " chats turned into a booking or an order.</p>";
    document.getElementById("recent").innerHTML =
      (a.recent_activity || []).length
        ? '<ul class="timeline">' + a.recent_activity.map((r) =>
            '<li><span class="t-dot kind-' + esc(r.kind) + '"></span><span class="t-text"><b>' + esc(r.kind) + "</b> " + esc(r.reference) + " — " + esc(r.text) +
            '</span><span class="badge info">' + esc(r.status) + "</span></li>").join("") + "</ul>"
        : '<p class="empty">Nothing yet — try a demo chat first.</p>';
    const open = d.issues.filter((i) => i.status === "open");
    document.getElementById("issues").innerHTML =
      table(open, [
        ["Ref", (r) => '<span class="ref-code">' + esc(r.reference) + "</span>", true], ["Problem", (r) => r.problem_type],
        ["What happened", (r) => r.summary], ["Customer", (r) => r.customer_name + " — " + r.customer_contact],
        ["Business", (r) => bizById[r.business_id] || ""], ["When", (r) => r.created_at],
        ["", (r) => actionBtn("Resolve", "secondary", "resolve-issue:" + r.id), true],
      ]) + (open.length ? '<div class="callout"><b>Needs callback:</b> call these customers back first.</div>' : "");
    document.getElementById("bookings").innerHTML = table(d.bookings, [
      ["Ref", (r) => '<span class="ref-code">' + esc(r.reference) + "</span>", true], ["Service", (r) => r.service],
      ["When", (r) => r.date + " " + r.time], ["Customer", (r) => r.customer_name + " — " + r.customer_phone],
      ["Status", (r) => r.status], ["Business", (r) => bizById[r.business_id] || ""],
      ["", (r) => bookingActions(r), true],
    ]);
    document.getElementById("orders").innerHTML = table(d.orders, [
      ["Ref", (r) => '<span class="ref-code">' + esc(r.reference) + "</span>", true],
      ["Items", (r) => r.items.map((i) => i.quantity + " × " + i.name).join(", ")],
      ["Customer", (r) => r.customer_name + " — " + r.customer_phone],
      ["Status", (r) => r.status], ["Business", (r) => bizById[r.business_id] || ""],
    ]);
    document.getElementById("sessions").innerHTML = table(d.sessions, [
      ["Business", (r) => bizById[r.business_id] || ""],
      ["Started", (r) => r.created_at],
      ["Session", (r) => r.id],
    ]);
    const setCount = (id, n) => {
      const el = document.getElementById(id);
      if (el) el.textContent = n ? n + (n === 1 ? " item" : " items") : "";
    };
    setCount("issuesCount", open.length);
    setCount("bookingsCount", d.bookings.length);
    setCount("ordersCount", d.orders.length);
    setCount("sessionsCount", d.sessions.length);
  }

  function statCard(value, label, cls) {
    return '<div class="stat ' + (cls || "") + '"><div class="stat-num">' + esc(value) + '</div><div class="muted">' + esc(label) + "</div></div>";
  }

  function bookingActions(r) {
    if (r.status === "needs_confirmation") {
      return actionBtn("Confirm", "", "confirm-booking:" + r.id) + " " +
        actionBtn("Decline", "danger", "decline-booking:" + r.id);
    }
    if (r.status === "confirmed") {
      return actionBtn("Decline", "danger", "decline-booking:" + r.id);
    }
    return "";
  }

  document.addEventListener("click", async (e) => {
    const btn = e.target.closest("button[data-act]");
    if (!btn) return;
    const act = btn.dataset.act;
    const id = btn.dataset.id;
    btn.disabled = true;
    try {
      if (act === "Resolve") await api("/api/issues/" + id + "/resolve", "POST");
      if (act === "Confirm") await api("/api/bookings/" + id + "/confirm", "POST");
      if (act === "Decline") await api("/api/bookings/" + id + "/decline", "POST");
      await loadDashboard();
    } catch (err) {
      btn.disabled = false;
      alert("Could not do that: " + err.message);
    }
  });

  loadDashboard().catch((e) => {
    document.getElementById("issues").textContent = "Could not load dashboard: " + e.message;
  });
}
