import {
  birdnetDetections, birdnetGet, birdnetRating, notableLabel, stationDate
} from "./backyard-birds-card.js?v=4";

class BackyardBirdsFirstObservations extends HTMLElement {
  setConfig(config) {
    const origin = new URL(config.birdnet_url);
    if (!["http:", "https:"].includes(origin.protocol) || origin.username || origin.password) {
      throw new Error("Use a BirdNET-Go HTTP or HTTPS origin");
    }
    this.origin = origin.origin;
    if (!this.shadowRoot) {
      this.attachShadow({mode: "open"});
      this.shadowRoot.innerHTML = `
        <style>
          :host { display: block; }
          ha-card[hidden] { display: none !important; }
          ha-card { padding: 16px; }
          h2 { font-size: 1.5rem; line-height: 1.2; margin: 0 0 6px; }
          p { color: var(--secondary-text-color); margin: 0; }
          ul { list-style: none; padding: 0; margin: 10px 0 0; }
          li { border-top: 1px solid var(--divider-color); padding: 9px 0;
               display: flex; flex-wrap: wrap; justify-content: space-between; gap: 3px 12px; }
          li:last-child { padding-bottom: 0; }
          time { color: var(--secondary-text-color); }
          a { color: var(--primary-color); font-weight: 650; }
          .badge { margin-inline-start: 8px; font-size: .78em; color: var(--warning-color, #b87807); }
          .badge.very_rare { color: var(--error-color, #b94037); }
        </style>
        <ha-card hidden>
          <h2>First observations</h2>
          <p role="status">Loading first recorded dates…</p>
          <ul></ul>
        </ha-card>`;
    }
    if (this.isConnected) this.refresh();
  }

  set hass(hass) {
    this.zone = hass.config?.time_zone;
  }

  connectedCallback() {
    this.refresh();
    this.timer = setInterval(() => this.refresh(), 60_000);
  }

  disconnectedCallback() {
    clearInterval(this.timer);
    this.request = undefined;
  }

  async refresh() {
    if (!this.origin) return;
    const request = {};
    this.request = request;
    const panel = this.shadowRoot.querySelector("ha-card");
    const status = this.shadowRoot.querySelector("p");
    const list = this.shadowRoot.querySelector("ul");
    try {
      const rows = await birdnetGet("analytics/species/summary", {}, this.origin);
      if (!Array.isArray(rows)) throw new Error("Unexpected species summary");
      if (!this.isConnected || this.request !== request) return;
      const bySpecies = new Map();
      for (const row of rows) {
        const time = Date.parse(row.first_heard);
        if (!Number.isFinite(time) || !row.common_name || !row.scientific_name) continue;
        const earlier = bySpecies.get(row.scientific_name);
        if (!earlier || time < earlier.time) bySpecies.set(row.scientific_name, {...row, time});
      }
      const dates = new Intl.DateTimeFormat(undefined, {dateStyle: "medium", timeZone: this.zone});
      const latest = [...bySpecies.values()].sort((a, b) => b.time - a.time).slice(0, 6);
      const ratingDay = stationDate(Date.now(), this.zone);
      const enriched = await Promise.all(latest.map(async row => {
        const date = stationDate(row.time, this.zone);
        const [rating, matches] = await Promise.all([
          birdnetRating(row.scientific_name, ratingDay, this.origin),
          birdnetDetections({
            start_date: date, end_date: date, species: row.common_name
          }, this.origin).catch(() => [])
        ]);
        const first = matches.filter(d => d.scientificName === row.scientific_name && d.time === row.time)
          .sort((a, b) => a.id - b.id)[0];
        return {...row, rating, first};
      }));
      if (!this.isConnected || this.request !== request) return;
      list.replaceChildren(...enriched.map(row => {
        const item = document.createElement("li");
        const label = document.createElement("span");
        const name = document.createElement(row.first ? "a" : "strong");
        name.textContent = row.common_name;
        if (row.first) {
          name.href = new URL("/ui/detections/" + row.first.id, this.origin).href;
          name.target = "_blank";
          name.rel = "noopener noreferrer";
        }
        label.append(name);
        const rarity = notableLabel(row.rating);
        if (rarity) {
          const badge = document.createElement("span");
          badge.className = "badge " + row.rating;
          badge.textContent = rarity;
          label.append(badge);
        }
        const date = document.createElement("time");
        date.dateTime = row.first_heard;
        date.textContent = dates.format(row.time);
        item.append(label, date);
        return item;
      }));
      panel.hidden = false;
      status.textContent = latest.length ?
        "Most recent additions to the BirdNET-Go record" : "No first observations recorded.";
    } catch {
      if (this.isConnected && this.request === request) {
          panel.hidden = true;
        list.replaceChildren();
      }
    }
  }

  getCardSize() { return 5; }
  getGridOptions() { return {columns: 12, rows: 5}; }
}

if (!customElements.get("backyard-birds-first-observations")) {
  customElements.define("backyard-birds-first-observations", BackyardBirdsFirstObservations);
}