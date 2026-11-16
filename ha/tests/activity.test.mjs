import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {test} from "node:test";

globalThis.HTMLElement = class {};
globalThis.window = {};
globalThis.location = undefined;
let BirdCard;
globalThis.customElements = {get: () => undefined, define(_name, card) { BirdCard = card; }};

const code = await readFile(new URL("../www/backyard-birds-card.js", import.meta.url), "utf8");
const subject = await import("data:text/javascript;base64," + Buffer.from(
  code + "\nexport { loadBirdnetActivity };"
).toString("base64"));
const origin = "http://birdnet-go.example.invalid";
const zone = "America/New_York";
const instant = "2026-11-15T09:00:00-05:00";

function mockFetch(t, {rows = [], rating, total = rows.length} = {}) {
  t.mock.method(globalThis, "fetch", async (url) => {
    const {pathname, searchParams} = new URL(url);
    if (pathname.endsWith("/health")) {
      return Response.json({timestamp: instant, database_status: "connected"});
    }
    if (pathname.endsWith("/detections")) {
      assert.equal(searchParams.get("start_date"), "2026-11-14");
      assert.equal(searchParams.get("end_date"), "2026-11-15");
      return Response.json({total, offset: 0, limit: 100, data: rows});
    }
    return Response.json({
      scientific_name: searchParams.get("scientific_name"),
      rarity: {date: "2026-11-15", location_based: true, status: rating},
    });
  });
}

function detection(id, timestamp, verified = "unverified") {
  return {id, timestamp, verified, commonName: "Fish Crow", scientificName: "Corvus ossifragus"};
}

test("counts repeat records independently and distinct rare species once", async t => {
  mockFetch(t, {
    rating: "rare",
    rows: [
      detection(1, "2026-11-14T08:59:59-05:00"),
      detection(2, "2026-11-14T09:00:00-05:00"),
      detection(3, "2026-11-15T07:00:01-05:00"),
      detection(4, "2026-11-15T07:00:02-05:00", "false_positive"),
      detection(5, instant),
    ],
  });
  const result = await subject.loadBirdnetActivity(24, zone, origin);
  assert.equal(result.sound_events_24h, 2);
  assert.equal(result.species_24h, 1);
  assert.equal(result.rare_species_24h, 1);
  assert.equal(result.activity.species[0].rarity, "rare");
  assert.equal(result.activity.hourly.reduce((sum, count) => sum + count), 2);
});

test("accepts an empty history and refuses an incomplete page", async t => {
  mockFetch(t);
  const result = await subject.loadBirdnetActivity(24, zone, origin + ":8081");
  assert.equal(result.sound_events_24h, 0);
  assert.equal(result.rare_species_24h, 0);

  t.mock.restoreAll();
  mockFetch(t, {total: 5});
  await assert.rejects(subject.loadBirdnetActivity(24, zone, origin + ":8082"),
    /changed during paging/);
});

test("does not use a stale or non-local rarity rating", async t => {
  const fetch = t.mock.method(globalThis, "fetch", async () => Response.json({
    scientific_name: "Corvus ossifragus",
    rarity: {date: "2026-11-14", location_based: true, status: "very_rare"},
  }));
  assert.equal(await subject.birdnetRating("Corvus ossifragus", "2026-11-15", origin + ":8083"), null);
  fetch.mock.mockImplementation(async () => Response.json({
    scientific_name: "Corvus ossifragus",
    rarity: {date: "2026-11-15", location_based: false, status: "rare"},
  }));
  assert.equal(await subject.birdnetRating("Corvus ossifragus", "2026-11-15", origin + ":8084"), null);
});


test("an HTTPS dashboard skips HTTP BirdNET-Go and keeps the MQTT counts", async t => {
  t.mock.property(globalThis, "location", {protocol: "https:"});
  const fetch = t.mock.method(globalThis, "fetch", async () => {
    throw new Error("unexpected fetch");
  });
  await assert.rejects(subject.birdnetGet("health", {}, origin), /local Home Assistant connection/);
  assert.equal(fetch.mock.callCount(), 0);

  const html = BirdCard.prototype.stats({
    fallback: true, sound_events_24h: 41, species_24h: 12, rare_species_24h: 2,
  });
  assert.match(html, /Activity entries/);
  assert.match(html, /Species heard/);
  assert.doesNotMatch(html, /Rare species/);

  const local = BirdCard.prototype.stats({
    sound_events_24h: 190, species_24h: 11, rare_species_24h: 0,
  });
  assert.match(local, /Rare species/);
});
