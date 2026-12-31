# 🐉 Shadow of the Dragon: Westeros (1–4 Bosqichlar)

*Game of Thrones / House of the Dragon* va *Assassin's Creed* atmosferasidagi o'zbek tilidagi Telegram MMO Strategiya & Assasin RPG boti + Telegram Mini App.

## Imkoniyatlar
- **1-bosqich:** FSM ro'yxatdan o'tish (15 mashhur xonadon yoki shaxsiy sulola), qal'a/binolar/soliq yig'ish, qo'shin yollash, Qirollik Bandargohi (Temir Taxt), Sezon Reytingi, soatlik energiya tiklanishi.
- **2-bosqich (Assasinlar va Ittifoqlar):**
  - Josus (`200 🪙`) va Qotil (`500 🪙`) yollash, Qarshi Razvedka kuchaytirish.
  - Razvedka va 3 xil Suiqasd (Xazinani o'g'irlash, Sarkardani yo'q qilish, Ajdarho boqchisiga suiqasd).
  - Ittifoqlar: `Qoralar`, `Yashillar`, **Yangi ittifoq ochish (`5,000 🪙`)**, ittifoqdoshga hujum qila olmaslik va oltin yordam (tribute).
- **3-bosqich (Ajdarholar Do'koni va Karta Donati):**
  - 4 ta oltin ajdarho (`Arrax`, `Moondancer`, `Vermax`, `Syrax`).
  - 4 ta premium gigant ajdarho (`Caraxes`, `Vermithor`, `Cannibal`, `Vhagar`).
  - Chek rasmi/PDF yuborish → Admin `approve_pay_{id}` / `reject_pay_{id}` tugmalari bilan tasdiqlashi.
- **4-bosqich (Telegram Mini App):**
  - `FastAPI` backend: `/api/state?user_id={id}`, `/api/dragons`, `/api/health`.
  - Interaktiv Vesteros xaritasi, Ajdarholar Galereyasi va Sezon Reytingi (Dark Fantasy UI).

## Ishga tushirish
1. Kutubxonalarni o'rnatish:
   ```powershell
   pip install -r requirements.txt
   ```
2. `.env.example` dan `.env` yarating va sozlang:
   ```powershell
   Copy-Item .env.example .env
   ```
   `.env` ichida `BOT_TOKEN`, `ADMIN_ID`, `PAYMENT_CARD_NUMBER`, `PAYMENT_CARD_HOLDER`, `WEBAPP_URL` ni kiriting.
3. Bot va FastAPI serverni birga ishga tushirish:
   ```powershell
   python main.py
   ```
   Server default holatda `http://0.0.0.0:8000` da ochiladi.

## Local test uchun Mini App (ngrok)
1. Boshqa terminalda:
   ```powershell
   ngrok http 8000
   ```
2. Ngrok bergan `https://...ngrok-free.app` havolasini `.env` dagi `WEBAPP_URL` ga yozing va `python main.py` ni qayta ishga tushiring.
3. Bot asosiy menyusida `[🗺️ Vesteros Xaritasi (Mini App)]` tugmasi paydo bo'ladi.

## Serverda ishga tushirish
- `WEBAPP_URL=https://sizning-domeningiz.uz` qilib qo'ying va Nginx orqali `127.0.0.1:8000` ga HTTPS reverse proxy ulang.
