/* Brittany's Backyard Birds — native, dependency-free Home Assistant custom card.
 * This file belongs in /config/www/backyard-birds-card.js and is loaded via /local/.
 * Detection history comes from the Home Assistant Activity feed.
 */
(() => {
  "use strict";
  const MODES = new Set(["overview", "activity", "recent", "rare", "stats"]);
  const escapeHTML = (value) => String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
  const safeURL = (value) => {
    if (typeof value !== "string" || value.length > 2048) return "";
    try {
      const url = new URL(value, window.location.origin);
      return ["https:", "http:"].includes(url.protocol) ? url.href : "";
    } catch (_) { return ""; }
  };
  const speciesFile = (name) => {
    const words = String(name || "").trim().toLowerCase().split(/\s+/);
    if (words.length !== 2 || words.some(w => !/^[a-z-]+$/.test(w))) return "";
    return words.join("_");
  };
  const fmtTime = (value) => {
    const date = new Date(value);
    return Number.isNaN(date.getTime()) ? "—" :
      new Intl.DateTimeFormat(undefined, {hour:"numeric", minute:"2-digit"}).format(date);
  };
  const fmtAge = (value) => {
    const delta = Date.now() - new Date(value).getTime();
    if (!Number.isFinite(delta)) return "Unknown";
    if (delta < 60000) return "just now";
    if (delta < 3600000) return Math.floor(delta / 60000) + "m ago";
    if (delta < 86400000) return Math.floor(delta / 3600000) + "h ago";
    return Math.floor(delta / 86400000) + "d ago";
  };
  const numeric = (value) => Number.isFinite(Number(value)) ? Number(value) : 0;
  const styles = [
    ":host{display:block;--bb-ink:#23372f;--bb-muted:#62796d;--bb-paper:#fffdf6;--bb-leaf:#416d55;--bb-gold:#b48b4d;--bb-blush:#b76f52;--bb-line:#dce2d7;}",
    "*{box-sizing:border-box;}ha-card{background:var(--bb-paper);color:var(--bb-ink);border:1px solid var(--bb-line);border-radius:18px;overflow:hidden;box-shadow:0 4px 22px #243d3010;}",
    ".wrap{padding:clamp(15px,2.2vw,32px);font-family:system-ui,-apple-system,'Segoe UI',sans-serif;min-width:0;}",
    ".eyebrow{text-transform:uppercase;font-size:.68rem;letter-spacing:.19em;font-weight:750;color:var(--bb-leaf)}",
    "h1,h2,h3,.species{font-family:Georgia,'Times New Roman',serif;margin:0;font-weight:550;line-height:1.1;}h1{font-size:clamp(1.6rem,3.2vw,2.85rem)}h2{font-size:clamp(1.35rem,2.3vw,2rem)}h3{font-size:1.4rem}",
    "p{line-height:1.52;margin:.45rem 0;}a{color:var(--bb-leaf);text-decoration:underline;text-underline-offset:3px;}a:focus-visible{outline:2px solid var(--bb-leaf);outline-offset:3px;}",
    ".top{display:flex;justify-content:space-between;align-items:center;gap:18px;border-bottom:1px solid var(--bb-line);padding-bottom:14px;margin-bottom:17px}",
    ".subtitle{font-size:.81rem;color:var(--bb-muted);margin-top:4px}.house{width:125px;height:68px;object-fit:contain;filter:sepia(.28);flex:none}",
    ".overview{display:grid;grid-template-columns:minmax(210px,0.9fr) minmax(250px,1.25fr);gap:clamp(16px,2.4vw,34px);align-items:center}",
    ".image{background:linear-gradient(145deg,#eaf0df,#f4e8cd 75%,#f6f0e5);border:1px solid #d7ddcb;min-height:215px;aspect-ratio:1.15;display:grid;place-items:center;border-radius:15px;overflow:hidden;position:relative}",
    ".image img{width:100%;height:100%;object-fit:contain;position:absolute;inset:0;padding:6px;mix-blend-mode:multiply}",
    ".image .fallback{font-size:6.5rem;opacity:.53;color:#5e7b66;font-family:Georgia,serif}.image img+span{display:none}.image img.broken{display:none}.image img.broken+span{display:block}",
    ".species{font-size:clamp(1.8rem,3.4vw,3rem)}.latin{font-style:italic;color:var(--bb-muted);font-family:Georgia,serif;font-size:1rem;margin:7px 0 18px}",
    ".tag{display:inline-flex;padding:5px 10px;border-radius:30px;background:#e3ede0;color:#315c40;font-size:.72rem;font-weight:700;letter-spacing:.06em;text-transform:uppercase}",
    ".fact{max-width:65ch;color:#3e4b42;font-size:clamp(.9rem,1.3vw,1.04rem)}.action{display:inline-block;padding:10px 15px;border:1px solid #8ca691;border-radius:8px;text-decoration:none;font-weight:650;font-size:.85rem;margin-top:13px}",
    ".section{border-top:1px solid var(--bb-line);padding-top:16px;margin-top:16px}.section-title{display:flex;align-items:baseline;justify-content:space-between;gap:12px;margin-bottom:13px}",
    ".small{font-size:.79rem;color:var(--bb-muted)}.kpis{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}",
    ".kpi{padding:12px 15px;background:#eef2e9;border:1px solid #dfe8d9;border-radius:10px}.kpi strong{display:block;font-family:Georgia,serif;font-size:clamp(1.5rem,3vw,2rem);font-weight:500}",
    ".kpi span{display:block;font-size:.72rem;letter-spacing:.05em;text-transform:uppercase;color:#51685b;font-weight:650}",
    ".chart{width:100%;height:auto;max-height:250px;display:block}.axis{font:10px system-ui,sans-serif;fill:#718377}.gridline{stroke:#dce5d9;stroke-width:1}.bar{fill:#77967d}",
    ".list{list-style:none;padding:0;margin:0}.bird-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 2px;border-bottom:1px solid var(--bb-line)}.bird-row:last-child{border-bottom:0}",
    ".bird-row .species-name{font-family:Georgia,serif;font-size:1.08rem}.bird-row .when{color:var(--bb-muted);font-size:.81rem;white-space:nowrap}",
    ".matrix{width:100%;overflow-x:auto}.matrix-inner{min-width:610px}.matrix-head,.matrix-row{display:grid;grid-template-columns:minmax(135px,1.5fr) repeat(24,minmax(12px,1fr)) 36px;gap:3px;align-items:center;margin:5px 0}",
    ".matrix-head{font-size:.61rem;color:var(--bb-muted)}.matrix-head span{overflow:hidden;text-align:center}",
    ".matrix-label{font-size:.76rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.cell{height:18px;border-radius:2px;background:#f0f2e9;display:block}.level1{background:#c5dfc4}.level2{background:#90bd9b}.level3{background:#5c9875}.level4{background:#2c6950}.total{text-align:right;font-size:.72rem;font-weight:750}",
    ".foot{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-top:18px;border-top:1px solid var(--bb-line);padding-top:11px;font-size:.7rem;color:var(--bb-muted)}",
    ".empty{padding:24px;border:1px dashed #cbd6ca;border-radius:10px;text-align:center;color:var(--bb-muted)}.stale{background:#fff0da;color:#87552c;padding:9px 12px;border-radius:9px;margin:10px 0;font-size:.85rem}",
    ".mini{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(200px,1fr);gap:18px;margin-top:14px}",
    "@media(max-width:690px){.overview,.mini{grid-template-columns:1fr}.image{aspect-ratio:1.45;min-height:185px}.house{width:90px;height:52px}.kpis{gap:6px}.kpi{padding:11px 9px}.kpi strong{font-size:1.35rem}.wrap{padding:15px}.top{align-items:flex-start}.matrix-inner{min-width:580px}}",
    "@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}"
  ].join("");


  const HOUR_MS = 60 * 60 * 1000;
  const REFRESH_MS = 60 * 1000;
  const activityRequests = new WeakMap();
  const isSpecies = (value) => typeof value === "string" &&
    value.trim() && !["unknown", "unavailable"].includes(value.toLowerCase());

  function summarizeActivity(entries, entity, scientificEntity, end) {
    const start = end - 24 * HOUR_MS;
    const hourly = Array(24).fill(0);
    const species = new Map();
    const seen = new Set();
    const events = [];
    const scientific = entries.filter(entry => entry.entity_id === scientificEntity &&
      isSpecies(entry.state) && Number.isFinite(entry.when))
      .sort((a, b) => a.when - b.when);
    let index = 0;

    for (const entry of [...entries].sort((a, b) => a.when - b.when)) {
      const timestamp = entry.when * 1000;
      if (entry.entity_id !== entity || !isSpecies(entry.state) ||
          !Number.isFinite(timestamp) || timestamp < start || timestamp >= end) continue;
      const key = JSON.stringify([entry.when, entry.state]);
      if (seen.has(key)) continue;
      seen.add(key);

      while (index + 1 < scientific.length &&
             Math.abs(scientific[index + 1].when - entry.when) <
             Math.abs(scientific[index].when - entry.when)) index++;
      const scientificName = scientific[index] &&
        Math.abs(scientific[index].when - entry.when) <= 1 ? scientific[index].state : "";
      const bin = Math.floor((timestamp - start) / HOUR_MS);
      const data = species.get(entry.state) || {
        common_name: entry.state, scientific_name: "", total: 0, hourly: Array(24).fill(0)
      };
      if (scientificName) data.scientific_name = scientificName;
      data.hourly[bin]++;
      data.total++;
      hourly[bin]++;
      species.set(entry.state, data);
      events.push({common_name: entry.state, timestamp: new Date(timestamp).toISOString()});
    }

    const rows = [...species.values()].sort((a, b) =>
      b.total - a.total || a.common_name.localeCompare(b.common_name));
    const recent = [...new Map(events.map(event => [event.common_name, event])).values()]
      .sort((a, b) => Date.parse(b.timestamp) - Date.parse(a.timestamp)).slice(0, 8);
    return {
      as_of: new Date(end).toISOString(),
      sound_events_24h: events.length,
      species_24h: rows.length,
      featured: recent[0] && {
        ...recent[0], scientific_name: species.get(recent[0].common_name).scientific_name
      },
      recent,
      activity: {
        hourly,
        bin_starts: hourly.map((_, bin) => new Date(start + bin * HOUR_MS).toISOString()),
        species: rows.slice(0, 12),
        other_species_count: Math.max(0, rows.length - 12)
      },
      history_status: "Historical rarity is unavailable from the 24-hour Activity feed."
    };
  }

  function loadActivity(hass, entity, scientificEntity) {
    let sources = activityRequests.get(hass.connection);
    if (!sources) {
      sources = new Map();
      activityRequests.set(hass.connection, sources);
    }
    const key = JSON.stringify([entity, scientificEntity]);
    const end = Date.now();
    const cached = sources.get(key);
    if (cached && end - cached.requestedAt < REFRESH_MS) return cached.request;
    const request = hass.callWS({
      type: "logbook/get_events",
      start_time: new Date(end - 24 * HOUR_MS).toISOString(),
      end_time: new Date(end).toISOString(),
      entity_ids: [entity, scientificEntity]
    }).then(entries => summarizeActivity(entries, entity, scientificEntity, end));
    sources.set(key, {requestedAt: end, request});
    return request;
  }

  class BackyardBirdsCard extends HTMLElement {
    setConfig(config) {
      if (typeof config.entity !== "string" || typeof config.scientific_entity !== "string" ||
          !config.entity || !config.scientific_entity || config.entity === config.scientific_entity)
        throw new Error("Backyard Birds needs separate common and scientific name entities");
      if (config.mode && !MODES.has(config.mode))
        throw new Error("Invalid Backyard Birds mode");
      this.config = {...config, mode: config.mode || "overview"};
      this._requestedAt = undefined;
      this._activity = undefined;
      if (!this.shadowRoot) {
        this.attachShadow({mode:"open"});
        const style = document.createElement("style");
        style.textContent = styles;
        this.shadowRoot.appendChild(style);
        const host = document.createElement("ha-card");
        host.innerHTML = '<div class="wrap" aria-live="polite"></div>';
        this.shadowRoot.appendChild(host);
      }
      this.refreshActivity();
    }
    connectedCallback() {
      this.refreshActivity();
      this._timer = setInterval(() => this.refreshActivity(), REFRESH_MS);
    }
    disconnectedCallback() {
      clearInterval(this._timer);
      this._requestedAt = undefined;
    }
    set hass(hass) {
      this._hass = hass;
      this.refreshActivity();
    }
    async refreshActivity() {
      const hass = this._hass;
      const config = this.config;
      if (!this.isConnected || !hass || !config ||
          Date.now() - this._requestedAt < REFRESH_MS) return;
      const requestedAt = Date.now();
      this._requestedAt = requestedAt;
      const container = this.shadowRoot.querySelector(".wrap");
      if (!this._activity) container.textContent = "Loading Backyard Birds Activity…";
      try {
        const activity = await loadActivity(hass, config.entity, config.scientific_entity);
        if (!this.isConnected || this._requestedAt !== requestedAt || this.config !== config) return;
        this._activity = activity;
        this.drawActivity(activity, "");
      } catch (_) {
        if (!this.isConnected || this._requestedAt !== requestedAt || this.config !== config) return;
        if (this._activity) this.drawActivity(this._activity, "Showing the last available Activity data.");
        else container.textContent = "Backyard Birds Activity is unavailable.";
      }
    }
    drawActivity(a, warning) {
      const container = this.shadowRoot.querySelector(".wrap");
      const tag = warning ? '<div class="stale">' + escapeHTML(warning) + '</div>' : "";
      const head = '<header class="top"><div><div class="eyebrow">A little window into nature</div>' +
        '<h1>Our Backyard Birds</h1><div class="subtitle">A field guide to the birds heard at home</div></div>' +
        this.house() + '</header>';
      let body = "";
      switch (this.config.mode) {
        case "activity": body = this.activity(a); break;
        case "recent": body = this.recent(a); break;
        case "rare": body = this.rare(a); break;
        case "stats": body = this.stats(a); break;
        default: body = this.overview(a); break;
      }
      container.innerHTML = head + tag + body +
        '<footer class="foot"><span>Recorded by Home Assistant Activity</span><span>' +
        escapeHTML("Updated " + fmtTime(a.as_of)) +
        '</span></footer>';
      for (const img of container.querySelectorAll("img[data-fallback]")) {
        img.addEventListener("error", () => img.classList.add("broken"), {once:true});
      }
    }
    house() {
      const src = safeURL(this.config.house_image);
      if (src) return '<img class="house" src="' + escapeHTML(src) + '" alt="Illustration of our home">';
      return '<svg class="house" aria-hidden="true" viewBox="0 0 145 78" fill="none" stroke="#526959" stroke-width="1.6">' +
        '<path d="M4 70h136M18 70V28h55v42M13 28 45 4l33 24M79 70V42h54v28M75 42l30-22 34 22"/>' +
        '<path d="M39 36h15v17H39zM19 36h11v17H19zM43 70V57h13v13M92 49h14v13H92zM116 49h12v13h-12z"/>' +
        '</svg>';
    }
    illustration(name) {
      const id = speciesFile(name);
      const root = typeof this.config.image_base === "string" ?
        this.config.image_base.replace(/\/+$/, "") : "/local/backyard-birds/birds";
      const path = id ? safeURL(root + "/" + id + ".webp") : "";
      const img = path ? '<img data-fallback="1" loading="lazy" src="' +
        escapeHTML(path) + '" alt="' + escapeHTML(name + " scientific illustration") + '">' : "";
      return '<div class="image">' + img +
        '<span class="fallback" aria-hidden="true">❧</span></div>';
    }
    overview(a) {
      const b = a.featured || {};
      return '<div class="overview">' + this.illustration(b.scientific_name) +
        '<div><span class="tag">Latest heard</span>' +
        (b.timestamp ? '<p class="small">Heard ' + escapeHTML(fmtAge(b.timestamp)) + '</p>' : "") +
        '<h2 class="species">' + escapeHTML(b.common_name || "Listening for birds") + '</h2>' +
        '<div class="latin">' + escapeHTML(b.scientific_name || "") + '</div>' +
        '</div></div>' +
        '<div class="section">' + this.kpis(a) + '</div>' +
        '<div class="mini"><section class="section"><div class="section-title"><h3>Activity · 24 hours</h3><span class="small">Recorded detections</span></div>' +
        this.chart(a.activity) + '</section><section class="section"><div class="section-title"><h3>Recently heard</h3></div>' +
        this.recentList(a, 4) + '</section></div>';
    }
    kpis(a) {
      const total = numeric(a.sound_events_24h);
      const species = numeric(a.species_24h);
      return '<div class="kpis">' +
        [['Recorded detections', total], ['Species heard', species]]
        .map(([label,value]) => '<div class="kpi"><strong>' + escapeHTML(value) +
          '</strong><span>' + escapeHTML(label) + '</span></div>').join("") + '</div>';
    }
    chart(activity) {
      const values = activity && Array.isArray(activity.hourly) ? activity.hourly.slice(0, 24) : [];
      if (values.length !== 24) return '<p class="empty">Activity data unavailable</p>';
      const max = Math.max(1, ...values.map(numeric));
      const base = 165, width = 700, height = 195;
      const bars = values.map((v, index) => {
        const h = Math.round(numeric(v) / max * 136);
        const x = 24 + index * 28;
        return '<rect class="bar" x="' + x + '" y="' + (base - h) +
          '" width="19" height="' + h + '" rx="3"><title>' +
          escapeHTML(v) + ' recorded detections</title></rect>';
      }).join("");
      return '<svg class="chart" role="img" aria-label="Bar chart of hourly recorded detections over the last 24 hours" ' +
        'viewBox="0 0 ' + width + ' ' + height + '" preserveAspectRatio="xMidYMid meet">' +
        '<path class="gridline" d="M24 165H690M24 92H690M24 20H690"/>' + bars +
        '<text x="25" y="188" class="axis">24h ago</text>' +
        '<text x="600" y="188" class="axis">Now</text></svg>';
    }
    recentList(a, count) {
      const birds = (Array.isArray(a.recent) ? a.recent : []).slice(0, count);
      if (!birds.length) return '<p class="empty">No bird detections recorded in this window.</p>';
      return '<ul class="list">' + birds.map(b => {
        return '<li class="bird-row"><span class="species-name">' +
          escapeHTML(b.common_name) + '</span>' +
          '<span class="when">' + escapeHTML(fmtTime(b.timestamp)) + '</span></li>';
      }).join("") + '</ul>';
    }
    recent(a) {
      return '<div class="section-title"><h2>Recently heard</h2><span class="small">Most recent sound for each species</span></div>' +
        this.recentList(a, 8);
    }
    rare(a) {
      return '<h2>Rare finds</h2><p class="empty">' + escapeHTML(a.history_status) + '</p>';
    }
    stats(a) {
      return '<h2>Today in the backyard</h2><div class="section">' + this.kpis(a) +
        '</div><section class="section"><h3>24-hour listening activity</h3>' +
        this.chart(a.activity) + '</section>';
    }
    activity(a) {
      const rows = a.activity && Array.isArray(a.activity.species) ? a.activity.species : [];
      const starts = a.activity && Array.isArray(a.activity.bin_starts) ?
        a.activity.bin_starts : [];
      let matrix = '<h2>Bird activity</h2><p class="small">Last 24 hours · recorded detections per hour</p>' +
        this.chart(a.activity);
      if (!rows.length || starts.length !== 24) return matrix;
      matrix += '<div class="section"><div class="section-title"><h3>By species</h3><span class="small">Top ' +
        rows.length + ' species' + (a.activity.other_species_count ?
        ' · ' + escapeHTML(a.activity.other_species_count) + ' more' : '') + '</span></div>' +
        '<div class="matrix" role="region" aria-label="Bird activity by species, scroll horizontally on small screens" tabindex="0">' +
        '<div class="matrix-inner"><div class="matrix-head"><span></span>' +
        starts.map((s, i) => '<span>' + (i % 3 === 0 ? escapeHTML(fmtTime(s).replace(/\s?(AM|PM)/i, "")) : "") +
          '</span>').join("") + '<span>Total</span></div>';
      rows.forEach(row => {
        matrix += '<div class="matrix-row"><span class="matrix-label" title="' +
          escapeHTML(row.common_name) + '">' + escapeHTML(row.common_name) + '</span>';
        const values = Array.isArray(row.hourly) ? row.hourly.slice(0, 24) : [];
        for (let i = 0; i < 24; i++) {
          const n = numeric(values[i]);
          const level = n <= 0 ? 0 : n <= 2 ? 1 : n <= 5 ? 2 : n <= 12 ? 3 : 4;
          matrix += '<span class="cell level' + level + '" title="' +
            escapeHTML(row.common_name) + ': ' + n + ' recorded detections"></span>';
        }
        matrix += '<span class="total">' + escapeHTML(row.total) + '</span></div>';
      });
      return matrix + '</div></div></div>';
    }
    getCardSize() { return this.config && this.config.mode === "overview" ? 7 : 4; }
    getGridOptions() {
      return {columns: 12, rows: this.config && this.config.mode === "overview" ? 7 : 5};
    }
  }
  if (!customElements.get("backyard-birds-card"))
    customElements.define("backyard-birds-card", BackyardBirdsCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "backyard-birds-card",
    name: "Backyard Birds",
    description: "Responsive scientific field guide for BirdNET-Go via Home Assistant"
  });
})();
