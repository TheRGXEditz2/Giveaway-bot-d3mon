# ⛧ D3MONAG Giveaway Bot + WebApp

Dark demonic style Telegram bot for **CPM / CPM2 account giveaways**.

Prizes are delivered as unique `email:pass` accounts (one account → one winner only).

---

## Features

### Bot
- Join gate (must join channel + group)
- Multiple concurrent giveaways (CPM1 / CPM2)
- Admin wizard: title → category → duration → winners → publish
- Add prizes in bulk (`email:pass` one per line)
- Automatic random winner selection
- Unique account assignment (never re-used)
- Private DM of account to each winner
- Free drop inventory (separate from giveaway prizes)
- `/accounts` command for users to view their wins
- Job recovery after bot restart

### WebApp
- Dark D3MONAG theme (red / purple / black)
- User page: see active giveaways + Enter button
- Admin page: create giveaway, add prizes, view list
- Uses Telegram WebApp JS (`sendData` back to bot)

---

## Quick Setup

### 1. BotFather
1. Create bot → copy token
2. `/setmenubutton` → set WebApp URL to your hosted `index.html`
3. Optional: `/setdomain` for the WebApp domain

### 2. Environment
```bash
cp .env.example .env
# Edit .env:
# BOT_TOKEN=...
# ADMIN_ID=your_telegram_id
# CHANNEL=@yourchannel
# CHANNEL_LINK=https://t.me/yourchannel
# REQUIRED_GROUP=@yourgroup
# GROUP_LINK=https://t.me/yourgroup
# WEBAPP_URL=https://your-webapp-domain.com
```

### 3. Install & Run Bot
```bash
pip install -r requirements.txt
python bot.py
```

### 4. Host WebApp
Upload the entire `webapp/` folder to any static host:

- GitHub Pages
- Cloudflare Pages
- Netlify
- Vercel
- Your own VPS / Nginx

Point `WEBAPP_URL` in `.env` to that URL (no trailing slash).

In `webapp/js/app.js` and `admin.js` change:
- `YourBotUsername` → real bot username
- `ADMIN_IDS` array → your real admin Telegram user ID(s)

---

## How to Run a Giveaway (Admin)

1. Open bot → `/admin` (or Admin button)
2. **Create Giveaway**
   - Title, CPM1 or CPM2, duration, number of winners
3. **Add Prizes**
   - Select the giveaway ID
   - Paste accounts:
     ```
     user1@mail.com:pass123
     user2@mail.com:pass456
     ```
4. Bot posts the giveaway in your channel with Enter button
5. When time ends → bot picks winners, assigns unique accounts, DMs them

---

## Prize Rules (built-in)

- Every account is stored with UNIQUE constraint
- Once assigned to a winner it can never be given to another
- Delivery status tracked: PENDING / DELIVERED / FAILED
- Users can recover via `/accounts`

---

## File Structure

```
D3MONAG_Giveaway_Bot/
├── bot.py                 # Main bot
├── requirements.txt
├── .env.example
├── README.md
└── webapp/
    ├── index.html         # User WebApp
    ├── admin.html         # Admin WebApp
    ├── css/style.css
    └── js/
        ├── app.js
        └── admin.js
```

---

## Notes

- Bot must be **administrator** in the channel and group so it can check membership and post.
- WebApp `sendData` works only when opened as a Telegram Mini App from the bot.
- For production you can add a small Flask/FastAPI backend that shares the same `d3monag.db` and expose `/api/giveaways` — the JS already has a comment placeholder for it.
- Never post real accounts in public channels. The bot only DMs them.

---

**⛧ D3MONAG — Stay dark. Stay sharp. ⛧**
