const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg) { tg.ready(); tg.expand(); }

let appState = null;
let dragonsCatalog = [];
let map = null;
let markersLayer = null;
let selectedBuilding = null;
let soundEnabled = true;
let audioCtx = null;
let battleTimers = [];

function getUserId() {
  const params = new URLSearchParams(window.location.search);
  const q = Number(params.get("user_id") || 0);
  if (q > 0) return q;
  if (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) return Number(tg.initDataUnsafe.user.id || 0);
  return 0;
}
const USER_ID = getUserId();

function esc(s) {
  return String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}
function fmt(n) { return Number(n || 0).toLocaleString("en-US"); }
function fmtTime(sec) {
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return h > 0 ? `${String(h).padStart(2,"0")}:${String(m).padStart(2,"0")}:${String(s).padStart(2,"0")}` : `${String(m).padStart(2,"0")}:${String(s).padStart(2,"0")}`;
}

// ============================================================
// WEB AUDIO API SYNTHESIZER (NO EXTERNAL MP3)
// ============================================================
function playSfx(kind) {
  if (!soundEnabled) return;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator();
    const gain = audioCtx.createGain();
    osc.connect(gain); gain.connect(audioCtx.destination);

    if (kind === "click") {
      osc.type = "triangle"; osc.frequency.setValueAtTime(170, now); osc.frequency.exponentialRampToValueAtTime(70, now + 0.09);
      gain.gain.setValueAtTime(0.18, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
      osc.start(now); osc.stop(now + 0.1);
    } else if (kind === "coin") {
      osc.type = "sine"; osc.frequency.setValueAtTime(880, now); osc.frequency.setValueAtTime(1320, now + 0.07);
      gain.gain.setValueAtTime(0.15, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.28);
      osc.start(now); osc.stop(now + 0.28);
    } else if (kind === "hammer") {
      osc.type = "square"; osc.frequency.setValueAtTime(240, now); osc.frequency.exponentialRampToValueAtTime(85, now + 0.12);
      gain.gain.setValueAtTime(0.16, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
      osc.start(now); osc.stop(now + 0.14);
    } else if (kind === "fanfare" || kind === "chest") {
      osc.type = "triangle";
      osc.frequency.setValueAtTime(523, now);
      osc.frequency.setValueAtTime(659, now + 0.11);
      osc.frequency.setValueAtTime(784, now + 0.22);
      osc.frequency.setValueAtTime(1046, now + 0.34);
      gain.gain.setValueAtTime(0.16, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.58);
      osc.start(now); osc.stop(now + 0.58);
    } else if (kind === "hit") {
      osc.type = "sawtooth"; osc.frequency.setValueAtTime(140, now); osc.frequency.exponentialRampToValueAtTime(45, now + 0.18);
      gain.gain.setValueAtTime(0.18, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
      osc.start(now); osc.stop(now + 0.2);
    }
  } catch (_) {}
}

document.getElementById("btn-sound").onclick = (e) => {
  soundEnabled = !soundEnabled;
  e.target.textContent = soundEnabled ? "🔊" : "🔇";
  if (soundEnabled) playSfx("click");
};

function haptic(type = "light") {
  try {
    if (tg && tg.HapticFeedback) {
      if (["success","error","warning"].includes(type)) tg.HapticFeedback.notificationOccurred(type);
      else tg.HapticFeedback.impactOccurred(type);
    }
  } catch (_) {}
}

let toastTimer = null;
function showToast(htmlMsg, isError = false) {
  const el = document.getElementById("toast");
  el.innerHTML = htmlMsg;
  el.style.borderColor = isError ? "#e53e3e" : "#d4af37";
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3800);
}

function spawnCoins(count = 9) {
  const c = document.getElementById("coin-fx");
  for (let i = 0; i < count; i++) {
    const d = document.createElement("div");
    d.className = "flying-coin";
    d.textContent = "🪙";
    d.style.left = `${22 + Math.random() * 52}%`;
    d.style.top = `${38 + Math.random() * 14}%`;
    d.style.animationDelay = `${i * 0.05}s`;
    c.appendChild(d);
    setTimeout(() => d.remove(), 1000);
  }
}

function openSheet(html) {
  document.getElementById("sheet-content").innerHTML = html;
  document.getElementById("sheet-backdrop").classList.remove("hidden");
  document.getElementById("bottom-sheet").classList.remove("hidden");
}
function closeSheet() {
  document.getElementById("sheet-backdrop").classList.add("hidden");
  document.getElementById("bottom-sheet").classList.add("hidden");
}
document.getElementById("sheet-backdrop").onclick = closeSheet;
document.getElementById("sheet-close").onclick = closeSheet;

async function postApi(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

function setupTabs() {
  const btns = document.querySelectorAll(".nav-btn");
  const panels = {
    map: document.getElementById("tab-map"),
    castle: document.getElementById("tab-castle"),
    dragons: document.getElementById("tab-dragons"),
    throne: document.getElementById("tab-throne"),
  };
  btns.forEach((btn) => {
    btn.onclick = () => {
      playSfx("click"); haptic("light");
      const t = btn.dataset.tab;
      btns.forEach((b) => b.classList.remove("active"));
      Object.values(panels).forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      panels[t].classList.add("active");
      if (t === "map" && map) setTimeout(() => map.invalidateSize(), 120);
    };
  });
}

// ============================================================
// BUILDER BUTTON
// ============================================================
document.getElementById("btn-builders").onclick = () => {
  if (!appState || !appState.castle) return;
  playSfx("click");
  const c = appState.castle;
  const active = (c.active_upgrades || []).length;
  const total = c.builders_count || 1;
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">🔨 Quruvchilar (${active}/${total})</h3>
    <p style="font-size:12px;color:#9da4b8;margin-bottom:12px;">Bir vaqtning o'zida bir nechta bino qurish uchun 2-quruvchini oching!</p>
    ${total >= 2
      ? `<p style="color:#68d391;font-size:13px;text-align:center;">✅ Sizda barcha quruvchilar (2/2) ochilgan!</p>`
      : `<button class="btn gold-btn full" onclick="buyBuilder()">🔨 2-quruvchini ochish (${fmt(c.second_builder_cost || 2500)}🪙)</button>`}
  `);
};

async function buyBuilder() {
  const data = await postApi("/api/buy_builder", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit");
  showToast(esc(data.message), !data.ok);
  if (data.ok) closeSheet();
}

// ============================================================
// LEAFLET MAP
// ============================================================
function initLeafletMap() {
  const bounds = [[0, 0], [100, 100]];
  map = L.map("westeros-map", {
    crs: L.CRS.Simple, minZoom: 1, maxZoom: 4,
    zoomControl: true, attributionControl: false,
    maxBounds: [[-10, -10], [110, 110]],
  });
  L.imageOverlay("/static/westeros_map.jpg", bounds, { opacity: 0.94 }).addTo(map);
  map.fitBounds(bounds);

  [
    ["THE NORTH", 78, 46], ["IRON ISLANDS", 54, 17], ["THE VALE", 59, 68],
    ["RIVERLANDS", 51, 43], ["WESTERLANDS", 40, 21], ["CROWNLANDS", 41, 61],
    ["THE REACH", 24, 30], ["STORMLANDS", 27, 65], ["DORNE", 12, 54],
  ].forEach(([name, lat, lng]) => {
    L.marker([lat, lng], {
      interactive: false,
      icon: L.divIcon({ className: "", html: `<div class="region-map-label">${name}</div>`, iconSize: [120, 18], iconAnchor: [60, 9] }),
    }).addTo(map);
  });
  markersLayer = L.layerGroup().addTo(map);
}

function renderMapMarkers(state) {
  if (!markersLayer) return;
  markersLayer.clearLayers();
  const throne = state.throne;
  L.marker([38, 59], {
    zIndexOffset: 900,
    icon: L.divIcon({ className: "", html: `<div class="kings-landing-marker">👑</div>`, iconSize: [38, 38], iconAnchor: [19, 19] }),
  }).on("click", () => {
    playSfx("click"); haptic("medium");
    const holder = throne.holder_lord_name
      ? `👑 Lord ${esc(throne.holder_lord_name)} [${esc(throne.holder_house_name)}]`
      : `🛡️ Qirollik Gvardiyasi (${fmt(throne.npc_defense)} kuch)`;
    const isMe = state.user && throne.holder_id === state.user.user_id;
    openSheet(`
      <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">👑 Qirollik Bandargohi (Temir Taxt)</h3>
      <div class="glass-card"><div class="row-item"><span>Hukmdor</span><strong>${holder}</strong></div></div>
      ${isMe ? `<p style="color:#f5d76e;font-size:12px;text-align:center;">Temir Taxt hozir sizning qo'lingizda!</p>`
        : `<button class="btn gold-btn full" onclick="attackThrone()">⚔️ Temir Taxtga Yurish (25⚡)</button>`}
    `);
  }).addTo(markersLayer);

  (state.castles || []).forEach((c) => {
    const ally = (c.alliance_name || "").toLowerCase();
    const cls = c.is_king ? "king" : (ally.includes("qora") || ally.includes("black") ? "blacks" : (ally.includes("yashil") || ally.includes("green") ? "greens" : "neutral"));
    L.marker([c.y, c.x], {
      icon: L.divIcon({ className: "", html: `<div class="map-castle-marker ${cls}">${c.is_king ? "👑" : "🏰"}</div>`, iconSize: [22, 22], iconAnchor: [11, 11] }),
    }).on("click", () => {
      playSfx("click");
      const isMe = state.user && c.user_id === state.user.user_id;
      openSheet(`
        <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">🏰 ${esc(c.castle_name)}</h3>
        <div class="glass-card stack">
          <div class="row-item"><span>Lord</span><strong>${esc(c.lord_name)} ${c.is_king ? "👑" : ""}</strong></div>
          <div class="row-item"><span>Xonadon</span><strong>${esc(c.house_name)} (${esc(c.region)})</strong></div>
          <div class="row-item"><span>Ittifoq</span><strong>${esc(c.alliance_name)}</strong></div>
          <div class="row-item"><span>Jami Kuch</span><strong>🔥 ${fmt(c.total_power)} (🐉 ${c.dragons_count})</strong></div>
        </div>
        ${!isMe && USER_ID > 0 ? `<div class="btn-grid">
          <button class="btn green-btn" onclick="doEspionage(${c.user_id}, 'spy')">👁️ Josus Yuborish</button>
          <button class="btn red-btn" onclick="openKillOptions(${c.user_id}, '${esc(c.lord_name)}')">🔪 Suiqasd</button>
        </div>` : ""}
      `);
    }).addTo(markersLayer);
  });
}

// ============================================================
// 2.5D LIVE CASTLE COURTYARD
// ============================================================
const BUILDINGS_META = [
  { key: "keep", field: "keep_level", name: "Asosiy Qal'a", icon: "🏰", x: 50, y: 34, bonus: "Boshqa binolar limiti" },
  { key: "mine", field: "mine_level", name: "Oltin Koni", icon: "⛏️", x: 22, y: 50, bonus: "+150 oltin/soat" },
  { key: "barracks", field: "barracks_level", name: "Kazarma", icon: "⚔️", x: 78, y: 50, bonus: "+300 qo'shin limiti" },
  { key: "assassin", field: "assassin_level", name: "Assasinlar", icon: "🗡️", x: 25, y: 76, bonus: "+4% suiqasd bonusi" },
  { key: "dragon_pit", field: "dragon_pit_level", name: "Ajdarho Ini", icon: "🐉", x: 50, y: 74, bonus: "+5% ajdarho kuchi" },
  { key: "tower", field: "tower_level", name: "Mudofaa", icon: "🗼", x: 76, y: 76, bonus: "+250 himoya kuchi" },
];

function getTierClass(lvl) {
  if (lvl >= 8) return "tier-high";
  if (lvl >= 4) return "tier-mid";
  return "";
}

function renderCastleTab(state) {
  const el = document.getElementById("castle-panel");
  if (!state.user || !state.castle) {
    el.innerHTML = `<div class="glass-card"><p style="font-size:12px;text-align:center;">Avval botda /start bosib ro'yxatdan o'ting.</p></div>`;
    return;
  }
  const c = state.castle;
  const u = state.user;
  const activeMap = {};
  (c.active_upgrades || []).forEach((a) => { activeMap[a.building_type] = a; });

  const villageNodes = BUILDINGS_META.map((b) => {
    const lvl = Number(c[b.field] || 0);
    const up = activeMap[b.key];
    const sel = selectedBuilding === b.key ? "selected" : "";
    const coinBubble = (b.key === "mine" && c.pending_gold >= 10)
      ? `<div class="coin-bubble" onclick="event.stopPropagation();collectGold()">💰 +${fmt(c.pending_gold)}</div>`
      : "";
    const scaffold = up ? `<div class="bldg-scaffold">🔨</div><div class="bldg-timer" data-finish="${esc(up.finish_at)}">${fmtTime(up.remaining_seconds)}</div>` : "";
    return `
      <div class="bldg-node ${sel}" style="left:${b.x}%;top:${b.y}%;" onclick="selectBuilding('${b.key}')">
        ${coinBubble}
        <div class="bldg-base ${getTierClass(lvl)}">${b.icon}${scaffold}</div>
        <div class="bldg-label">${b.name} Lvl ${lvl}</div>
      </div>
    `;
  }).join("");

  const questsHtml = (state.daily_quests || []).map((q) => `
    <div class="row-item">
      <div><strong>${esc(q.title)}</strong><small>${esc(q.desc)} (${q.progress}/${q.target}) → +${q.reward_gold}🪙${q.reward_energy ? " +" + q.reward_energy + "⚡" : ""}</small></div>
      ${q.claimed
        ? `<span style="font-size:11px;color:#68d391;">✅</span>`
        : (q.completed
          ? `<button class="btn gold-btn" onclick="claimQuest('${q.quest_code}')">🎁 Olish</button>`
          : `<span style="font-size:10px;color:#9da4b8;">${q.progress}/${q.target}</span>`)}
    </div>
  `).join("");

  const ch = state.chests || { free_ready: false, free_remaining_seconds: 0, royal_cost: 1500 };
  const freeLabel = ch.free_ready ? "Ochish (Bepul)" : fmtTime(ch.free_remaining_seconds);

  el.innerHTML = `
    <div class="castle-village ${c.keep_level >= 8 ? "tier-high" : ""}">
      <div class="village-wall"></div>
      <div class="patrol-guard">💂</div>
      ${c.dragon_pit_level >= 1 || c.keep_level >= 8 ? `<div class="dragon-shadow">🐉</div>` : ""}
      ${villageNodes}
    </div>

    <div class="glass-card">
      <h3>📦 Resurs Sandiqlari</h3>
      <div class="chest-grid">
        <div class="chest-card">
          <span class="chest-icon" id="chest-free-icon">📦</span>
          <div style="font-size:11px;font-weight:700;margin-bottom:5px;">Yog'och Sandiq</div>
          <button class="btn ${ch.free_ready ? "green-btn" : ""} full" onclick="openChest('free')">${freeLabel}</button>
        </div>
        <div class="chest-card">
          <span class="chest-icon" id="chest-royal-icon">👑</span>
          <div style="font-size:11px;font-weight:700;margin-bottom:5px;">Qirollik Sandig'i</div>
          <button class="btn gold-btn full" onclick="openChest('royal')">${fmt(ch.royal_cost)}🪙</button>
        </div>
      </div>
    </div>

    <div class="glass-card">
      <h3>📜 Kunlik Topshiriqlar</h3>
      <div class="stack">${questsHtml}</div>
    </div>
  `;
}

function selectBuilding(bkey) {
  playSfx("click"); haptic("light");
  selectedBuilding = bkey;
  const c = appState.castle;
  const u = appState.user;
  const meta = BUILDINGS_META.find((b) => b.key === bkey);
  if (!meta) return;

  const lvl = Number(c[meta.field] || 0);
  const cost = c.upgrade_costs[bkey];
  const dur = c.upgrade_times[bkey];
  const up = (c.active_upgrades || []).find((a) => a.building_type === bkey);
  const canAfford = u.gold >= cost;

  let extraHtml = "";
  if (bkey === "barracks") {
    extraHtml = `
      <div class="glass-card" style="margin-top:10px;">
        <h3>⚔️ Qo'shin Yollash (${fmt(u.army_power)} / ${fmt(c.army_limit)})</h3>
        <div class="btn-grid">
          <button class="btn green-btn" onclick="trainTroops('infantry', 100)">🛡️ +100 Piyoda (100🪙)</button>
          <button class="btn green-btn" onclick="trainTroops('archer', 100)">🏹 +100 Kamonchi (200🪙)</button>
        </div>
        <div class="manual-box">
          <select id="manual-troop-type">
            <option value="infantry">🛡️ Piyoda (1🪙)</option>
            <option value="archer">🏹 Kamonchi (2🪙)</option>
            <option value="cavalry">🐎 Otliq (5🪙)</option>
          </select>
          <input type="number" id="manual-troop-count" placeholder="Soni" min="1" value="50" />
          <button class="btn gold-btn" onclick="trainTroopsManual()">Yollash</button>
        </div>
      </div>
    `;
  } else if (bkey === "assassin") {
    extraHtml = `
      <div class="glass-card" style="margin-top:10px;">
        <h3>🗡️ Assasinlar Gildiyasi</h3>
        <p style="font-size:11px;color:#9da4b8;margin-bottom:6px;">Josuslar: ${u.spies_count || 0} | Qotillar: ${u.assassins_count || 0} | Qarshi Razvedka: Lvl ${u.counter_intel_level || 1}</p>
        <div class="btn-grid">
          <button class="btn" onclick="doUpgrade('spy')">🕵️ +1 Josus (200🪙)</button>
          <button class="btn red-btn" onclick="doUpgrade('assassin')">🔪 +1 Qotil (500🪙)</button>
        </div>
        <button class="btn gold-btn full" style="margin-top:6px;" onclick="doUpgrade('counter_intel')">🛡️ Qarshi Razvedka (${fmt(c.counter_intel_cost)}🪙)</button>
      </div>
    `;
  }

  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:4px;">${meta.icon} ${meta.name} (Lvl ${lvl})</h3>
    <p style="font-size:11px;color:#9da4b8;margin-bottom:10px;">Bonus: ${meta.bonus}</p>
    ${up
      ? `<button class="btn gold-btn full" onclick="finishInstant('${bkey}')">⚡ Tezlatish (${fmt(up.instant_cost)}🪙) • ${fmtTime(up.remaining_seconds)}</button>`
      : (lvl >= 10
        ? `<p style="color:#68d391;text-align:center;">✅ Maksimal daraja (Lvl 10)</p>`
        : `<button class="btn ${canAfford ? "gold-btn" : "red-btn"} full" onclick="buildStart('${bkey}')">⬆️ Kuchaytirish Lvl ${lvl}→${lvl + 1} (${fmt(cost)}🪙 • ${fmtTime(dur)})</button>`)}
    ${extraHtml}
  `);
}

async function buildStart(bkey) {
  const data = await postApi("/api/build_start", { user_id: USER_ID, building_type: bkey });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "hammer" : "hit"); haptic(data.ok ? "medium" : "error");
  showToast(esc(data.message), !data.ok);
  if (data.ok) closeSheet();
}

async function finishInstant(bkey) {
  const data = await postApi("/api/build_finish_instant", { user_id: USER_ID, building_type: bkey });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit"); haptic(data.ok ? "success" : "error");
  showToast(esc(data.message), !data.ok);
  if (data.ok) closeSheet();
}

async function collectGold() {
  const data = await postApi("/api/collect", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  if (data.ok) { playSfx("coin"); haptic("medium"); spawnCoins(10); showToast(esc(data.message)); }
  else showToast(esc(data.message), true);
}

async function trainTroops(type, count) {
  const data = await postApi("/api/train_troops", { user_id: USER_ID, troop_type: type, count });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "coin" : "hit"); haptic(data.ok ? "success" : "error");
  showToast(data.message, !data.ok);
  if (data.ok) selectBuilding("barracks");
}

function trainTroopsManual() {
  const type = document.getElementById("manual-troop-type").value;
  const count = Number(document.getElementById("manual-troop-count").value || 0);
  if (count <= 0) return showToast("Musbat son kiriting!", true);
  trainTroops(type, count);
}

async function claimQuest(code) {
  const data = await postApi("/api/claim_quest", { user_id: USER_ID, quest_code: code });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit"); haptic(data.ok ? "success" : "error");
  showToast(esc(data.message), !data.ok);
}

async function openChest(chestType) {
  const icon = document.getElementById(chestType === "free" ? "chest-free-icon" : "chest-royal-icon");
  if (icon) { icon.classList.add("chest-shake"); setTimeout(() => icon.classList.remove("chest-shake"), 500); }
  const data = await postApi("/api/open_chest", { user_id: USER_ID, chest_type: chestType });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "chest" : "hit"); haptic(data.ok ? "success" : "error");
  showToast(esc(data.message), !data.ok);
  if (data.ok && chestType === "free") spawnCoins(6);
}

async function doUpgrade(action, key = "") {
  const data = await postApi("/api/upgrade", { user_id: USER_ID, action, key: String(key) });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "coin" : "hit"); haptic(data.ok ? "success" : "error");
  showToast(esc(data.message), !data.ok);
}

// ============================================================
// ESPIONAGE
// ============================================================
function openKillOptions(targetId, lordName) {
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#e53e3e;margin-bottom:8px;">🔪 Suiqasd: Lord ${lordName}</h3>
    <div class="stack">
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'steal_gold')">💰 Xazinani o'g'irlash (15–25%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'kill_commander')">⚔️ Sarkardani yo'q qilish (-15%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'wound_dragon')">🐉 Ajdarho boqchisiga suiqasd</button>
    </div>
  `);
}

async function doEspionage(targetId, action) {
  const data = await postApi("/api/espionage", { user_id: USER_ID, target_id: targetId, action });
  if (data.state) applyState(data.state);
  if (!data.ok) { playSfx("hit"); showToast(esc(data.reason || "Xatolik"), true); return; }
  if (action === "spy" && data.success) {
    playSfx("coin");
    const t = data.target;
    openSheet(`
      <h3 style="color:#38a169;margin-bottom:8px;">👁️ Razvedka Hisoboti (${data.chance}%)</h3>
      <div class="glass-card stack">
        <div class="row-item"><span>Lord</span><strong>${esc(t.lord_name)} [${esc(t.house_name)}]</strong></div>
        <div class="row-item"><span>Oltin</span><strong>${fmt(t.gold)} 🪙</strong></div>
        <div class="row-item"><span>Qo'shin</span><strong>${fmt(t.army_power)} ⚔️</strong></div>
        <div class="row-item"><span>Ajdarholar</span><strong>${t.dragons_count} (+${fmt(t.dragon_power)})</strong></div>
      </div>
    `);
  } else {
    playSfx(data.success ? "fanfare" : "hit");
    showToast(data.success ? `🩸 Suiqasd muvaffaqiyatli! ${data.outcome_text}` : "❌ Muvaffaqiyatsiz yakunlandi!", !data.success);
    closeSheet();
  }
}

// ============================================================
// DRAGONS & PREMIUM PAYMENT
// ============================================================
async function buyGoldDragon(code) {
  const data = await postApi("/api/buy_dragon", { user_id: USER_ID, dragon_code: code });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit");
  showToast(esc(data.message), !data.ok);
}

function openPremiumModal(d) {
  const card = (appState && appState.payment_card) || { number: "8600...", holder: "ADMIN" };
  const botLink = appState && appState.bot_username ? `https://t.me/${appState.bot_username}` : "";
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:6px;">${d.emoji} ${esc(d.name)}</h3>
    <p style="font-size:12px;color:#9da4b8;margin-bottom:10px;">${esc(d.desc)}</p>
    <div class="glass-card stack">
      <div class="row-item"><span>Kuch</span><strong>+${fmt(d.power)} ⚔️</strong></div>
      <div class="row-item"><span>Summa</span><strong>${fmt(d.price_uzs)} so'm</strong></div>
      <div class="row-item">
        <span>Karta: <b>${esc(card.number)}</b><small>${esc(card.holder)}</small></span>
        <button class="btn gold-btn" onclick="copyCard('${esc(card.number)}')">📋 Nusxa</button>
      </div>
    </div>
    ${botLink ? `<a class="btn gold-btn full" style="display:block;text-align:center;text-decoration:none;" href="${botLink}">📸 Chekni botga yuborish</a>` : ""}
  `);
}
function copyCard(num) { navigator.clipboard?.writeText(num); playSfx("coin"); showToast("📋 Karta raqami nusxalandi!"); }

function renderDragonsTab(state) {
  const mine = document.getElementById("my-dragons-list");
  const list = state.my_dragons || [];
  mine.innerHTML = !list.length
    ? `<div class="glass-card"><p style="font-size:12px;color:#9da4b8;text-align:center;">Hozircha ajdarholaringiz yo'q.</p></div>`
    : list.map((d) => {
        const upCost = Math.floor(1000 * Math.pow(1.6, Math.max(0, d.level - 1)));
        return `<div class="row-item glass-card" style="margin:0;">
          <div><strong>${esc(d.dragon_name)} (${d.tier === "premium" ? "💎" : "🪙"})</strong><small>Lvl ${d.level} • Kuch: +${fmt(d.power)}</small></div>
          <button class="btn gold-btn" onclick="doUpgrade('dragon_lvlup','${d.id}')">⬆️ ${fmt(upCost)}🪙</button>
        </div>`;
      }).join("");

  const grid = document.getElementById("dragons-grid");
  grid.innerHTML = "";
  dragonsCatalog.forEach((d) => {
    const isPrem = d.tier === "premium";
    const card = document.createElement("div");
    card.className = "dragon-card";
    card.style.background = d.gradient || "linear-gradient(135deg,#1a202c,#2d3748)";
    card.innerHTML = `
      <div class="dragon-top"><div class="dragon-name">${d.emoji} ${esc(d.name)}</div><div class="dragon-badge">${isPrem ? "💎 PREMIUM" : "🪙 OLTIN"}</div></div>
      <div class="dragon-desc">${esc(d.desc)}</div>
      <div class="dragon-meta"><span>⚔️ +${fmt(d.power)}</span>
      <button class="btn ${isPrem ? "gold-btn" : "green-btn"}" id="bd-${d.code}">${isPrem ? fmt(d.price_uzs) + " so'm" : fmt(d.price_gold) + "🪙"}</button></div>
    `;
    grid.appendChild(card);
    card.querySelector(`#bd-${d.code}`).onclick = () => isPrem ? openPremiumModal(d) : buyGoldDragon(d.code);
  });
}

// ============================================================
// 15-SEC 3-ROUND LIVE BATTLE REPLAY ARENA
// ============================================================
function clearBattleTimers() { battleTimers.forEach(clearTimeout); battleTimers = []; }

function playBattleReplay(data) {
  clearBattleTimers();
  closeSheet();
  const r = data.replay;
  const ov = document.getElementById("battle-overlay");
  const title = document.getElementById("battle-round-title");
  const attHp = document.getElementById("bat-att-hp");
  const defHp = document.getElementById("bat-def-hp");
  const fx = document.getElementById("battle-fx");
  const log = document.getElementById("battle-log");
  const resBox = document.getElementById("battle-result");

  document.getElementById("bat-att-name").textContent = r.attacker_name;
  document.getElementById("bat-def-name").textContent = r.defender_name;
  document.getElementById("bat-att-sprite").textContent = r.attacker_has_dragon ? "🐉⚔️" : "🛡️🐎";
  document.getElementById("bat-def-sprite").textContent = r.defender_has_dragon ? "🐉🏰" : "🏰🛡️";
  attHp.style.width = "100%"; defHp.style.width = "100%";
  fx.innerHTML = ""; log.innerHTML = ""; resBox.classList.add("hidden");
  ov.classList.remove("hidden");

  const finishBattle = () => {
    clearBattleTimers();
    attHp.style.width = `${r.att_end_hp}%`;
    defHp.style.width = `${r.def_end_hp}%`;
    title.textContent = r.won ? "👑 G'ALABA!" : "💀 MAG'LUBIYAT";
    playSfx(r.won ? "fanfare" : "hit");
    haptic(r.won ? "success" : "error");
    resBox.innerHTML = `
      <h3 style="font-family:Cinzel,serif;color:${r.won ? "#f5d76e" : "#fc8181"};margin-bottom:6px;">
        ${r.won ? "👑 G'ALABA! TEMIR TAXT SIZNIKI!" : "💀 MAG'LUBIYAT"}
      </h3>
      <p style="font-size:12px;margin-bottom:10px;">
        Zarba: <b>${fmt(data.attacker_eff)}</b> vs Mudofaa: <b>${fmt(data.defender_eff)}</b><br/>
        Yo'qotish: -${fmt(data.attacker_loss)} | ${r.won ? `Mukofot: <b>+${data.influence_gain}⭐</b>` : `Dushman talofati: -${fmt(data.defender_loss)}`}
      </p>
      <button class="btn gold-btn full" onclick="document.getElementById('battle-overlay').classList.add('hidden')">Yopish</button>
    `;
    resBox.classList.remove("hidden");
  };

  document.getElementById("btn-skip-battle").onclick = finishBattle;

  // Round 1: Arrows (0-4s)
  title.textContent = r.rounds[0].title;
  log.innerHTML += `<p><b>1-raund:</b> ${esc(r.rounds[0].log)}</p>`;
  playSfx("hit");
  for (let i = 0; i < 4; i++) {
    battleTimers.push(setTimeout(() => {
      const p = document.createElement("div");
      p.className = "fx-proj"; p.textContent = "🏹"; fx.appendChild(p);
      setTimeout(() => p.remove(), 1100);
    }, i * 500));
  }
  battleTimers.push(setTimeout(() => { attHp.style.width = "82%"; defHp.style.width = "76%"; }, 1500));

  // Round 2: Clash + Shake (4-9s)
  battleTimers.push(setTimeout(() => {
    title.textContent = r.rounds[1].title;
    log.innerHTML += `<p><b>2-raund:</b> ${esc(r.rounds[1].log)}</p>`;
    playSfx("hit"); haptic("medium");
    document.getElementById("battle-arena").classList.add("shake");
    setTimeout(() => document.getElementById("battle-arena").classList.remove("shake"), 500);
    attHp.style.width = r.won ? "68%" : "36%";
    defHp.style.width = r.won ? "34%" : "64%";
  }, 4200));

  // Round 3: Dragon Fire (9-13s)
  battleTimers.push(setTimeout(() => {
    title.textContent = r.rounds[2].title;
    log.innerHTML += `<p><b>3-raund:</b> ${esc(r.rounds[2].log)}</p>`;
    playSfx("hammer"); haptic("heavy");
    const fire = document.createElement("div");
    fire.className = "fx-fire"; fx.appendChild(fire);
    setTimeout(() => fire.remove(), 1500);
    attHp.style.width = `${r.att_end_hp}%`;
    defHp.style.width = `${r.def_end_hp}%`;
  }, 9000));

  // Finish (13.2s)
  battleTimers.push(setTimeout(finishBattle, 13200));
}

async function attackThrone() {
  if (!USER_ID) return showToast("Avval botda /start bosing!", true);
  haptic("heavy");
  const data = await postApi("/api/attack_throne", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  if (!data.ok) { playSfx("hit"); showToast(esc(data.reason || "Yurish amalga oshmadi."), true); return; }
  playBattleReplay(data);
}

// ============================================================
// THRONE & ALLIANCES
// ============================================================
async function allianceAction(action, allianceId = null, name = "") {
  const data = await postApi("/api/alliance", { user_id: USER_ID, action, alliance_id: allianceId, name });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit");
  showToast(esc(data.message), !data.ok);
}

function renderThroneTab(state) {
  const hero = document.getElementById("throne-hero");
  const podium = document.getElementById("podium-row");
  const rankList = document.getElementById("ranking-list");
  const allyList = document.getElementById("alliances-list");

  const first = state.ranking.first;
  const isMe = state.user && state.throne.holder_id === state.user.user_id;
  hero.innerHTML = `
    <div class="tag">👑 1-O'RIN: QIROLLIK BANDARGOHI HUKMDORI</div>
    <h3>${first ? "Lord " + esc(first.lord_name) : "Bo'sh (NPC Gvardiya)"}</h3>
    <div style="font-size:12px;color:#d4af37;margin-bottom:8px;">
      ${first ? `${esc(first.house_name)} • ⭐ ${fmt(first.influence)} | 🔥 ${fmt(first.total_power)}` : `Mudofaa: ${fmt(state.throne.npc_defense)}`}
    </div>
    ${isMe ? `<div style="font-size:11px;color:#f5d76e;">Temir Taxt sizning qo'lingizda!</div>`
      : `<button class="btn gold-btn full" onclick="attackThrone()">⚔️ Taxtga Yurish (25⚡)</button>`}
  `;

  const s = state.ranking.second, t = state.ranking.third;
  podium.innerHTML = `
    <div class="podium-card"><strong>🥈 2-o'rin</strong><div>${s ? "Lord " + esc(s.lord_name) : "—"}</div><small style="color:#d4af37">${s ? "⭐ " + fmt(s.influence) : ""}</small></div>
    <div class="podium-card"><strong>🥉 3-o'rin</strong><div>${t ? "Lord " + esc(t.lord_name) : "—"}</div><small style="color:#d4af37">${t ? "⭐ " + fmt(t.influence) : ""}</small></div>
  `;
  rankList.innerHTML = (state.ranking.top_list || []).map((p, i) => `
    <div class="rank-row">
      <div><strong>${i + 1}.</strong> ${p.is_king ? "👑 " : ""}Lord ${esc(p.lord_name)} <span style="color:#9da4b8;font-size:10px;">(${esc(p.house_name)})</span></div>
      <div style="color:#d4af37;font-weight:700;">⭐ ${fmt(p.influence)}</div>
    </div>
  `).join("") || `<p style="font-size:12px;color:#9da4b8;">Hozircha lordlar yo'q.</p>`;

  const myAllyId = state.user ? state.user.alliance_id : null;
  allyList.innerHTML = (state.alliances || []).map((a) => `
    <div class="row-item">
      <div><strong>${esc(a.name)}</strong><small>${a.member_count} a'zo • 🔥 ${fmt(a.total_power)} kuch</small></div>
      ${myAllyId === a.id
        ? `<button class="btn red-btn" onclick="allianceAction('leave')">Chiqish</button>`
        : `<button class="btn gold-btn" onclick="allianceAction('join', ${a.id})">Qo'shilish</button>`}
    </div>
  `).join("");
}

function applyState(state) {
  appState = state;
  document.getElementById("season-num").textContent = state.throne.season_number || 1;
  if (state.user && state.castle) {
    document.getElementById("stat-gold").textContent = `${fmt(state.user.gold)}🪙`;
    document.getElementById("stat-energy").textContent = `${state.user.energy}⚡`;
    const active = (state.castle.active_upgrades || []).length;
    document.getElementById("btn-builders").textContent = `🔨 ${active}/${state.castle.builders_count || 1}`;
  }
  renderMapMarkers(state);
  renderCastleTab(state);
  renderDragonsTab(state);
  renderThroneTab(state);
}

// Live 1-second timer tick for active upgrades
setInterval(() => {
  const timers = document.querySelectorAll(".bldg-timer[data-finish]");
  if (!timers.length) return;
  let shouldRefresh = false;
  timers.forEach((el) => {
    const finishMs = Date.parse(el.dataset.finish);
    const rem = Math.max(0, Math.floor((finishMs - Date.now()) / 1000));
    el.textContent = fmtTime(rem);
    if (rem <= 0) shouldRefresh = true;
  });
  if (shouldRefresh) refreshState();
}, 1000);

async function refreshState() {
  try {
    const res = await fetch(`/api/state?user_id=${USER_ID}`);
    applyState(await res.json());
  } catch (_) {}
}

document.getElementById("btn-create-ally").onclick = () => {
  const inp = document.getElementById("new-ally-name");
  const name = inp.value.trim();
  if (!name) return showToast("Ittifoq nomini kiriting!", true);
  allianceAction("create", null, name);
  inp.value = "";
};

async function init() {
  setupTabs();
  initLeafletMap();
  try {
    const [stateRes, dragonsRes] = await Promise.all([
      fetch(`/api/state?user_id=${USER_ID}`),
      fetch(`/api/dragons`),
    ]);
    dragonsCatalog = (await dragonsRes.json()).dragons || [];
    applyState(await stateRes.json());
  } catch (err) {
    console.error(err);
    showToast("Server bilan aloqa xatosi!", true);
  }
}
init();
