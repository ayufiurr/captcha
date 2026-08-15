# captcha
Telegram бот с генерацией капчи и ссылок для защиты от спама
# coded by fiurr 
import os
import random
import string
import sqlite3
import time
import threading
from datetime import datetime, timedelta
from flask import Flask, request, redirect
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
import json
import hashlib 


TOKEN = "8716153567:AAGJDbpbVKbZW1MxAa6ujXaIsD2FfCi1sDQ"  
ADMIN_ID = 832696725 

db = sqlite3.connect('captcha_bot.db', check_same_thread=False)
cursor = db.cursor() 

cursor.execute('''
CREATE TABLE IF NOT EXISTS captcha (
    user_id INTEGER PRIMARY KEY,
    captcha_text TEXT,
    expires_at TEXT,
    attempts INTEGER DEFAULT 0
)
''') 

cursor.execute('''
CREATE TABLE IF NOT EXISTS verified (
    user_id INTEGER PRIMARY KEY,
    verified_at TEXT
)
''')
db.commit() 


def generate_captcha():
    """генерирует текстовую капчу (математический пример)"""
    a = random.randint(1, 20)
    b = random.randint(1, 20)
    operators = ['+', '-', '*']
    op = random.choice(operators)
    
    if op == '+':
        result = a + b
    elif op == '-':
        result = a - b
    else:
        result = a * b
    
    captcha_text = f"{a} {op} {b} = ?"
    return captcha_text, str(result)

def save_captcha(user_id):
    """сохраняет капчу для пользователя"""
    captcha_text, answer = generate_captcha()
    expires = (datetime.now() + timedelta(minutes=2)).isoformat()
    
    cursor.execute('REPLACE INTO captcha (user_id, captcha_text, expires_at, attempts) VALUES (?, ?, ?, 0)',
                   (user_id, f"{captcha_text}|{answer}", expires))
    db.commit()
    return captcha_text

def get_captcha(user_id):
    """получает сохраненную капчу"""
    cursor.execute('SELECT captcha_text, expires_at, attempts FROM captcha WHERE user_id = ?', (user_id,))
    row = cursor.fetchone()
    if row:
        captcha_text, expires_at, attempts = row
        if datetime.now().isoformat() > expires_at:
            cursor.execute('DELETE FROM captcha WHERE user_id = ?', (user_id,))
            db.commit()
            return None, None, None
        parts = captcha_text.split('|')
        return parts[0], parts[1], attempts
    return None, None, None

def delete_captcha(user_id):
    cursor.execute('DELETE FROM captcha WHERE user_id = ?', (user_id,))
    db.commit()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    name = update.effective_user.first_name
    
    # Проверяем, верифицирован ли пользователь
    cursor.execute('SELECT user_id FROM verified WHERE user_id = ?', (user_id,))
    if cursor.fetchone():
        await update.message.reply_text(f"👋 п
        ривет, {name}! Ты уже верифицирован.")
        return
    
    # Генерируем капчу
    captcha_text = save_captcha(user_id)
    
    await update.message.reply_text(
        f"👋 Привет, {name}!\n\n"
        f" Реши пример, чтобы подтвердить, что ты не бот:\n"
        f"**{captcha_text}**\n\n"
        f"Введи ответ текстом (только число).\n"
        f"
        У тебя 2 минуты.",
        parse_mode='Markdown'
    )
     async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip() 
 captcha, answer, attempts = get_captcha(user_id)
    if not captcha:
        await update.message.reply_text(" время вышло. Напиши /start заново.")
        return
    
    if text == answer:
        delete_captcha(user_id)
        cursor.execute('REPLACE INTO verified (user_id, verified_at) VALUES (?, ?)', (user_id, datetime.now().isoformat()))
        db.commit()
        await update.message.reply_text("✅ правильно! Ты верифицирован.")
    else:
        attempts += 1
        cursor.execute('UPDATE captcha SET attempts = ? WHERE user_id = ?', (attempts, user_id))
        db.commit()
        if attempts >= 3:
            delete_captcha(user_id)
            await update.message.reply_text("❌ слишком много ошибок. Напиши /start заново.")
        else:
            await update.message.reply_text(f"❌ неправильно. Осталось попыток: {3 - attempts}")

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID:
        await update.message.reply_text("⛔ доступ запрещен")
        return
    
    cursor.execute('SELECT COUNT(*) FROM verified')
    verified_count = cursor.fetchone()[0]
    
    cursor.execute('SELECT COUNT(*) FROM captcha')
    captcha_count = cursor.fetchone()[0]
    
    await update.message.reply_text(
        f"📊 **статистика бота**\n\n"
        f"✅ Верифицировано: {verified_count}\n"
        f" активных капч: {captcha_count}\n"
        f" время: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        parse_mode='Markdown'
    )
  async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🤖 **помощь**\n\n"
        "/start — начать верификацию\n"
        "/help — помощь\n"
        "/admin — статистика (только админ)\n\n"
        " **Как это работает:**\n"
        "1. напиши /start\n"
        "2. реши математический пример\n"
        "3. после верификации доступ открыт\n\n"
        " на решение 2 минуты. Всего 3 попытки.",
        parse_mode='Markdown'
    )

def main():
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("admin", admin_panel))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    print("🤖 Бот запущен! Жду сообщений...")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
