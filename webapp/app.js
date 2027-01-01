const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg) {
  tg.ready();
  tg.expand();
  if (typeof tg.disableVerticalSwipes === "function") tg.disableVerticalSwipes();
}

function getInitData() {
  return (tg && tg.initData) ? tg.initData : "";
}
function getUserId() {
  const q = Number(new URLSearchParams(window.location.search).get("user_id") || 0);
  if (q > 0) return q;
  if (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) return Number(tg.initDataUnsafe.user.id || 0);
  return 0;
}
const USER_ID = getUserId();

function apiHeaders(isJson = false) {
  const h = { "X-Telegram-Init-Data": getInitData() };
  if (isJson) h["Content-Type"] = "application/json";
  return h;
}
async function getApi(url) {
  const res = await fetch(url, { headers: apiHeaders(false) });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
async function postApi(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: apiHeaders(true),
    body: JSON.stringify(body),
  });
  return res.json();
}

let appState = null;
let dragonsCatalog = [];
let map = null;
let markersLayer = null;
let selectedBuilding = null;
let soundEnabled = true;
let audioCtx = null;
let battleTimers = [];

// Castle Camera State (Pan + Zoom + 2.5D/3D)
let camMode = "2.5d";
let camScale = 0.88;
let camX = 0;
let camY = 0;
let dragStart = null;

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
// WEB AUDIO API
// ============================================================
function playSfx(kind) {
  if (!soundEnabled) return;
  try {
    if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
    if (audioCtx.state === "suspended") audioCtx.resume();
    const now = audioCtx.currentTime;
    const osc = audioCtx.createOscillator(), gain = audioCtx.createGain();
    osc.connect(gain); gain.connect(audioCtx.destination);
    if (kind === "click") {
      osc.type = "triangle"; osc.frequency.setValueAtTime(175, now); osc.frequency.exponentialRampToValueAtTime(70, now + 0.09);
      gain.gain.setValueAtTime(0.16, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.1);
      osc.start(now); osc.stop(now + 0.1);
    } else if (kind === "coin") {
      osc.type = "sine"; osc.frequency.setValueAtTime(900, now); osc.frequency.setValueAtTime(1350, now + 0.07);
      gain.gain.setValueAtTime(0.15, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.25);
      osc.start(now); osc.stop(now + 0.25);
    } else if (kind === "hammer") {
      osc.type = "square"; osc.frequency.setValueAtTime(240, now); osc.frequency.exponentialRampToValueAtTime(85, now + 0.12);
      gain.gain.setValueAtTime(0.14, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.14);
      osc.start(now); osc.stop(now + 0.14);
    } else if (kind === "fanfare" || kind === "chest") {
      osc.type = "triangle";
      [523,659,784,1046].forEach((f, i) => osc.frequency.setValueAtTime(f, now + i * 0.1));
      gain.gain.setValueAtTime(0.15, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.55);
      osc.start(now); osc.stop(now + 0.55);
    } else {
      osc.type = "sawtooth"; osc.frequency.setValueAtTime(135, now); osc.frequency.exponentialRampToValueAtTime(45, now + 0.18);
      gain.gain.setValueAtTime(0.16, now); gain.gain.exponentialRampToValueAtTime(0.001, now + 0.2);
      osc.start(now); osc.stop(now + 0.2);
    }
  } catch (_) {}
}

document.getElementById("btn-sound").onclick = (e) => {
  soundEnabled = !soundEnabled;
  e.target.textContent = soundEnabled ? "ON" : "OFF";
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

function spawnCoins(count = 8) {
  const c = document.getElementById("coin-fx");
  for (let i = 0; i < count; i++) {
    const d = document.createElement("div");
    d.className = "flying-coin"; d.textContent = "✦";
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

// ============================================================
// DETAILED ISOMETRIC SVG BUILDINGS (NO EMOJIS)
// ============================================================
function getBuildingSvg(key, lvl = 1) {
  const stone = lvl >= 8 ? "#1c1824" : (lvl >= 4 ? "#363b48" : "#4b4238");
  const trim = lvl >= 8 ? "#f5d76e" : "#d4af37";
  const glow = lvl >= 8 ? "#ff6b00" : "#ff922b";

  if (key === "keep") {
    return `<svg viewBox="0 0 100 84">
      <polygon points="50,6 84,26 84,66 50,82 16,66 16,26" fill="${stone}" stroke="${trim}" stroke-width="2"/>
      <polygon points="50,6 84,26 50,42 16,26" fill="#2d2633" stroke="${trim}" stroke-width="1.5"/>
      <rect x="40" y="14" width="20" height="34" fill="#25212c" stroke="${trim}" stroke-width="1.5"/>
      <polygon points="50,2 62,15 38,15" fill="#8b1e1e" stroke="${trim}" stroke-width="1.2"/>
      <rect x="22" y="34" width="12" height="28" fill="${stone}" stroke="${trim}" stroke-width="1"/>
      <rect x="66" y="34" width="12" height="28" fill="${stone}" stroke="${trim}" stroke-width="1"/>
      <path d="M44 80V62a6 6 0 0 1 12 0v18z" fill="#0d0e14" stroke="${trim}" stroke-width="1.2"/>
      <line x1="50" y1="2" x2="50" y2="11" stroke="${trim}" stroke-width="1.5"/>
    </svg>`;
  }
  if (key === "mine") {
    return `<svg viewBox="0 0 100 84">
      <polygon points="10,66 36,24 68,20 92,66 50,80" fill="#262223" stroke="${trim}" stroke-width="1.6"/>
      <path d="M36 70V46a14 14 0 0 1 28 0v24z" fill="#0c0a0d" stroke="${trim}" stroke-width="1.5"/>
      <line x1="34" y1="74" x2="66" y2="74" stroke="#9c6b30" stroke-width="3"/>
      <polygon points="44,58 58,58 62,70 40,70" fill="#4a3728" stroke="${trim}" stroke-width="1.2"/>
      <circle cx="48" cy="57" r="3" fill="${trim}"/><circle cx="53" cy="56" r="3.5" fill="#f5d76e"/><circle cx="57" cy="58" r="2.5" fill="${trim}"/>
    </svg>`;
  }
  if (key === "barracks") {
    return `<svg viewBox="0 0 100 84">
      <polygon points="50,12 90,34 90,68 50,82 10,68 10,34" fill="#2f2222" stroke="${trim}" stroke-width="1.6"/>
      <polygon points="50,12 90,34 50,50 10,34" fill="#742a2a" stroke="${trim}" stroke-width="1.5"/>
      <polygon points="50,18 68,42 32,42" fill="#9b2c2c" stroke="${trim}" stroke-width="1.2"/>
      <line x1="50" y1="12" x2="50" y2="4" stroke="${trim}" stroke-width="2"/>
      <polygon points="50,4 66,8 50,12" fill="#d4af37"/>
      <path d="M41 78V58a9 9 0 0 1 18 0v20z" fill="#141010" stroke="${trim}" stroke-width="1.2"/>
    </svg>`;
  }
  if (key === "assassin") {
    return `<svg viewBox="0 0 100 84">
      <polygon points="50,10 82,30 82,68 50,82 18,68 18,30" fill="#11131a" stroke="#6b7280" stroke-width="1.6"/>
      <polygon points="50,6 76,34 24,34" fill="#181b26" stroke="${trim}" stroke-width="1.3"/>
      <circle cx="32" cy="52" r="4" fill="#38bdf8" opacity="0.85"/>
      <circle cx="68" cy="52" r="4" fill="#38bdf8" opacity="0.85"/>
      <path d="M44 80V54l6-8 6 8v26z" fill="#07080d" stroke="#38bdf8" stroke-width="1.2"/>
    </svg>`;
  }
  if (key === "dragon_pit") {
    return `<svg viewBox="0 0 100 84">
      <ellipse cx="50" cy="60" rx="38" ry="18" fill="#1d1818" stroke="${trim}" stroke-width="1.8"/>
      <path d="M16 58 C16 14, 84 14, 84 58" fill="${stone}" stroke="${trim}" stroke-width="2"/>
      <ellipse cx="50" cy="40" rx="18" ry="10" fill="${glow}" opacity="0.75"/>
      <path d="M36 58 C36 42, 64 42, 64 58" fill="#ff4500" opacity="0.85"/>
      <path d="M24 34 L50 18 L76 34" fill="none" stroke="${trim}" stroke-width="1.2"/>
    </svg>`;
  }
  // Scorpion Tower
  return `<svg viewBox="0 0 100 84">
    <polygon points="50,14 70,26 70,74 50,82 30,74 30,26" fill="${stone}" stroke="${trim}" stroke-width="1.8"/>
    <rect x="24" y="18" width="52" height="10" rx="2" fill="#2b2626" stroke="${trim}" stroke-width="1.4"/>
    <line x1="22" y1="12" x2="78" y2="12" stroke="${trim}" stroke-width="3"/>
    <line x1="50" y1="4" x2="50" y2="20" stroke="#e53e3e" stroke-width="2.5"/>
    <rect x="44" y="42" width="12" height="18" rx="6" fill="#0d0e14" stroke="${trim}" stroke-width="1"/>
  </svg>`;
}

// ============================================================
// DRAGON FALLBACK SVG PORTRAIT
// ============================================================
function getDragonFallbackSvg(d) {
  const colors = {
    arrax: ["#2d3748", "#90cdf4", "#e2e8f0"],
    moondancer: ["#1a365d", "#4fd1c5", "#e6fffa"],
    vermax: ["#22543d", "#68d391", "#f0fff4"],
    syrax: ["#744210", "#ecc94b", "#fffff0"],
    caraxes: ["#4a0404", "#e53e3e", "#fed7d7"],
    vermithor: ["#3c2208", "#d69e2e", "#fefcbf"],
    cannibal: ["#0a0a0c", "#6b46c1", "#e9d8fd"],
    vhagar: ["#162619", "#d4af37", "#fff5cc"],
  }[d.code] || ["#1a202c", "#d4af37", "#f3efe4"];

  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 150">
    <defs>
      <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0%" stop-color="${colors[0]}"/>
        <stop offset="100%" stop-color="#090a0f"/>
      </linearGradient>
    </defs>
    <rect width="360" height="150" fill="url(#g)"/>
    <circle cx="290" cy="40" r="55" fill="${colors[1]}" opacity="0.18"/>
    <path d="M40 120 Q110 35 190 78 Q245 30 320 62 Q270 84 225 102 Q180 132 105 118 Z" fill="${colors[1]}" opacity="0.88"/>
    <path d="M180 78 Q210 55 245 64 L225 84 Z" fill="${colors[2]}" opacity="0.65"/>
    <circle cx="268" cy="66" r="4" fill="#fff"/>
    <text x="18" y="135" fill="${colors[2]}" font-family="Georgia,serif" font-size="16" font-weight="bold" opacity="0.9">${esc(d.name)}</text>
  </svg>`;
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

// ============================================================
// TABS & BUILDER
// ============================================================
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

document.getElementById("btn-builders").onclick = () => {
  if (!appState || !appState.castle) return;
  playSfx("click");
  const c = appState.castle;
  const active = (c.active_upgrades || []).length, total = c.builders_count || 1;
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">Quruvchilar (${active}/${total})</h3>
    <p style="font-size:12px;color:#9da4b8;margin-bottom:12px;">Bir vaqtda 2 ta bino qurish uchun 2-quruvchini oching.</p>
    ${total >= 2
      ? `<p style="color:#68d391;font-size:13px;text-align:center;">Barcha quruvchilar (2/2) ochilgan.</p>`
      : `<button class="btn gold-btn full" onclick="buyBuilder()">2-quruvchini ochish (${fmt(c.second_builder_cost || 2500)} oltin)</button>`}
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
// LEAFLET MAP WITH 3-LEVEL LOD (0.5x – 4.0x)
// ============================================================
function updateMapLod() {
  if (!map) return;
  const z = map.getZoom();
  const scale = Math.pow(2, z);
  const el = document.getElementById("westeros-map");
  const badge = document.getElementById("map-zoom-badge");

  el.classList.remove("lod-low", "lod-mid", "lod-high", "lod-ultra");
  let label = "Qirollik";
  if (scale >= 6.0) { el.classList.add("lod-ultra"); label = "Ichki Qal'a"; }
  else if (scale >= 2.6) { el.classList.add("lod-high"); label = "Barcha Hududlar"; }
  else if (scale >= 1.5) { el.classList.add("lod-mid"); label = "Asosiy Qasrlar"; }
  else { el.classList.add("lod-low"); label = "15 Qasr"; }
  badge.textContent = `Zoom: ${scale.toFixed(1)}x • ${label}`;
}

function drawKingdomBorders() {
  // Crisp vector polygon borders for each Westeros kingdom (sharp at ANY zoom!)
  const borders = [
    // The North
    { color: "#90cdf4", coords: [[88,30],[88,69],[76,68],[61,66],[56,57],[56,43],[58,31],[70,29]] },
    // Iron Islands
    { color: "#a0aec0", coords: [[53,23],[53,35],[43,35],[43,23]] },
    // Riverlands
    { color: "#68d391", coords: [[56,37],[56,55],[46,57],[37,55],[36,44],[40,38]] },
    // The Vale
    { color: "#e2e8f0", coords: [[58,56],[58,72],[47,73],[44,61],[48,55]] },
    // Westerlands
    { color: "#f6e05e", coords: [[44,29],[44,39],[36,42],[27,39],[27,29]] },
    // Crownlands
    { color: "#fc8181", coords: [[45,56],[45,77],[33,77],[33,57]] },
    // The Reach
    { color: "#48bb78", coords: [[32,29],[32,53],[16,52],[10,37],[13,26]] },
    // Stormlands
    { color: "#63b3ed", coords: [[32,53],[32,74],[17,73],[17,53]] },
    // Dorne
    { color: "#f6ad55", coords: [[16,37],[16,69],[5,66],[5,37]] },
  ];

  borders.forEach((b) => {
    L.polygon(b.coords, {
      color: b.color,
      weight: 1.5,
      opacity: 0.48,
      dashArray: "5, 5",
      fillColor: b.color,
      fillOpacity: 0.04,
      interactive: false,
    }).addTo(map);
  });
}

function initLeafletMap() {
  const bounds = [[0, 0], [100, 100]];
  map = L.map("westeros-map", {
    crs: L.CRS.Simple,
    minZoom: -0.5, // 0.7x
    maxZoom: 4.5,  // ~22x crisp vector ultra-zoom!
    zoomSnap: 0.25,
    zoomDelta: 0.5,
    zoomControl: false,
    attributionControl: false,
    maxBounds: [[-18, -18], [118, 118]],
  });
  L.imageOverlay("/static/westeros_map.jpg", bounds, { opacity: 0.96 }).addTo(map);
  map.fitBounds(bounds);
  map.on("zoomend", updateMapLod);

  drawKingdomBorders();

  document.getElementById("btn-map-zin").onclick = () => map.zoomIn(0.75);
  document.getElementById("btn-map-zout").onclick = () => map.zoomOut(0.75);

  // Clean serif region labels (hidden when zoomed out, shown on zoom)
  [
    ["THE NORTH", 79, 48], ["IRON ISLANDS", 49, 28], ["THE VALE", 53, 62],
    ["RIVERLANDS", 46, 46], ["WESTERLANDS", 36, 33], ["CROWNLANDS", 39, 63],
    ["THE REACH", 22, 41], ["STORMLANDS", 27, 65], ["DORNE", 10, 52],
  ].forEach(([name, lat, lng]) => {
    L.marker([lat, lng], {
      interactive: false,
      icon: L.divIcon({ className: "", html: `<div class="region-map-label">${name}</div>`, iconSize: [120, 18], iconAnchor: [60, 9] }),
    }).addTo(map);
  });

  markersLayer = L.layerGroup().addTo(map);
  updateMapLod();
}

function fmtCompact(n) {
  n = Number(n || 0);
  if (n >= 1000000) return `${(n / 1000000).toFixed(1)}M`;
  if (n >= 1000) return `${(n / 1000).toFixed(1)}K`;
  return String(n);
}

function renderMapMarkers(state) {
  if (!markersLayer) return;
  markersLayer.clearLayers();
  const throne = state.throne;

  // King's Landing Crown (Blackwater Bay on new Westeros map)
  L.marker([38, 61], {
    zIndexOffset: 900,
    icon: L.divIcon({
      className: "",
      html: `<div class="kings-landing-marker">
        <svg viewBox="0 0 24 24" fill="none" stroke-width="2"><path d="M3 18l2-11 5 4 2-6 2 6 5-4 2 11H3z"/></svg>
      </div>`,
      iconSize: [38, 38], iconAnchor: [19, 19],
    }),
  }).on("click", () => {
    playSfx("click"); haptic("medium");
    const holder = throne.holder_lord_name
      ? `Lord ${esc(throne.holder_lord_name)} [${esc(throne.holder_house_name)}]`
      : `Qirollik Gvardiyasi (${fmt(throne.npc_defense)} kuch)`;
    const isMe = state.user && throne.holder_id === state.user.user_id;
    openSheet(`
      <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">Qirollik Bandargohi (Temir Taxt)</h3>
      <div class="glass-card"><div class="row-item"><span>Hukmdor</span><strong>${holder}</strong></div></div>
      ${isMe ? `<p style="color:#f5d76e;font-size:12px;text-align:center;">Temir Taxt hozir sizning qo'lingizda!</p>`
        : `<button class="btn gold-btn full" onclick="attackThrone()">Temir Taxtga Yurish (25 energiya)</button>`}
    `);
  }).addTo(markersLayer);

  // Empty Province Plots — draw tiny irregular territory border polygons around each plot!
  (state.provinces || []).forEach((p, idx) => {
    if (p.is_taken) return;
    const regKey = String(p.region || "").toLowerCase();
    let rCls = "";
    let bColor = "#d4af37";
    if (regKey.includes("north")) { rCls = "north"; bColor = "#90cdf4"; }
    else if (regKey.includes("vale")) { rCls = "vale"; bColor = "#e2e8f0"; }
    else if (regKey.includes("crown")) { rCls = "crown"; bColor = "#fc8181"; }
    else if (regKey.includes("storm")) { rCls = "storm"; bColor = "#63b3ed"; }
    else if (regKey.includes("dorne")) { rCls = "dorne"; bColor = "#f6ad55"; }

    // Organic irregular mini-border polygon around this plot
    const s = p.is_capital ? 2.5 : 1.7;
    const j = (idx % 3) * 0.35;
    L.polygon([
      [p.y + s, p.x - s * 0.7 + j],
      [p.y + s * 0.8 - j, p.x + s],
      [p.y - s * 0.9, p.x + s * 0.8 + j],
      [p.y - s, p.x - s * 0.9],
    ], {
      color: bColor, weight: 0.9, opacity: 0.36, dashArray: "3, 3",
      fillColor: bColor, fillOpacity: 0.03, interactive: false,
    }).addTo(markersLayer);

    L.marker([p.y, p.x], {
      zIndexOffset: p.is_capital ? 200 : 50,
      icon: L.divIcon({
        className: "",
        html: `<div class="empty-plot ${p.is_capital ? "is-capital" : ""} ${rCls}">
          <div class="plot-marker-dot"></div>
          <span class="plot-name-pill">${esc(p.name)}</span>
        </div>`,
        iconSize: [0, 0], iconAnchor: [0, 0],
      }),
    }).on("click", () => {
      playSfx("click");
      const note = p.is_capital && p.house
        ? `Ushbu asosiy qasr <b>${esc(p.house)}</b> uchun ajratilgan. Botda /start orqali tanlashingiz mumkin.`
        : `Bu hudud hozircha bo'sh. Botda /start → <b>O'z sulolamni yaratish</b> → <b>${esc(p.region)}</b> orqali egallash mumkin.`;
      openSheet(`
        <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">${esc(p.name)}</h3>
        <div class="glass-card stack">
          <div class="row-item"><span>Hudud</span><strong>${esc(p.region)}</strong></div>
          <div class="row-item"><span>Toifa</span><strong>${p.is_capital ? "Asosiy Qasr (Unique)" : "Hududiy Yer"}</strong></div>
          <div class="row-item"><span>Holat</span><strong style="color:#68d391;">Bo'sh</strong></div>
        </div>
        <p style="font-size:11.5px;color:#9da4b8;text-align:center;">${note}</p>
      `);
    }).addTo(markersLayer);
  });

  (state.castles || []).forEach((c) => {
    const ally = (c.alliance_name || "").toLowerCase();
    const cls = c.is_king ? "king" : (ally.includes("qora") || ally.includes("black") ? "blacks" : (ally.includes("yashil") || ally.includes("green") ? "greens" : "neutral"));

    L.marker([c.y, c.x], {
      icon: L.divIcon({
        className: "",
        html: `<div class="lod-marker ${cls}">
          <div class="shield-pin">
            <div class="mini-estate">
              <span class="me-part me-keep">🏰</span>
              <span class="me-part me-mine">⛏️</span>
              <span class="me-part me-barr">⚔️</span>
              <span class="me-part me-pit">${c.dragons_count > 0 ? "🐉" : "🗼"}</span>
            </div>
            <svg class="shield-svg" viewBox="0 0 28 32">
              <path class="shield-fill" d="M14 2L3 6v10c0 7 4.7 12.1 11 14 6.3-1.9 11-7 11-14V6L14 2z" stroke="#f5d76e" stroke-width="2"/>
              <path d="M9 21v-8l2.5-2 2.5 2 2.5-2 2.5 2v8H9z" fill="#fff" opacity="0.9"/>
            </svg>
            <div class="shield-power">${fmtCompact(c.total_power)}</div>
            <div class="shield-banner">${esc(c.castle_name)} • ${esc(c.lord_name)}</div>
          </div>
        </div>`,
        iconSize: [0, 0], iconAnchor: [0, 0],
      }),
    }).on("click", () => {
      playSfx("click");
      const isMe = state.user && c.user_id === state.user.user_id;
      openSheet(`
        <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">${esc(c.castle_name)}</h3>
        <div class="glass-card stack">
          <div class="row-item"><span>Lord</span><strong>${esc(c.lord_name)}</strong></div>
          <div class="row-item"><span>Xonadon</span><strong>${esc(c.house_name)} (${esc(c.region)})</strong></div>
          <div class="row-item"><span>Ittifoq</span><strong>${esc(c.alliance_name)}</strong></div>
          <div class="row-item"><span>Jami Kuch</span><strong>${fmt(c.total_power)} (Ajdarho: ${c.dragons_count})</strong></div>
        </div>
        ${!isMe && USER_ID > 0 ? `<div class="btn-grid">
          <button class="btn emerald-btn" onclick="doEspionage(${c.user_id}, 'spy')">Josus Yuborish</button>
          <button class="btn red-btn" onclick="openKillOptions(${c.user_id}, '${esc(c.lord_name)}')">Suiqasd</button>
        </div>` : ""}
      `);
    }).addTo(markersLayer);
  });
}

// ============================================================
// 2.5D / 3D ILLUSTRATED CASTLE VIEWPORT (Taxtlar afsonasi style)
// ============================================================
const BUILDINGS_META = [
  { key: "keep", field: "keep_level", name: "Qal'a", x: 50, y: 24, bonus: "Boshqa binolar limiti" },
  { key: "mine", field: "mine_level", name: "Oltin Koni", x: 24, y: 40, bonus: "+150 oltin/soat" },
  { key: "barracks", field: "barracks_level", name: "Kazarma", x: 72, y: 42, bonus: "+1,000 qo'shin limiti" },
  { key: "assassin", field: "assassin_level", name: "Assasinlar", x: 27, y: 60, bonus: "+4% suiqasd bonusi" },
  { key: "dragon_pit", field: "dragon_pit_level", name: "Ajdarho Ini", x: 50, y: 76, bonus: "+5% ajdarho kuchi" },
  { key: "tower", field: "tower_level", name: "Minora", x: 76, y: 63, bonus: "+250 himoya kuchi" },
];

function applyCastleTransform() {
  const st = document.getElementById("castle-stage");
  if (!st) return;
  st.classList.toggle("cam-3d", camMode === "3d");
}

function bindCastleControls() {
  // Handled cleanly via static aspect-ratio frame & 3D tilt toggle
}

function toggleCameraMode(mode) {
  playSfx("click");
  camMode = mode || (camMode === "2.5d" ? "3d" : "2.5d");
  document.querySelectorAll(".cam-toggle-group button").forEach((b) => {
    b.classList.toggle("active", b.dataset.mode === camMode);
  });
  applyCastleTransform();
}

function zoomCastle() {}

function getRegionTheme(region) {
  const r = String(region || "").toLowerCase();
  if (r.includes("north")) return { img: "/static/assets/castle_north.jpg", fx: "snow", label: "Qish • Qor", cls: "" };
  if (r.includes("vale")) return { img: "/static/assets/castle_vale.jpg", fx: "mist", label: "Tog' • Bulut", cls: "" };
  if (r.includes("crown")) return { img: "/static/assets/castle_crownlands.jpg", fx: "embers", label: "Dragonstone • Olov", cls: "" };
  if (r.includes("iron")) return { img: "/static/assets/castle_crownlands.jpg", fx: "rain", label: "Orollar • Shamol", cls: "region-iron" };
  if (r.includes("storm")) return { img: "/static/assets/castle_bg.jpg", fx: "rain", label: "Bo'ron • Yomg'ir", cls: "region-stormlands" };
  if (r.includes("dorne")) return { img: "/static/assets/castle_bg.jpg", fx: "embers", label: "Sahro • Quyosh", cls: "region-dorne" };
  if (r.includes("reach")) return { img: "/static/assets/castle_bg.jpg", fx: "mist", label: "Bog'lar • Quyosh", cls: "region-reach" };
  if (r.includes("wester")) return { img: "/static/assets/castle_bg.jpg", fx: "mist", label: "Oltin Tepaliklar", cls: "region-westerlands" };
  return { img: "/static/assets/castle_bg.jpg", fx: "mist", label: "Daryo • Tuman", cls: "" };
}

function buildWeatherParticles(fxType) {
  if (fxType === "snow") {
    return Array.from({ length: 24 }, (_, i) =>
      `<i class="snowflake" style="left:${(i * 4.3) % 100}%;animation-duration:${4 + (i % 5) * 1.1}s;animation-delay:-${(i * 0.7) % 5}s;"></i>`
    ).join("");
  }
  if (fxType === "embers") {
    return Array.from({ length: 18 }, (_, i) =>
      `<i class="ember" style="left:${(i * 5.7) % 100}%;animation-duration:${3.5 + (i % 4) * 0.9}s;animation-delay:-${(i * 0.6) % 4}s;"></i>`
    ).join("");
  }
  if (fxType === "rain") {
    return Array.from({ length: 28 }, (_, i) =>
      `<i class="raindrop" style="left:${(i * 3.8) % 105}%;animation-duration:${0.75 + (i % 4) * 0.18}s;animation-delay:-${(i * 0.23) % 2}s;"></i>`
    ).join("");
  }
  return `<div class="mist-band" style="top:14%;"></div><div class="mist-band" style="bottom:12%;animation-delay:-7s;"></div>`;
}

function renderCastleTab(state) {
  const el = document.getElementById("castle-panel");
  if (!state.user || !state.castle) {
    el.innerHTML = `<div class="glass-card"><p style="font-size:12px;text-align:center;">Avval botda /start bosib ro'yxatdan o'ting.</p></div>`;
    return;
  }
  const c = state.castle;
  const u = state.user;
  const theme = getRegionTheme(u.region);
  const weatherHtml = buildWeatherParticles(theme.fx);
  const activeMap = {};
  (c.active_upgrades || []).forEach((a) => { activeMap[a.building_type] = a; });

  const keepLvl = Number(c.keep_level || 1);
  const keepCost = c.upgrade_costs.keep;
  const keepPct = Math.min(100, Math.round((keepLvl / 10) * 100));

  const nodes = BUILDINGS_META.map((b) => {
    const lvl = Number(c[b.field] || 0);
    const up = activeMap[b.key];
    const sel = selectedBuilding === b.key ? "selected" : "";
    const cost = c.upgrade_costs[b.key];
    const canUp = !up && lvl < 10 && (b.key === "keep" || lvl < keepLvl) && u.gold >= cost;

    const coinBubble = (b.key === "mine" && c.pending_gold >= 10)
      ? `<div class="coin-bubble" onclick="event.stopPropagation();collectGold()">+${fmtCompact(c.pending_gold)}</div>` : "";
    const timerBadge = up
      ? `<div class="iso-timer" data-finish="${esc(up.finish_at)}">${fmtTime(up.remaining_seconds)}</div>` : "";
    const upDot = canUp ? `<span class="pin-up-dot">▲</span>` : "";

    return `<div class="bldg-pin ${sel}" style="left:${b.x}%;top:${b.y}%;" onclick="selectBuilding('${b.key}')">
      ${coinBubble}${timerBadge}
      <div class="pin-row">
        <span class="pin-lvl">${lvl}</span>
        <span class="pin-name">${b.name}</span>
        ${upDot}
      </div>
    </div>`;
  }).join("");

  const questsHtml = (state.daily_quests || []).map((q) => `
    <div class="row-item">
      <div><strong>${esc(q.title)}</strong><small>${esc(q.desc)} (${q.progress}/${q.target}) → +${q.reward_gold} oltin${q.reward_energy ? " +" + q.reward_energy + " energiya" : ""}</small></div>
      ${q.claimed ? `<span style="font-size:10px;color:#68d391;">Olindi</span>`
        : (q.completed ? `<button class="btn gold-btn" onclick="claimQuest('${q.quest_code}')">Olish</button>`
          : `<span style="font-size:10px;color:#9da4b8;">${q.progress}/${q.target}</span>`)}
    </div>
  `).join("");

  const ch = state.chests || { free_ready: false, free_remaining_seconds: 0, royal_cost: 1500 };

  el.innerHTML = `
    <div class="keep-banner">
      <div class="keep-banner-left">
        <div class="keep-lvl-box">${keepLvl}</div>
        <div style="min-width:0;flex:1;">
          <div class="keep-banner-title">QAL'A · ${keepLvl}-DARAJA</div>
          <div class="keep-banner-sub">${esc(u.castle_name)} • Qo'shin ${fmt(u.army_power)}/${fmt(c.army_limit)}</div>
          <div class="keep-progress"><i style="width:${keepPct}%;"></i></div>
        </div>
      </div>
      <button class="btn gold-btn" onclick="selectBuilding('keep')">YAXSHILASH<br/><span style="font-size:9px;">${fmt(keepCost)}</span></button>
    </div>

    <div class="castle-toolbar">
      <span style="font-size:10.5px;color:#9da4b8;">Binoni bosib boshqaring</span>
      <div class="cam-toggle-group">
        <button data-mode="3d" class="${camMode === "3d" ? "active" : ""}" onclick="toggleCameraMode('3d')">3D</button>
        <button data-mode="2.5d" class="${camMode === "2.5d" ? "active" : ""}" onclick="toggleCameraMode('2.5d')">2.5D</button>
      </div>
    </div>

    <div class="castle-viewport" id="castle-viewport">
      <div class="castle-stage ${camMode === "3d" ? "cam-3d" : ""}" id="castle-stage">
        <img class="castle-bg-img ${theme.cls}" src="${theme.img}" alt="Castle" />
        <div class="weather-layer">${weatherHtml}</div>
        ${nodes}
      </div>
      <div class="weather-badge">${esc(u.region)} • ${theme.label}</div>
      ${c.pending_gold >= 10 ? `<button class="castle-collect-fab" onclick="collectGold()">+${fmtCompact(c.pending_gold)} Oltin</button>` : ""}
    </div>

    <div class="glass-card">
      <h3>Resurs Sandiqlari</h3>
      <div class="chest-grid">
        <div class="chest-card">
          <span class="chest-icon" id="chest-free-icon">▤</span>
          <div style="font-size:11px;font-weight:700;margin-bottom:5px;">Yog'och Sandiq</div>
          <button class="btn ${ch.free_ready ? "emerald-btn" : ""} full" onclick="openChest('free')">${ch.free_ready ? "Ochish (Bepul)" : fmtTime(ch.free_remaining_seconds)}</button>
        </div>
        <div class="chest-card">
          <span class="chest-icon" id="chest-royal-icon">♔</span>
          <div style="font-size:11px;font-weight:700;margin-bottom:5px;">Qirollik Sandig'i</div>
          <button class="btn gold-btn full" onclick="openChest('royal')">${fmt(ch.royal_cost)} oltin</button>
        </div>
      </div>
    </div>

    <div class="glass-card">
      <h3>Kunlik Topshiriqlar</h3>
      <div class="stack">${questsHtml}</div>
    </div>
  `;
}

function selectBuilding(bkey) {
  playSfx("click"); haptic("light");
  selectedBuilding = bkey;
  const c = appState.castle, u = appState.user;
  const meta = BUILDINGS_META.find((b) => b.key === bkey);
  if (!meta) return;

  const lvl = Number(c[meta.field] || 0);
  const cost = c.upgrade_costs[bkey], dur = c.upgrade_times[bkey];
  const up = (c.active_upgrades || []).find((a) => a.building_type === bkey);

  let extra = "";
  if (bkey === "barracks") {
    extra = `<div class="glass-card" style="margin-top:10px;">
      <h3>Qo'shin Yollash (${fmt(u.army_power)} / ${fmt(c.army_limit)})</h3>
      <div class="btn-grid">
        <button class="btn emerald-btn" onclick="trainTroops('infantry', 100)">+100 Piyoda (100)</button>
        <button class="btn emerald-btn" onclick="trainTroops('archer', 100)">+100 Kamonchi (200)</button>
      </div>
      <div class="manual-box">
        <select id="manual-troop-type">
          <option value="infantry">Piyoda (1 oltin)</option>
          <option value="archer">Kamonchi (2 oltin)</option>
          <option value="cavalry">Otliq (5 oltin)</option>
        </select>
        <input type="number" id="manual-troop-count" placeholder="Soni" min="1" value="100" />
        <button class="btn gold-btn" onclick="trainTroopsManual()">Yollash</button>
      </div>
    </div>`;
  } else if (bkey === "assassin") {
    extra = `<div class="glass-card" style="margin-top:10px;">
      <h3>Assasinlar Gildiyasi</h3>
      <p style="font-size:11px;color:#9da4b8;margin-bottom:6px;">Josus: ${u.spies_count || 0} | Qotil: ${u.assassins_count || 0} | Qarshi Razvedka: Lvl ${u.counter_intel_level || 1}</p>
      <div class="btn-grid">
        <button class="btn" onclick="doUpgrade('spy')">+1 Josus (200)</button>
        <button class="btn red-btn" onclick="doUpgrade('assassin')">+1 Qotil (500)</button>
      </div>
      <button class="btn gold-btn full" style="margin-top:6px;" onclick="doUpgrade('counter_intel')">Qarshi Razvedka (${fmt(c.counter_intel_cost)} oltin)</button>
    </div>`;
  }

  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:4px;">${meta.name} [Lvl ${lvl}]</h3>
    <p style="font-size:11px;color:#9da4b8;margin-bottom:10px;">Bonus: ${meta.bonus}</p>
    ${up
      ? `<button class="btn gold-btn full" onclick="finishInstant('${bkey}')">Tezlatish (${fmt(up.instant_cost)} oltin) • ${fmtTime(up.remaining_seconds)}</button>`
      : (lvl >= 10
        ? `<p style="color:#68d391;text-align:center;">Maksimal daraja (Lvl 10)</p>`
        : `<button class="btn ${u.gold >= cost ? "gold-btn" : "red-btn"} full" onclick="buildStart('${bkey}')">Kuchaytirish Lvl ${lvl}→${lvl + 1} (${fmt(cost)} oltin • ${fmtTime(dur)})</button>`)}
    ${extra}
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
  playSfx(data.ok ? "fanfare" : "hit"); showToast(esc(data.message), !data.ok);
  if (data.ok) closeSheet();
}
async function collectGold() {
  const data = await postApi("/api/collect", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  if (data.ok) { playSfx("coin"); haptic("medium"); spawnCoins(9); showToast(esc(data.message)); }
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
  playSfx(data.ok ? "fanfare" : "hit"); showToast(esc(data.message), !data.ok);
}
async function openChest(chestType) {
  const icon = document.getElementById(chestType === "free" ? "chest-free-icon" : "chest-royal-icon");
  if (icon) { icon.classList.add("chest-shake"); setTimeout(() => icon.classList.remove("chest-shake"), 500); }
  const data = await postApi("/api/open_chest", { user_id: USER_ID, chest_type: chestType });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "chest" : "hit"); showToast(esc(data.message), !data.ok);
  if (data.ok && chestType === "free") spawnCoins(6);
}
async function doUpgrade(action, key = "") {
  const data = await postApi("/api/upgrade", { user_id: USER_ID, action, key: String(key) });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "coin" : "hit"); showToast(esc(data.message), !data.ok);
}

// ============================================================
// ESPIONAGE
// ============================================================
function openKillOptions(targetId, lordName) {
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#e53e3e;margin-bottom:8px;">Suiqasd: Lord ${lordName}</h3>
    <div class="stack">
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'steal_gold')">Xazinani o'g'irlash (15–25%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'kill_commander')">Sarkardani yo'q qilish (-15%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'wound_dragon')">Ajdarho boqchisiga suiqasd</button>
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
      <h3 style="color:#38a169;margin-bottom:8px;">Razvedka Hisoboti (${data.chance}%)</h3>
      <div class="glass-card stack">
        <div class="row-item"><span>Lord</span><strong>${esc(t.lord_name)} [${esc(t.house_name)}]</strong></div>
        <div class="row-item"><span>Oltin</span><strong>${fmt(t.gold)}</strong></div>
        <div class="row-item"><span>Qo'shin</span><strong>${fmt(t.army_power)}</strong></div>
        <div class="row-item"><span>Ajdarholar</span><strong>${t.dragons_count} (+${fmt(t.dragon_power)})</strong></div>
      </div>
    `);
  } else {
    playSfx(data.success ? "fanfare" : "hit");
    showToast(data.success ? `Suiqasd muvaffaqiyatli! ${data.outcome_text}` : "Muvaffaqiyatsiz yakunlandi!", !data.success);
    closeSheet();
  }
}

// ============================================================
// DRAGONS & PREMIUM PAYMENT
// ============================================================
async function buyGoldDragon(code) {
  const data = await postApi("/api/buy_dragon", { user_id: USER_ID, dragon_code: code });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit"); showToast(esc(data.message), !data.ok);
}
function openCardPaymentModal(title, priceUzs, subtitle = "") {
  const card = (appState && appState.payment_card) || { number: "8600...", holder: "ADMIN" };
  const botLink = appState && appState.bot_username ? `https://t.me/${appState.bot_username}` : "";
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:6px;">${esc(title)}</h3>
    ${subtitle ? `<p style="font-size:12px;color:#9da4b8;margin-bottom:10px;">${esc(subtitle)}</p>` : ""}
    <div class="glass-card stack">
      <div class="row-item"><span>Summa</span><strong>${fmt(priceUzs)} so'm</strong></div>
      <div class="row-item">
        <span>Karta: <b>${esc(card.number)}</b><small>${esc(card.holder)}</small></span>
        <button class="btn gold-btn" onclick="copyCard('${esc(card.number)}')">Nusxa</button>
      </div>
    </div>
    ${botLink ? `<a class="btn gold-btn full" style="display:block;text-align:center;text-decoration:none;" href="${botLink}">Chekni botga yuborish</a>`
      : `<p style="font-size:11px;color:#f5d76e;text-align:center;">To'lov chekini botga yuboring.</p>`}
  `);
}
function copyCard(num) { navigator.clipboard?.writeText(num); playSfx("coin"); showToast("Karta raqami nusxalandi!"); }

function renderDragonsTab(state) {
  const mine = document.getElementById("my-dragons-list");
  const list = state.my_dragons || [];
  mine.innerHTML = !list.length
    ? `<div class="glass-card"><p style="font-size:12px;color:#9da4b8;text-align:center;">Hozircha ajdarholaringiz yo'q.</p></div>`
    : list.map((d) => {
        const upCost = Math.floor(1000 * Math.pow(1.6, Math.max(0, d.level - 1)));
        return `<div class="row-item glass-card" style="margin:0;">
          <div><strong>${esc(d.dragon_name)} (${d.tier === "premium" ? "PREMIUM" : "OLTIN"})</strong><small>Lvl ${d.level} • Kuch: +${fmt(d.power)}</small></div>
          <button class="btn gold-btn" onclick="doUpgrade('dragon_lvlup','${d.id}')">+Lvl (${fmt(upCost)})</button>
        </div>`;
      }).join("");

  const grid = document.getElementById("dragons-grid");
  grid.innerHTML = "";
  dragonsCatalog.forEach((d) => {
    const isPrem = d.tier === "premium";
    const fallback = getDragonFallbackSvg(d);
    const card = document.createElement("div");
    card.className = "dragon-card";
    card.innerHTML = `
      <div class="dragon-portrait">
        <img src="/static/assets/dragons/${esc(d.code)}.jpg" alt="${esc(d.name)}" onerror="this.onerror=null;this.src='${fallback}'" />
        <span class="dragon-badge">${isPrem ? "PREMIUM" : "OLTIN"}</span>
      </div>
      <div class="dragon-body">
        <div class="dragon-name">${esc(d.name)}</div>
        <div class="dragon-desc">${esc(d.desc)}</div>
        <div class="dragon-meta">
          <span>Kuch: +${fmt(d.power)}</span>
          <button class="btn ${isPrem ? "gold-btn" : "emerald-btn"}" id="bd-${d.code}">${isPrem ? fmt(d.price_uzs) + " so'm" : fmt(d.price_gold) + " oltin"}</button>
        </div>
      </div>
    `;
    grid.appendChild(card);
    card.querySelector(`#bd-${d.code}`).onclick = () => isPrem
      ? openCardPaymentModal(d.name, d.price_uzs, d.desc)
      : buyGoldDragon(d.code);
  });
}

// ============================================================
// 15-SEC LIVE BATTLE REPLAY
// ============================================================
function clearBattleTimers() { battleTimers.forEach(clearTimeout); battleTimers = []; }
function playBattleReplay(data) {
  clearBattleTimers(); closeSheet();
  const r = data.replay;
  const ov = document.getElementById("battle-overlay");
  const title = document.getElementById("battle-round-title");
  const attHp = document.getElementById("bat-att-hp"), defHp = document.getElementById("bat-def-hp");
  const fx = document.getElementById("battle-fx"), log = document.getElementById("battle-log"), resBox = document.getElementById("battle-result");

  document.getElementById("bat-att-name").textContent = r.attacker_name;
  document.getElementById("bat-def-name").textContent = r.defender_name;
  attHp.style.width = "100%"; defHp.style.width = "100%";
  fx.innerHTML = ""; log.innerHTML = ""; resBox.classList.add("hidden");
  ov.classList.remove("hidden");

  const finish = () => {
    clearBattleTimers();
    attHp.style.width = `${r.att_end_hp}%`; defHp.style.width = `${r.def_end_hp}%`;
    title.textContent = r.won ? "G'ALABA!" : "MAG'LUBIYAT";
    playSfx(r.won ? "fanfare" : "hit"); haptic(r.won ? "success" : "error");
    resBox.innerHTML = `
      <h3 style="font-family:Cinzel,serif;color:${r.won ? "#f5d76e" : "#fc8181"};margin-bottom:6px;">${r.won ? "TEMIR TAXT SIZNIKI!" : "MAG'LUBIYAT"}</h3>
      <p style="font-size:12px;margin-bottom:10px;">Zarba: <b>${fmt(data.attacker_eff)}</b> vs Mudofaa: <b>${fmt(data.defender_eff)}</b><br/>Yo'qotish: -${fmt(data.attacker_loss)}</p>
      <button class="btn gold-btn full" onclick="document.getElementById('battle-overlay').classList.add('hidden')">Yopish</button>
    `;
    resBox.classList.remove("hidden");
  };
  document.getElementById("btn-skip-battle").onclick = finish;

  title.textContent = r.rounds[0].title;
  log.innerHTML += `<p><b>1-raund:</b> ${esc(r.rounds[0].log)}</p>`;
  playSfx("hit");
  for (let i = 0; i < 4; i++) {
    battleTimers.push(setTimeout(() => {
      const p = document.createElement("div"); p.className = "fx-proj"; p.textContent = "➶"; fx.appendChild(p);
      setTimeout(() => p.remove(), 1100);
    }, i * 500));
  }
  battleTimers.push(setTimeout(() => { attHp.style.width = "82%"; defHp.style.width = "76%"; }, 1500));
  battleTimers.push(setTimeout(() => {
    title.textContent = r.rounds[1].title;
    log.innerHTML += `<p><b>2-raund:</b> ${esc(r.rounds[1].log)}</p>`;
    playSfx("hit"); haptic("medium");
    document.getElementById("battle-arena").classList.add("shake");
    setTimeout(() => document.getElementById("battle-arena").classList.remove("shake"), 500);
    attHp.style.width = r.won ? "68%" : "36%"; defHp.style.width = r.won ? "34%" : "64%";
  }, 4200));
  battleTimers.push(setTimeout(() => {
    title.textContent = r.rounds[2].title;
    log.innerHTML += `<p><b>3-raund:</b> ${esc(r.rounds[2].log)}</p>`;
    playSfx("hammer"); haptic("heavy");
    const fire = document.createElement("div"); fire.className = "fx-fire"; fx.appendChild(fire);
    setTimeout(() => fire.remove(), 1500);
    attHp.style.width = `${r.att_end_hp}%`; defHp.style.width = `${r.def_end_hp}%`;
  }, 9000));
  battleTimers.push(setTimeout(finish, 13200));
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
// THRONE, RANKING (RATING_SCORE) & ALLIANCES (15k GOLD / 5k UZS)
// ============================================================
async function allianceAction(action, allianceId = null, name = "") {
  const data = await postApi("/api/alliance", { user_id: USER_ID, action, alliance_id: allianceId, name });
  if (data.state) applyState(data.state);
  playSfx(data.ok ? "fanfare" : "hit");
  showToast(esc(data.message), !data.ok);
}

document.getElementById("btn-create-ally-gold").onclick = () => {
  const name = document.getElementById("new-ally-name").value.trim();
  if (!name) return showToast("Ittifoq nomini kiriting!", true);
  allianceAction("create", null, name);
  document.getElementById("new-ally-name").value = "";
};
document.getElementById("btn-create-ally-card").onclick = () => {
  const name = document.getElementById("new-ally-name").value.trim();
  if (!name) return showToast("Avval ittifoq nomini kiriting!", true);
  openCardPaymentModal(`Yangi Ittifoq: ${name}`, 5000, "Karta orqali to'lab, chek rasmini botdagi «Ittifoqlar → Yangi Ittifoq» bo'limiga yuboring.");
};

function renderThroneTab(state) {
  const hero = document.getElementById("throne-hero");
  const podium = document.getElementById("podium-row");
  const rankList = document.getElementById("ranking-list");
  const allyList = document.getElementById("alliances-list");

  const first = state.ranking.first;
  const isMe = state.user && state.throne.holder_id === state.user.user_id;
  hero.innerHTML = `
    <div class="tag">1-O'RIN: ${state.throne.holder_id ? "QIROLLIK BANDARGOHI HUKMDORI" : "REYTING YETAKCHISI"}</div>
    <h3>${first ? "Lord " + esc(first.lord_name) : "Bo'sh"}</h3>
    <div style="font-size:11.5px;color:#d4af37;margin-bottom:8px;">
      ${first ? `${esc(first.house_name)} • Ball: <b>${fmt(first.rating_score)}</b><br/><span style="color:#9da4b8;font-size:10px;">(Kuch ${fmt(first.total_power)} + Nufuz ${fmt(first.influence)} + Boylik/50 ${fmt(Math.floor(first.gold / 50))})</span>` : ""}
    </div>
    ${isMe ? `<div style="font-size:11px;color:#f5d76e;">Temir Taxt sizning qo'lingizda!</div>`
      : `<button class="btn gold-btn full" onclick="attackThrone()">Taxtga Yurish (25 energiya)</button>`}
  `;

  const s = state.ranking.second, t = state.ranking.third;
  podium.innerHTML = `
    <div class="podium-card"><strong>2-o'rin</strong><div>${s ? "Lord " + esc(s.lord_name) : "—"}</div><small style="color:#d4af37">${s ? "Ball: " + fmt(s.rating_score) : ""}</small></div>
    <div class="podium-card"><strong>3-o'rin</strong><div>${t ? "Lord " + esc(t.lord_name) : "—"}</div><small style="color:#d4af37">${t ? "Ball: " + fmt(t.rating_score) : ""}</small></div>
  `;
  rankList.innerHTML = (state.ranking.top_list || []).map((p, i) => `
    <div class="rank-row">
      <div><strong>${i + 1}.</strong> ${p.is_king ? "♔ " : ""}Lord ${esc(p.lord_name)} <small>${esc(p.house_name)} • Kuch ${fmt(p.total_power)} + Nufuz ${fmt(p.influence)} + Boylik/50 ${fmt(Math.floor(p.gold / 50))}</small></div>
      <div style="color:#d4af37;font-weight:700;white-space:nowrap;">${fmt(p.rating_score)}</div>
    </div>
  `).join("") || `<p style="font-size:12px;color:#9da4b8;">Hozircha lordlar yo'q.</p>`;

  const myAllyId = state.user ? state.user.alliance_id : null;
  allyList.innerHTML = (state.alliances || []).map((a) => `
    <div class="row-item">
      <div><strong>${esc(a.name)}</strong><small>${a.member_count} a'zo • Kuch: ${fmt(a.total_power)}</small></div>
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
    document.getElementById("btn-builders").textContent = `${active}/${state.castle.builders_count || 1}`;
  }
  renderMapMarkers(state);
  renderCastleTab(state);
  renderDragonsTab(state);
  renderThroneTab(state);
}

setInterval(() => {
  const timers = document.querySelectorAll(".iso-timer[data-finish]");
  if (!timers.length) return;
  let refresh = false;
  timers.forEach((el) => {
    const rem = Math.max(0, Math.floor((Date.parse(el.dataset.finish) - Date.now()) / 1000));
    el.textContent = fmtTime(rem);
    if (rem <= 0) refresh = true;
  });
  if (refresh) refreshState();
}, 1000);

async function refreshState() {
  try {
    applyState(await getApi(`/api/state?user_id=${USER_ID}`));
  } catch (_) {}
}

async function init() {
  setupTabs();
  initLeafletMap();
  try {
    const [state, dragonsData] = await Promise.all([
      getApi(`/api/state?user_id=${USER_ID}`),
      getApi("/api/dragons"),
    ]);
    dragonsCatalog = dragonsData.dragons || [];
    applyState(state);
  } catch (err) {
    console.error(err);
    showToast("Autentifikatsiya yoki server xatosi!", true);
  }
}
init();
