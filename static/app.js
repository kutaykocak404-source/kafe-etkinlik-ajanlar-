const state = {
  view: "dashboard",
  filterStatus: "all",
  assetCategoryFilter: "all",
  packages: [],
  assets: [],
  logoAssets: [],
  selectedPackageId: null,
  visualVariant: "feed",
  activeSubtab: "post",
  activeRunId: null,
  pollTimer: null,
  overview: null,
};

const PRESET_MOOD_TAGS = [
  "Ana Logo",
  "Seramik & Kil",
  "Kahve & Matcha",
  "Mum & Huzur",
  "Resim & Linol",
  "Kolaj & Zine",
  "Gece & Sosyal",
];

const ASSET_CAT_LABELS = {
  logo: "Logo / Maskot",
  inspiration: "İlham & Fikir",
  poster_ref: "Afiş Stili",
  cafe_photo: "Mekan Foto",
};

const STATUS_LABELS = {
  pending_review: "Onay Bekliyor",
  approved: "Onaylandı",
  revision_requested: "Revizyon İstendi",
  published: "Yayınlandı",
  archived: "Arşiv",
};

const VIEW_META = {
  dashboard: [
    "Atölye Brief & Antigravity Ekibi",
    "Ne zaman isterseniz aklınızdaki fikirleri girin; Antigravity çevrenizi araştırıp fiyat belirlesin, projenizi geliştirsin ve Instagram görsellerini üretsin.",
  ],
  queue: [
    "Instagram & Workshop Onay Kuyruğu",
    "Üretilen görselleri, metinleri, kâr hesabını, 4 slayt Carousel & QR afişlerini düzenleyin ve HTML + ZIP indirin.",
  ],
  calendar: [
    "Aylık Atölye Takvimi & Kafe QR Afişi",
    "Seçtiğiniz atölyeleri tek tıkla 4:5 Instagram Takvim postuna ve kafe kasası için QR kodlu A4 baskı afişine birleştirin.",
  ],
  assets: [
    "Marka Assetleri & İlham Dönüştürücü",
    "Mongel vektör logolarınızı (SVG, AI, PDF, PNG...) veya dışarıdan beğendiğiniz görselleri yükleyin; sistem otomatik dönüştürüp tüm ajanların kullanımına sunsun.",
  ],
  trends: [
    "Bölge & Pazar Analiz Arşivi",
    "Antigravity'nin bulunduğunuz semt için yaptığı canlı rakip, fiyat ve trend araştırmaları.",
  ],
  settings: [
    "Kafe Marka Profili",
    "Marka dilinizi, renk paletinizi ve semtinizi kaydedin — harici API anahtarı gerekmeden her üretimde otomatik kullanılır.",
  ],
};

function esc(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function toast(msg, type = "info") {
  const container = document.getElementById("toastContainer");
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = msg;
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {}
    throw new Error(detail);
  }
  return res.json();
}

function switchView(viewName) {
  state.view = viewName;
  document.querySelectorAll(".view").forEach((el) => el.classList.remove("active"));
  document.getElementById(`view-${viewName}`).classList.add("active");
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.view === viewName);
  });
  const [title, sub] = VIEW_META[viewName] || ["", ""];
  document.getElementById("pageTitle").textContent = title;
  document.getElementById("pageSubtitle").textContent = sub;

  if (viewName === "queue") {
    loadLogoAssets();
    loadPackages();
  }
  if (viewName === "calendar") loadCalendarBuilder();
  if (viewName === "assets") loadAssets();
  if (viewName === "trends") loadTrends();
  if (viewName === "settings") loadSettings();
}

function formatDateTime(iso) {
  if (!iso) return "—";
  try {
    return new Date(iso).toLocaleString("tr-TR", {
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

async function loadOverview() {
  try {
    const data = await api("/api/overview");
    state.overview = data;

    document.getElementById("sidebarCafeName").textContent = data.cafe_name;
    document.getElementById("sidebarCafeCity").textContent = data.city_district;
    const mark = document.getElementById("sidebarBrandMark");
    if (mark && data.main_logo_url) {
      mark.innerHTML = `<img src="${esc(data.main_logo_url)}" alt="${esc(data.cafe_name)}" />`;
    }

    const distInput = document.getElementById("briefDistrictInput");
    if (distInput && !distInput.value) {
      distInput.value = data.city_district || "";
    }

    const banner = document.getElementById("modeBanner");
    banner.classList.toggle("live", Boolean(data.antigravity_direct || data.has_api_key));
    document.getElementById("modeTitle").textContent = data.antigravity_direct
      ? "Antigravity Doğrudan Bağlı"
      : "Antigravity Sohbet Köprüsü";
    document.getElementById("modeSubtitle").textContent = data.has_api_key
      ? `5 Ajan + Nano Banana API (${data.image_model})`
      : "API Anahtarsız • Tek Tıkla Çalışır";

    const s = data.stats;
    document.getElementById("kpiPending").textContent = s.pending_review || 0;
    document.getElementById("kpiApproved").textContent = s.approved || 0;
    document.getElementById("kpiPublished").textContent = s.published || 0;
    document.getElementById("kpiRuns").textContent = s.total_runs || 0;
    document.getElementById("pendingNavBadge").textContent = s.pending_review || 0;
    const assetsBadge = document.getElementById("assetsNavBadge");
    if (assetsBadge) assetsBadge.textContent = data.assets_count ?? 0;

    renderLatestRun(data.latest_run);

    if (data.latest_run && data.latest_run.status === "running") {
      startPollingRun(data.latest_run.id);
    }
  } catch (err) {
    toast(`Genel bakış yüklenemedi: ${err.message}`, "error");
  }
}

function updateAgentRosterVisual(stage, status) {
  const order = ["trend_radar", "workshop_curator", "workshop_guide", "instagram_strategist", "visual_designer"];
  const activeIdx = order.indexOf(stage);
  document.querySelectorAll("#agentRoster .agent-card").forEach((card) => {
    const st = card.dataset.stage;
    const idx = order.indexOf(st);
    const label = card.querySelector(".agent-state");
    card.classList.remove("active", "done");

    if (status === "completed") {
      card.classList.add("done");
      label.textContent = "Tamamlandı";
    } else if (status === "running") {
      if (idx < activeIdx) {
        card.classList.add("done");
        label.textContent = "Tamamlandı";
      } else if (idx === activeIdx) {
        card.classList.add("active");
        label.textContent = "Çalışıyor...";
      } else {
        label.textContent = "Sırada";
      }
    } else {
      label.textContent = "Hazır";
    }
  });
}

function renderLatestRun(run) {
  const meta = document.getElementById("latestRunMeta");
  const body = document.getElementById("latestRunBody");
  const goBtn = document.getElementById("goToQueueFromSummary");

  if (!run) {
    meta.textContent = "Henüz bir üretim yapılmadı. Yukarıdan fikrinizi yazıp ekibi başlatabilirsiniz.";
    body.innerHTML =
      "Brief gönderdiğinizde bölge analizi, fiyat özeti ve hazırlanan atölyeler burada görünecek.";
    goBtn.classList.add("hidden");
    updateAgentRosterVisual("", "idle");
    return;
  }

  updateAgentRosterVisual(run.current_stage, run.status);
  meta.textContent = `Üretim #${run.id} • ✦ Antigravity (API'siz) • ${formatDateTime(run.created_at)} • ${run.package_count} paket üretildi`;

  if (run.trend_report) {
    goBtn.classList.remove("hidden");
    const tr = run.trend_report;
    body.innerHTML = `
      <div style="display:flex; flex-direction:column; gap:12px;">
        <div>
          <strong style="font-family:Fraunces,serif; font-size:1.1rem;">${esc(tr.week_theme)}</strong>
          <p style="margin:6px 0 0; color:var(--ink-muted);">${esc(tr.executive_summary)}</p>
        </div>
        <div class="info-box">
          <small>Bölge &amp; Dönem Fırsatı</small>
          <strong>${esc(tr.seasonal_hook)}</strong>
        </div>
      </div>
    `;
  } else if (run.status === "failed") {
    body.innerHTML = `<div style="color:var(--danger);">Üretim hata verdi: ${esc(run.error_message || "Bilinmeyen hata")}</div>`;
  }
}

async function launchBrief() {
  const userBrief = document.getElementById("customFocusInput").value.trim();
  const cityDistrict = (document.getElementById("briefDistrictInput")?.value || "").trim();
  const workshopCount = Number(document.getElementById("runWorkshopCount").value || 2);
  const generateStory = document.getElementById("runStoryVisuals").checked;

  if (!userBrief) {
    toast("Önce aklınızdaki atölye fikrini kısaca yazın.", "error");
    document.getElementById("customFocusInput").focus();
    return;
  }

  const btn = document.getElementById("launchBriefBtn");
  btn.disabled = true;
  document.getElementById("fallbackCommandBox").classList.add("hidden");

  try {
    const res = await api("/api/briefs/launch", {
      method: "POST",
      body: JSON.stringify({
        city_district: cityDistrict,
        workshop_count: workshopCount,
        user_brief: userBrief,
        generate_story_visuals: generateStory,
      }),
    });

    if (res.launched_directly && res.run_id) {
      toast(`Antigravity ekibi çalışmaya başladı! (Üretim #${res.run_id})`, "success");
      startPollingRun(res.run_id);
    } else {
      btn.disabled = false;
      const box = document.getElementById("fallbackCommandBox");
      document.getElementById("fallbackCommandText").textContent = res.chat_command;
      box.classList.remove("hidden");
      try {
        await navigator.clipboard.writeText(res.chat_command);
        toast("Brief kaydedildi ve Antigravity komutu panoya kopyalandı!", "success");
      } catch {
        toast("Brief kaydedildi! Komutu Antigravity sohbetine yapıştırabilirsiniz.", "success");
      }
    }
  } catch (err) {
    btn.disabled = false;
    toast(err.message, "error");
  }
}

function startPollingRun(runId) {
  state.activeRunId = runId;
  const box = document.getElementById("liveProgressBox");
  box.classList.remove("hidden");
  document.getElementById("launchBriefBtn").disabled = true;

  if (state.pollTimer) clearInterval(state.pollTimer);

  const poll = async () => {
    try {
      const { run } = await api(`/api/runs/${runId}`);
      document.getElementById("liveProgressPct").textContent = `${run.progress_pct}%`;
      document.getElementById("liveProgressFill").style.width = `${run.progress_pct}%`;
      document.getElementById("liveProgressTitle").textContent =
        run.status === "completed"
          ? `Üretim #${run.id} tamamlandı!`
          : run.status === "failed"
          ? `Üretim #${run.id} hata ile durdu`
          : `Antigravity ekibi çalışıyor (Üretim #${run.id})...`;

      const consoleEl = document.getElementById("liveLogConsole");
      consoleEl.innerHTML = (run.logs || [])
        .map(
          (l) =>
            `<div class="log-line"><span class="log-agent">[${esc(l.agent)}]</span><span>${esc(l.message)}</span></div>`
        )
        .join("");
      consoleEl.scrollTop = consoleEl.scrollHeight;
      updateAgentRosterVisual(run.current_stage, run.status);

      if (run.status === "completed" || run.status === "failed") {
        clearInterval(state.pollTimer);
        state.pollTimer = null;
        document.getElementById("launchBriefBtn").disabled = false;
        await loadOverview();
        if (run.status === "completed") {
          toast("Yeni workshop & Nano Banana görsel paketleri Onay Kuyruğu'na eklendi!", "success");
        } else {
          toast(`Üretim hatası: ${run.error_message || "Detaylar logda"}`, "error");
        }
      }
    } catch {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
      document.getElementById("launchBriefBtn").disabled = false;
    }
  };

  poll();
  state.pollTimer = setInterval(poll, 2500);
}

/* ------------------ APPROVAL QUEUE ------------------ */

async function loadPackages() {
  try {
    const data = await api(`/api/packages?status=${encodeURIComponent(state.filterStatus)}`);
    state.packages = data.packages || [];
    document.getElementById("pendingNavBadge").textContent = data.stats?.pending_review ?? 0;

    if (
      state.packages.length > 0 &&
      !state.packages.some((p) => p.id === state.selectedPackageId)
    ) {
      state.selectedPackageId = state.packages[0].id;
    } else if (state.packages.length === 0) {
      state.selectedPackageId = null;
    }

    renderPackageList();
    renderInspector();

    const clearFiltBtn = document.getElementById("clearFilteredQueueBtn");
    if (clearFiltBtn) {
      clearFiltBtn.classList.toggle("hidden", state.filterStatus === "all");
    }
  } catch (err) {
    toast(`Paketler yüklenemedi: ${err.message}`, "error");
  }
}

function renderPackageList() {
  const container = document.getElementById("packageList");
  if (!state.packages.length) {
    container.innerHTML = `<div class="card"><div class="empty-inline">Bu filtrede workshop paketi bulunmuyor.</div></div>`;
    return;
  }

  container.innerHTML = state.packages
    .map((pkg) => {
      const ws = pkg.workshop;
      const selected = pkg.id === state.selectedPackageId ? "selected" : "";
      const imgSrc = pkg.feed_image_url || "";
      return `
        <div class="pkg-item ${selected}" data-id="${pkg.id}">
          <img class="pkg-thumb" src="${esc(imgSrc)}" alt="${esc(ws.title)}" />
          <div>
            <div class="pkg-item-title">${esc(ws.title)}</div>
            <div class="pkg-item-meta">${esc(ws.category)} • ${esc(ws.suggested_price_try)} TL • Skor ${esc(ws.trend_score)}</div>
            <span class="status-badge status-${esc(pkg.status)}">${esc(STATUS_LABELS[pkg.status] || pkg.status)}</span>
          </div>
        </div>
      `;
    })
    .join("");

  container.querySelectorAll(".pkg-item").forEach((el) => {
    el.addEventListener("click", () => {
      state.selectedPackageId = Number(el.dataset.id);
      renderPackageList();
      renderInspector();
    });
  });
}

async function pollPackageUntilUpdated(packageId, previousUpdatedAt, successMsg, onDone, conversationId = null) {
  let attempts = 0;
  let idleSeen = 0;
  const maxAttempts = 60;
  const timer = setInterval(async () => {
    attempts += 1;
    try {
      const { package: fresh } = await api(`/api/packages/${packageId}`);
      if (fresh.updated_at !== previousUpdatedAt) {
        clearInterval(timer);
        replacePackageInState(fresh);
        if ((fresh.reviewer_notes || "").startsWith("[HATA]")) {
          toast(fresh.reviewer_notes.replace("[HATA]", "").trim(), "error");
        } else {
          toast(successMsg, "success");
        }
        if (onDone) onDone();
        return;
      }
      if (conversationId && attempts >= 3) {
        const st = await api(`/api/conversations/${encodeURIComponent(conversationId)}/status`);
        if (st.run_state === "RUN_STATE_IDLE") {
          idleSeen += 1;
          if (idleSeen >= 2) {
            clearInterval(timer);
            toast(
              "Görev tamamlandı ama görsel/metin güncellenemedi (ör. Nano Banana görsel üretim kotası dolmuş olabilir).",
              "error"
            );
            if (onDone) onDone();
            return;
          }
        }
      }
    } catch {}
    if (attempts >= maxAttempts) {
      clearInterval(timer);
      toast("Antigravity arka planda çalışmaya devam ediyor; birazdan Yenile butonuna basabilirsiniz.", "info");
      if (onDone) onDone();
    }
  }, 2500);
}

function renderInspector() {
  const wrap = document.getElementById("packageInspector");
  const pkg = state.packages.find((p) => p.id === state.selectedPackageId);
  if (!pkg) {
    wrap.innerHTML = `
      <div class="empty-state">
        <div class="empty-icon">◫</div>
        <h3>İncelemek için bir workshop paketi seçin</h3>
        <p>Onay kuyruğunuz boşsa Atölye Brief ekranından ilk projenizi başlatabilirsiniz.</p>
      </div>
    `;
    return;
  }

  const ws = pkg.workshop;
  const ig = pkg.instagram;
  const hasStory = Boolean(pkg.story_image_url);
  const currentVariant = state.visualVariant === "story" && hasStory ? "story" : "feed";
  const currentImg = currentVariant === "story" ? pkg.story_image_url : pkg.feed_image_url;
  const handle = state.overview?.instagram_handle || "@atolyekahve";

  wrap.innerHTML = `
    <div class="inspector-top">
      <div>
        <span class="status-badge status-${esc(pkg.status)}">${esc(STATUS_LABELS[pkg.status] || pkg.status)}</span>
        <h2 style="margin-top:8px; font-size:1.45rem;">${esc(ws.title)}</h2>
        <p class="muted">${esc(ws.subtitle)}</p>
      </div>
      <div class="inspector-actions">
        <button class="btn btn-sage btn-sm" id="btnApprove">✓ Onayla</button>
        <button class="btn btn-secondary btn-sm" id="btnMarkPublished">↗ Yayınlandı</button>
        <a class="btn btn-primary btn-sm" href="/api/packages/${pkg.id}/export">↓ HTML + ZIP İndir</a>
        <button class="btn btn-danger btn-sm" id="btnDeletePkg">Sil</button>
      </div>
    </div>

    <div class="inspector-body">
      <div class="ig-preview-card">
        <div class="ig-preview-head">
          <span>${esc(handle)}</span>
          <div class="ig-ratio-tabs">
            <button class="ig-ratio-btn ${currentVariant === "feed" ? "active" : ""}" data-ratio="feed">Feed</button>
            <button class="ig-ratio-btn ${currentVariant === "story" ? "active" : ""}" data-ratio="story">9:16 Story</button>
          </div>
        </div>
        <div class="ig-image-wrap">
          ${
            currentImg
              ? `<img src="${esc(currentImg)}?t=${Date.now()}" alt="Instagram Görseli" />`
              : `<div style="padding:60px 20px; text-align:center; color:var(--ink-muted);">Bu oran için henüz görsel üretilmedi.</div>`
          }
        </div>
        <div class="ig-visual-tools">
          <select id="visualMascotSelect" style="width:100%; padding:7px 8px; border-radius:8px; border:1px solid var(--border); background:#FFFDF9; font-size:0.8rem; font-family:inherit;">
            <option value="">Otomatik Maskot Eşleştir (Konuya Uygun Mongel)</option>
            ${state.logoAssets.map((l) => `<option value="${l.id}">${esc(l.name)}</option>`).join("")}
          </select>
          <input type="text" id="visualFeedbackInput" placeholder="Görsel yönlendirme (örn: maymun mum yapsın, sıcak kafe ışığı)..." />
          <button class="btn btn-primary btn-sm" id="btnNanoBananaApiVisual">✦ Nano Banana API ile Üret (Maskotlu)</button>
          <button class="btn btn-secondary btn-sm" id="btnRegenVisual">✦ Antigravity ile Görseli Yenile</button>
          <button class="btn btn-ghost btn-sm" id="btnBrandedFallbackVisual">❖ Kotasız Mongel Maskot Afişi Üret</button>
        </div>
        <div class="logo-stamp-box">
          <strong style="font-size:0.8rem;">❖ Afişe Logo Yerleştir (${state.logoAssets.length} logo hazır)</strong>
          ${
            state.logoAssets.length
              ? `
                <select id="logoStampSelect">
                  ${state.logoAssets.map((l) => `<option value="${l.id}">${esc(l.name)}</option>`).join("")}
                </select>
                <div class="logo-stamp-row">
                  <select id="logoStampPos">
                    <option value="bottom-right" selected>Sağ Alt</option>
                    <option value="bottom-left">Sol Alt</option>
                    <option value="top-right">Sağ Üst</option>
                    <option value="top-left">Sol Üst</option>
                    <option value="bottom-center">Alt Orta</option>
                    <option value="top-center">Üst Orta</option>
                  </select>
                  <select id="logoStampScale">
                    <option value="14">Küçük (%14)</option>
                    <option value="20" selected>Orta (%20)</option>
                    <option value="28">Büyük (%28)</option>
                  </select>
                </div>
                <button class="btn btn-primary btn-sm" id="btnApplyLogoStamp">✦ Seçili Logoyu Görsele Damgala</button>
              `
              : `<small class="muted" style="margin:0;">Logo damgalamak için sol menüden <strong>Marka Assetleri</strong> sekmesine logolarınızı yükleyin.</small>`
          }
        </div>
      </div>

      <div>
        <div class="subtabs">
          <button class="subtab-btn ${state.activeSubtab === "post" ? "active" : ""}" data-subtab="post">Instagram Post</button>
          <button class="subtab-btn ${state.activeSubtab === "carousel" ? "active" : ""}" data-subtab="carousel">Carousel &amp; QR Afiş</button>
          <button class="subtab-btn ${state.activeSubtab === "guide" ? "active" : ""}" data-subtab="guide">Yapım &amp; Malzeme Rehberi</button>
          <button class="subtab-btn ${state.activeSubtab === "reels" ? "active" : ""}" data-subtab="reels">Reels</button>
          <button class="subtab-btn ${state.activeSubtab === "finance" ? "active" : ""}" data-subtab="finance">Kâr &amp; Finans</button>
          <button class="subtab-btn ${state.activeSubtab === "ops" ? "active" : ""}" data-subtab="ops">Operasyon</button>
        </div>

        <div class="subtab-panel ${state.activeSubtab === "post" ? "active" : ""}" data-panel="post">
          <div class="info-grid">
            <label class="field">
              <span>Önerilen Gün / Saat</span>
              <input type="text" id="editDayTime" value="${esc(ws.suggested_day_time)}" />
            </label>
            <label class="field">
              <span>Katılım Ücreti (TL)</span>
              <input type="number" id="editPrice" value="${esc(ws.suggested_price_try)}" />
            </label>
          </div>
          <label class="field">
            <span>Açılış Kancası (Hook)</span>
            <input type="text" id="editHook" value="${esc(ig.hook_line)}" />
          </label>
          <label class="field">
            <span>Instagram Açıklama Metni (Caption)</span>
            <textarea id="editCaption" rows="7">${esc(ig.caption)}</textarea>
          </label>
          <label class="field">
            <span>Hashtagler</span>
            <textarea id="editHashtags" rows="2">${esc((ig.hashtags || []).join(" "))}</textarea>
          </label>
          <div class="info-box">
            <small>Önerilen Paylaşım Zamanı</small>
            <strong>${esc(ig.best_posting_time)}</strong>
          </div>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button class="btn btn-primary btn-sm" id="btnSaveEdits">Değişiklikleri Kaydet</button>
            <button class="btn btn-secondary btn-sm" id="btnCopyCaption">Metni &amp; Hashtagleri Kopyala</button>
          </div>
          <div class="revision-box">
            <input type="text" id="copyFeedbackInput" placeholder="Revizyon notu (örn: daha kısa tut, ikili bilet indirimi ekle)..." />
            <button class="btn btn-secondary btn-sm" id="btnRegenCopy">✦ Antigravity ile Revize Et</button>
          </div>
        </div>

        <div class="subtab-panel ${state.activeSubtab === "carousel" ? "active" : ""}" data-panel="carousel">
          <div class="slide-card" style="display:flex; flex-direction:column; gap:10px;">
            <strong>✦ Sıfır Canva: Otomatik 4 Slayt PNG Carousel &amp; Kafe QR Afişi</strong>
            <div class="form-row">
              <label class="field">
                <span>Kullanılacak Mongel Logosu</span>
                <select id="designLogoSelect">
                  <option value="">Otomatik Maskot Eşleştir (Tema Etiketine Göre)</option>
                  ${state.logoAssets.map((l) => `<option value="${l.id}">${esc(l.name)}</option>`).join("")}
                </select>
              </label>
            </div>
            <div style="display:flex; gap:8px; flex-wrap:wrap;">
              <button class="btn btn-primary btn-sm" id="btnBuildCarousel">✦ 4 Slayt Hazır PNG Carousel Üret</button>
              <button class="btn btn-sage btn-sm" id="btnBuildQrPoster">✦ A4 Kafe Cam / Masa QR Afişi Üret</button>
            </div>
          </div>

          ${
            (pkg.carousel_urls || []).length
              ? `
                <h3 style="font-size:1.05rem;">Hazır 4 Slayt PNG Carousel (ZIP'e otomatik eklenir)</h3>
                <div class="design-slides-grid">
                  ${pkg.carousel_urls
                    .map(
                      (u, idx) => `
                      <div class="design-slide-thumb">
                        <img src="${esc(u)}?t=${Date.now()}" alt="Slayt ${idx + 1}" />
                        <div class="design-slide-foot">
                          <strong>Slayt ${idx + 1}/4</strong>
                          <a href="${esc(u)}" download="slayt_${idx + 1}.png" class="btn btn-ghost btn-sm">İndir</a>
                        </div>
                      </div>
                    `
                    )
                    .join("")}
                </div>
              `
              : ""
          }

          ${
            pkg.poster_image_url
              ? `
                <h3 style="font-size:1.05rem;">Hazır A4 Kafe Cam / Masa QR Afişi</h3>
                <div class="design-slide-thumb" style="max-width:340px;">
                  <img src="${esc(pkg.poster_image_url)}?t=${Date.now()}" alt="A4 QR Afiş" />
                  <div class="design-slide-foot">
                    <strong>Baskıya Hazır A4 + QR</strong>
                    <a href="${esc(pkg.poster_image_url)}" download="kafe_qr_afis.png" class="btn btn-primary btn-sm">PNG İndir</a>
                  </div>
                </div>
              `
              : ""
          }

          <h3 style="font-size:1.05rem;">Carousel Metin Planı</h3>
          ${(ig.carousel_slides || [])
            .map(
              (s) => `
              <div class="slide-card">
                <strong>Slayt ${esc(s.slide_number)} — ${esc(s.headline)}</strong>
                <p>${esc(s.body_text)}</p>
                <small>Görsel Yönü: ${esc(s.visual_direction)}</small>
              </div>
            `
            )
            .join("")}
          <h3 style="font-size:1.05rem; margin-top:8px;">3 Karelik Etkileşimli Story Akışı</h3>
          ${(ig.story_sequence || [])
            .map(
              (f) => `
              <div class="slide-card">
                <strong>Kare ${esc(f.frame_number)} • ${esc(f.interactive_element)}</strong>
                <p>${esc(f.copy_text)}</p>
                <small>Sahne Notu: ${esc(f.visual_note)}</small>
              </div>
            `
            )
            .join("")}
        </div>

        <div class="subtab-panel ${state.activeSubtab === "guide" ? "active" : ""}" data-panel="guide">
          ${renderGuidePanelHtml(pkg)}
        </div>

        <div class="subtab-panel ${state.activeSubtab === "reels" ? "active" : ""}" data-panel="reels">
          <div class="info-box">
            <small>İlk 3 Saniye Kanca</small>
            <strong>${esc(ig.reels_idea?.hook_0_3s)}</strong>
          </div>
          <div class="info-box">
            <small>Müzik &amp; Ses Atmosferi</small>
            <strong>${esc(ig.reels_idea?.audio_vibe)}</strong>
          </div>
          <div class="slide-card">
            <strong>Çekim Planı</strong>
            <ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">
              ${(ig.reels_idea?.shot_list || []).map((x) => `<li>${esc(x)}</li>`).join("")}
            </ul>
          </div>
          <div class="slide-card">
            <strong>Ekran Yazıları</strong>
            <ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">
              ${(ig.reels_idea?.on_screen_text || []).map((x) => `<li>${esc(x)}</li>`).join("")}
            </ul>
          </div>
        </div>

        <div class="subtab-panel ${state.activeSubtab === "finance" ? "active" : ""}" data-panel="finance">
          ${renderFinancePanelHtml(pkg)}
        </div>

        <div class="subtab-panel ${state.activeSubtab === "ops" ? "active" : ""}" data-panel="ops">
          <div class="info-grid">
            <div class="info-box"><small>Kategori &amp; Trend Skoru</small><strong>${esc(ws.category)} • ${esc(ws.trend_score)}/100</strong></div>
            <div class="info-box"><small>Süre &amp; Kontenjan</small><strong>${esc(ws.duration_minutes)} dk • ${esc(ws.capacity_min)}-${esc(ws.capacity_max)} kişi</strong></div>
            <div class="info-box"><small>Bölgedeki Piyasa Aralığı</small><strong>${esc(ws.local_price_range_try || "Bölgeye göre hesaplandı")}</strong></div>
            <div class="info-box"><small>İkili Bilet (Arkadaşınla Gel)</small><strong>${ws.duo_ticket_price_try ? esc(ws.duo_ticket_price_try) + " TL (2 kişi)" : "—"}</strong></div>
            <div class="info-box"><small>Kafe İkram Eşleşmesi</small><strong>${esc(ws.cafe_pairing)}</strong></div>
            <div class="info-box"><small>Hedef Kitle</small><strong>${esc(ws.target_audience)}</strong></div>
          </div>
          ${
            ws.pricing_rationale
              ? `<div class="slide-card"><strong>Bölgeye Göre Fiyatlandırma Analizi</strong><p>${esc(ws.pricing_rationale)}</p></div>`
              : ""
          }
          <div class="slide-card">
            <strong>Neden Bu Dönemde Tutacak?</strong>
            <p>${esc(ws.why_now)}</p>
          </div>
          ${
            (ws.creative_twists || []).length
              ? `<div class="slide-card"><strong>Fikri Geliştiren Yaratıcı Dokunuşlar</strong><ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">${ws.creative_twists
                  .map((t) => `<li>${esc(t)}</li>`)
                  .join("")}</ul></div>`
              : ""
          }
          <div class="slide-card">
            <strong>Malzeme &amp; Hazırlık Listesi</strong>
            <ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">
              ${(ws.materials_list || []).map((m) => `<li>${esc(m)}</li>`).join("")}
            </ul>
          </div>
          <div class="slide-card">
            <strong>Eğitmen Akış Notu</strong>
            <p>${esc(ws.instructor_brief)}</p>
          </div>
        </div>
      </div>
    </div>
  `;

  wrap.querySelectorAll(".ig-ratio-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.visualVariant = btn.dataset.ratio;
      renderInspector();
    });
  });

  wrap.querySelectorAll(".subtab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.activeSubtab = btn.dataset.subtab;
      renderInspector();
    });
  });

  document.getElementById("btnApprove").addEventListener("click", () => updatePackageStatus(pkg.id, "approved"));
  document.getElementById("btnMarkPublished").addEventListener("click", () => updatePackageStatus(pkg.id, "published"));

  document.getElementById("btnDeletePkg").addEventListener("click", async () => {
    if (!confirm("Bu workshop paketini silmek istediğinize emin misiniz?")) return;
    try {
      await api(`/api/packages/${pkg.id}`, { method: "DELETE" });
      toast("Paket silindi.", "info");
      await loadPackages();
      await loadOverview();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("btnSaveEdits").addEventListener("click", async () => {
    const hashtags = document
      .getElementById("editHashtags")
      .value.split(/\s+/)
      .map((s) => s.trim())
      .filter(Boolean);
    try {
      const res = await api(`/api/packages/${pkg.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          suggested_day_time: document.getElementById("editDayTime").value.trim(),
          suggested_price_try: Number(document.getElementById("editPrice").value) || ws.suggested_price_try,
          hook_line: document.getElementById("editHook").value.trim(),
          caption: document.getElementById("editCaption").value,
          hashtags,
        }),
      });
      replacePackageInState(res.package);
      toast("Değişiklikler kaydedildi.", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });

  document.getElementById("btnCopyCaption").addEventListener("click", async () => {
    const caption = document.getElementById("editCaption").value;
    const tags = document.getElementById("editHashtags").value;
    try {
      await navigator.clipboard.writeText(`${caption}\n\n${tags}`);
      toast("Post metni ve hashtagler panoya kopyalandı!", "success");
    } catch {
      toast("Panoya kopyalanamadı.", "error");
    }
  });

  document.getElementById("btnRegenCopy").addEventListener("click", async () => {
    const feedback = document.getElementById("copyFeedbackInput").value.trim();
    if (!feedback) {
      toast("Lütfen kısa bir revizyon notu yazın.", "error");
      return;
    }
    const btn = document.getElementById("btnRegenCopy");
    btn.disabled = true;
    btn.textContent = "Antigravity yazıyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/regenerate-copy`, {
        method: "POST",
        body: JSON.stringify({ feedback }),
      });
      toast("Antigravity metin revizyonuna başladı...", "info");
      pollPackageUntilUpdated(
        pkg.id,
        res.previous_updated_at,
        "Metin Antigravity tarafından güncellendi!",
        () => {
          btn.disabled = false;
          btn.textContent = "✦ Antigravity ile Revize Et";
        },
        res.conversation_id
      );
    } catch (err) {
      btn.disabled = false;
      toast(err.message, "error");
    }
  });

  document.getElementById("btnRegenVisual").addEventListener("click", async () => {
    const feedback = document.getElementById("visualFeedbackInput").value.trim();
    const btn = document.getElementById("btnRegenVisual");
    btn.disabled = true;
    btn.textContent = "Nano Banana üretiyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/regenerate-visual`, {
        method: "POST",
        body: JSON.stringify({ variant: state.visualVariant, feedback }),
      });
      toast("Antigravity yeni Nano Banana görselini üretiyor...", "info");
      pollPackageUntilUpdated(
        pkg.id,
        res.previous_updated_at,
        "Yeni görsel hazır!",
        () => {
          btn.disabled = false;
          btn.textContent = "✦ Antigravity ile Görseli Yenile";
        },
        res.conversation_id
      );
    } catch (err) {
      btn.disabled = false;
      toast(err.message, "error");
    }
  });

  document.getElementById("btnNanoBananaApiVisual")?.addEventListener("click", async () => {
    const feedback = document.getElementById("visualFeedbackInput").value.trim();
    const mascotVal = document.getElementById("visualMascotSelect")?.value || "";
    const btn = document.getElementById("btnNanoBananaApiVisual");
    btn.disabled = true;
    btn.textContent = "Nano Banana API üretiyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/generate-api-visual`, {
        method: "POST",
        body: JSON.stringify({
          variant: state.visualVariant,
          feedback,
          logo_asset_id: mascotVal ? Number(mascotVal) : null,
        }),
      });
      replacePackageInState(res.package);
      const mInfo = res.matched_mascot ? ` • ${res.matched_mascot}` : "";
      if (res.fallback_used) {
        toast(`API kotası dolu olduğu için Mongel grafik yedeği üretildi${mInfo}`, "info");
      } else {
        toast(`Görsel üretildi (${res.model_used}${mInfo})!`, "success");
      }
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "✦ Nano Banana API ile Üret (Maskotlu)";
    }
  });

  document.getElementById("btnBrandedFallbackVisual")?.addEventListener("click", async () => {
    const feedback = document.getElementById("visualFeedbackInput").value.trim();
    const mascotVal = document.getElementById("visualMascotSelect")?.value || "";
    const btn = document.getElementById("btnBrandedFallbackVisual");
    btn.disabled = true;
    btn.textContent = "Mongel afişi hazırlanıyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/build-branded-visual`, {
        method: "POST",
        body: JSON.stringify({
          variant: state.visualVariant,
          feedback,
          logo_asset_id: mascotVal ? Number(mascotVal) : null,
        }),
      });
      replacePackageInState(res.package);
      const mName = res.matched_mascot ? ` (${res.matched_mascot})` : "";
      toast(`Kotasız Mongel grafik afişi hazır!${mName}`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
      btn.textContent = "❖ Kotasız Mongel Maskot Afişi Üret";
    }
  });

  const btnStamp = document.getElementById("btnApplyLogoStamp");
  if (btnStamp) {
    btnStamp.addEventListener("click", async () => {
      const assetId = Number(document.getElementById("logoStampSelect").value);
      const position = document.getElementById("logoStampPos").value;
      const scalePct = Number(document.getElementById("logoStampScale").value);
      btnStamp.disabled = true;
      btnStamp.textContent = "Logo yerleştiriliyor...";
      try {
        const res = await api(`/api/packages/${pkg.id}/apply-logo`, {
          method: "POST",
          body: JSON.stringify({
            asset_id: assetId,
            variant: state.visualVariant,
            position,
            scale_pct: scalePct,
            opacity_pct: 96,
          }),
        });
        replacePackageInState(res.package);
        toast("Logo görsele kusursuz şekilde yerleştirildi!", "success");
      } catch (err) {
        toast(err.message, "error");
      } finally {
        btnStamp.disabled = false;
      }
    });
  }

  // Feature #1: Build 4-Slide PNG Carousel & A4 QR Poster
  document.getElementById("btnBuildCarousel")?.addEventListener("click", async () => {
    const btn = document.getElementById("btnBuildCarousel");
    const logoVal = document.getElementById("designLogoSelect")?.value || "";
    btn.disabled = true;
    btn.textContent = "4 Slayt PNG hazırlanıyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/build-carousel`, {
        method: "POST",
        body: JSON.stringify({ logo_asset_id: logoVal ? Number(logoVal) : null }),
      });
      replacePackageInState(res.package);
      const logoNote = res.matched_logo ? ` (${res.matched_logo} logosu eşleştirildi)` : "";
      toast(`4 slayt hazır PNG Carousel üretildi!${logoNote}`, "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("btnBuildQrPoster")?.addEventListener("click", async () => {
    const btn = document.getElementById("btnBuildQrPoster");
    const logoVal = document.getElementById("designLogoSelect")?.value || "";
    btn.disabled = true;
    btn.textContent = "A4 QR Afiş hazırlanıyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/build-poster`, {
        method: "POST",
        body: JSON.stringify({ logo_asset_id: logoVal ? Number(logoVal) : null }),
      });
      replacePackageInState(res.package);
      toast("Baskıya hazır A4 Kafe QR Afişi oluşturuldu!", "success");
    } catch (err) {
      toast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  // Agent 3: Generate / Update Technical Material & Step-by-Step Guide
  document.getElementById("btnGenerateGuide")?.addEventListener("click", async () => {
    const btn = document.getElementById("btnGenerateGuide");
    const extraNotes = (document.getElementById("guideExtraNotesInput")?.value || "").trim();
    btn.disabled = true;
    btn.textContent = "Teknik Eğitmen yazıyor...";
    try {
      const res = await api(`/api/packages/${pkg.id}/generate-guide`, {
        method: "POST",
        body: JSON.stringify({ extra_notes: extraNotes }),
      });
      toast("Atölye Teknik Eğitmeni malzeme kullanım & yapım rehberini hazırlıyor...", "info");
      pollPackageUntilUpdated(
        pkg.id,
        res.previous_updated_at,
        "Yapım & Malzeme Rehberi hazır! (ZIP'e HTML olarak eklendi)",
        () => {
          btn.disabled = false;
          btn.textContent = "✦ Teknik Eğitmen ile Rehber Üret";
        },
        res.conversation_id
      );
    } catch (err) {
      btn.disabled = false;
      toast(err.message, "error");
    }
  });

  // Feature #2: Live Finance Calculator bindings
  const finIds = ["finMatCost", "finCafeCost", "finInstFee", "finInstShare", "finOtherFixed"];
  finIds.forEach((id) => {
    document.getElementById(id)?.addEventListener("input", () => updateLiveFinancePreview(pkg));
  });
  document.getElementById("btnSaveFinance")?.addEventListener("click", async () => {
    const payload = {
      material_cost_per_person_try: Number(document.getElementById("finMatCost").value) || 0,
      cafe_pairing_cost_per_person_try: Number(document.getElementById("finCafeCost").value) || 0,
      instructor_fee_total_try: Number(document.getElementById("finInstFee").value) || 0,
      instructor_share_pct: Number(document.getElementById("finInstShare").value) || 0,
      other_fixed_cost_try: Number(document.getElementById("finOtherFixed").value) || 0,
    };
    try {
      const res = await api(`/api/packages/${pkg.id}/finance`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      replacePackageInState(res.package);
      toast("Kâr ve maliyet hesabı kaydedildi (HTML/ZIP rapora eklendi)!", "success");
    } catch (err) {
      toast(err.message, "error");
    }
  });
}

function renderGuidePanelHtml(pkg) {
  const g = pkg.guide || {};
  const hasGuide = Boolean((g.detailed_materials || []).length || (g.step_by_step_guide || []).length);

  const actionHeader = `
    <div class="revision-box" style="align-items:center;">
      <input type="text" id="guideExtraNotesInput" placeholder="Ek teknik not (örn: fırınlama yok, hava ile kuruyan kil kullanalım veya başlangıç seviyesi)..." />
      <button class="btn btn-primary btn-sm" id="btnGenerateGuide">✦ ${hasGuide ? "Rehberi Güncelle" : "Teknik Eğitmen ile Rehber Üret"}</button>
    </div>
  `;

  if (!hasGuide) {
    return `
      ${actionHeader}
      <div class="empty-state" style="padding:30px 16px;">
        <div class="empty-icon">✦</div>
        <h3>Detaylı Malzeme Kullanım &amp; Yapım Rehberi Henüz Oluşturulmadı</h3>
        <p>Yukarıdaki butona bastığınızda <strong>Atölye Teknik Eğitmeni</strong> ajanı her malzemenin kişi başı miktarını, nasıl kullanılacağını, dakika dakika yapım aşamalarını ve sık yapılan hataları yazar (ve ZIP paketine yazdırılabilir HTML olarak ekler).</p>
      </div>
    `;
  }

  return `
    ${actionHeader}
    ${g.overview ? `<div class="info-box"><small>Teknik Özet</small><strong>${esc(g.overview)}</strong></div>` : ""}

    ${
      (g.prep_before_workshop || []).length
        ? `<div class="slide-card"><strong>Atölye Öncesi Masa Hazırlığı (30-60 dk Önce)</strong><ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">${g.prep_before_workshop
            .map((p) => `<li>${esc(p)}</li>`)
            .join("")}</ul></div>`
        : ""
    }

    <h3 style="font-size:1.05rem;">Malzeme Listesi &amp; Nasıl Kullanılır?</h3>
    ${(g.detailed_materials || [])
      .map(
        (m) => `
        <div class="slide-card">
          <strong>${esc(m.name)} <span style="color:var(--terra);">(${esc(m.quantity_per_person)})</span></strong>
          <p><b>Nasıl Kullanılır:</b> ${esc(m.how_to_use)}</p>
          <small><b>Püf Noktası / Güvenlik:</b> ${esc(m.pro_tip_or_safety)}</small>
        </div>
      `
      )
      .join("")}

    <h3 style="font-size:1.05rem; margin-top:6px;">Adım Adım Yapım Aşamaları</h3>
    ${(g.step_by_step_guide || [])
      .map(
        (st) => `
        <div class="slide-card">
          <strong>Adım ${esc(st.step_number)} — ${esc(st.title)} <span style="color:var(--terra);">(${esc(st.duration_minutes)} dk)</span></strong>
          <p>${esc(st.instructions)}</p>
          <small><b>Eğitmen İpucu:</b> ${esc(st.facilitator_tip)}</small>
        </div>
      `
      )
      .join("")}

    ${
      (g.common_mistakes || []).length
        ? `<div class="slide-card"><strong>Sık Yapılan Hatalar &amp; Kurtarma Çözümleri</strong><ul style="margin:6px 0 0 18px; padding:0; font-size:0.86rem;">${g.common_mistakes
            .map((c) => `<li>${esc(c)}</li>`)
            .join("")}</ul></div>`
        : ""
    }

    ${
      g.cleanup_and_aftercare
        ? `<div class="slide-card"><strong>Temizlik, Kurutma &amp; Bakım Notu</strong><p>${esc(g.cleanup_and_aftercare)}</p></div>`
        : ""
    }
  `;
}

function renderFinancePanelHtml(pkg) {
  const f = pkg.finance_summary || {
    inputs: {
      material_cost_per_person_try: 250,
      cafe_pairing_cost_per_person_try: 130,
      instructor_fee_total_try: 2500,
      instructor_share_pct: 0,
      other_fixed_cost_try: 350,
    },
    ticket_price_try: pkg.workshop.suggested_price_try,
    capacity_max: pkg.workshop.capacity_max,
    contribution_per_person_try: 0,
    break_even_attendees: 0,
    scenarios: {
      occ_60: { attendees: 7, net_profit_try: 0, margin_pct: 0, revenue_try: 0 },
      occ_100: { attendees: 12, net_profit_try: 0, margin_pct: 0, revenue_try: 0 },
    },
    health_label: "Dengeli",
    health_code: "balanced",
  };
  const inp = f.inputs;
  const sc60 = f.scenarios.occ_60;
  const sc100 = f.scenarios.occ_100;
  const beText = f.break_even_attendees != null ? `${f.break_even_attendees} kişi` : "Zarar (Fiyatı artır)";

  return `
    <div style="display:flex; justify-content:space-between; align-items:center;">
      <strong style="font-family:Fraunces,serif; font-size:1.1rem;">Gerçek Kâr &amp; Doluluk Hesaplayıcı</strong>
      <span class="status-badge finance-health-${esc(f.health_code)}" id="finHealthBadge">${esc(f.health_label)}</span>
    </div>

    <div class="finance-kpis">
      <div class="info-box"><small>Başabaş (Masraf Çıkışı)</small><strong id="finOutBreakEven">${esc(beText)}</strong></div>
      <div class="info-box"><small>Kişi Başı Katkı Payı</small><strong id="finOutContrib">${f.contribution_per_person_try.toLocaleString("tr-TR")} TL</strong></div>
      <div class="info-box"><small>%60 Doluluk (${sc60.attendees} kişi) Net Kâr</small><strong id="finOut60">${sc60.net_profit_try.toLocaleString("tr-TR")} TL (%${sc60.margin_pct})</strong></div>
      <div class="info-box"><small>%100 Doluluk (${sc100.attendees} kişi) Net Kâr</small><strong id="finOut100">${sc100.net_profit_try.toLocaleString("tr-TR")} TL (%${sc100.margin_pct})</strong></div>
    </div>

    <div class="info-grid">
      <label class="field">
        <span>Kişi Başı Malzeme Maliyeti (TL)</span>
        <input type="number" id="finMatCost" value="${inp.material_cost_per_person_try}" min="0" />
      </label>
      <label class="field">
        <span>Kafe İkram Maliyeti / Kişi (TL)</span>
        <input type="number" id="finCafeCost" value="${inp.cafe_pairing_cost_per_person_try}" min="0" />
      </label>
      <label class="field">
        <span>Eğitmen Sabit Ücreti (TL)</span>
        <input type="number" id="finInstFee" value="${inp.instructor_fee_total_try}" min="0" />
      </label>
      <label class="field">
        <span>Eğitmen Ciro Payı (%)</span>
        <input type="number" id="finInstShare" value="${inp.instructor_share_pct}" min="0" max="80" step="1" />
      </label>
      <label class="field">
        <span>Diğer Sabit Gider (İlan/Hazırlık TL)</span>
        <input type="number" id="finOtherFixed" value="${inp.other_fixed_cost_try}" min="0" />
      </label>
      <div class="info-box">
        <small>Bilet Fiyatı &amp; Max Kontenjan</small>
        <strong>${pkg.workshop.suggested_price_try} TL × ${pkg.workshop.capacity_max} kişi</strong>
      </div>
    </div>
    <div>
      <button class="btn btn-primary btn-sm" id="btnSaveFinance">Finans Hesabını Kaydet</button>
    </div>
  `;
}

function updateLiveFinancePreview(pkg) {
  const price = Number(pkg.workshop.suggested_price_try) || 0;
  const capMax = Math.max(1, Number(pkg.workshop.capacity_max) || 12);
  const mat = Math.max(0, Number(document.getElementById("finMatCost")?.value) || 0);
  const cafe = Math.max(0, Number(document.getElementById("finCafeCost")?.value) || 0);
  const instFee = Math.max(0, Number(document.getElementById("finInstFee")?.value) || 0);
  const instShare = Math.max(0, Math.min(80, Number(document.getElementById("finInstShare")?.value) || 0));
  const other = Math.max(0, Number(document.getElementById("finOtherFixed")?.value) || 0);

  const varPP = mat + cafe + Math.round(price * (instShare / 100));
  const contrib = price - varPP;
  const fixed = instFee + other;
  const be = contrib > 0 ? Math.ceil(fixed / contrib) : null;

  const n60 = Math.max(1, Math.round(capMax * 0.6));
  const rev60 = price * n60;
  const prof60 = rev60 - (fixed + varPP * n60);
  const m60 = rev60 > 0 ? Math.round((prof60 / rev60) * 1000) / 10 : 0;

  const rev100 = price * capMax;
  const prof100 = rev100 - (fixed + varPP * capMax);
  const m100 = rev100 > 0 ? Math.round((prof100 / rev100) * 1000) / 10 : 0;

  document.getElementById("finOutBreakEven").textContent = be != null ? `${be} kişi` : "Zarar (Fiyatı artır)";
  document.getElementById("finOutContrib").textContent = `${contrib.toLocaleString("tr-TR")} TL`;
  document.getElementById("finOut60").textContent = `${prof60.toLocaleString("tr-TR")} TL (%${m60})`;
  document.getElementById("finOut100").textContent = `${prof100.toLocaleString("tr-TR")} TL (%${m100})`;

  const badge = document.getElementById("finHealthBadge");
  if (contrib <= 0 || prof100 <= 0) {
    badge.className = "status-badge finance-health-risk";
    badge.textContent = "Fiyatı Artır";
  } else if (prof60 > 0 && m100 >= 35) {
    badge.className = "status-badge finance-health-high";
    badge.textContent = "Yüksek Kâr";
  } else {
    badge.className = "status-badge finance-health-balanced";
    badge.textContent = "Dengeli";
  }
}

function replacePackageInState(updatedPkg) {
  const idx = state.packages.findIndex((p) => p.id === updatedPkg.id);
  if (idx >= 0) state.packages[idx] = updatedPkg;
  renderPackageList();
  renderInspector();
}

async function updatePackageStatus(pkgId, newStatus) {
  try {
    const res = await api(`/api/packages/${pkgId}`, {
      method: "PATCH",
      body: JSON.stringify({ status: newStatus }),
    });
    replacePackageInState(res.package);
    await loadOverview();
    toast(`Durum güncellendi: ${STATUS_LABELS[newStatus]}`, "success");
  } catch (err) {
    toast(err.message, "error");
  }
}

async function clearApprovalQueue(scopeStatus) {
  const isAll = !scopeStatus || scopeStatus === "all";
  const label = isAll ? "TÜM onay kuyruğundaki paketleri" : `'${STATUS_LABELS[scopeStatus] || scopeStatus}' durumundaki paketleri`;
  if (!confirm(`${label} ve üretilen görsellerini kalıcı olarak silmek istediğinize emin misiniz?`)) {
    return;
  }
  try {
    const res = await api(`/api/packages?status=${encodeURIComponent(scopeStatus || "all")}`, {
      method: "DELETE",
    });
    toast(`${res.deleted_count} workshop paketi temizlendi.`, "success");
    state.selectedPackageId = null;
    await loadPackages();
    await loadOverview();
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ------------------ BRAND ASSETS & CONVERTER ------------------ */

async function loadLogoAssets() {
  try {
    const data = await api("/api/assets?category=logo");
    state.logoAssets = (data.assets || []).filter((a) => a.is_active);
  } catch {
    state.logoAssets = [];
  }
}

async function loadAssets() {
  try {
    const data = await api(`/api/assets?category=${encodeURIComponent(state.assetCategoryFilter)}`);
    state.assets = data.assets || [];
    renderAssetsGrid();
    await loadLogoAssets();
  } catch (err) {
    toast(`Assetler yüklenemedi: ${err.message}`, "error");
  }
}

async function uploadSelectedAssets(fileList) {
  if (!fileList || !fileList.length) return;
  const fd = new FormData();
  for (const f of fileList) {
    fd.append("files", f);
  }
  fd.append("category", document.getElementById("assetCategorySelect").value);
  const selectedTags = Array.from(document.querySelectorAll("#uploadMoodTagPicker .tag-chip.active")).map(
    (b) => b.dataset.tag
  );
  fd.append("mood_tags", selectedTags.join(","));
  fd.append("user_notes", document.getElementById("assetNoteInput").value.trim());
  fd.append("remove_white_bg", document.getElementById("assetRemoveWhiteBg").checked ? "true" : "false");

  const btn = document.getElementById("assetPickBtn");
  btn.disabled = true;
  btn.textContent = "Dönüştürülüyor & Yükleniyor...";

  try {
    const res = await fetch("/api/assets/upload", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
    toast(`${data.count} dosya PNG'ye dönüştürülüp assets/ klasörüne kaydedildi!`, "success");
    if (data.errors && data.errors.length) {
      toast(`${data.errors.length} dosya dönüştürülemedi: ${data.errors[0].error}`, "error");
    }
    document.getElementById("assetNoteInput").value = "";
    document.getElementById("assetFileInput").value = "";
    await loadAssets();
    await loadOverview();
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Dosya Seç (Toplu Yükle)";
  }
}

function pollAssetUntilAnalyzed(assetId, previousUpdatedAt) {
  let tries = 0;
  const timer = setInterval(async () => {
    tries += 1;
    try {
      const data = await api("/api/assets?category=all");
      const found = (data.assets || []).find((a) => a.id === assetId);
      if (found && found.updated_at !== previousUpdatedAt) {
        clearInterval(timer);
        toast(`'${found.name}' için Antigravity fikir analizi tamamlandı!`, "success");
        await loadAssets();
        return;
      }
    } catch {}
    if (tries >= 50) {
      clearInterval(timer);
    }
  }, 2500);
}

function renderAssetsGrid() {
  const grid = document.getElementById("assetsGrid");
  if (!state.assets.length) {
    grid.innerHTML = `
      <div class="card empty-state" style="grid-column:1/-1;">
        <div class="empty-icon">❖</div>
        <h3>Henüz yüklenmiş marka asset'i yok</h3>
        <p>Yukarıdaki alana Mongel vektör logolarınızı (SVG/AI/PDF/PNG) veya beğendiğiniz ilham görsellerini sürükleyip bırakın.</p>
      </div>
    `;
    return;
  }

  grid.innerHTML = state.assets
    .map((a) => {
      const swatches = (a.palette || [])
        .map((c) => `<span class="swatch" style="background:${esc(c)}" title="${esc(c)}"></span>`)
        .join("");
      return `
        <div class="asset-card ${a.is_active ? "" : "inactive"}">
          <div class="asset-thumb-box">
            <img src="${esc(a.ready_url)}" alt="${esc(a.name)}" />
          </div>
          <div class="asset-body">
            <div class="asset-meta-row">
              <span class="status-badge status-approved">${esc(ASSET_CAT_LABELS[a.category] || a.category)}</span>
              <span class="mono">${esc((a.original_ext || "").toUpperCase().replace(".", ""))} → PNG • ${a.width}×${a.height}</span>
            </div>
            <strong style="font-family:Fraunces,serif; font-size:1.02rem;">${esc(a.name)}</strong>
            ${a.user_notes ? `<div style="font-size:0.82rem; color:var(--ink-muted);">${esc(a.user_notes)}</div>` : ""}
            <div class="tag-picker" style="margin-top:2px;">
              ${PRESET_MOOD_TAGS.map((t) => {
                const on = (a.mood_tags || []).includes(t) ? "active" : "";
                return `<button type="button" class="tag-chip btn-asset-tag ${on}" data-id="${a.id}" data-tag="${esc(t)}">${esc(t)}</button>`;
              }).join("")}
            </div>
            ${swatches ? `<div class="palette-row"><small style="color:var(--ink-muted); font-size:0.75rem;">Palet:</small>${swatches}</div>` : ""}
            ${
              a.ai_idea_notes
                ? `<div class="asset-ideas"><strong>✦ Antigravity Fikir &amp; Uyarlama Notları:</strong>\n${esc(a.ai_idea_notes)}</div>`
                : ""
            }
            <div class="asset-actions">
              <button class="btn btn-secondary btn-sm btn-analyze-asset" data-id="${a.id}">✦ Analiz Et &amp; Fikir Üret</button>
              <button class="btn btn-ghost btn-sm btn-toggle-asset" data-id="${a.id}" data-active="${a.is_active ? "1" : "0"}">${a.is_active ? "Aktif ✓" : "Pasif"}</button>
              <button class="btn btn-danger btn-sm btn-del-asset" data-id="${a.id}">Sil</button>
            </div>
          </div>
        </div>
      `;
    })
    .join("");

  grid.querySelectorAll(".btn-analyze-asset").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      btn.disabled = true;
      btn.textContent = "Antigravity inceliyor...";
      try {
        const res = await api(`/api/assets/${id}/analyze`, { method: "POST" });
        toast("Antigravity bu görseli inceleyip Mongel için fikir üretiyor...", "info");
        pollAssetUntilAnalyzed(id, res.previous_updated_at);
      } catch (err) {
        btn.disabled = false;
        btn.textContent = "✦ Analiz Et & Fikir Üret";
        toast(err.message, "error");
      }
    });
  });

  grid.querySelectorAll(".btn-toggle-asset").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const nextActive = btn.dataset.active !== "1";
      try {
        await api(`/api/assets/${id}`, {
          method: "PATCH",
          body: JSON.stringify({ is_active: nextActive }),
        });
        toast(nextActive ? "Ajanlar bu asset'i kullanacak." : "Asset pasife alındı.", "info");
        await loadAssets();
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  grid.querySelectorAll(".btn-asset-tag").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      const tag = btn.dataset.tag;
      const asset = state.assets.find((x) => x.id === id);
      if (!asset) return;
      const current = new Set(asset.mood_tags || []);
      if (current.has(tag)) current.delete(tag);
      else current.add(tag);
      try {
        await api(`/api/assets/${id}`, {
          method: "PATCH",
          body: JSON.stringify({ mood_tags: Array.from(current) }),
        });
        await loadAssets();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });

  grid.querySelectorAll(".btn-del-asset").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const id = Number(btn.dataset.id);
      if (!confirm("Bu asset dosyasını silmek istediğinize emin misiniz?")) return;
      try {
        await api(`/api/assets/${id}`, { method: "DELETE" });
        toast("Asset silindi.", "info");
        await loadAssets();
        await loadOverview();
      } catch (err) {
        toast(err.message, "error");
      }
    });
  });
}

/* ------------------ MONTHLY CALENDAR BUILDER ------------------ */

async function loadCalendarBuilder() {
  try {
    await loadLogoAssets();
    const data = await api("/api/packages?status=all");
    const pkgs = (data.packages || []).filter((p) => p.status !== "archived");

    const logoSelect = document.getElementById("calLogoSelect");
    logoSelect.innerHTML =
      `<option value="">Otomatik Seç (Aktif Ana Logo)</option>` +
      state.logoAssets.map((l) => `<option value="${l.id}">${esc(l.name)}</option>`).join("");

    const listEl = document.getElementById("calPackageChecklist");
    if (!pkgs.length) {
      listEl.innerHTML = `<div class="empty-inline">Takvime eklenecek workshop henüz yok.</div>`;
      return;
    }

    listEl.innerHTML = pkgs
      .map(
        (p, idx) => `
        <label class="cal-check-item">
          <input type="checkbox" class="cal-pkg-cb" value="${p.id}" ${idx < 4 ? "checked" : ""} />
          <div>
            <strong>${esc(p.workshop.title)}</strong>
            <div style="font-size:0.78rem; color:var(--ink-muted);">${esc(p.workshop.suggested_day_time)} • ${esc(p.workshop.suggested_price_try)} TL • ${esc(STATUS_LABELS[p.status] || p.status)}</div>
          </div>
        </label>
      `
      )
      .join("");
  } catch (err) {
    toast(`Takvim verileri yüklenemedi: ${err.message}`, "error");
  }
}

async function generateMonthlyCalendar() {
  const checked = Array.from(document.querySelectorAll(".cal-pkg-cb:checked")).map((cb) => Number(cb.value));
  if (!checked.length) {
    toast("Lütfen takvime en az 1 workshop seçin.", "error");
    return;
  }
  const btn = document.getElementById("btnGenerateCalendar");
  btn.disabled = true;
  btn.textContent = "Takvim afişleri üretiliyor...";
  try {
    const logoVal = document.getElementById("calLogoSelect").value;
    const res = await api("/api/calendar/generate", {
      method: "POST",
      body: JSON.stringify({
        title: document.getElementById("calTitleInput").value.trim() || "Mongel Atölye Takvimi",
        subtitle: document.getElementById("calSubtitleInput").value.trim(),
        package_ids: checked.slice(0, 6),
        logo_asset_id: logoVal ? Number(logoVal) : null,
        booking_url: document.getElementById("calBookingUrlInput").value.trim() || null,
      }),
    });
    const out = document.getElementById("calPreviewOutput");
    out.className = "cal-posters-grid";
    out.innerHTML = `
      <div class="design-slide-thumb">
        <img src="${esc(res.instagram_url)}?t=${Date.now()}" alt="Instagram Aylık Takvim" />
        <div class="design-slide-foot">
          <strong>4:5 Instagram Takvim</strong>
          <a href="${esc(res.instagram_url)}" download="mongel_instagram_takvim.png" class="btn btn-primary btn-sm">İndir</a>
        </div>
      </div>
      <div class="design-slide-thumb">
        <img src="${esc(res.print_qr_url)}?t=${Date.now()}" alt="A4 QR Kafe Takvimi" />
        <div class="design-slide-foot">
          <strong>A4 Kafe QR Afişi</strong>
          <a href="${esc(res.print_qr_url)}" download="mongel_a4_qr_takvim.png" class="btn btn-sage btn-sm">İndir</a>
        </div>
      </div>
    `;
    toast(`${res.workshop_count} atölyelik aylık takvim afişleri hazır!`, "success");
  } catch (err) {
    toast(err.message, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "✦ Aylık Instagram + A4 QR Takvim Afişlerini Üret";
  }
}

/* ------------------ TRENDS ARCHIVE ------------------ */

async function loadTrends() {
  const container = document.getElementById("trendsContainer");
  try {
    const { runs } = await api("/api/runs?limit=12");
    const withTrends = (runs || []).filter((r) => r.trend_report);
    if (!withTrends.length) {
      container.innerHTML = `
        <div class="card empty-state">
          <div class="empty-icon">◎</div>
          <h3>Henüz bölge &amp; pazar analizi yok</h3>
          <p>Atölye Brief ekranından ilk çalışmanızı başlattığınızda tüm yerel fiyat ve trend analizleri burada arşivlenir.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = withTrends
      .map((run) => {
        const tr = run.trend_report;
        return `
          <div class="card">
            <div class="card-head">
              <div>
                <span class="status-badge status-approved">Üretim #${run.id} • ✦ Antigravity Web Analizi</span>
                <h2 style="margin-top:8px;">${esc(tr.week_theme)}</h2>
                <p class="muted">${formatDateTime(run.created_at)} ${run.custom_focus ? `• Brief: ${esc(run.custom_focus)}` : ""}</p>
              </div>
            </div>
            <p>${esc(tr.executive_summary)}</p>
            <div class="info-box" style="margin-top:10px;">
              <small>Bölge &amp; Dönem Fırsatı</small>
              <strong>${esc(tr.seasonal_hook)}</strong>
            </div>
            <div class="trend-items-grid">
              ${(tr.top_trends || [])
                .map(
                  (t) => `
                  <div class="trend-card">
                    <div class="trend-card-top">
                      <strong>${esc(t.name)}</strong>
                      <span class="status-badge status-pending_review">${esc(t.momentum)}</span>
                    </div>
                    <small style="color:var(--terra); font-weight:600;">${esc(t.category)}</small>
                    <p style="font-size:0.86rem; margin:6px 0;">${esc(t.summary)}</p>
                    <small style="color:var(--ink-muted);">Estetik: ${esc(t.visual_aesthetic)}</small>
                  </div>
                `
                )
                .join("")}
            </div>
            ${
              (run.citations || []).length
                ? `<div class="citation-list">${run.citations
                    .map(
                      (c) =>
                        `<a class="citation-chip" href="${esc(c.url)}" target="_blank" rel="noopener">↗ ${esc(c.title)}</a>`
                    )
                    .join("")}</div>`
                : ""
            }
          </div>
        `;
      })
      .join("");
  } catch (err) {
    toast(`Analiz arşivi yüklenemedi: ${err.message}`, "error");
  }
}

/* ------------------ CAFE PROFILE ------------------ */

async function loadSettings() {
  try {
    const s = await api("/api/settings");
    const form = document.getElementById("settingsForm");
    form.cafe_name.value = s.cafe_name || "";
    form.instagram_handle.value = s.instagram_handle || "";
    form.city_district.value = s.city_district || "";
    form.booking_url.value = s.booking_url || "";
    form.price_band_try.value = s.price_band_try || "";
    form.brand_tone.value = s.brand_tone || "";
    form.brand_palette.value = s.brand_palette || "";
    form.target_audience.value = s.target_audience || "";
    form.workshop_categories.value = (s.workshop_categories || []).join("\n");
    if (form.image_model) form.image_model.value = s.image_model || "gemini-nano-banana-2.1";
    if (form.image_size) form.image_size.value = s.image_size || "2K";
    const keyInput = document.getElementById("geminiApiKeyInput");
    if (keyInput) keyInput.value = "";

    const statusBox = document.getElementById("apiKeyStatusBox");
    if (statusBox) {
      if (s.has_api_key) {
        statusBox.className = "api-key-status ok";
        statusBox.textContent = `✓ Nano Banana API Aktif (${s.api_key_source === "env" ? ".env" : "Panel"}: ${s.api_key_preview})`;
      } else {
        statusBox.className = "api-key-status";
        statusBox.textContent = "API anahtarı girilmedi — Antigravity & Kotasız Mongel Grafik Modu aktif.";
      }
    }
  } catch (err) {
    toast(`Profil yüklenemedi: ${err.message}`, "error");
  }
}

async function saveSettingsForm(e) {
  e.preventDefault();
  const form = e.target;
  const categories = form.workshop_categories.value
    .split("\n")
    .map((x) => x.trim())
    .filter(Boolean);

  const payload = {
    cafe_name: form.cafe_name.value.trim(),
    instagram_handle: form.instagram_handle.value.trim(),
    city_district: form.city_district.value.trim(),
    booking_url: form.booking_url.value.trim(),
    price_band_try: form.price_band_try.value.trim(),
    brand_tone: form.brand_tone.value.trim(),
    brand_palette: form.brand_palette.value.trim(),
    target_audience: form.target_audience.value.trim(),
    workshop_categories: categories,
    image_model: form.image_model ? form.image_model.value : "gemini-nano-banana-2.1",
    image_size: form.image_size ? form.image_size.value : "2K",
  };
  const newKey = (document.getElementById("geminiApiKeyInput")?.value || "").trim();
  if (newKey) payload.gemini_api_key = newKey;

  try {
    await api("/api/settings", { method: "PUT", body: JSON.stringify(payload) });
    toast("Kafe profiliniz kaydedildi!", "success");
    await loadSettings();
    await loadOverview();
  } catch (err) {
    toast(err.message, "error");
  }
}

/* ------------------ INIT ------------------ */

document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });

  document.getElementById("quickSettingsBtn").addEventListener("click", () => switchView("settings"));
  document.getElementById("quickRunBtn").addEventListener("click", () => {
    switchView("dashboard");
    document.getElementById("customFocusInput")?.focus();
  });
  document.getElementById("launchBriefBtn").addEventListener("click", launchBrief);
  document.getElementById("goToQueueFromSummary").addEventListener("click", () => switchView("queue"));

  document.querySelectorAll("#statusFilterPills .filter-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.filterStatus = pill.dataset.status;
      document.querySelectorAll("#statusFilterPills .filter-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      loadPackages();
    });
  });

  document.getElementById("refreshQueueBtn").addEventListener("click", loadPackages);
  document.getElementById("clearFilteredQueueBtn")?.addEventListener("click", () => clearApprovalQueue(state.filterStatus));
  document.getElementById("clearAllQueueBtn")?.addEventListener("click", () => clearApprovalQueue("all"));
  document.getElementById("settingsForm").addEventListener("submit", saveSettingsForm);
  document.getElementById("clearApiKeyBtn")?.addEventListener("click", async () => {
    try {
      await api("/api/settings", { method: "PUT", body: JSON.stringify({ gemini_api_key: "__CLEAR__" }) });
      toast("Kayıtlı Gemini API anahtarı temizlendi.", "info");
      await loadSettings();
      await loadOverview();
    } catch (err) {
      toast(err.message, "error");
    }
  });

  // Asset uploader events
  const dropzone = document.getElementById("assetDropzone");
  const fileInput = document.getElementById("assetFileInput");
  document.getElementById("assetPickBtn").addEventListener("click", (e) => {
    e.stopPropagation();
    fileInput.click();
  });
  dropzone.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => uploadSelectedAssets(fileInput.files));
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    uploadSelectedAssets(e.dataTransfer.files);
  });

  document.querySelectorAll("#assetFilterPills .filter-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.assetCategoryFilter = pill.dataset.cat;
      document.querySelectorAll("#assetFilterPills .filter-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      loadAssets();
    });
  });
  document.getElementById("refreshAssetsBtn").addEventListener("click", loadAssets);
  document.getElementById("btnGenerateCalendar")?.addEventListener("click", generateMonthlyCalendar);
  document.querySelectorAll("#uploadMoodTagPicker .tag-chip").forEach((chip) => {
    chip.addEventListener("click", () => chip.classList.toggle("active"));
  });

  loadLogoAssets();
  loadOverview();
});
