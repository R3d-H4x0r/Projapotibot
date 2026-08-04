import asyncio
import logging
import csv
import os
import time
import random
from datetime import datetime
from threading import Thread

import aiohttp
from flask import Flask
from aiogram import Bot, Dispatcher, F, types
from aiogram.filters import CommandStart, Command, ChatMemberUpdatedFilter, IS_MEMBER, IS_NOT_MEMBER, ADMINISTRATOR
from aiogram.types import (
    ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, ChatMemberUpdated
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.enums import ParseMode
from aiogram.client.default import DefaultBotProperties
from motor.motor_asyncio import AsyncIOMotorClient
from aiogram.exceptions import TelegramConflictError

# ==========================================
# ⚙️ কনফিগারেশন
# ==========================================
BOT_TOKEN = "8885404913:AAHd6zU_w2jLIQp6Gfg4uwkzIF6GsjXaq6g"
BOT_USERNAME = "YourBotUsername" # ⚠️ এখানে আপনার বটের ইউজারনেম দিন (যেমন: Zarifa_bot)
ADMIN_IDS = [8272050428, 5552260958]  
MONGO_URI = "mongodb+srv://zarifaisrat:zarifa69@zarifa.etlbzwr.mongodb.net/?appName=Zarifa"

WELCOME_IMAGE_URL = "https://graph.org/file/40a02a153ab47ab3e2599-0245f251da6f714be1.jpg"

# ==========================================
# 🗄️ ডাটাবেস ও ফ্লাস্ক সেটআপ
# ==========================================
db_client = AsyncIOMotorClient(MONGO_URI)
db = db_client["ZarifaWorld"]
users_col = db["users"]
msgs_col = db["messages"]
groups_col = db["groups"] # নতুন: গ্রুপের ডাটাবেস

app = Flask(__name__)
@app.route('/')
def home():
    return "🚀 Zarifa Proxy Support Bot is Running 24/7!"

def run_server():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

async def keep_awake():
    port = os.environ.get("PORT", 8080)
    url = f"http://127.0.0.1:{port}/"
    while True:
        await asyncio.sleep(600)  
        try:
            async with aiohttp.ClientSession() as session:
                await session.get(url)
        except Exception as e:
            logging.error(f"Keep-awake ping failed: {e}")

# ==========================================
# 🤖 বট এবং ডিসপ্যাচার সেটআপ
# ==========================================
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

class AdminStates(StatesGroup):
    waiting_for_broadcast = State()

user_msg_times = {}

def main_keyboard():
    kb = [
        [KeyboardButton(text="💎 Our Services"), KeyboardButton(text="📞 Contact Admin")]
    ]
    return ReplyKeyboardMarkup(keyboard=kb, resize_keyboard=True)

def admin_dashboard_keyboard():
    kb = [
        [InlineKeyboardButton(text="📊 Total Users", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📢 Broadcast", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="💾 Backup Users (CSV)", callback_data="admin_backup")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=kb)

# ==========================================
# ১. স্টার্ট কমান্ড এবং পিন মেসেজ
# ==========================================
@dp.message(CommandStart())
async def start_command(message: types.Message):
    if message.chat.type != "private":
        return

    user = message.from_user
    
    existing_user = await users_col.find_one({"_id": user.id})
    if not existing_user:
        await users_col.insert_one({
            "_id": user.id,
            "name": user.full_name,
            "username": user.username,
            "joined_at": datetime.now(),
            "is_banned": False,
            "added_groups": 0 # গ্রুপ কাউন্টার
        })
        for admin_id in ADMIN_IDS:
            try:
                await bot.send_message(admin_id, f"🔔 <b>New User Alert:</b>\n👤 Name: {user.full_name}\n🆔 ID: <code>{user.id}</code>")
            except: pass

    if existing_user and existing_user.get("is_banned"): return

    welcome_text = (
        "✨ <b>Welcome To Zarifa Israt World</b> ✨\n"
        "<i>“আপনার ভিতরে লুকিয়ে থাকা ফ্যান্টাসি এক্সপ্লোর করুন আমার সাথে”</i> 🦋\n\n"
        "📌 <b>সার্ভিস সম্পর্কিত গুরুত্বপূর্ণ নিয়মাবলী:</b>\n\n"
        "💙 <b>পেইড সার্ভিস:</b> আমি শুধুমাত্র পেইড সার্ভিস দেই। ফ্রি সার্ভিস বা ফালতু কথা বলতে ইনবক্সে আসবেন না। පেমেন্ট ছাড়া কোনো সার্ভিস বা ডেমো দেয়া হয় না। 💵🔓\n"
        "💙 <b>ফেস পলিসি:</b> আমি ফেস দেখিয়ে কাজ করি না। এখানে আপনার এবং আমার গোপনীয়তা সম্পূর্ণভাবে রক্ষা করা হয়! 🟡\n"
        "💙 <b>ভার্চুয়াল সার্ভিস:</b> আমি কোনো রিয়াল সার্ভিস দেই না, এটি শুধুমাত্র ভার্চুয়াল এনজয়মেন্ট। 😶‍🌫️😙\n\n"
        "📩 শুধুমাত্র সিরিয়াস হলে তবেই ইনবক্স করুন, অযথা ফালতু সময় নষ্ট করবেন না।\n"
        "⭐️ ধন্যবাদ! 🌺 🌸"
    )
    
    try:
        await bot.send_photo(chat_id=message.chat.id, photo=WELCOME_IMAGE_URL, caption=welcome_text, reply_markup=main_keyboard())
    except Exception as e:
        await message.answer(welcome_text, reply_markup=main_keyboard())

    # পিন মেসেজ এবং গ্রুপ এড বাটন
    free_service_text = (
        "🎁 <b>৫ মিনিট ফ্রী সার্ভিস পেতে চান?</b>\n\n"
        "নিচের <b>'Free Service'</b> বাটনে ক্লিক করে আমাকে ৫টি গ্রুপে অ্যাড করুন এবং কল দিন! 💖"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Free Service (Add to Group)", url=f"https://t.me/{BOT_USERNAME}?startgroup=true")]
    ])
    
    pin_msg = await message.answer(free_service_text, reply_markup=kb)
    try:
        await bot.pin_chat_message(chat_id=message.chat.id, message_id=pin_msg.message_id)
    except: pass


# ==========================================
# ২. গ্রুপ ট্র্যাকিং সিস্টেম
# ==========================================
@dp.my_chat_member(ChatMemberUpdatedFilter(IS_NOT_MEMBER >> IS_MEMBER))
async def bot_added_to_group(event: ChatMemberUpdated):
    chat_id = event.chat.id
    is_admin = event.new_chat_member.status == "administrator"
    
    await groups_col.update_one(
        {"_id": chat_id},
        {"$set": {"title": event.chat.title, "is_admin": is_admin, "added_at": datetime.now()}},
        upsert=True
    )

@dp.my_chat_member(ChatMemberUpdatedFilter(IS_MEMBER >> IS_NOT_MEMBER))
async def bot_removed_from_group(event: ChatMemberUpdated):
    await groups_col.delete_one({"_id": event.chat.id})

@dp.my_chat_member(ChatMemberUpdatedFilter(IS_MEMBER >> ADMINISTRATOR))
async def bot_promoted(event: ChatMemberUpdated):
    await groups_col.update_one({"_id": event.chat.id}, {"$set": {"is_admin": True}})


# ==========================================
# ৩. অটোমেটিক পোস্ট লুপ (ব্যাকগ্রাউন্ড টাস্ক)
# ==========================================
async def auto_post_to_admin_groups():
    text = "🔥 যারা যারা সল্প মূল্যে ভিডিও কল সার্ভিস নিবা, জলদি ইনবক্স করো। সব খুলে বসে আছি, আউট করতে মন চাচ্ছে 💦🥵"
    while True:
        await asyncio.sleep(1800) # 1800 সেকেন্ড = 30 মিনিট
        admin_groups = await groups_col.find({"is_admin": True}).to_list(length=None)
        for group in admin_groups:
            try:
                await bot.send_message(group["_id"], text)
                await asyncio.sleep(1) # স্প্যাম লিমিট থেকে বাঁচতে
            except: pass

async def random_group_broadcast():
    random_messages = [
        "ভাইরাল ভিডিও গ্রুফের জন্য ইনbox** 🔞",
        "👩‍❤️‍👨 **রিয়েল কাপল গ্রুফের জন্য ইনbox** 💌",
        "✅ **ভেরিফাইড কাপল গ্রুফের জন্য ইনbox** 💯",
        "💑 **রিয়েল কাপল ঘ্রুপে এড হতে ম্যাছেজ করো** 🚀",
        "🎁 **ফ্রী গ্রুফ লাগলে ইনbox** 🏃‍♂️💨",
        "💬 **কাপল আড্ডা গ্রুফে এড হতে ইনbox** ✨",
        "ফ্রী আছো কেউ ? 👀",
        "মিরপুরের কেউ আছো এখানে 🙋‍♀️",
        "বনানির কেউ আছো 🌸",
        "প্রচুর H*T হয়ে আছে ,কেউ ঠান্ডা করে দিবা 💦🔥",
        "কি অবস্থা সবার 💖",
        "কেউ আছো ভিডি*ও কলে কথা বলার মতো 🎥💋",
        "লেসবিয়ান কেউ আছো 👩‍❤️‍💋‍👩"
    ]
    while True:
        await asyncio.sleep(3600) # প্রতি ১ ঘন্টা পর পর র‍্যান্ডম মেসেজ (আপনার ইচ্ছেমতো সময় বদলাতে পারেন)
        all_groups = await groups_col.find({}).to_list(length=None)
        for group in all_groups:
            try:
                msg = random.choice(random_messages)
                await bot.send_message(group["_id"], msg)
                await asyncio.sleep(2)
            except: pass


# ==========================================
# ৪. গ্রুপে অটো রিপ্লাই সিস্টেম
# ==========================================
@dp.message(F.chat.type.in_({"group", "supergroup"}))
async def group_message_handler(message: types.Message):
    if not message.text: return
    text = message.text.lower()
    
    if "কোন মেয়ে আছো" in text or "মেয়ে আছো" in text:
        await message.reply("হুম আছি তো বেবি 🙈💖")
    elif "ফ্রী মাইন্ডের কেউ আছো" in text or "ফ্রি মাইন্ড" in text:
        await message.reply("হুম্ 💋, বাসা কোথায় তোমার? 👀")


# ==========================================
# ৫. অ্যাডমিন কমান্ড ও প্যানেল
# ==========================================
@dp.message(Command("admin"))
async def admin_panel(message: types.Message):
    if message.from_user.id not in ADMIN_IDS: return
    await message.answer("👑 <b>Welcome to Admin Dashboard</b>", reply_markup=admin_dashboard_keyboard())

@dp.callback_query(F.data.startswith("admin_"))
async def admin_callback(call: types.CallbackQuery, state: FSMContext):
    if call.from_user.id not in ADMIN_IDS: return
    action = call.data.split("_")[1]

    if action == "stats":
        total_users = await users_col.count_documents({})
        total_groups = await groups_col.count_documents({})
        await call.answer()
        await bot.send_message(call.from_user.id, f"📊 <b>Total Users:</b> {total_users}\n👥 <b>Total Groups:</b> {total_groups}")

    elif action == "broadcast":
        await call.answer()
        await bot.send_message(call.from_user.id, "📢 <b>Broadcast Mode:</b>\nমেসেজ পাঠান। বাতিল করতে /cancel লিখুন।")
        await state.set_state(AdminStates.waiting_for_broadcast)

    elif action == "backup":
        await call.answer("Generating CSV...")
        users = await users_col.find({}).to_list(length=None)
        filename = "users_backup.csv"
        with open(filename, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(["User ID", "Name", "Username", "Joined At"])
            for u in users:
                writer.writerow([u["_id"], u.get("name"), u.get("username"), u.get("joined_at")])
        doc = FSInputFile(filename)
        await bot.send_document(call.from_user.id, doc, caption="💾 <b>Backup</b>")
        os.remove(filename)

@dp.message(AdminStates.waiting_for_broadcast)
async def process_broadcast(message: types.Message, state: FSMContext):
    if message.text == "/cancel":
        await state.clear()
        await message.answer("🚫 Cancelled.")
        return
    users = await users_col.find({"is_banned": False}).to_list(length=None)
    success, fail = 0, 0
    await message.answer("⏳ <b>Broadcasting...</b>")
    for u in users:
        try:
            await bot.copy_message(chat_id=u["_id"], from_chat_id=message.from_user.id, message_id=message.message_id)
            success += 1
            await asyncio.sleep(0.05)
        except: fail += 1
    await state.clear()
    await message.answer(f"✅ <b>Done!</b>\n✔️ {success} ❌ {fail}")


# ==========================================
# ৬. সাধারণ ইউজার মেসেজ এবং প্রক্সি সিস্টেম
# ==========================================
async def is_spamming(user_id):
    now = time.time()
    if user_id not in user_msg_times: user_msg_times[user_id] = []
    user_msg_times[user_id] = [t for t in user_msg_times[user_id] if now - t <= 15]
    user_msg_times[user_id].append(now)
    return len(user_msg_times[user_id]) > 5

@dp.message(F.text & F.chat.type == "private")
async def user_message_handler(message: types.Message, state: FSMContext):
    user_id = message.from_user.id
    
    # অ্যাডমিন প্রক্সি রিপ্লাই
    if user_id in ADMIN_IDS and message.reply_to_message:
        replied_msg_id = message.reply_to_message.message_id
        msg_data = await msgs_col.find_one({"admin_msg_id": replied_msg_id, "admin_id": user_id})
        if msg_data:
            target_user_id = msg_data["user_id"]
            try:
                await bot.copy_message(chat_id=target_user_id, from_chat_id=user_id, message_id=message.message_id)
                await message.reply("✅ <b>Sent!</b>")
            except:
                await message.reply("❌ <b>Failed!</b> Blocked by user.")
            return

    user = await users_col.find_one({"_id": user_id})
    if user and user.get("is_banned"): return

    if user_id not in ADMIN_IDS:
        if await is_spamming(user_id):
            await message.reply("⚠️ <b>Warning!</b> স্প্যাম করবেন না! 🛑")
            return

    text = message.text.lower()
    
    if text == "💎 our services":
        await message.answer("🚀 <b>Our Premium Services:</b>\n1️⃣ Audio Call\n2️⃣ Video Call\n3️⃣ Sex Chat")
        return
    elif text == "📞 contact admin":
        await message.answer("💬 আমাকে এখানে মেসেজ করুন, আমি রিপ্লাই দিচ্ছি। 💋")
        return
    elif text in ["hi", "hello", "hey"]:
        await message.answer("💖 হ্যালো! আমি Zarifa Israt. তুমি কেমন আছো বেবি? 🦋")
        return
    elif text in ["kemon aso", "kemon aso?", "কেমন আছো"]:
        await message.answer("✨ আমি অনেক ভালো আছি! তুমি কেমন আছো? 💋")
        return
    elif "সাইজ" in text or "size" in text:
        await message.answer("🔥 এসব সিক্রেট জানতে পেইড সার্ভিসে আসতে হবে বেবি! ইনবক্সে মেসেজ দাও 💦🍑")
        return

    # লাইভ চ্যাট প্রক্সি (User -> Admin)
    if user_id not in ADMIN_IDS:
        for admin_id in ADMIN_IDS:
            try:
                info_msg = await bot.send_message(admin_id, f"📩 <b>From:</b> {message.from_user.full_name}\n🆔 <code>{user_id}</code>")
                fwd_msg = await bot.forward_message(chat_id=admin_id, from_chat_id=user_id, message_id=message.message_id)
                await msgs_col.insert_one({"admin_msg_id": fwd_msg.message_id, "admin_id": admin_id, "user_id": user_id})
            except: pass


# ==========================================
# 🚀 মেইন রানার (Main Runner)
# ==========================================
async def main():
    logging.basicConfig(level=logging.INFO)
    
    Thread(target=run_server, daemon=True).start()
    asyncio.create_task(keep_awake())
    
    # অটো পোস্ট লুপ চালু করা
    asyncio.create_task(auto_post_to_admin_groups())
    asyncio.create_task(random_group_broadcast())
    
    print("🤖 Bot is starting...")
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    except TelegramConflictError:
        logging.error("❌ Conflict Error!")

if __name__ == "__main__":
    asyncio.run(main())
