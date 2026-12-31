const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg) {
  tg.ready();
  tg.expand();
}

let appState = null;
let dragonsCatalog = [];
let map = null;
let markersLayer = null;

function getUserId() {
  const params = new URLSearchParams(window.location.search);
  const q = Number(params.get("user_id") || 0);
  if (q > 0) return q;
  if (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) {
    return Number(tg.initDataUnsafe.user.id || 0);
  }
  return 0;
}

const USER_ID = getUserId();

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmt(n) {
  return Number(n || 0).toLocaleString("en-US");
}

function haptic(type = "light") {
  try {
    if (tg && tg.HapticFeedback) {
      if (type === "success" || type === "error" || type === "warning") {
        tg.HapticFeedback.notificationOccurred(type);
      } else {
        tg.HapticFeedback.impactOccurred(type);
      }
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
  toastTimer = setTimeout(() => el.classList.add("hidden"), 3400);
}

function spawnCoins(count = 8) {
  const container = document.getElementById("coin-fx");
  for (let i = 0; i < count; i++) {
    const c = document.createElement("div");
    c.className = "flying-coin";
    c.textContent = "🪙";
    c.style.left = `${20 + Math.random() * 60}%`;
    c.style.top = `${48 + Math.random() * 20}%`;
    c.style.animationDelay = `${i * 0.05}s`;
    container.appendChild(c);
    setTimeout(() => c.remove(), 1100);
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
  const buttons = document.querySelectorAll(".nav-btn");
  const panels = {
    map: document.getElementById("tab-map"),
    castle: document.getElementById("tab-castle"),
    dragons: document.getElementById("tab-dragons"),
    throne: document.getElementById("tab-throne"),
  };
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      haptic("light");
      const target = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("active"));
      Object.values(panels).forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      panels[target].classList.add("active");
      if (target === "map" && map) {
        setTimeout(() => map.invalidateSize(), 120);
      }
    });
  });
}

function initLeafletMap() {
  const bounds = [[0, 0], [100, 100]];
  map = L.map("westeros-map", {
    crs: L.CRS.Simple,
    minZoom: 1,
    maxZoom: 4,
    zoomControl: true,
    attributionControl: false,
    maxBounds: [[-10, -10], [110, 110]],
  });

  L.imageOverlay("/static/westeros_map.jpg", bounds, {
    opacity: 0.94,
    errorOverlayUrl: "",
  }).addTo(map);
  map.fitBounds(bounds);

  // 9 Region Serif Labels
  const regions = [
    ["THE NORTH", 78, 46],
    ["IRON ISLANDS", 54, 17],
    ["THE VALE", 59, 68],
    ["RIVERLANDS", 51, 43],
    ["WESTERLANDS", 40, 21],
    ["CROWNLANDS", 41, 61],
    ["THE REACH", 24, 30],
    ["STORMLANDS", 27, 65],
    ["DORNE", 12, 54],
  ];
  regions.forEach(([name, lat, lng]) => {
    L.marker([lat, lng], {
      interactive: false,
      icon: L.divIcon({
        className: "",
        html: `<div class="region-map-label">${name}</div>`,
        iconSize: [120, 18],
        iconAnchor: [60, 9],
      }),
    }).addTo(map);
  });

  markersLayer = L.layerGroup().addTo(map);
}

function renderMapMarkers(state) {
  if (!markersLayer) return;
  markersLayer.clearLayers();

  // King's Landing (Iron Throne)
  const throne = state.throne;
  L.marker([38, 59], {
    zIndexOffset: 900,
    icon: L.divIcon({
      className: "",
      html: `<div class="kings-landing-marker">👑</div>`,
      iconSize: [38, 38],
      iconAnchor: [19, 19],
    }),
  })
    .on("click", () => {
      haptic("medium");
      const holder = throne.holder_lord_name
        ? `👑 Lord ${esc(throne.holder_lord_name)} [${esc(throne.holder_house_name)}]`
        : `🛡️ Qirollik Gvardiyasi (NPC — ${fmt(throne.npc_defense)} kuch)`;
      const isMe = state.user && throne.holder_id === state.user.user_id;
      openSheet(`
        <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">👑 Qirollik Bandargohi (Temir Taxt)</h3>
        <div class="glass-card">
          <div class="row-item"><span>Hukmdor</span><strong>${holder}</strong></div>
          <div class="row-item"><span>Sezon</span><strong>${throne.season_number}-sezon</strong></div>
        </div>
        ${isMe ? `<p style="color:#f5d76e;font-size:12px;text-align:center;">Temir Taxt hozir sizning qo'lingizda, Hazratim!</p>`
          : `<button class="btn gold-btn full" onclick="attackThrone()">⚔️ Temir Taxtga Yurish Qilish (25⚡)</button>`}
      `);
    })
    .addTo(markersLayer);

  // Player Castles
  (state.castles || []).forEach((c) => {
    const ally = (c.alliance_name || "").toLowerCase();
    let cls = "neutral";
    if (c.is_king) cls = "king";
    else if (ally.includes("qora") || ally.includes("black")) cls = "blacks";
    else if (ally.includes("yashil") || ally.includes("green")) cls = "greens";

    L.marker([c.y, c.x], {
      icon: L.divIcon({
        className: "",
        html: `<div class="map-castle-marker ${cls}">${c.is_king ? "👑" : "🏰"}</div>`,
        iconSize: [22, 22],
        iconAnchor: [11, 11],
      }),
    })
      .on("click", () => {
        haptic("light");
        const isMe = state.user && c.user_id === state.user.user_id;
        openSheet(`
          <h3 style="font-family:Cinzel,serif;color:#d4af37;margin-bottom:8px;">🏰 ${esc(c.castle_name)}</h3>
          <div class="glass-card stack">
            <div class="row-item"><span>Lord</span><strong>${esc(c.lord_name)} ${c.is_king ? "👑" : ""}</strong></div>
            <div class="row-item"><span>Xonadon</span><strong>${esc(c.house_name)} (${esc(c.region)})</strong></div>
            <div class="row-item"><span>Ittifoq</span><strong>${esc(c.alliance_name)}</strong></div>
            <div class="row-item"><span>Jami Kuch</span><strong>🔥 ${fmt(c.total_power)} (🐉 ${c.dragons_count})</strong></div>
          </div>
          ${!isMe && USER_ID > 0 ? `
            <div class="btn-grid">
              <button class="btn green-btn" onclick="doEspionage(${c.user_id}, 'spy')">👁️ Josus Yuborish</button>
              <button class="btn red-btn" onclick="openKillOptions(${c.user_id}, '${esc(c.lord_name)}')">🔪 Suiqasd</button>
            </div>
          ` : `<p style="font-size:11px;color:#9da4b8;text-align:center;">${isMe ? "Bu sizning qal'angiz." : "O'ynash uchun botdan kiring."}</p>`}
        `);
      })
      .addTo(markersLayer);
  });
}

function openKillOptions(targetId, lordName) {
  openSheet(`
    <h3 style="font-family:Cinzel,serif;color:#e53e3e;margin-bottom:8px;">🔪 Suiqasd: Lord ${lordName}</h3>
    <p style="font-size:11px;color:#9da4b8;margin-bottom:10px;">1 ta Assasin va 30⚡ sarflanadi:</p>
    <div class="stack">
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'steal_gold')">💰 Xazinani o'g'irlash (15–25%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'kill_commander')">⚔️ Sarkardani yo'q qilish (-15%)</button>
      <button class="btn red-btn full" onclick="doEspionage(${targetId}, 'wound_dragon')">🐉 Ajdarho boqchisiga suiqasd</button>
    </div>
  `);
}

async function doEspionage(targetId, action) {
  haptic("medium");
  const data = await postApi("/api/espionage", { user_id: USER_ID, target_id: targetId, action });
  if (data.state) applyState(data.state);
  if (!data.ok) {
    haptic("error");
    showToast(esc(data.reason || "Amal bajarilmadi."), true);
    return;
  }
  if (action === "spy") {
    if (data.success) {
      haptic("success");
      const t = data.target;
      openSheet(`
        <h3 style="color:#38a169;margin-bottom:8px;">👁️ Razvedka Hisoboti (${data.chance}%)</h3>
        <div class="glass-card stack">
          <div class="row-item"><span>Lord</span><strong>${esc(t.lord_name)} [${esc(t.house_name)}]</strong></div>
          <div class="row-item"><span>Oltin</span><strong>${fmt(t.gold)} 🪙</strong></div>
          <div class="row-item"><span>Qo'shin</span><strong>${fmt(t.army_power)} ⚔️</strong></div>
          <div class="row-item"><span>Ajdarholar</span><strong>${t.dragons_count} (+${fmt(t.dragon_power)})</strong></div>
          <div class="row-item"><span>Ittifoq</span><strong>${esc(t.alliance_name || "Betaraf")}</strong></div>
        </div>
      `);
    } else {
      haptic("error");
      showToast("🚨 Josus qo'lga tushdi! (-1 Josus)", true);
      closeSheet();
    }
  } else {
    if (data.success) {
      haptic("success");
      document.getElementById("app-shell").classList.add("shake");
      setTimeout(() => document.getElementById("app-shell").classList.remove("shake"), 500);
      showToast(`🩸 Suiqasd muvaffaqiyatli! ${data.outcome_text}`);
    } else {
      haptic("error");
      showToast("❌ Assasin halok bo'ldi!", true);
    }
    closeSheet();
  }
}

async function collectGold() {
  haptic("medium");
  const data = await postApi("/api/collect", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  if (data.ok) {
    haptic("success");
    spawnCoins(10);
    showToast(esc(data.message));
  } else {
    showToast(esc(data.message), true);
  }
}

async function doUpgrade(action, key = "") {
  haptic("light");
  const data = await postApi("/api/upgrade", { user_id: USER_ID, action, key: String(key) });
  if (data.state) applyState(data.state);
  if (data.ok) {
    haptic("success");
    showToast(esc(data.message));
  } else {
    haptic("error");
    showToast(esc(data.message), true);
  }
}

async function buyGoldDragon(code) {
  haptic("medium");
  const data = await postApi("/api/buy_dragon", { user_id: USER_ID, dragon_code: code });
  if (data.state) applyState(data.state);
  if (data.ok) {
    haptic("success");
    showToast(esc(data.message));
  } else {
    haptic("error");
    showToast(esc(data.message), true);
  }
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
    ${botLink
      ? `<a class="btn gold-btn full" style="display:block;text-align:center;text-decoration:none;" href="${botLink}">📸 Chekni botga yuborish</a>`
      : `<p style="font-size:11px;color:#f5d76e;text-align:center;">To'lov chekini botdagi «Ajdarholar Ini → Bozori» bo'limiga yuboring.</p>`}
  `);
}

function copyCard(num) {
  navigator.clipboard?.writeText(num);
  haptic("success");
  showToast("📋 Karta raqami nusxalandi!");
}

async function attackThrone() {
  if (!USER_ID) { showToast("Avval botda /start bosing!", true); return; }
  haptic("heavy");
  const data = await postApi("/api/attack_throne", { user_id: USER_ID });
  if (data.state) applyState(data.state);
  if (!data.ok) {
    haptic("error");
    showToast(esc(data.reason || "Yurish amalga oshmadi."), true);
    return;
  }
  document.getElementById("app-shell").classList.add("shake");
  setTimeout(() => document.getElementById("app-shell").classList.remove("shake"), 500);
  if (data.won) {
    haptic("success");
    openSheet(`
      <h3 style="color:#f5d76e;font-family:Cinzel,serif;text-align:center;">👑 TEMIR TAXT EGALLANDI!</h3>
      <p style="text-align:center;font-size:12px;margin:10px 0;">
        Zarbangiz: <b>${fmt(data.attacker_eff)}</b> | Mudofaa: <b>${fmt(data.defender_eff)}</b><br/>
        Yo'qotish: -${fmt(data.attacker_loss)} | Mukofot: <b>+${data.influence_gain}⭐</b>
      </p>
      <p style="text-align:center;font-size:11px;color:#d4af37;">Syujet kanaliga xronika joylandi!</p>
    `);
  } else {
    haptic("error");
    showToast(`💔 Mag'lubiyat! Zarba ${fmt(data.attacker_eff)} vs Mudofaa ${fmt(data.defender_eff)}`, true);
    closeSheet();
  }
}

async function allianceAction(action, allianceId = null, name = "") {
  haptic("light");
  const data = await postApi("/api/alliance", { user_id: USER_ID, action, alliance_id: allianceId, name });
  if (data.state) applyState(data.state);
  if (data.ok) {
    haptic("success");
    showToast(esc(data.message));
  } else {
    haptic("error");
    showToast(esc(data.message), true);
  }
}

function renderCastleTab(state) {
  const el = document.getElementById("castle-panel");
  if (!state.user || !state.castle) {
    el.innerHTML = `<div class="glass-card"><p style="font-size:12px;text-align:center;">Avval botda /start bosib ro'yxatdan o'ting.</p></div>`;
    return;
  }
  const c = state.castle;
  const u = state.user;
  const names = {
    castle: ["🏰 Qal'a Devori", "castle_level"],
    mine: ["⛏️ Oltin Koni", "mine_level"],
    barracks: ["⚔️ Kazarma", "barracks_level"],
    assassin_guild: ["🗡️ Assasinlar Gildiyasi", "assassin_guild_level"],
    dragon_pit: ["🐉 Ajdarho Ini", "dragon_pit_level"],
  };

  let buildingsHtml = "";
  Object.entries(names).forEach(([key, [label, field]]) => {
    const lvl = c[field] || 0;
    const cost = c.upgrade_costs[key];
    buildingsHtml += `
      <div class="row-item">
        <div><strong>${label}</strong><small>Daraja: Lvl ${lvl}</small></div>
        <button class="btn gold-btn" onclick="doUpgrade('building','${key}')">⬆️ ${fmt(cost)}🪙</button>
      </div>
    `;
  });

  let recruitHtml = "";
  Object.entries(c.recruit_packs || {}).forEach(([k, p]) => {
    recruitHtml += `
      <button class="btn green-btn" onclick="doUpgrade('recruit','${k}')">+${fmt(p.army)}⚔️ (${fmt(p.gold)}🪙/${p.energy}⚡)</button>
    `;
  });

  el.innerHTML = `
    <div class="glass-card">
      <h3>🏰 ${esc(u.castle_name)} (${esc(u.house_name)})</h3>
      <div class="row-item">
        <div><strong>🧾 To'plangan oltin: ${fmt(c.pending_gold)}🪙</strong><small>+${fmt(c.income_per_hour)}/soat • ${c.elapsed_minutes} daq o'tdi</small></div>
        <button class="btn gold-btn" onclick="collectGold()">Yig'ish</button>
      </div>
    </div>
    <div class="glass-card">
      <h3>🏗 Binolar</h3>
      <div class="stack">${buildingsHtml}</div>
    </div>
    <div class="glass-card">
      <h3>⚔️ Qo'shin Yollash</h3>
      <div class="btn-grid">${recruitHtml}</div>
    </div>
    <div class="glass-card">
      <h3>🗡️ Assasinlar Gildiyasi</h3>
      <div class="row-item">
        <div><strong>Josuslar: ${u.spies_count || 0} | Qotillar: ${u.assassins_count || 0}</strong><small>Qarshi razvedka: Lvl ${u.counter_intel_level || 1}</small></div>
      </div>
      <div class="btn-grid">
        <button class="btn" onclick="doUpgrade('spy')">🕵️ +1 Josus (200🪙)</button>
        <button class="btn red-btn" onclick="doUpgrade('assassin')">🔪 +1 Qotil (500🪙)</button>
      </div>
      <button class="btn gold-btn full" style="margin-top:8px;" onclick="doUpgrade('counter_intel')">🛡️ Qarshi Razvedka (${fmt(c.counter_intel_cost)}🪙)</button>
    </div>
  `;
}

function renderDragonsTab(state) {
  const mine = document.getElementById("my-dragons-list");
  const list = state.my_dragons || [];
  if (!list.length) {
    mine.innerHTML = `<div class="glass-card"><p style="font-size:12px;color:#9da4b8;text-align:center;">Hozircha ajdarholaringiz yo'q.</p></div>`;
  } else {
    mine.innerHTML = list.map((d) => {
      const upCost = Math.floor(1000 * Math.pow(1.6, Math.max(0, d.level - 1)));
      return `
        <div class="row-item glass-card" style="margin:0;">
          <div>
            <strong>${esc(d.dragon_name)} (${d.tier === "premium" ? "💎" : "🪙"})</strong>
            <small>Lvl ${d.level} • Kuch: +${fmt(d.power)} ${d.wounded_next_battle ? "🩹 Yarador" : ""}</small>
          </div>
          <button class="btn gold-btn" onclick="doUpgrade('dragon_lvlup','${d.id}')">⬆️ ${fmt(upCost)}🪙</button>
        </div>
      `;
    }).join("");
  }

  const grid = document.getElementById("dragons-grid");
  grid.innerHTML = "";
  dragonsCatalog.forEach((d) => {
    const card = document.createElement("div");
    card.className = "dragon-card";
    card.style.background = d.gradient || "linear-gradient(135deg,#1a202c,#2d3748)";
    const isPrem = d.tier === "premium";
    card.innerHTML = `
      <div class="dragon-top">
        <div class="dragon-name">${d.emoji} ${esc(d.name)}</div>
        <div class="dragon-badge">${isPrem ? "💎 PREMIUM" : "🪙 OLTIN"}</div>
      </div>
      <div class="dragon-desc">${esc(d.desc)}</div>
      <div class="dragon-meta">
        <span>⚔️ +${fmt(d.power)} kuch</span>
        <button class="btn ${isPrem ? "gold-btn" : "green-btn"}" id="btn-dragon-${d.code}">
          ${isPrem ? fmt(d.price_uzs) + " so'm" : fmt(d.price_gold) + "🪙"}
        </button>
      </div>
    `;
    grid.appendChild(card);
    card.querySelector(`#btn-dragon-${d.code}`).onclick = () => {
      if (isPrem) openPremiumModal(d);
      else buyGoldDragon(d.code);
    };
  });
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

  const s = state.ranking.second;
  const t = state.ranking.third;
  podium.innerHTML = `
    <div class="podium-card"><strong>🥈 2-o'rin</strong><div>${s ? "Lord " + esc(s.lord_name) : "—"}</div><small style="color:#d4af37">${s ? "⭐ " + fmt(s.influence) : ""}</small></div>
    <div class="podium-card"><strong>🥉 3-o'rin</strong><div>${t ? "Lord " + esc(t.lord_name) : "—"}</div><small style="color:#d4af37">${t ? "⭐ " + fmt(t.influence) : ""}</small></div>
  `;

  rankList.innerHTML = (state.ranking.top_list || [])
    .map((p, i) => `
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
  if (state.user) {
    document.getElementById("stat-gold").textContent = `${fmt(state.user.gold)}🪙`;
    document.getElementById("stat-energy").textContent = `${state.user.energy}⚡`;
    document.getElementById("stat-power").textContent = `${fmt(state.user.total_power)}⚔️`;
  }
  renderMapMarkers(state);
  renderCastleTab(state);
  renderDragonsTab(state);
  renderThroneTab(state);
}

document.getElementById("btn-create-ally").onclick = () => {
  const input = document.getElementById("new-ally-name");
  const name = input.value.trim();
  if (!name) return showToast("Ittifoq nomini kiriting!", true);
  allianceAction("create", null, name);
  input.value = "";
};

async function init() {
  setupTabs();
  initLeafletMap();
  try {
    const [stateRes, dragonsRes] = await Promise.all([
      fetch(`/api/state?user_id=${USER_ID}`),
      fetch(`/api/dragons`),
    ]);
    const state = await stateRes.json();
    const dragonsData = await dragonsRes.json();
    dragonsCatalog = dragonsData.dragons || [];
    applyState(state);
  } catch (err) {
    console.error(err);
    showToast("Server bilan aloqa xatosi!", true);
  }
}

init();
