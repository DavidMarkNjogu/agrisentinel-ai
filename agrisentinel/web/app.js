const state = {
  mode: "synthetic",
  lang: "en",
  selectedFarmId: 1,
  currentLevel: "LOW",
};

const els = {
  farmTotal: document.getElementById("farm-total"),
  severityBar: document.getElementById("severity-bar"),
  severityLegend: document.getElementById("severity-legend"),
  farmList: document.getElementById("farm-list"),
  errorBanner: document.getElementById("error-banner"),
  farmName: document.getElementById("farm-name"),
  farmMeta: document.getElementById("farm-meta"),
  farmScore: document.getElementById("farm-score"),
  farmLevel: document.getElementById("farm-level"),
  smsMeta: document.getElementById("sms-meta"),
  smsText: document.getElementById("sms-text"),
  sendAlertBtn: document.getElementById("send-alert-btn"),
  alertStatus: document.getElementById("alert-dispatch-status"),
  attribution: document.getElementById("data-attribution"),
  hazardTable: document.getElementById("hazard-table"),
  recList: document.getElementById("rec-list"),
  disclaimerText: document.getElementById("disclaimer-text"),
  photoForm: document.getElementById("photo-form"),
  photoInput: document.getElementById("photo-input"),
  uploadStatus: document.getElementById("upload-status"),
  registerModal: document.getElementById("register-modal"),
  openRegisterBtn: document.getElementById("open-register-btn"),
  closeRegisterBtn: document.getElementById("close-register-btn"),
  registerForm: document.getElementById("register-form"),
  registerError: document.getElementById("register-error"),
};

function clearError() {
  els.errorBanner.textContent = "";
  els.errorBanner.classList.add("hidden");
}

function showError(msg) {
  els.errorBanner.textContent = msg;
  els.errorBanner.classList.remove("hidden");
}

function levelColorVar(level) {
  const map = {
    CRITICAL: "var(--crit)",
    HIGH: "var(--high)",
    MEDIUM: "var(--med)",
    LOW: "var(--low)",
  };
  return map[level] || "var(--unk)";
}

function renderTriage(data) {
  els.farmTotal.textContent = `${data.total} farms`;
  const order = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
  els.severityBar.innerHTML = "";
  els.severityLegend.innerHTML = "";

  for (const lv of order) {
    const count = data.counts[lv] || 0;
    if (count > 0) {
      const seg = document.createElement("div");
      seg.className = `sev-seg-${lv}`;
      seg.style.width = `${(count / Math.max(1, data.total)) * 100}%`;
      seg.title = `${lv}: ${count}`;
      els.severityBar.appendChild(seg);
    }
    const leg = document.createElement("span");
    leg.className = "legend-item";
    leg.innerHTML = `<span class="legend-swatch sev-seg-${lv}"></span><span>${lv}: ${count}</span>`;
    els.severityLegend.appendChild(leg);
  }

  els.farmList.innerHTML = "";
  for (const f of data.farms) {
    const li = document.createElement("li");
    li.className = "farm-item";
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `farm-btn${f.id === state.selectedFarmId ? " active" : ""}`;
    btn.setAttribute("role", "option");
    btn.setAttribute("aria-selected", String(f.id === state.selectedFarmId));
    btn.innerHTML = `
      <span>
        <span class="farm-item-name">${f.name}</span>
        <span class="farm-item-sub">${f.county} &middot; ${f.stage.replaceAll("_", " ")}</span>
      </span>
      <span class="farm-item-score">
        <span>${f.farm_score ?? "--"}</span>
        <span class="level-badge level-${f.farm_level}">${f.farm_level}</span>
      </span>
    `;
    btn.addEventListener("click", () => {
      state.selectedFarmId = f.id;
      loadAll();
    });
    li.appendChild(btn);
    els.farmList.appendChild(li);
  }
}

function renderDetail(d) {
  els.farmName.textContent = `${d.farm.name} (${d.farm.county})`;
  const stageRel = d.stage_reliable ? "stage verified" : "partial weather window";
  els.farmMeta.textContent =
    `Maize · ${d.stage.replaceAll("_", " ")} (${d.gdd} GDD, ${stageRel}) · Completeness ${Math.round(d.data_completeness * 100)}%`;

  els.farmScore.textContent = d.farm_score ?? "--";
  els.farmLevel.textContent = d.farm_level;
  els.farmLevel.className = `level-badge level-${d.farm_level}`;
  state.currentLevel = d.farm_level;

  els.smsText.textContent = d.sms_preview.text;
  els.smsMeta.textContent = `${d.sms_preview.length} / 160 GSM-7 chars · ${d.farm.phone_masked}`;
  els.attribution.textContent = d.attribution;
  els.alertStatus.textContent =
    d.farm_level === "HIGH" || d.farm_level === "CRITICAL"
      ? "Eligible for SMS alert"
      : "Dashboard only (LOW/MEDIUM)";

  els.hazardTable.innerHTML = "";
  for (const h of d.hazards) {
    const row = document.createElement("div");
    row.className = "hazard-row";
    const pct = h.score == null ? 0 : Math.min(100, Math.max(0, h.score));
    const factorStr = (h.factors || [])
      .slice(0, 2)
      .map((f) => `${f.name.replaceAll("_", " ")}=${f.value ?? "unknown"}`)
      .join(" | ");

    row.innerHTML = `
      <span class="hazard-name">${h.name.replaceAll("_", " ")}</span>
      <div class="hazard-bar-track">
        <div class="hazard-bar-fill" style="width:${pct}%;background:${levelColorVar(h.level)}"></div>
      </div>
      <span>${h.score ?? "--"}</span>
      <span class="level-badge level-${h.level}">${h.level}</span>
      <div class="hazard-factors">Confidence: ${h.confidence}${factorStr ? " · " + factorStr : ""}</div>
    `;
    els.hazardTable.appendChild(row);
  }

  els.recList.innerHTML = "";
  if (state.lang === "sw") {
    const note = document.createElement("li");
    note.innerHTML = `<span class="rec-id">SW-POLICY</span>: Swahili translations are pending agronomist review; showing verified English guidance.`;
    els.recList.appendChild(note);
  }
  for (const r of d.recommendations) {
    const li = document.createElement("li");
    li.innerHTML = `<span class="rec-id">${r.id}</span>: ${r.text}`;
    els.recList.appendChild(li);
  }
  els.disclaimerText.textContent = d.disclaimer;
}

async function loadAll() {
  clearError();
  els.attribution.textContent = state.mode === "live" ? "Fetching live Open-Meteo weather..." : "Loading...";
  try {
    const q = `mode=${encodeURIComponent(state.mode)}&lang=${encodeURIComponent(state.lang)}`;
    const [tRes, dRes] = await Promise.all([
      fetch(`/demo/triage?${q}`),
      fetch(`/demo/farms/${state.selectedFarmId}?${q}`),
    ]);
    if (!tRes.ok) throw new Error(`Triage load failed (${tRes.status})`);
    if (!dRes.ok) throw new Error(`Farm detail failed (${dRes.status})`);
    const triage = await tRes.json();
    const detail = await dRes.json();
    renderTriage(triage);
    renderDetail(detail);
  } catch (err) {
    showError(`${err.message}. Switch to Synthetic Demo if offline.`);
  }
}

document.querySelectorAll("[data-mode]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-mode]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.mode = btn.dataset.mode;
    loadAll();
  });
});

document.querySelectorAll("[data-lang]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-lang]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.lang = btn.dataset.lang;
    loadAll();
  });
});

els.sendAlertBtn.addEventListener("click", async () => {
  els.alertStatus.textContent = "Dispatching...";
  const q = `mode=${encodeURIComponent(state.mode)}&lang=${encodeURIComponent(state.lang)}`;
  const res = await fetch(`/demo/farms/${state.selectedFarmId}/send-alert?${q}`, { method: "POST" });
  const data = await res.json();
  if (data.action === "send") {
    els.alertStatus.textContent = `SMS dispatched (${data.timestamp})`;
  } else if (data.action === "suppress_cooldown") {
    els.alertStatus.textContent = `Suppressed by 24h cooldown (${data.timestamp})`;
  } else if (data.level === "HIGH" || data.level === "CRITICAL") {
    els.alertStatus.textContent = `Already alerted at ${data.level} (${data.timestamp})`;
  } else {
    els.alertStatus.textContent = `Held on dashboard — SMS only for HIGH/CRITICAL (${data.timestamp})`;
  }
});

els.photoForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const file = els.photoInput.files[0];
  if (!file) {
    els.uploadStatus.textContent = "Choose a JPEG or PNG file first.";
    return;
  }
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch(`/demo/farms/${state.selectedFarmId}/photos`, { method: "POST", body: fd });
  const data = await res.json();
  els.uploadStatus.textContent = res.ok
    ? `Queued as ${data.stored_as}: ${data.triage}`
    : `Rejected (${res.status}): ${data.detail}`;
});

els.openRegisterBtn.addEventListener("click", () => els.registerModal.showModal());
els.closeRegisterBtn.addEventListener("click", () => els.registerModal.close());

els.registerForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  els.registerError.classList.add("hidden");
  const fd = new FormData(els.registerForm);
  const body = {
    name: fd.get("name"),
    county: fd.get("county"),
    lat: Number(fd.get("lat")),
    lon: Number(fd.get("lon")),
    planting_date: fd.get("planting_date"),
    crop: "maize",
  };
  const res = await fetch("/demo/farms", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = await res.json();
  if (!res.ok) {
    els.registerError.textContent = JSON.stringify(data.detail || "Validation failed");
    els.registerError.classList.remove("hidden");
    return;
  }
  state.selectedFarmId = data.id;
  els.registerModal.close();
  loadAll();
});

loadAll();
