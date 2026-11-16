
const HOUR = 3_600_000;
const PAGE_SIZE = 100;
const MAX_PAGES = 100;
const minuteCache = new Map();

function cached(key, maxAge, load) {
  const existing = minuteCache.get(key);
  if (existing && Date.now() - existing.time < maxAge) return existing.promise;
  const entry = {time: Date.now()};
  entry.promise = Promise.resolve().then(load).catch(error => {
    if (minuteCache.get(key) === entry) minuteCache.delete(key);
    throw error;
  });
  minuteCache.set(key, entry);
  return entry.promise;
}

export async function birdnetGet(path, params = {}, origin) {
  const url = new URL("/api/v2/" + path, origin);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password) {
    throw new Error("Invalid BirdNET-Go address");
  }
  if (globalThis.location?.protocol === "https:" && url.protocol === "http:") {
    throw new Error("BirdNET-Go requires the local Home Assistant connection");
  }
  url.search = new URLSearchParams(params);
  const response = await fetch(url, {
    credentials: "omit", signal: AbortSignal.timeout(10_000)
  });
  if (!response.ok) throw new Error("BirdNET-Go returned " + response.status);
  return response.json();
}

export function stationDate(time, zone) {
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit"
  }).formatToParts(time);
  const value = key => parts.find(part => part.type === key).value;
  return value("year") + "-" + value("month") + "-" + value("day");
}

export function birdnetRating(name, day, origin) {
  return cached(JSON.stringify(["rating", origin, name, day]), 300_000, async () => {
    const response = await birdnetGet("species", {scientific_name: name}, origin);
    const rarity = response.rarity;
    if (response.scientific_name !== name || rarity?.location_based !== true ||
        rarity.date !== day || !["very_common", "common", "uncommon", "rare", "very_rare"].includes(rarity.status)) return null;
    return rarity.status;
  }).catch(() => null);
}

export function notableLabel(rating) {
  return rating === "very_rare" ? "Very rare" : rating === "rare" ? "Rare" : "";
}

export async function birdnetDetections(params, origin) {
  const rows = [];
  const seen = new Set();
  let total;
  for (let page = 0; page < MAX_PAGES; page++) {
    const offset = page * PAGE_SIZE;
    const data = await birdnetGet("detections", {
      ...params, sortBy: "date_asc", numResults: PAGE_SIZE, offset
    }, origin);
    if (!Number.isSafeInteger(data.total) || data.total < 0 ||
        (total !== undefined && total !== data.total) || data.offset !== offset ||
        data.limit !== PAGE_SIZE || !Array.isArray(data.data) ||
        data.data.length !== Math.min(PAGE_SIZE, Math.max(0, data.total - offset))) {
      throw new Error("BirdNET-Go detection list changed during paging");
    }
    total = data.total;
    for (const row of data.data) {
      const time = Date.parse(row.timestamp);
      if (!Number.isSafeInteger(row.id) || row.id < 1 || seen.has(row.id) ||
          !Number.isFinite(time) || typeof row.commonName !== "string" || !row.commonName.trim() ||
          typeof row.scientificName !== "string" || !row.scientificName.trim()) {
        throw new Error("Invalid BirdNET-Go detection record");
      }
      seen.add(row.id);
      if (row.verified !== "false_positive") rows.push({...row, time});
    }
    if (offset + data.data.length >= total) return rows;
  }
  throw new Error("BirdNET-Go detection result exceeded the page limit");
}

function loadBirdnetActivity(hours, zone, origin) {
  return cached(JSON.stringify(["activity", origin, hours, zone]), 60_000, async () => {
    const health = await cached(JSON.stringify(["health", origin]), 55_000, () => birdnetGet("health", {}, origin));
    const end = Date.parse(health.timestamp);
    if (health.database_status !== "connected" || !Number.isFinite(end)) {
      throw new Error("BirdNET-Go database unavailable");
    }
    const start = end - hours * HOUR;
    const day = stationDate(end, zone);
    const records = (await birdnetDetections({
      start_date: stationDate(start, zone), end_date: day
    }, origin)).filter(row => row.time >= start && row.time < end);
    const firstHour = Math.floor(start / HOUR) * HOUR;
    const hourly = Array(Math.ceil((end - firstHour) / HOUR)).fill(0);
    const species = new Map();
    for (const record of records) {
      const name = record.scientificName.trim();
      let row = species.get(name);
      if (!row) {
        row = {scientific_name: name, total: 0, hourly: Array(hourly.length).fill(0)};
        species.set(name, row);
      }
      row.common_name = record.commonName.trim();
      const bin = Math.floor((record.time - firstHour) / HOUR);
      row.total++;
      row.hourly[bin]++;
      hourly[bin]++;
    }
    const rows = [...species.values()].sort((a, b) =>
      b.total - a.total || a.scientific_name.localeCompare(b.scientific_name));
    const rated = hours === 24 ? rows : rows.slice(0, 12);
    for (let i = 0; i < rated.length; i += 6) {
      await Promise.all(rated.slice(i, i + 6).map(async row => {
        row.rarity = await birdnetRating(row.scientific_name, day, origin);
      }));
    }
    const rare = rated.filter(row => notableLabel(row.rarity)).length;
    const complete = rated.every(row => row.rarity);
    return {
      as_of: new Date(end).toISOString(),
      sound_events_24h: records.length,
      species_24h: rows.length,
      rare_species_24h: complete ? rare : rare ? rare + "+" : null,
      source: "birdnet",
      activity: {
        hourly, start, end, zone,
        bin_starts: hourly.map((_, i) => firstHour + i * HOUR),
        species: rows.slice(0, 12),
        other_species_count: Math.max(0, rows.length - 12)
      }
    };
  });
}

/* Brittany's Backyard Birds — Home Assistant cards with locally hosted Plotly.
 * This file belongs in /config/www/backyard-birds-card.js and is loaded via /local/.
 * BirdNET-Go is the primary source for totals and charts; Home Assistant Activity is the fallback.
 */
(() => {
  "use strict";
  const MODES = new Set(["overview", "activity", "recent", "rare", "stats", "trend", "heatmap"]);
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
    ,".birds-summary{container-type:inline-size;display:flex;gap:16px;align-items:center;justify-content:space-between;flex-wrap:wrap}.birds-title{flex:2 1 200px}.birds-title p{font-size:.8rem;color:var(--bb-muted)}.summary-counts{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;flex:1 0 268px}.summary-counts small{display:block;font-size:.62rem;color:var(--bb-muted);margin-top:3px}.summary-counts .kpi{min-width:0}.clock-axis{font-size:16px;fill:var(--bb-muted)}.matrix .matrix-inner{min-width:810px}.matrix-head,.matrix-row{grid-template-columns:145px 38px repeat(var(--hours),minmax(18px,1fr));}.matrix-head .matrix-hour{overflow:visible;white-space:nowrap;justify-self:center;color:var(--bb-muted)}.matrix-sum{text-align:center;font-weight:750;background:var(--secondary-background-color);border-radius:3px;padding:2px 0}"
    ,":host{container-type:inline-size}.trend-days{display:flex;margin:12px 3.7% 0 4%;gap:2px;font-size:.75rem}.trend-days span,.date-band{padding:4px;text-align:center;background:var(--secondary-background-color);color:var(--primary-text-color);border-radius:4px;font-weight:650}.trend-days span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.midnight{stroke:var(--secondary-text-color);stroke-dasharray:5 4;stroke-width:1.2}.matrix-head .day-start,.cell.day-start{box-shadow:inset 2px 0 var(--primary-color)}.matrix-head.matrix-days span{white-space:nowrap;text-overflow:ellipsis;line-height:1.4}.matrix.matrix-compact{display:none}.compact-note{margin:8px 0 2px}.matrix-hourly .matrix-days .date-band{font-size:.73rem}@container(max-width:730px){.matrix.matrix-hourly{display:none}.matrix.matrix-compact{display:block}.matrix.matrix-compact .matrix-inner{min-width:0!important}.matrix.matrix-compact .matrix-head,.matrix.matrix-compact .matrix-row{grid-template-columns:minmax(74px,1.6fr) 24px repeat(var(--hours),minmax(0,1fr))!important;gap:2px}.matrix.matrix-compact .matrix-hour{font-size:.59rem!important}.matrix.matrix-compact .matrix-label{font-size:.68rem}.matrix.matrix-compact .matrix-days .date-band{font-size:.65rem;padding-inline:1px}.clock-axis{font-size:20px}.clock-axis.dense-tick{display:none}}"
  ].join("");


  const HOUR_MS = 60 * 60 * 1000;
  let plotlyPromise;
  function plotlyReady() {
    if (globalThis.Plotly) return Promise.resolve(globalThis.Plotly);
    if (!plotlyPromise) {
      plotlyPromise = new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = new URL("./plotly-cartesian-4.3.0.min.js", import.meta.url).href;
        script.onload = () => globalThis.Plotly ? resolve(globalThis.Plotly) : reject(new Error("Plotly unavailable"));
        script.onerror = reject;
        document.head.appendChild(script);
      }).catch(error => {
        plotlyPromise = undefined;
        throw error;
      });
    }
    return plotlyPromise;
  }
  const REFRESH_MS = 60 * 1000;
  const activityRequests = new WeakMap();
  const isSpecies = (value) => typeof value === "string" &&
    value.trim() && !["unknown", "unavailable"].includes(value.toLowerCase());

  const DETAIL_ENTITY = "sensor.backyard_bird_detection";
  const clockLabel = (value, zone) => new Intl.DateTimeFormat("en-US", {
    hour: "numeric", hour12: true, timeZone: zone
  }).format(new Date(value));
  const timeLabel = (value, zone) => new Intl.DateTimeFormat("en-US", {
    weekday: "short", hour: "numeric", minute: "2-digit", timeZoneName: "short",
    timeZone: zone
  }).format(new Date(value));
  function dayBands(starts, zone) {
    const formatter = new Intl.DateTimeFormat("en-US", {
      weekday: "short", month: "short", day: "numeric", timeZone: zone
    });
    const bands = [];
    starts.forEach((start, index) => {
      const label = formatter.format(new Date(start));
      const last = bands.at(-1);
      if (last?.label === label) last.count++;
      else bands.push({label, index, count: 1});
    });
    return bands;
  }
  function rareSpecies(states, start, end) {
    const assessed = states.filter(({a}) => {
      const observed = Date.parse(a?.observed_at);
      return observed >= start && observed < end && isSpecies(a.scientific_name) && a.rarity;
    });
    if (!assessed.length) return null;
    return new Set(assessed.filter(({a}) => ["Rare", "Very rare"].includes(a.rarity))
      .map(({a}) => a.scientific_name)).size;
  }

  function summarizeActivity(entries, entity, scientificEntity, end, zone, details, hours) {
    const start = end - hours * HOUR_MS;
    const firstHour = Math.floor(start / HOUR_MS) * HOUR_MS;
    const hourly = Array(Math.ceil((end - firstHour) / HOUR_MS)).fill(0);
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
      const bin = Math.floor((timestamp - firstHour) / HOUR_MS);
      const data = species.get(entry.state) || {
        common_name: entry.state, scientific_name: "", total: 0, hourly: Array(hourly.length).fill(0)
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
      rare_species_24h: rareSpecies(details, start, end),
      featured: recent[0] && {
        ...recent[0], scientific_name: species.get(recent[0].common_name).scientific_name
      },
      recent,
      activity: {
        hourly,
        start, end, zone,
        bin_starts: hourly.map((_, bin) => firstHour + bin * HOUR_MS),
        species: rows.slice(0, 12),
        other_species_count: Math.max(0, rows.length - 12)
      },
      history_status: "Historical rarity is unavailable from the 24-hour Activity feed."
    };
  }

  function loadActivity(hass, entity, scientificEntity, hours) {
    let sources = activityRequests.get(hass.connection);
    if (!sources) {
      sources = new Map();
      activityRequests.set(hass.connection, sources);
    }
    const key = JSON.stringify([entity, scientificEntity, hours]);
    const end = Date.now();
    const cached = sources.get(key);
    if (cached && end - cached.requestedAt < REFRESH_MS) return cached.request;
    const span = {
      start_time: new Date(end - hours * HOUR_MS).toISOString(),
      end_time: new Date(end).toISOString()
    };
    const logbook = hass.callWS({
      type: "logbook/get_events", ...span, entity_ids: [entity, scientificEntity]
    });
    const history = hours === 24 && hass.states?.[DETAIL_ENTITY] ? hass.callWS({
      type: "history/history_during_period", ...span, entity_ids: [DETAIL_ENTITY],
      minimal_response: false, no_attributes: false
    }).then(result => result[DETAIL_ENTITY] || []).catch(() => []) : Promise.resolve([]);
    const request = Promise.all([logbook, history]).then(([entries, details]) =>
      summarizeActivity(entries, entity, scientificEntity, end, hass.config?.time_zone, details, hours));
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
      this._hours = 24;
      this.config = {...config, mode: config.mode || "overview"};
      this._requestedAt = undefined;
      this._activity = undefined;
      if (!this.shadowRoot) {
        this.attachShadow({mode:"open"});
        const style = document.createElement("style");
        style.textContent = styles + '.bird-plot{width:100%;min-width:0}.plot-range{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}.plot-range button{padding:5px 10px;border:1px solid var(--divider-color);border-radius:8px;background:var(--card-background-color);color:var(--primary-text-color);cursor:pointer}.plot-range button[aria-pressed=true]{border-color:var(--primary-color);color:var(--primary-color)}';
        this.shadowRoot.appendChild(style);
        const host = document.createElement("ha-card");
        host.innerHTML = '<div class="wrap" aria-live="polite"></div>';
        this.shadowRoot.appendChild(host);
      }
      this.refreshActivity();
    }
    connectedCallback() {
      this.refreshActivity();
      const wrap = this.shadowRoot?.querySelector(".wrap");
      if (wrap) this._resize?.observe(wrap);
      this._timer = setInterval(() => this.refreshActivity(), REFRESH_MS);
    }
    disconnectedCallback() {
      clearInterval(this._timer);
      this._resize?.disconnect();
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
        const useBirdnet = ["stats", "trend", "heatmap"].includes(config.mode);
        let activity;
        if (useBirdnet && config.birdnet_url) {
          try {
            activity = await loadBirdnetActivity(this._hours, hass.config?.time_zone, config.birdnet_url);
          } catch (_) {
            // Use the current MQTT Activity when the browser cannot reach BirdNET-Go.
          }
        }
        if (!this.isConnected || this._requestedAt !== requestedAt || this.config !== config) return;
        if (config.mode === "stats") {
          document.documentElement.style.setProperty("--backyard-birds-audio-display",
            activity ? "block" : "none");
        }
        if (!activity) {
          activity = await loadActivity(hass, config.entity, config.scientific_entity, this._hours);
          if (useBirdnet) activity = {...activity, rare_species_24h: null, fallback: true};
        }
        if (!this.isConnected || this._requestedAt !== requestedAt || this.config !== config) return;
        this._activity = activity;
        this.drawActivity(activity, activity.stale ? "Showing the last loaded BirdNET-Go data." : "");
      } catch (_) {
        if (!this.isConnected || this._requestedAt !== requestedAt || this.config !== config) return;
        if (this._activity) {
          const previous = {...this._activity, stale: true, rare_species_24h: null};
          this.drawActivity(previous, "Showing the last available activity data.");
        }
        else container.textContent = "Backyard Birds Activity is unavailable.";
      }
    }
    drawPlot(a, warning) {
      const container = this.shadowRoot.querySelector(".wrap");
      const heatmap = this.config.mode === "heatmap";
      if (!container.querySelector(".bird-plot")) {
        container.innerHTML = '<h2>' + (heatmap ? "By species" : "Bird activity") + '</h2>' +
          (heatmap ? '<div role="group" aria-label="Activity range" class="plot-range">' +
            '<button data-hours="24">24 hours</button><button data-hours="72">3 days</button>' +
            '<button data-hours="168">7 days</button></div>' : '') +
          '<p class="small plot-note"></p><div class="bird-plot"></div>';
        container.querySelectorAll("[data-hours]").forEach(button => {
          button.onclick = () => {
            this._hours = Number(button.dataset.hours);
            this._requestedAt = undefined;
            this.refreshActivity();
          };
        });
        this._resize?.disconnect();
        this._resize = new ResizeObserver(() => {
          const width = container.clientWidth;
          if (width !== this._plotWidth && this._activity && this.isConnected) {
            this._plotWidth = width;
            this.drawPlot(this._activity, this._plotWarning);
          }
        });
        this._resize.observe(container);
      }
      this._plotWarning = warning;
      const {start, end, zone, bin_starts: starts, hourly, species} = a.activity;
      const hours = this._hours || 24;
      const target = container.querySelector(".bird-plot");
      const compact = container.clientWidth < 550;
      const step = heatmap ? (hours === 168 ? (compact ? 24 : 12) :
        hours === 72 ? (compact ? 12 : 6) : (compact ? 3 : 1)) : 1;
      container.querySelectorAll("[data-hours]").forEach(button =>
        button.setAttribute("aria-pressed", String(Number(button.dataset.hours) === hours)));
      container.querySelector(".plot-note").textContent = warning ||
        timeLabel(start, zone) + " → " + timeLabel(end, zone) +
        (heatmap ? " · Up to " + step + (step === 1 ? " hour per cell" : " hours per cell") : "") +
        (a.fallback ? " · Home Assistant Activity fallback" : "") +
        (heatmap && species.some(row => notableLabel(row.rarity)) ? " · ★ Rare · ★★ Very rare" : "");
      if (heatmap && !species.length) {
        globalThis.Plotly?.purge(target);
        target.textContent = "No recorded species in this period.";
        return;
      }
      const bands = dayBands(starts, zone);
      const groups = bands.flatMap(band => Array.from({length: Math.ceil(band.count / step)},
        (_, offset) => ({
          index: band.index + offset * step,
          size: Math.min(step, band.count - offset * step),
          day: band.label,
          first: offset === 0
        })));
      const x = groups.map((_, i) => i);
      const ticks = x.filter(i => groups[i].first ||
        (hours === 24 && !groups.some((group, j) => group.first && Math.abs(i - j) < (compact ? 3 : 2)) && i % (compact && !heatmap ? 6 : step === 1 ? 4 : 2) === 0));
      const labels = groups.map(group => group.day + " · " + clockLabel(starts[group.index], zone));
      const shortDate = new Intl.DateTimeFormat("en-US", {month:"numeric", day:"numeric", timeZone:zone});
      const foreground = getComputedStyle(this).getPropertyValue("--primary-text-color").trim() || "#ddd";
      const background = getComputedStyle(this).getPropertyValue("--card-background-color").trim() || "#222";
      const trace = heatmap ? {
        type: "heatmap", x, y: species.map(row => row.scientific_name || row.common_name),
        z: species.map(row => groups.map(group => row.hourly.slice(group.index, group.index + group.size)
          .reduce((sum, value) => sum + value, 0))),
        customdata: species.map(row => labels.map(label => [label, row.total, escapeHTML(row.common_name), notableLabel(row.rarity)])),
        zmin: 0, zmax: 13, xgap: 2, ygap: 3, showscale: false,
        colorscale: [[0,"#454545"],[0.038,"#454545"],[0.039,"#4399df"],[0.19,"#4399df"],
          [0.191,"#39b8a5"],[0.42,"#39b8a5"],[0.423,"#e9bc54"],[0.96,"#e9bc54"],
          [0.961,"#eb824d"],[1,"#eb824d"]],
        hovertemplate: "%{customdata[2]} %{customdata[3]}<br>%{customdata[0]}<br>%{z} detections · %{customdata[1]} in selected period<extra></extra>"
      } : {
        type: "bar", x, y: hourly, customdata: labels, marker: {color:"#28a6c6"},
        hovertemplate: "%{customdata}<br>%{y} detections<extra></extra>"
      };
      const layout = {
        autosize: true, height: heatmap ? Math.max(240, 104 + species.length * 24) : 245,
        margin: {l: heatmap ? (compact ? 108 : 157) : 35, r: 13, t: 12, b: 57},
        font: {color:foreground, size:compact ? 10 : 12},
        paper_bgcolor: "transparent", plot_bgcolor: background,
        uirevision: this.config.mode + hours + step,
        dragmode: "zoom",
        xaxis: {
          autorange:true, tickangle:0, tickmode:"array", tickvals:ticks,
          ticktext: ticks.map(i => {
            const group = groups[i];
            const date = shortDate.format(starts[group.index]);
            if (hours > 24) return date;
            const clock = clockLabel(starts[group.index], zone);
            return group.first ? date + "<br>" + clock : clock;
          }),
          showgrid:false, zeroline:false
        },
        yaxis: heatmap ? {
          type:"category", autorange:"reversed", fixedrange:true, tickmode:"array", tickvals:trace.y,
          ticktext:species.map(row => {
            const badge = row.rarity === "very_rare" ? "★★ " : row.rarity === "rare" ? "★ " : "";
            const name = badge + row.common_name;
            return escapeHTML(compact && name.length > 18 ? name.slice(0,16) + "…" : name);
          })
        } : {rangemode:"tozero", nticks:5, fixedrange:true, gridcolor:"rgba(140,140,140,.2)"},
        shapes: groups.flatMap((group, i) => group.first && i > 0 ? [{
          type:"line", x0:i-0.5, x1:i-0.5, y0:0, y1:1, yref:"paper",
          line:{color:foreground, width:1, dash:"dot"}
        }] : [])
      };
      plotlyReady().then(Plotly => {
        if (!target.isConnected || this._activity !== a) return;
        if (target.textContent === "No recorded species in this period.") target.textContent = "";
        return Plotly.react(target, [trace], layout, {
          responsive:true, displaylogo:false, displayModeBar:heatmap,
          modeBarButtonsToRemove:["toImage","lasso2d","select2d","autoScale2d"]
        });
      }).catch(() => {
        if (target.isConnected && this._activity === a) target.textContent = "Could not load the activity chart.";
      });
    }
    drawActivity(a, warning) {
      if (this.config.mode === "trend" || this.config.mode === "heatmap") {
        this.drawPlot(a, warning);
        return;
      }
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
      const values = activity.hourly;
      const max = Math.max(1, ...values.map(numeric));
      const base = 165, width = 700, height = 190, left = 28, step = 646 / values.length;
      const marks = values.map((v, index) => {
        const h = Math.round(numeric(v) / max * 136);
        const x = left + index * step;
        const hour = clockLabel(activity.bin_starts[index], activity.zone);
        return '<rect class="bar" x="' + x + '" y="' + (base - h) +
          '" width="' + (step * 0.66) + '" height="' + h + '" rx="3"><title>' +
          escapeHTML(hour + ': ' + v + ' recorded detections') + '</title></rect>';
      }).join("");
      const ticks = activity.bin_starts.map((value, index) => {
        if (index % 4 !== 0 && index !== activity.bin_starts.length - 1) return "";
        if (index % 4 === 0 && index !== activity.bin_starts.length - 1 &&
            index > activity.bin_starts.length - 4) return "";
        const x = left + (index + 0.33) * step;
        const dense = index % 8 !== 0 && index !== activity.bin_starts.length - 1;
        return '<text class="axis clock-axis' + (dense ? " dense-tick" : "") +
          '" text-anchor="middle" x="' + x + '" y="184">' +
          escapeHTML(clockLabel(value, activity.zone)) + '</text>';
      }).join("");
      const bands = dayBands(activity.bin_starts, activity.zone);
      const dayLabels = '<div class="trend-days">' + bands.map(band =>
        '<span style="flex:' + band.count + '">' + escapeHTML(band.label) + '</span>').join("") + '</div>';
      const dividers = bands.slice(1).map(band => {
        const x = left + band.index * step - step * 0.17;
        return '<line class="midnight" x1="' + x + '" x2="' + x + '" y1="20" y2="165"/>';
      }).join("");
      return dayLabels + '<svg class="chart" role="img" aria-label="Recorded detections by local clock hour" ' +
        'viewBox="0 0 ' + width + ' ' + height + '" preserveAspectRatio="xMidYMid meet">' +
        '<path class="gridline" d="M24 165H680M24 92H680M24 20H680"/>' +
        dividers + marks + ticks + '</svg>';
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
      const metrics = [
        [a.fallback ? "Activity entries" : "Recorded detections", a.sound_events_24h],
        ["Species heard", a.species_24h]
      ];
      if (!a.fallback && !a.stale && a.rare_species_24h != null) {
        metrics.push(["Rare species", a.rare_species_24h]);
      }
      return '<div class="birds-summary"><div class="birds-title"><h2>Our Backyard Birds</h2>' +
        '<p>' + (a.fallback ? 'Home Assistant Activity entries · last 24 hours' :
          a.stale ? 'Last loaded BirdNET-Go data · 24 hours' : 'Recorded activity · last 24 hours') +
        '</p></div><div class="summary-counts" style="grid-template-columns:repeat(' +
        metrics.length + ',minmax(0,1fr))">' +
        metrics.map(([label, value]) => '<div class="kpi"><strong>' + escapeHTML(value) +
          '</strong><span>' + escapeHTML(label) + '</span></div>').join("") + '</div></div>';
    }
    activity(a) {
      const rows = a.activity && Array.isArray(a.activity.species) ? a.activity.species : [];
      const starts = a.activity && Array.isArray(a.activity.bin_starts) ?
        a.activity.bin_starts : [];
      const {start, end, zone} = a.activity;
      const range = timeLabel(start, zone) + ' → ' + timeLabel(end, zone);
      let matrix = '<h2>Bird activity</h2><p class="small">' + escapeHTML(range) +
        ' · Local clock hours</p>' + this.chart(a.activity);
      if (!rows.length) return matrix;
      matrix += '<div class="section"><div class="section-title"><h3>By species</h3><span class="small">Top ' +
        rows.length + ' species' + (a.activity.other_species_count ?
        ' · ' + escapeHTML(a.activity.other_species_count) + ' more' : '') + '</span></div>';
      const bands = dayBands(starts, zone);
      return matrix + this.heatmap(rows, starts, bands, zone, 1) +
        this.heatmap(rows, starts, bands, zone, 3) + '</div>';
    }
    heatmap(rows, starts, bands, zone, step) {
      const groups = bands.flatMap(band => Array.from({length: Math.ceil(band.count / step)},
        (_, offset) => ({index: band.index + offset * step,
          size: Math.min(step, band.count - offset * step), dayStart: offset === 0})));
      const days = bands.map(band => '<span class="date-band" style="grid-column:span ' +
        Math.ceil(band.count / step) + '">' + escapeHTML(band.label) + '</span>').join("");
      const headers = groups.map((group, index) => {
        const label = escapeHTML(clockLabel(starts[group.index], zone));
        const show = step > 1 ? index % 2 === 0 :
          index % 3 === 0 || index === groups.length - 1;
        return '<span class="matrix-hour' + (group.dayStart ? ' day-start' : '') +
          '" title="' + label + '">' + (show ? label : "") + '</span>';
      }).join("");
      const table = rows.map(row => {
        const name = escapeHTML(row.common_name);
        const cells = groups.map(group => {
          const count = row.hourly.slice(group.index, group.index + group.size)
            .reduce((sum, value) => sum + value, 0);
          const level = count === 0 ? 0 : count <= 2 ? 1 : count <= 5 ? 2 : count <= 12 ? 3 : 4;
          const label = row.common_name + ' · ' + timeLabel(starts[group.index], zone) + ': ' +
            count + ' detections across ' + group.size + (group.size === 1 ? ' hour' : ' hours');
          return '<span class="cell level' + level + (group.dayStart ? ' day-start' : '') +
            '" title="' + escapeHTML(label) + '"></span>';
        }).join("");
        return '<div class="matrix-row"><span class="matrix-label" title="' + name + '">' +
          name + '</span><span class="total matrix-sum">' + escapeHTML(row.total) + '</span>' +
          cells + '</div>';
      }).join("");
      return '<div class="matrix ' + (step === 1 ? 'matrix-hourly' : 'matrix-compact') +
        '" role="region" aria-label="Bird activity by species" tabindex="0">' +
        '<div class="matrix-inner" style="--hours:' + groups.length + '">' +
        '<div class="matrix-head matrix-days"><span></span><span></span>' + days + '</div>' +
        '<div class="matrix-head"><span>Species</span><span class="matrix-sum">Sum</span>' +
        headers + '</div>' + table + '</div>' +
        (step > 1 ? '<p class="small compact-note">Up to 3 hours per cell · local time</p>' : '') +
        '</div>';
    }
    getCardSize() { return this.config && this.config.mode === "overview" ? 7 : 4; }
    getGridOptions() {
      if (["trend", "heatmap"].includes(this.config.mode)) return {columns:12, rows:5};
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
