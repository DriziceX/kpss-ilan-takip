const STORAGE_KEYS = {
  saved: "kpss-saved-ids",
  read: "kpss-read-ids",
  theme: "color-scheme",
};

const CATEGORY_ORDER = [
  "Tümü",
  "Merkezi (ÖSYM)",
  "Memur (A/B Grubu)",
  "Sözleşmeli (4/B)",
  "Belediye",
  "İşçi / İŞKUR",
  "Askeri / Güvenlik",
  "Diğer Kamu",
];

const state = {
  data: null,
  items: [],
  view: "all",
  category: "Tümü",
  search: "",
  sort: "newest",
  savedIds: loadSet(STORAGE_KEYS.saved),
  readIds: loadSet(STORAGE_KEYS.read),
};

const els = {
  lastUpdated: document.getElementById("last-updated"),
  statTotal: document.getElementById("stat-total"),
  statNew: document.getElementById("stat-new"),
  statUrgent: document.getElementById("stat-urgent"),
  statOfficial: document.getElementById("stat-official"),
  filterForm: document.getElementById("filter-form"),
  searchInput: document.getElementById("search-input"),
  clearSearchBtn: document.getElementById("clear-search-btn"),
  sortSelect: document.getElementById("sort-select"),
  viewChips: document.getElementById("view-chips"),
  savedCount: document.getElementById("saved-count"),
  categoryChips: document.getElementById("category-chips"),
  resultsCount: document.getElementById("results-count"),
  resetFiltersBtn: document.getElementById("reset-filters-btn"),
  listings: document.getElementById("listings"),
  errorState: document.getElementById("error-state"),
  errorMessage: document.getElementById("error-message"),
  retryLoadBtn: document.getElementById("retry-load-btn"),
  emptyState: document.getElementById("empty-state"),
  emptyResetBtn: document.getElementById("empty-reset-btn"),
  footerSources: document.getElementById("footer-sources"),
  openSettingsBtn: document.getElementById("open-settings-btn"),
  settingsDialog: document.getElementById("settings-dialog"),
  closeSettingsBtn: document.getElementById("close-settings-btn"),
  sourceStatusBody: document.getElementById("source-status-body"),
  themeSystemLabel: document.getElementById("theme-system-label"),
  clearSavedBtn: document.getElementById("clear-saved-btn"),
  clearReadBtn: document.getElementById("clear-read-btn"),
  toast: document.getElementById("toast"),
};

let announceTimer = null;
let toastTimer = null;

function loadSet(key) {
  try {
    const raw = localStorage.getItem(key);
    const parsed = raw ? JSON.parse(raw) : [];
    return new Set(Array.isArray(parsed) ? parsed : []);
  } catch {
    return new Set();
  }
}

function persistSet(key, set) {
  try {
    localStorage.setItem(key, JSON.stringify([...set]));
  } catch {
    // Ignore quota or privacy mode errors.
  }
}

function trLower(text) {
  return String(text || "").toLocaleLowerCase("tr");
}

function getTodayTrIso() {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Istanbul",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const y = parts.find((p) => p.type === "year")?.value || "2026";
  const m = parts.find((p) => p.type === "month")?.value || "01";
  const d = parts.find((p) => p.type === "day")?.value || "01";
  return `${y}-${m}-${d}`;
}

function dayDiffFromToday(isoDate) {
  if (!isoDate) return null;
  const todayStr = getTodayTrIso();
  const a = new Date(`${isoDate.slice(0, 10)}T00:00:00Z`).getTime();
  const b = new Date(`${todayStr}T00:00:00Z`).getTime();
  if (Number.isNaN(a) || Number.isNaN(b)) return null;
  return Math.round((a - b) / 864e5);
}

function isNewItem(item) {
  const diff = dayDiffFromToday(item.yayinTarihi);
  return diff !== null && diff >= -3 && diff <= 1;
}

function isUrgentItem(item) {
  const diff = dayDiffFromToday(item.sonBasvuru);
  if (diff !== null) return diff >= 0 && diff <= 3;
  return item.durum === "son-gunler";
}

function formatDateTr(isoDate) {
  if (!isoDate) return "";
  const dt = new Date(`${isoDate.slice(0, 10)}T12:00:00Z`);
  if (Number.isNaN(dt.getTime())) return isoDate;
  return dt.toLocaleDateString("tr-TR", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "Europe/Istanbul",
  });
}

function formatTimestampTr(isoString) {
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return isoString;
  return dt.toLocaleString("tr-TR", {
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "Europe/Istanbul",
  });
}

function showToast(message) {
  els.toast.textContent = message;
  clearTimeout(toastTimer);
  try {
    if (typeof els.toast.showPopover === "function") {
      els.toast.showPopover();
    } else {
      els.toast.hidden = false;
    }
  } catch {
    els.toast.hidden = false;
  }
  toastTimer = setTimeout(() => {
    try {
      if (typeof els.toast.hidePopover === "function") {
        els.toast.hidePopover();
      } else {
        els.toast.hidden = true;
      }
    } catch {
      els.toast.hidden = true;
    }
  }, 2200);
}

function svgIcon(pathD, filled = false) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", "16");
  svg.setAttribute("height", "16");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("fill", filled ? "currentColor" : "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.9");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS(ns, "path");
  path.setAttribute("d", pathD);
  svg.append(path);
  return svg;
}

function createBadge(text, className = "") {
  const span = document.createElement("span");
  span.className = className ? `badge ${className}` : "badge";
  span.textContent = text;
  return span;
}

function matchesView(item) {
  switch (state.view) {
    case "new":
      return isNewItem(item);
    case "urgent":
      return isUrgentItem(item);
    case "official":
      return Boolean(item.resmi);
    case "saved":
      return state.savedIds.has(item.id);
    case "unread":
      return !state.readIds.has(item.id);
    default:
      return true;
  }
}

function matchesSearch(item, q) {
  if (!q) return true;
  const hay = trLower(
    [
      item.kurum,
      item.baslik,
      item.kategori,
      item.kaynak,
      (item.egitim || []).join(" "),
      (item.puanTurleri || []).join(" "),
    ].join(" ")
  );
  return hay.includes(q);
}

function sortItems(items) {
  const copy = [...items];
  if (state.sort === "deadline") {
    copy.sort((a, b) => {
      const da = a.sonBasvuru || "9999-12-31";
      const db = b.sonBasvuru || "9999-12-31";
      if (da !== db) return da.localeCompare(db);
      return (b.yayinTarihi || "").localeCompare(a.yayinTarihi || "");
    });
  } else if (state.sort === "quota") {
    copy.sort((a, b) => {
      const qa = typeof a.kontenjan === "number" ? a.kontenjan : -1;
      const qb = typeof b.kontenjan === "number" ? b.kontenjan : -1;
      if (qa !== qb) return qb - qa;
      return (b.yayinTarihi || "").localeCompare(a.yayinTarihi || "");
    });
  } else {
    copy.sort((a, b) => {
      const pa = a.yayinTarihi || "";
      const pb = b.yayinTarihi || "";
      if (pa !== pb) return pb.localeCompare(pa);
      return (a.sonBasvuru || "9999-12-31").localeCompare(b.sonBasvuru || "9999-12-31");
    });
  }
  return copy;
}

function renderSummary() {
  const total = state.items.length;
  const newCount = state.items.filter(isNewItem).length;
  const urgentCount = state.items.filter(isUrgentItem).length;
  const officialCount = state.items.filter((i) => i.resmi).length;

  els.statTotal.textContent = String(total);
  els.statNew.textContent = String(newCount);
  els.statUrgent.textContent = String(urgentCount);
  els.statOfficial.textContent = String(officialCount);
  els.savedCount.textContent = String(state.savedIds.size);
}

function renderCategoryChips() {
  const counts = new Map();
  for (const item of state.items) {
    counts.set(item.kategori, (counts.get(item.kategori) || 0) + 1);
  }
  const available = CATEGORY_ORDER.filter((cat) => cat === "Tümü" || counts.has(cat));
  for (const cat of counts.keys()) {
    if (!available.includes(cat)) available.push(cat);
  }

  const buttons = available.map((cat) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "chip";
    btn.dataset.category = cat;
    btn.setAttribute("aria-pressed", String(state.category === cat));
    btn.textContent = cat;

    const countSpan = document.createElement("span");
    countSpan.className = "chip-count";
    countSpan.textContent = String(cat === "Tümü" ? state.items.length : counts.get(cat) || 0);
    btn.append(" ", countSpan);

    btn.addEventListener("click", () => {
      state.category = cat;
      renderCategoryChips();
      renderListings();
    });
    return btn;
  });

  els.categoryChips.replaceChildren(...buttons);
}

function buildCard(item) {
  const li = document.createElement("li");
  li.className = "listing-item";

  const article = document.createElement("article");
  const isSaved = state.savedIds.has(item.id);
  const isRead = state.readIds.has(item.id);
  article.className = isRead ? "listing-card is-read" : "listing-card";

  // Top row: badges + personal actions
  const top = document.createElement("div");
  top.className = "card-top";

  const badges = document.createElement("div");
  badges.className = "badge-row";

  if (isNewItem(item)) badges.append(createBadge("Yeni", "badge-new"));

  const deadlineDiff = dayDiffFromToday(item.sonBasvuru);
  if (deadlineDiff !== null && deadlineDiff === 0) {
    badges.append(createBadge("Bugün son gün", "badge-urgent"));
  } else if (deadlineDiff !== null && deadlineDiff > 0 && deadlineDiff <= 3) {
    badges.append(createBadge(`${deadlineDiff} gün kaldı`, "badge-urgent"));
  } else if (item.durum === "yakinda") {
    badges.append(createBadge("Yakında", "badge-soon"));
  }

  if (item.resmi) {
    badges.append(createBadge("Resmî", "badge-official"));
  }
  badges.append(createBadge(item.kategori || "Diğer Kamu"));

  const actions = document.createElement("div");
  actions.className = "card-actions";

  const saveBtn = document.createElement("button");
  saveBtn.type = "button";
  saveBtn.className = "icon-action-btn btn-save";
  saveBtn.setAttribute("aria-pressed", String(isSaved));
  saveBtn.setAttribute("aria-label", isSaved ? "Kaydedilenlerden çıkar" : "İlanı kaydet");
  saveBtn.append(
    svgIcon(
      "M12 17.27 18.18 21l-1.64-7.03L22 9.24l-7.19-.61L12 2 9.19 8.63 2 9.24l5.46 4.73L5.82 21z",
      isSaved
    )
  );
  saveBtn.addEventListener("click", () => toggleSaved(item.id));

  const readBtn = document.createElement("button");
  readBtn.type = "button";
  readBtn.className = "icon-action-btn btn-read";
  readBtn.setAttribute("aria-pressed", String(isRead));
  readBtn.setAttribute("aria-label", isRead ? "Okunmadı olarak işaretle" : "İncelendi olarak işaretle");
  readBtn.append(svgIcon("M20 6 9 17l-5-5", false));
  readBtn.addEventListener("click", () => toggleRead(item.id));

  actions.append(saveBtn, readBtn);
  top.append(badges, actions);

  // Body
  const body = document.createElement("div");
  body.className = "card-body";

  const org = document.createElement("p");
  org.className = "card-org";
  org.textContent = item.kurum || "Kamu Kurumu";

  const title = document.createElement("h2");
  title.className = "card-title";
  const titleLink = document.createElement("a");
  titleLink.href = item.link;
  titleLink.target = "_blank";
  titleLink.rel = "noopener noreferrer";
  titleLink.textContent = item.baslik;
  titleLink.addEventListener("click", () => {
    if (!state.readIds.has(item.id)) {
      state.readIds.add(item.id);
      persistSet(STORAGE_KEYS.read, state.readIds);
      article.classList.add("is-read");
      readBtn.setAttribute("aria-pressed", "true");
      readBtn.setAttribute("aria-label", "Okunmadı olarak işaretle");
    }
  });
  title.append(titleLink);
  body.append(org, title);

  const extraTags = [...(item.egitim || []), ...(item.puanTurleri || [])];
  if (extraTags.length) {
    const tagRow = document.createElement("div");
    tagRow.className = "card-tags";
    for (const t of extraTags) {
      const chip = document.createElement("span");
      chip.className = "tag-chip";
      chip.textContent = t;
      tagRow.append(chip);
    }
    body.append(tagRow);
  }

  // Footer
  const footer = document.createElement("div");
  footer.className = "card-footer";

  const meta = document.createElement("div");
  meta.className = "meta-group";

  if (item.yayinTarihi) {
    const pub = document.createElement("span");
    pub.className = "meta-item";
    pub.textContent = `Yayım: ${formatDateTr(item.yayinTarihi)}`;
    meta.append(pub);
  }

  if (item.sonBasvuru) {
    const dl = document.createElement("span");
    dl.className = deadlineDiff !== null && deadlineDiff <= 3 ? "meta-item meta-deadline-urgent" : "meta-item";
    dl.append("Son: ");
    const strong = document.createElement("strong");
    strong.textContent = formatDateTr(item.sonBasvuru);
    dl.append(strong);
    meta.append(dl);
  }

  if (typeof item.kontenjan === "number" && item.kontenjan > 0) {
    const quota = document.createElement("span");
    quota.className = "meta-item";
    const strong = document.createElement("strong");
    strong.textContent = `${item.kontenjan.toLocaleString("tr-TR")} kişi`;
    quota.append(strong);
    meta.append(quota);
  }

  const src = document.createElement("span");
  src.className = "meta-item";
  src.textContent = item.kaynak || "";
  meta.append(src);

  const ctaWrap = document.createElement("div");
  ctaWrap.className = "meta-group";

  if (item.ozetLink && item.ozetLink !== item.link) {
    const summaryLink = document.createElement("a");
    summaryLink.href = item.ozetLink;
    summaryLink.target = "_blank";
    summaryLink.rel = "noopener noreferrer";
    summaryLink.className = "card-secondary-link";
    summaryLink.textContent = "Özet";
    ctaWrap.append(summaryLink);
  }

  const cta = document.createElement("a");
  cta.href = item.link;
  cta.target = "_blank";
  cta.rel = "noopener noreferrer";
  cta.className = "card-link-cta";
  cta.append(item.resmi ? "Resmî ilana git" : "İlana git", " →");
  ctaWrap.append(cta);

  footer.append(meta, ctaWrap);
  article.append(top, body, footer);
  li.append(article);
  return li;
}

function scheduleCountAnnouncement(text) {
  clearTimeout(announceTimer);
  announceTimer = setTimeout(() => {
    els.resultsCount.textContent = text;
  }, 150);
}

function hasActiveFilters() {
  return state.view !== "all" || state.category !== "Tümü" || state.search.trim().length > 0;
}

function renderListings() {
  const q = trLower(state.search.trim());
  const filtered = state.items.filter(
    (item) =>
      matchesView(item) &&
      (state.category === "Tümü" || item.kategori === state.category) &&
      matchesSearch(item, q)
  );
  const sorted = sortItems(filtered);

  els.clearSearchBtn.hidden = state.search.length === 0;
  els.resetFiltersBtn.hidden = !hasActiveFilters();
  els.errorState.hidden = true;

  const countText =
    filtered.length === state.items.length
      ? `${filtered.length} güncel ilan listeleniyor`
      : `${state.items.length} ilan içinden ${filtered.length} ilan gösteriliyor`;
  scheduleCountAnnouncement(countText);

  if (sorted.length === 0) {
    els.listings.replaceChildren();
    els.emptyState.hidden = false;
    return;
  }

  els.emptyState.hidden = true;
  els.listings.replaceChildren(...sorted.map(buildCard));
}

function toggleSaved(id) {
  if (state.savedIds.has(id)) {
    state.savedIds.delete(id);
    showToast("Kaydedilenlerden çıkarıldı.");
  } else {
    state.savedIds.add(id);
    showToast("İlan kaydedildi.");
  }
  persistSet(STORAGE_KEYS.saved, state.savedIds);
  renderSummary();
  renderListings();
}

function toggleRead(id) {
  if (state.readIds.has(id)) {
    state.readIds.delete(id);
    showToast("Okunmadı olarak işaretlendi.");
  } else {
    state.readIds.add(id);
    showToast("İncelendi olarak işaretlendi.");
  }
  persistSet(STORAGE_KEYS.read, state.readIds);
  renderListings();
}

function updateViewChips() {
  for (const btn of els.viewChips.querySelectorAll("button[data-view]")) {
    btn.setAttribute("aria-pressed", String(btn.dataset.view === state.view));
  }
}

function resetFilters() {
  state.view = "all";
  state.category = "Tümü";
  state.search = "";
  els.searchInput.value = "";
  updateViewChips();
  renderCategoryChips();
  renderListings();
}

function renderSourceStatus() {
  const durumlar = state.data?.kaynakDurumlari || {};
  const entries = Object.entries(durumlar);
  if (entries.length === 0) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = 4;
    td.textContent = "Kaynak durum bilgisi henüz oluşmadı.";
    tr.append(td);
    els.sourceStatusBody.replaceChildren(tr);
    return;
  }

  const rows = entries.map(([name, info]) => {
    const tr = document.createElement("tr");
    const tdName = document.createElement("td");
    tdName.textContent = name;

    const tdType = document.createElement("td");
    tdType.textContent = info.resmi ? "Resmî (.gov.tr)" : "Yapısal Derleme";

    const tdStatus = document.createElement("td");
    const pill = document.createElement("span");
    if (info.durum === "ok") {
      pill.className = "status-pill status-pill-ok";
      pill.textContent = "Aktif";
    } else if (info.durum === "engelli_yurtdisi") {
      pill.className = "status-pill status-pill-warn";
      pill.textContent = "TR IP gerekli (403)";
    } else {
      pill.className = "status-pill status-pill-err";
      pill.textContent = "Geçici hata";
    }
    tdStatus.append(pill);

    const tdCount = document.createElement("td");
    tdCount.textContent = String(info.adet ?? 0);
    tr.append(tdName, tdType, tdStatus, tdCount);
    return tr;
  });

  els.sourceStatusBody.replaceChildren(...rows);

  const okNames = entries.filter(([, info]) => info.durum === "ok").map(([name]) => name);
  if (okNames.length) {
    els.footerSources.textContent = `Aktif kaynaklar: ${okNames.join(" • ")}`;
  }
}

/* Theme management (3-state: system / light / dark) */
const systemDarkMq = window.matchMedia("(prefers-color-scheme: dark)");

function getStoredTheme() {
  try {
    const val = localStorage.getItem(STORAGE_KEYS.theme);
    return val === "light" || val === "dark" ? val : "system";
  } catch {
    return "system";
  }
}

function applyTheme(choice) {
  const meta = document.querySelector('meta[name="color-scheme"]');
  if (meta) {
    meta.content = choice === "light" || choice === "dark" ? choice : "light dark";
  }
  const radio = document.querySelector(`input[name="theme-choice"][value="${choice}"]`);
  if (radio) radio.checked = true;
}

function updateSystemThemeLabel() {
  els.themeSystemLabel.textContent = systemDarkMq.matches ? "Sistem (Koyu)" : "Sistem (Açık)";
}

function initThemeControls() {
  updateSystemThemeLabel();
  applyTheme(getStoredTheme());

  systemDarkMq.addEventListener("change", updateSystemThemeLabel);

  for (const input of document.querySelectorAll('input[name="theme-choice"]')) {
    input.addEventListener("change", (ev) => {
      const val = ev.target.value;
      try {
        if (val === "system") {
          localStorage.removeItem(STORAGE_KEYS.theme);
        } else {
          localStorage.setItem(STORAGE_KEYS.theme, val);
        }
      } catch {
        // Apply visually even when storage is blocked.
      }
      applyTheme(val);
    });
  }

  window.addEventListener("storage", (ev) => {
    if (ev.key === STORAGE_KEYS.theme) {
      applyTheme(getStoredTheme());
    }
  });
}

async function loadData() {
  els.errorState.hidden = true;
  try {
    const res = await fetch("data/ilanlar.json", { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const payload = await res.json();
    state.data = payload;
    state.items = Array.isArray(payload.ilanlar) ? payload.ilanlar : [];

    els.lastUpdated.textContent = payload.guncelleme
      ? `Son güncelleme: ${formatTimestampTr(payload.guncelleme)}`
      : "Güncel ilan listesi";

    renderSummary();
    renderCategoryChips();
    renderSourceStatus();
    renderListings();
  } catch (err) {
    state.items = [];
    els.listings.replaceChildren();
    els.emptyState.hidden = true;
    els.errorState.hidden = false;
    els.errorMessage.textContent = `Veri dosyası okunamadı (${err.message}).`;
    els.lastUpdated.textContent = "Bağlantı hatası";
    els.resultsCount.textContent = "Veri yüklenemedi";
  }
}

function bindEvents() {
  els.filterForm.addEventListener("submit", (ev) => ev.preventDefault());

  els.searchInput.addEventListener("input", () => {
    state.search = els.searchInput.value;
    renderListings();
  });

  els.clearSearchBtn.addEventListener("click", () => {
    state.search = "";
    els.searchInput.value = "";
    renderListings();
    els.searchInput.focus();
  });

  els.sortSelect.addEventListener("change", () => {
    state.sort = els.sortSelect.value;
    renderListings();
  });

  for (const btn of els.viewChips.querySelectorAll("button[data-view]")) {
    btn.addEventListener("click", () => {
      state.view = btn.dataset.view;
      updateViewChips();
      renderListings();
    });
  }

  els.resetFiltersBtn.addEventListener("click", resetFilters);
  els.emptyResetBtn.addEventListener("click", resetFilters);
  els.retryLoadBtn.addEventListener("click", loadData);

  els.openSettingsBtn.addEventListener("click", () => {
    els.settingsDialog.showModal();
  });

  els.closeSettingsBtn.addEventListener("click", () => {
    els.settingsDialog.close();
  });

  // Fallback light-dismiss for browsers without closedby="any"
  els.settingsDialog.addEventListener("click", (ev) => {
    if (ev.target === els.settingsDialog && !("closedBy" in HTMLDialogElement.prototype)) {
      els.settingsDialog.close();
    }
  });

  els.clearSavedBtn.addEventListener("click", () => {
    state.savedIds.clear();
    persistSet(STORAGE_KEYS.saved, state.savedIds);
    renderSummary();
    renderListings();
    showToast("Kaydedilen ilanlar temizlendi.");
  });

  els.clearReadBtn.addEventListener("click", () => {
    state.readIds.clear();
    persistSet(STORAGE_KEYS.read, state.readIds);
    renderListings();
    showToast("İncelendi işaretleri temizlendi.");
  });

  document.addEventListener("keydown", (ev) => {
    if (
      ev.key === "/" &&
      !ev.ctrlKey &&
      !ev.metaKey &&
      !ev.altKey &&
      !els.settingsDialog.open &&
      !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName || "")
    ) {
      ev.preventDefault();
      els.searchInput.focus();
    }
  });
}

initThemeControls();
bindEvents();
loadData();
