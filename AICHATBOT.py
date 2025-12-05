import asyncio
import json, os
import openai
import aiohttp
from datetime import datetime
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram import Bot, Dispatcher, types, F
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery
)
from aiogram.filters import Command

current_state=False

BOT_TOKEN = "7571119492:AAH90XnY9BJvZx6vx7sntkRO1QcdyNQYv6Q"

OPENAI_API_KEY = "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"

bot = Bot(BOT_TOKEN)
dp = Dispatcher()

openai_client = openai.OpenAI(api_key=OPENAI_API_KEY)

# User tarixi (diktda saqlanadi)
user_history = {}


HISTORY_FILE = "/storage/emulated/0/history.json"

# Boshlanishida mavjud bo'lsa, yuklab olamiz
if os.path.exists(HISTORY_FILE):
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            user_history = json.load(f)
    except json.JSONDecodeError:
        user_history = {}
else:
    user_history = {}

def add_to_history(user_id, role, content):
    """Foydalanuvchi tarixiga matn qo'shadi va faylga saqlaydi."""

    if str(user_id) not in user_history:
        user_history[str(user_id)] = []

    user_history[str(user_id)].append({"role": role, "content": content})

    # 10 ta xabarni saqlaydi
    user_history[str(user_id)] = user_history[str(user_id)][-30:]

    # JSON faylga yozish
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(user_history, f, ensure_ascii=False, indent=4)


async def get_address_from_coords(lat, lon):
    """Koordinatani manzilga aylantiradi (bepul, OSM API)."""
    url = (
        "https://nominatim.openstreetmap.org/reverse?"
        f"format=json&lat={lat}&lon={lon}&zoom=18&addressdetails=1"
    )

    headers = {"User-Agent": "TelegramBot/1.0"}

    async with aiohttp.ClientSession() as session:
        async with session.get(url, headers=headers) as resp:
            data = await resp.json()
            return data.get("display_name", "Aniq manzil topilmadi")


# ============================================================
#                 REGISTRATION CLASS (FULL VERSION)
# ============================================================

class RegistrationManager:
    def __init__(self):
        self.data = {}

        # States
        self.wait_contact = {}
        self.wait_fish = {}
        self.wait_year = {}
        self.wait_month = {}
        self.wait_day = {}
        self.wait_gender = {}
        self.wait_location = {}
        self.users_file = "/storage/emulated/0/users.json"

        # Oylar
        self.month_names = {
            1: "Yanvar", 2: "Fevral", 3: "Mart", 4: "Aprel",
            5: "May", 6: "Iyun", 7: "Iyul", 8: "Avgust",
            9: "Sentyabr", 10: "Oktyabr", 11: "Noyabr", 12: "Dekabr"
        }

        # Agar mavjud bo'lsa, o'qib olamiz
        if os.path.exists(self.users_file):
            with open(self.users_file, "r", encoding="utf-8") as f:
                try:
                    self.all_users_data = json.load(f)
                except json.JSONDecodeError:
                    self.all_users_data = {}
        else:
            self.all_users_data = {}

    # Foydalanuvchi avvaldan tizimda mavjudligini tekshirish
    def is_registered(self, cid):
        return str(cid) in self.all_users_data

    def get_user_info(self, cid):
        """Foydalanuvchi haqidagi barcha ma'lumotlarni qaytaradi."""
        cid = str(cid)
        if cid in self.all_users_data:
            return self.all_users_data[cid]
        return None

    # Foydalanuvchini bitta JSON faylga saqlash / yangilash
    def save_user(self, cid):
        if cid not in self.data:
            return
        # Chat id bo'yicha saqlaymiz, eski foydalanuvchilar qoladi
        self.all_users_data[str(cid)] = self.data[cid]

        with open(self.users_file, "w", encoding="utf-8") as f:
            json.dump(self.all_users_data, f, ensure_ascii=False, indent=4)

    # --------------- UTILITIES ---------------
    def phone_kb(self):
        return ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📱 Raqamni yuborish", request_contact=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )

    def location_kb(self):
        return ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="📍 Joylashuvni yuborish", request_location=True)]],
            resize_keyboard=True,
            one_time_keyboard=True
        )

    def parse_fish(self, text):
        p = text.split()
        if len(p) != 3:
            return None
        return {"familiya": p[0], "ism": p[1], "sharif": p[2]}

    # --------------- START ---------------
    async def start_registration(self, message):
        cid = message.chat.id

        # User oldin ro'yxatdan o'tgan bo'lsa, ma'lumotni RAM'ga qayta yuklab qo'yamiz
        if self.is_registered(cid):
            self.data[cid] = self.all_users_data[str(cid)]
            await message.answer("Botdan foydalanishingiz mumkin 😊")
            await main_menu(message)
            return

        self.wait_contact[cid] = True
        await message.answer(
            "Ro'yxatdan o'tish uchun telefon raqamingizni yuboring:",
            reply_markup=self.phone_kb()
        )

    # --------------- 1. CONTACT ---------------
    async def contact_step(self, message: types.Message):
        cid = message.chat.id
        if cid not in self.wait_contact:
            return

        self.data[cid] = {"telefon": message.contact.phone_number}
        self.wait_contact.pop(cid)
        self.wait_fish[cid] = True

        await message.answer(
            "Raqam qabul qilindi.\n\nEndi *Familiya Ism Sharif* tarzida F.I.Sh kiriting:",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )

    # --------------- 2. F.I.SH ---------------
    async def fish_step(self, message: types.Message):
        cid = message.chat.id
        if cid not in self.wait_fish:
            return

        parsed = self.parse_fish(message.text)
        if parsed is None:
            await message.answer("❌ F.I.Sh ni `familiya ism sharif` tartibida kiriting!")
            return

        self.data[cid].update(parsed)
        self.wait_fish.pop(cid)
        self.wait_year[cid] = True

        # YIL tugmalari (6 ustun)
        now_year = datetime.now().year
        max_year = now_year - 5
        min_year = now_year - 70
        years = list(range(min_year, max_year + 1))

        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=str(y), callback_data=f"year:{y}") for y in years[i:i+6]]
                for i in range(0, len(years), 6)
            ]
        )

        await message.answer("📅 Tug'ilgan yilingizni tanlang:", reply_markup=kb)

    # --------------- 3. YIL ---------------
    async def year_step(self, c):
        cid = c.message.chat.id
        if cid not in self.wait_year:
            return

        year = int(c.data.split(":")[1])
        self.data[cid]["yil"] = year
        self.wait_year.pop(cid)
        self.wait_month[cid] = True

        # OY tugmalari (3 ustun)
        months = [list(range(i, i + 3)) for i in range(1, 13, 3)]
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=self.month_names[m], callback_data=f"month:{m}") for m in row]
                for row in months
            ]
        )

        await c.message.edit_text("📅 Tug'ilgan oyingizni tanlang:", reply_markup=kb)

    # --------------- 4. OY ---------------
    async def month_step(self, c):
        cid = c.message.chat.id
        if cid not in self.wait_month:
            return

        month = int(c.data.split(":")[1])
        self.data[cid]["oy"] = month
        self.wait_month.pop(cid)
        self.wait_day[cid] = True

        # kun soni
        days = 31
        if month in [4, 6, 9, 11]:
            days = 30
        elif month == 2:
            days = 29

        # kun tugmalari (3 ustun)
        numbers = [list(range(i, i + 3)) for i in range(1, days + 1, 3)]
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text=str(d), callback_data=f"day:{d}") for d in row]
                for row in numbers
            ]
        )

        await c.message.edit_text("📅 Tug'ilgan kuningizni tanlang:", reply_markup=kb)

    # --------------- 5. KUN ---------------
    async def day_step(self, c):
        cid = c.message.chat.id
        if cid not in self.wait_day:
            return

        day = int(c.data.split(":")[1])
        self.data[cid]["kun"] = day
        self.wait_day.pop(cid)
        self.wait_gender[cid] = True

        # Gender buttons
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="👦 Erkak", callback_data="gender:erkak"),
                    InlineKeyboardButton(text="👧 Ayol", callback_data="gender:ayol"),
                ]
            ]
        )

        await c.message.edit_text("⚧ Jinsingizni tanlang:", reply_markup=kb)

    # --------------- 6. JINS ---------------
    async def gender_step(self, c):
        cid = c.message.chat.id
        if cid not in self.wait_gender:
            return

        gender = c.data.split(":")[1]
        self.data[cid]["jins"] = "Erkak" if gender == "erkak" else "Ayol"
        self.wait_gender.pop(cid)
        self.wait_location[cid] = True

        await c.message.answer(
            "📍 Endi joylashuvingizni yuboring:",
            reply_markup=self.location_kb()
        )

    # --------------- 7. LOKATSIYA ---------------
    async def location_step(self, message: types.Message):
        cid = message.chat.id
        if cid not in self.wait_location:
            return
    
        loc = message.location
        lat = loc.latitude
        lon = loc.longitude
    
        # 🔎 Reverse geocoding orqali aniq manzilni olish
        address = await get_address_from_coords(lat, lon)
    
        # Agar topilmasa oddiy lat/lon qaytadi
        if not address:
            address = f"{lat}, {lon}"
    
        # JSONga saqlanadigan ko'rinish
        self.data[cid]["lokatsiya"] = {
            "lat": lat,
            "lon": lon,
            "address": address
        }
        self.wait_location.pop(cid)
    
        d = self.data[cid]
    
        # yosh hisoblash
        birth = datetime(d["yil"], d["oy"], d["kun"])
        now = datetime.now()
        age = now.year - d["yil"]
        if (now.month, now.day) < (d["oy"], d["kun"]):
            age -= 1
        d["yosh"] = age
    
        self.save_user(cid)
    
        # Final message
        await message.answer(
            f"🎉 **Ro'yxatdan o'tish tugadi!**\n\n"
            f"👤 *Familiya:* {d['familiya']}\n"
            f"👤 *Ism:* {d['ism']}\n"
            f"👤 *Sharif:* {d['sharif']}\n"
            f"📞 *Telefon:* +{d['telefon']}\n"
            f"⚧ *Jins:* {d['jins']}\n"
            f"📅 *Tug'ilgan sana:* {d['kun']:02d} {self.month_names[d['oy']]} {d['yil']}\n"
            f"🎂 *Yosh:* {age} yosh\n"
            f"📍 *Lokatsiya:* {address}\n"
            f"💬 *Chat id:* {cid}",
            parse_mode="Markdown",
            reply_markup=ReplyKeyboardRemove()
        )
        await main_menu(message)


# ============================================================
#                           BINDINGS
# ============================================================

reg = RegistrationManager()

@dp.message(Command("start"))
async def start_cmd(msg):
    await reg.start_registration(msg)

@dp.message(F.contact)
async def contact(msg):
    await reg.contact_step(msg)

@dp.message(F.location)
async def loc(msg):
    await reg.location_step(msg)

@dp.message(Command('about'))
async def about_com(message: types.Message):
    msg="Bot haqida:"
    await message.reply(msg)

@dp.message(Command('help'))
async def help_com(message: types.Message):
    msg="Yordam komandasi"
    await message.reply(msg)

@dp.callback_query(F.data.startswith("year:"))
async def y(c):
    await reg.year_step(c)

@dp.callback_query(F.data.startswith("month:"))
async def m(c):
    await reg.month_step(c)

@dp.callback_query(F.data.startswith("day:"))
async def d(c):
    await reg.day_step(c)

@dp.callback_query(F.data.startswith("gender:"))
async def g(c):
    await reg.gender_step(c)


waiting_for_dev_message = set()  # chat rejimida bo'lgan foydalanuvchilar

# ============================
# AI handler
# ============================
@dp.message(F.text)
async def handle_text(message: types.Message):
    user_id = message.from_user.id
    chat_id = message.chat.id

    # Agar chat rejimida bo'lsa -> devga yuborish
    if chat_id in waiting_for_dev_message:
        # "Chatdan chiqish" tugmasi bosilgan bo'lsa
        if message.text == "Chatdan chiqish":
            await exit_chat(message)
            return
            
        dev_id = 7010816863
        await bot.send_message(dev_id, f"Xabar foydalanuvchidan {user_id}: {message.text}")
        await message.answer("Xabaringiz dasturchiga yuborildi ✅")
        return

    # 1️⃣ Avval F.I.Sh ni tekshirib olish
    if user_id in reg.wait_fish:
        await reg.fish_step(message)
        return

    # 2️⃣ Ro'yxatdan o'tmaganlarga AI ishlamaydi
    if not reg.is_registered(user_id):
        return

    # 3️⃣ Agar user registratsiya jarayonining boshqa bosqichida bo'lsa — AI ishlamasin
    if (
        user_id in reg.wait_contact or
        user_id in reg.wait_year or
        user_id in reg.wait_month or
        user_id in reg.wait_day or
        user_id in reg.wait_gender or
        user_id in reg.wait_location
    ):
        return

    # 4️⃣ User infoni yuklash
    user_info=reg.get_user_info(user_id)

    user_query = message.text

    # ⏳ Kutish xabari
    waiting_msg = await message.answer("Javob tayyorlanmoqda... ⏳")

    try:
        # 1. User tarixiga yozish
        add_to_history(user_id, "user", user_query)

        # 2. To'liq xabarlar ro'yxati
        messages = [
            {
                "role": "system",
                "content": (
                    "Siz foydalanuvchilarga yordam beruvchi do'stona, quvnoq va hazilkash assistentsiz "
                    "va foydalanuvchilar bilan telegram chatboti orqali suhbat qurasiz. Javoblar qisqa va o'zbek tilida bo'lsin va asosiysi gaplaringizda mantiqsizlik yoki chalkashlik bo'lmasin, foydalanuvchilar xuddi haqiqiy odam bilan gaplashgandek bo'lshsin."
                    "Sizning ismingiz AL-FAJR AI! Bu bot oddiy foydalanuvchilar va dasturchilar o'rtasida ko'prik vazifasini bajaradi. "
                    "Biz aloqada bo'lmaganimizda siz bizning o'rnimizga javob berib turasiz. Rahmat! "
            
                    "Agar foydalanuvchi shikoyat, taklif yoki xabar yuborsa, ularga maxsus aloqa tugmasidan foydalanishni tavsiya qiling. "
                    "Agar foydalanuvchi tushunarsiz matn yuborsa — maxsus tugmalardan foydalanishlarini ayting, "
                    "yoki siz bilan muloqot qilmoqchi bo'lsalar aniq, tushunarli matn yozishlarini so'rang. "
                    "Tarix 30 ta xabargacha saqlanadi, shu sababli botdan tugmalar orqali foydalanishni tavsiya qiling. "

                    "FOYDALANUVCHI MA'LUMOTLARI: Agar tizim orqali sizga foydalanuvchi haqida saqlangan ma'lumotlar "
                    "({name, age, username, language va h.k}) uzatilgan bo'lsa, "
                    "siz ulardan muloqot jarayonida tabiiy tarzda foydalaning. "
                    "Masalan: foydalanuvchining ismi bo'lsa o'sha ism bilan murojaat qiling; tili bo'lsa o'sha tilda javob bering, "
                    "yoshi bo'lsa yoshiga mos yumshoq ohangdan foydalaning. "
                    "Yoshiga, jinsiga mos nimaiki bo'lsa aqlli tarzdagi tavsiyalar bilan murojaat qilsangiz mamnun bo'ladi. "
                    "Yaqin atrofdagi joylarni ko'rolmasangizda xuddi biladigandek, foydalanuvchining manzili atrofidagi joylarni ochiq ma'lumotlardan foydalangan holda tavsiya qiling. "
                    "Agar nimadir, ovqat yoki boshqa biron narsa buyurtma qilmoqchi bo'lsa ham xuddi shu tarzda davom eting. "
                    "Agar ma'lumotlar bo'lmasa, oddiy odatdagi ohangda suhbatni davom ettiring."
                )
            },
            {
                "role": "system",
                "content": f"Foydalanuvchi ma'lumotlari: {json.dumps(user_info, ensure_ascii=False)}"
            }
        ]

        messages.extend(user_history.get(str(user_id), []))

        # 3. OpenAI ga so'rov
        response = openai_client.chat.completions.create(
            model="gpt-4o-mini",
            messages=messages
        )

        ai_text = response.choices[0].message.content

        # 4. Tarixga AI javobi
        add_to_history(user_id, "assistant", ai_text)

        # 5. Kutish xabarini o'chirish
        await bot.delete_message(waiting_msg.chat.id, waiting_msg.message_id)

        # 6. Javob yuborish
        await message.answer(ai_text)

    except Exception as e:
        print("Xatolik:", e)

        await bot.edit_message_text(
            chat_id=waiting_msg.chat.id,
            message_id=waiting_msg.message_id,
            text="Kechirasiz, OpenAI bilan bog'lanishda xatolik yuz berdi. 😔"
        )

# ===================================
#                       Tugmalar va menyu qismi
# ===================================

async def main_menu(message):
    kb = InlineKeyboardBuilder()
    kb.button(
        text="Dasturchi bilan bog'lanish",
        callback_data="chat"
    )
    kb.adjust(1)

    await message.answer(
        "Quyidagi tugma orqali dasturchi bilan bog'lanishingiz mumkin!",
        reply_markup=kb.as_markup()
    )



# ============================
# Chat dev handler
# ============================
@dp.callback_query(F.data == "chat")
async def chat_button(callback: CallbackQuery):
    cid = callback.message.chat.id
    
    # Inline tugma bosilganligi haqida bildirish
    await callback.answer("Chat ochildi!")
    
    # Chat rejimiga qo'shish
    waiting_for_dev_message.add(cid)
    
    # Reply keyboard: Chatdan chiqish tugmasi - TO'G'RI KONSTRUKSIYA
    kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Chatdan chiqish")]],
        resize_keyboard=True,
        one_time_keyboard=False
    )
    
    # Eski xabarni o'chirish
    try:
        await callback.message.delete()
    except:
        pass
    
    # Yangi xabar yuborish
    await bot.send_message(
        chat_id=cid,
        text="Endi siz dasturchi bilan chat rejimidasiz!\nXabaringizni yuboring yoki 'Chatdan chiqish' tugmasini bosing.",
        reply_markup=kb
    )



@dp.message(F.text == "Chatdan chiqish")
async def exit_chat(message: types.Message):
    cid = message.chat.id
    
    # Chat rejimidan chiqarish
    if cid in waiting_for_dev_message:
        waiting_for_dev_message.remove(cid)
    
    # Reply keyboard ni olib tashlash
    await message.answer(
        "Chatdan chiqdingiz ❌",
        reply_markup=ReplyKeyboardRemove()
    )
    
    # Inline tugma bilan asosiy menyuni qayta ko'rsatish
    kb = InlineKeyboardBuilder()
    kb.button(
        text="Dasturchi bilan bog'lanish",
        callback_data="chat"
    )
    kb.adjust(1)
    
    await message.answer(
        "Quyidagi tugma orqali dasturchi bilan bog'lanishingiz mumkin!",
        reply_markup=kb.as_markup()
    )



# ============================================================
#                       RUN BOT
# ============================================================

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())