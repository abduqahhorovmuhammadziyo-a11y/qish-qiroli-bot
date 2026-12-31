# 🐉 Shadow of the Dragon: Westeros (Full Edition)

*Game of Thrones / House of the Dragon* va *Assassin's Creed* atmosferasidagi o'zbek tilidagi Telegram MMO Strategiya & Assasin RPG boti + interaktiv **Leaflet.js Telegram Mini App**.

## Yangi tizimlar
- **Majburiy Obuna:** Bot ishlatishdan oldin **Syujet Kanali** va **Muhokama Guruhi**ga a'zolik tekshiriladi (`check_subscription`).
- **Avtomatik Xronikalar (`utils/chronicles.py`):** Temir Taxt egallanganda, premium ajdarho qo'lga kiritilganda, muvaffaqiyatli suiqasd va yangi ittifoq ochilganda `PLOT_CHANNEL_ID` kanaliga badiiy postlar joylanadi.
- **Telegram Menu WebApp tugmasi:** Chatning pastki chap `Menu` tugmasi to'g'ridan-to'g'ri `WEBAPP_URL` ni ochadi.
- **Interaktiv Mini App (4 ta bo'lim):**
  1. `🗺️ Xarita` — `Leaflet.js` (`CRS.Simple`) zoom/pan haqiqiy Vesteros xaritasi, 15 mashhur qal'a, Temir Taxt, bulut/tuman effekti, qal'a ustida **Josuslik** va **Suiqasd**.
  2. `🏰 Qal'a & Gildiya` — soliq yig'ish (oltin tanga animatsiyasi), binolar upgrade, qo'shin yollash, josus/qotil yollash.
  3. `🐉 Ajdarholar` — mening ajdarholarim, level-up, oltin va karta orqali gigant ajdarholar.
  4. `👑 Taxt & Ittifoqlar` — Taxtga yurish, Top-20 reyting, ittifoqlar boshqaruvi.

## Muhim eslatma (Admin huquqi)
> Botni **Syujet kanali** (`PLOT_CHANNEL_ID`) va **Muhokama guruhiga** (`CHAT_GROUP_ID`) **Administrator** qilib qo'shing — aks holda majburiy obuna tekshiruvi (`get_chat_member`) va avtomatik xronika postlari ishlamaydi!

## Railway / Server O'zgaruvchilari (`.env`)
- `BOT_TOKEN`
- `BOT_USERNAME` (masalan: `dance_of_the_dragons_bot`)
- `ADMIN_ID`
- `PLOT_CHANNEL_ID`, `PLOT_CHANNEL_URL`
- `CHAT_GROUP_ID`, `CHAT_GROUP_URL`
- `PAYMENT_CARD_NUMBER`, `PAYMENT_CARD_HOLDER`
- `WEBAPP_URL` (Railway'da `RAILWAY_PUBLIC_DOMAIN` avtomatik olinadi)

## Ishga tushirish
```powershell
pip install -r requirements.txt
python main.py
```
