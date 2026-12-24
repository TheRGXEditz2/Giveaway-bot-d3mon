const tg = window.Telegram?.WebApp;
if (tg) {
  tg.ready();
  tg.expand();
  tg.setHeaderColor("#0a0a0c");
  tg.setBackgroundColor("#0a0a0c");
}

// ⚠️ Change this to your real ADMIN_ID from .env
const ADMIN_IDS = [8972048112];

function toast(msg, type = "success") {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = `toast show ${type}`;
  setTimeout(() => el.classList.remove("show"), 2800);
}

function getUser() {
  return tg?.initDataUnsafe?.user || null;
}

function checkAuth() {
  const user = getUser();
  if (!user) {
    toast("Open from Telegram as admin", "error");
    return;
  }
  if (!ADMIN_IDS.includes(user.id)) {
    toast("Access denied — not admin", "error");
    return;
  }
  document.getElementById("authGate").classList.add("hidden");
  document.getElementById("adminPanel").classList.remove("hidden");
  toast("Admin access granted");
  // Optional: load real stats from API
  document.getElementById("statActive").textContent = "—";
  document.getElementById("statEntries").textContent = "—";
}

// Tabs
document.querySelectorAll(".tab").forEach(tab => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach(t => t.classList.remove("active"));
    tab.classList.add("active");
    const name = tab.dataset.tab;
    ["create", "list", "prizes"].forEach(id => {
      document.getElementById(`tab-${id}`).classList.toggle("hidden", id !== name);
    });
  });
});

function createGiveaway() {
  const title = document.getElementById("gTitle").value.trim();
  const category = document.getElementById("gCategory").value;
  const duration = parseInt(document.getElementById("gDuration").value, 10);
  const winners = parseInt(document.getElementById("gWinners").value, 10);

  if (!title) {
    toast("Enter a title", "error");
    return;
  }
  if (!winners || winners < 1 || winners > 50) {
    toast("Winners must be 1–50", "error");
    return;
  }

  const payload = {
    action: "create_giveaway",
    title,
    category,
    duration,
    winner_count: winners
  };

  if (tg && tg.sendData) {
    tg.sendData(JSON.stringify(payload));
    toast("Create request sent to bot");
  } else {
    // Fallback message for testing outside Telegram
    console.log("CREATE PAYLOAD", payload);
    toast("Open from Telegram bot to actually create", "error");
  }
}

function addPrizes() {
  const gid = parseInt(document.getElementById("prizeGid").value, 10);
  const raw = document.getElementById("prizeList").value.trim();
  if (!gid) {
    toast("Enter giveaway ID", "error");
    return;
  }
  if (!raw) {
    toast("Paste at least one email:pass", "error");
    return;
  }
  const accounts = raw.split("\n").map(l => l.trim()).filter(Boolean);
  if (accounts.length > 200) {
    toast("Max 200 accounts at once", "error");
    return;
  }

  const payload = {
    action: "add_prizes",
    giveaway_id: gid,
    accounts
  };

  if (tg && tg.sendData) {
    tg.sendData(JSON.stringify(payload));
    toast(`Sent ${accounts.length} accounts to bot`);
  } else {
    console.log("PRIZES PAYLOAD", payload);
    toast("Open from Telegram bot to add prizes", "error");
  }
}

// Auto-check if already inside Telegram as admin
if (getUser() && ADMIN_IDS.includes(getUser().id)) {
  checkAuth();
}
