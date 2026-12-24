const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
  tg.setHeaderColor("#0a0a0c");
  tg.setBackgroundColor("#0a0a0c");
}

function toast(msg, type = "success") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast show ${type}`;
  setTimeout(() => el.classList.remove("show"), 2800);
}

function getUser() {
  if (!tg || !tg.initDataUnsafe?.user) return null;
  return tg.initDataUnsafe.user;
}

function renderUser() {
  const user = getUser();
  const box = document.getElementById("userInfo");
  if (!user) {
    box.innerHTML = `<div style="color:var(--muted);font-size:13px;">Open from Telegram bot for full access</div>`;
    return;
  }
  const name = user.username ? `@${user.username}` : user.first_name;
  box.innerHTML = `
    <div style="font-weight:700;">${name}</div>
    <div style="font-size:12px;color:var(--muted);margin-top:4px;">ID: ${user.id}</div>
  `;
}

// Demo / static list for when no backend API is connected yet.
// When you host a small API that shares the same SQLite, replace this.
const DEMO_GIVEAWAYS = [
  {
    id: 1,
    title: "CPM1 Night Drop",
    category: "CPM1",
    winners: 10,
    endsIn: "45m",
    status: "LIVE"
  },
  {
    id: 2,
    title: "CPM2 Premium Accounts",
    category: "CPM2",
    winners: 5,
    endsIn: "2h 10m",
    status: "LIVE"
  }
];

function renderGiveaways(list) {
  const root = document.getElementById("giveawayList");
  if (!list || list.length === 0) {
    root.innerHTML = `
      <div class="empty">
        <div class="empty-icon">🌑</div>
        <div>No active giveaways right now.<br>Check back later.</div>
      </div>`;
    return;
  }

  root.innerHTML = list.map(g => `
    <div class="card">
      <div class="card-title">
        ${g.title}
        <span class="badge badge-${g.category.toLowerCase()}">${g.category}</span>
        <span class="badge badge-live">${g.status}</span>
      </div>
      <div class="meta">
        <span>🏆 ${g.winners} winners</span>
        <span>⏳ ${g.endsIn}</span>
      </div>
      <button class="btn btn-primary" onclick="joinGiveaway(${g.id}, '${g.title.replace(/'/g, "\\'")}')">
        🔐 Enter Giveaway
      </button>
    </div>
  `).join("");
}

function joinGiveaway(id, title) {
  const user = getUser();
  if (!user) {
    toast("Open this page from the Telegram bot", "error");
    return;
  }
  // Send data back to bot so it can register the entry
  if (tg && tg.sendData) {
    tg.sendData(JSON.stringify({
      action: "join",
      giveaway_id: id,
      user_id: user.id,
      username: user.username || user.first_name
    }));
    toast(`Entry request sent for #${id}`);
  } else {
    // Fallback: open bot deep link
    const botUser = "YourBotUsername"; // change this
    window.open(`https://t.me/${botUser}?start=join_${id}`, "_blank");
    toast("Opening bot to join…");
  }
}

function openBot() {
  const botUser = "YourBotUsername"; // change this
  if (tg) {
    tg.openTelegramLink(`https://t.me/${botUser}`);
  } else {
    window.open(`https://t.me/${botUser}`, "_blank");
  }
}

// Init
renderUser();
renderGiveaways(DEMO_GIVEAWAYS);

// Optional: if you host an API endpoint that returns active giveaways
// fetch('/api/giveaways').then(r => r.json()).then(renderGiveaways).catch(() => {});
