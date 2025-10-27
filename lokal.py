import os
import requests
import sqlite3
import random
from datetime import datetime
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder, CommandHandler, MessageHandler,
    ContextTypes, filters
)

# === Load ENV ===
load_dotenv()
TOKEN = os.getenv("TELEGRAM_TOKEN")
GROQ_KEY = os.getenv("GROQ_API_KEY")

# === Database ===
conn = sqlite3.connect("data.db", check_same_thread=False)
cur = conn.cursor()
cur.execute("""
CREATE TABLE IF NOT EXISTS knowledge (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question TEXT,
    answer TEXT,
    created_at TEXT
)
""")
conn.commit()

# === Variabel Global ===
known_users = set()
user_modes = {}
user_states = {}
temp_data = {}

# === Fungsi bantu ===
def find_by_keyword(keyword):
    cur.execute("SELECT question, answer FROM knowledge WHERE question LIKE ?", (f"%{keyword}%",))
    rows = cur.fetchall()
    if not rows:
        return None
    return "\n\n".join([f"❓ *{q}*\n💬 {a}" for q, a in rows])

def save_to_db(question, answer):
    cur.execute("INSERT INTO knowledge (question, answer, created_at) VALUES (?, ?, ?)",
                (question, answer, datetime.now().isoformat()))
    conn.commit()

def ask_groq(prompt):
    try:
        res = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.1-8b-instant",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7
            },
            timeout=20
        )
        data = res.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception as e:
        return f"⚠️ Gagal menghubungi AI gratis: {e}"

# === Fungsi AI Lokal Trainer ===
def local_ai_response(prompt):
    """Simulasi kecerdasan buatan lokal (tanpa API)"""
    generic_responses = [
        "Coba jelaskan ulang dengan kata lain, mungkin aku bisa bantu lebih tepat.",
        "Hmm, dari yang aku tahu, biasanya hal itu tergantung pada konteksnya.",
        "Baik, dari data yang ada aku simpulkan bahwa itu berhubungan dengan operasional toko.",
        "Kalau dilihat dari pola umum, kemungkinan besar jawabannya seperti itu.",
        "Menarik, sepertinya itu mirip dengan kasus yang sering muncul di lapangan."
    ]
    # Buat respons random tapi nyambung
    return random.choice(generic_responses)

# === Menu ===
def main_menu_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📚 Mode Database"), KeyboardButton("🤖 Mode AI Langsung")],
            [KeyboardButton("🎓 Mode Trainer")]
        ],
        resize_keyboard=True
    )

def db_menu_keyboard():
    return ReplyKeyboardMarkup(
        [
            [KeyboardButton("📖 Cari di Database")],
            [KeyboardButton("💾 Tambah ke Database")],
            [KeyboardButton("⬅️ Kembali ke Menu Utama")]
        ],
        resize_keyboard=True
    )

def back_menu_keyboard():
    return ReplyKeyboardMarkup(
        [[KeyboardButton("⬅️ Kembali ke Menu Utama")]],
        resize_keyboard=True
    )

# === /start ===
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    known_users.add(user_id)
    await update.message.reply_text(
        "🏠 *Selamat datang di Bot AI Trainer!*\n\nPilih mode yang ingin kamu gunakan:",
        reply_markup=main_menu_keyboard(),
        parse_mode="Markdown"
    )

# === Handler Pesan ===
async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()

    # Otomatis tampilkan menu kalau user baru
    if user_id not in known_users:
        known_users.add(user_id)
        await update.message.reply_text(
            "🏠 Selamat datang! Pilih menu di bawah ini:",
            reply_markup=main_menu_keyboard()
        )
        return

    # Tombol utama
    if text == "📚 Mode Database":
        user_modes[user_id] = "db"
        await update.message.reply_text(
            "📚 *Mode Database aktif!*\n\nKamu bisa mencari atau menambah data di database.",
            reply_markup=db_menu_keyboard(),
            parse_mode="Markdown"
        )

    elif text == "🤖 Mode AI Langsung":
        user_modes[user_id] = "ai"
        await update.message.reply_text(
            "🤖 *Mode AI Langsung aktif!*\n\nKirim pertanyaanmu dan aku akan menjawab langsung.",
            reply_markup=back_menu_keyboard(),
            parse_mode="Markdown"
        )

    elif text == "🎓 Mode Trainer":
        user_modes[user_id] = "trainer"
        await update.message.reply_text(
            "🎓 *Mode Trainer aktif!*\n\nKirim pertanyaan seolah kamu trainee. Aku akan menjawab berdasarkan database dan pengalaman lapangan.",
            reply_markup=back_menu_keyboard(),
            parse_mode="Markdown"
        )

    elif text == "📖 Cari di Database":
        user_modes[user_id] = "db_search"
        await update.message.reply_text(
            "🔍 *Ketik pertanyaan yang ingin dicari:*",
            reply_markup=back_menu_keyboard(),
            parse_mode="Markdown"
        )

    elif text == "💾 Tambah ke Database":
        user_states[user_id] = "record_question"
        temp_data[user_id] = {}
        await update.message.reply_text(
            "📝 *Kirim pertanyaan yang ingin disimpan:*",
            reply_markup=back_menu_keyboard(),
            parse_mode="Markdown"
        )

    elif text == "⬅️ Kembali ke Menu Utama":
        user_modes[user_id] = None
        user_states[user_id] = None
        await update.message.reply_text(
            "🏠 *Kembali ke menu utama.*",
            reply_markup=main_menu_keyboard(),
            parse_mode="Markdown"
        )

    # === Input pertanyaan & jawaban ke database ===
    elif user_states.get(user_id) == "record_question":
        temp_data[user_id]["question"] = text
        user_states[user_id] = "record_answer"
        await update.message.reply_text("✅ Pertanyaan disimpan!\nSekarang kirim jawabannya.")
        return

    elif user_states.get(user_id) == "record_answer":
        temp_data[user_id]["answer"] = text
        q, a = temp_data[user_id]["question"], temp_data[user_id]["answer"]
        save_to_db(q, a)
        user_states[user_id] = None
        await update.message.reply_text(
            "💾 Data berhasil disimpan ke database!",
            reply_markup=db_menu_keyboard()
        )
        return

    # === Mode Database ===
    elif user_modes.get(user_id) == "db_search":
        result = find_by_keyword(text)
        await update.message.reply_text(
            result or "❌ Tidak ditemukan di database.",
            reply_markup=db_menu_keyboard(),
            parse_mode="Markdown"
        )

    # === Mode AI Langsung ===
    elif user_modes.get(user_id) == "ai":
        await update.message.reply_text("🤖 Sedang mencari jawaban dari AI...")
        ai_answer = ask_groq(text)
        await update.message.reply_text(ai_answer, reply_markup=back_menu_keyboard())

    # === Mode Trainer ===
    elif user_modes.get(user_id) == "trainer":
        result = find_by_keyword(text)
        if result:
            await update.message.reply_text(f"🎓 (Dari Database)\n\n{result}", parse_mode="Markdown")
        else:
            local_answer = local_ai_response(text)
            save_to_db(text, local_answer)
            await update.message.reply_text(f"🧠 (AI Lokal)\n\n{local_answer}", parse_mode="Markdown")

    else:
        result = find_by_keyword(text)
        if result:
            await update.message.reply_text(f"📚 (Dari database)\n\n{result}", parse_mode="Markdown")
        else:
            await update.message.reply_text("⏳ Tidak ditemukan di database, mencari ke AI...")
            ai_answer = ask_groq(text)
            save_to_db(text, ai_answer)
            await update.message.reply_text(ai_answer, reply_markup=back_menu_keyboard())

# === Main ===
def main():
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("🤖 Bot AI siap berjalan...")
    app.run_polling()

if __name__ == "__main__":
    main()
