const tg = window.Telegram ? window.Telegram.WebApp : null;
if (tg) {
  tg.ready();
  tg.expand();
}

function getUserId() {
  const params = new URLSearchParams(window.location.search);
  const fromQuery = Number(params.get("user_id") || 0);
  if (fromQuery > 0) return fromQuery;
  if (tg && tg.initDataUnsafe && tg.initDataUnsafe.user) {
    return Number(tg.initDataUnsafe.user.id || 0);
  }
  return 0;
}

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

function setupTabs() {
  const buttons = document.querySelectorAll(".nav-btn");
  const panels = {
    map: document.getElementById("tab-map"),
    dragons: document.getElementById("tab-dragons"),
    ranking: document.getElementById("tab-ranking"),
  };
  buttons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      buttons.forEach((b) => b.classList.remove("active"));
      Object.values(panels).forEach((p) => p.classList.remove("active"));
      btn.classList.add("active");
      if (panels[target]) panels[target].classList.add("active");
    });
  });
}

function renderMap(state) {
  const layer = document.getElementById("castles-layer");
  const info = document.getElementById("castle-info");
  const throneBtn = document.getElementById("throne-marker");
  layer.innerHTML = "";

  throneBtn.onclick = () => {
    const t = state.throne;
    const holder = t.holder_lord_name
      ? `👑 Lord ${esc(t.holder_lord_name)} [${esc(t.holder_house_name)}]`
      : `🛡️ Qirollik Gvardiyasi (Bo'sh — ${fmt(t.npc_defense)} kuch)`;
    info.innerHTML = `
      <div class="info-header">
        <strong>👑 Qirollik Bandargohi (Temir Taxt)</strong>
        <span style="color:#d4af37;font-size:11px;">Sezon ${t.season_number}</span>
      </div>
      <div class="info-stats">
        <div>Hukmdor<strong>${holder}</strong></div>
        <div>Holat<strong>${t.holder_id ? "Egallangan" : "Bo'sh (NPC)"}</strong></div>
      </div>
    `;
  };

  (state.castles || []).forEach((c) => {
    const dot = document.createElement("button");
    dot.className = "castle-dot";
    const ally = (c.alliance_name || "").toLowerCase();
    if (c.is_king) dot.classList.add("king");
    else if (ally.includes("qora") || ally.includes("black")) dot.classList.add("blacks");
    else if (ally.includes("yashil") || ally.includes("green")) dot.classList.add("greens");

    dot.style.left = `${c.x}%`;
    dot.style.top = `${c.y}%`;
    dot.title = `${c.lord_name} (${c.house_name})`;
    dot.onclick = () => {
      info.innerHTML = `
        <div class="info-header">
          <strong>${c.is_king ? "👑 " : "🏰 "}${esc(c.castle_name)}</strong>
          <span style="font-size:11px;color:#9da3b4;">${esc(c.region)}</span>
        </div>
        <div class="info-stats">
          <div>Lord<strong>${esc(c.lord_name)}</strong></div>
          <div>Xonadon<strong>${esc(c.house_name)}</strong></div>
          <div>Jami Kuch<strong>🔥 ${fmt(c.total_power)}</strong></div>
          <div>Ittifoq<strong>${esc(c.alliance_name)}</strong></div>
        </div>
      `;
    };
    layer.appendChild(dot);
  });
}

function renderDragons(dragons) {
  const grid = document.getElementById("dragons-grid");
  grid.innerHTML = "";
  dragons.forEach((d) => {
    const card = document.createElement("div");
    card.className = "dragon-card";
    card.style.background = d.gradient || "linear-gradient(135deg,#1a202c,#2d3748)";
    const badge = d.tier === "premium" ? "💎 PREMIUM" : "🪙 OLTIN";
    const price = d.tier === "premium" ? `${fmt(d.price_uzs)} so'm` : `${fmt(d.price_gold)} 🪙`;
    card.innerHTML = `
      <div class="dragon-top">
        <div class="dragon-name">${d.emoji} ${esc(d.name)}</div>
        <div class="dragon-badge">${badge}</div>
      </div>
      <div class="dragon-desc">${esc(d.desc)}</div>
      <div class="dragon-meta">
        <span>⚔️ Kuch: +${fmt(d.power)}</span>
        <span>${price}</span>
      </div>
    `;
    grid.appendChild(card);
  });
}

function renderRanking(state) {
  const hero = document.getElementById("throne-hero");
  const podium = document.getElementById("podium-row");
  const list = document.getElementById("ranking-list");

  const first = state.ranking.first;
  if (first) {
    hero.innerHTML = `
      <div class="tag">👑 1-O'RIN: QIROLLIK BANDARGOHI HUKMDORI</div>
      <h3>Lord ${esc(first.lord_name)}</h3>
      <div style="font-size:13px;color:#d4af37;">${esc(first.house_name)}</div>
      <div style="font-size:12px;margin-top:6px;color:#f3f0e8;">
        ⭐ ${fmt(first.influence)} Obro' &nbsp;|&nbsp; 🔥 ${fmt(first.total_power)} Kuch
      </div>
    `;
  } else {
    hero.innerHTML = `
      <div class="tag">👑 1-O'RIN: TEMIR TAXT</div>
      <h3>Hozircha Bo'sh (NPC Gvardiya)</h3>
      <div style="font-size:12px;color:#9da3b4;">Mudofaa kuchi: ${fmt(state.throne.npc_defense)}</div>
    `;
  }

  const second = state.ranking.second;
  const third = state.ranking.third;
  podium.innerHTML = `
    <div class="podium-card">
      <div style="color:#cbd5e0;font-weight:700;">🥈 2-o'rin</div>
      <div style="margin-top:4px;font-weight:700;">${second ? "Lord " + esc(second.lord_name) : "—"}</div>
      <div style="color:#9da3b4;font-size:11px;">${second ? esc(second.house_name) : ""}</div>
      <div style="margin-top:4px;color:#d4af37;">${second ? "⭐ " + fmt(second.influence) : ""}</div>
    </div>
    <div class="podium-card">
      <div style="color:#d69e2e;font-weight:700;">🥉 3-o'rin</div>
      <div style="margin-top:4px;font-weight:700;">${third ? "Lord " + esc(third.lord_name) : "—"}</div>
      <div style="color:#9da3b4;font-size:11px;">${third ? esc(third.house_name) : ""}</div>
      <div style="margin-top:4px;color:#d4af37;">${third ? "⭐ " + fmt(third.influence) : ""}</div>
    </div>
  `;

  list.innerHTML = "";
  const topList = state.ranking.top_list || [];
  if (!topList.length) {
    list.innerHTML = `<div class="info-empty">Hozircha lordlar yo'q.</div>`;
    return;
  }
  topList.forEach((p, idx) => {
    const row = document.createElement("div");
    row.className = "rank-row";
    row.innerHTML = `
      <div>
        <strong>${idx + 1}.</strong> ${p.is_king ? "👑 " : ""}Lord ${esc(p.lord_name)}
        <span style="color:#9da3b4;font-size:11px;">(${esc(p.house_name)})</span>
      </div>
      <div style="color:#d4af37;font-weight:700;">⭐ ${fmt(p.influence)}</div>
    `;
    list.appendChild(row);
  });
}

async function init() {
  setupTabs();
  const uid = getUserId();
  try {
    const [stateRes, dragonsRes] = await Promise.all([
      fetch(`/api/state?user_id=${uid}`),
      fetch(`/api/dragons`),
    ]);
    const state = await stateRes.json();
    const dragonsData = await dragonsRes.json();

    document.getElementById("season-num").textContent = state.throne.season_number || 1;
    const pill = document.getElementById("user-pill");
    if (state.user) {
      pill.textContent = `Lord ${state.user.lord_name} • ${fmt(state.user.gold)}🪙`;
    } else {
      pill.textContent = "Mehmon";
    }

    renderMap(state);
    renderDragons(dragonsData.dragons || []);
    renderRanking(state);
  } catch (err) {
    document.getElementById("user-pill").textContent = "Xatolik";
    console.error("Mini App yuklash xatosi:", err);
  }
}

init();
