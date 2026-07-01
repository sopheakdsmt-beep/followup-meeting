import os
import asyncio
from flask import Flask, request, jsonify
from telegram import Update, Bot
from datetime import datetime

import database
import pdf_parser

app = Flask(__name__)

# Use environment variables for sensitive info
BOT_TOKEN = os.environ.get("BOT_TOKEN")
TARGET_GROUP_ID = os.environ.get("TARGET_GROUP_ID")

async def process_update(update_json):
    if not BOT_TOKEN:
        return
        
    # We must use "async with" to properly handle the connection loop in Vercel
    async with Bot(token=BOT_TOKEN) as bot:
        update = Update.de_json(update_json, bot)
        
        if update.message and update.message.text == "/start":
            chat_id = update.message.chat_id
            await bot.send_message(
                chat_id=chat_id,
                text=f"សួស្តី! ខ្ញុំជា Bot សម្រាប់ទទួលកាលវិភាគប្រជុំ។\nChat ID របស់អ្នកគឺ: `{chat_id}`\n(សូមថតចម្លងលេខនេះដាក់ក្នុង Vercel Environment Variables ជា `TARGET_GROUP_ID`)"
            )
        elif update.message and update.message.document:
            doc = update.message.document
            if not doc.file_name.lower().endswith('.pdf'):
                await bot.send_message(chat_id=update.message.chat_id, text="សូមបញ្ជូនតែឯកសារជាទម្រង់ PDF ប៉ុណ្ណោះ។")
                return
                
            await bot.send_message(chat_id=update.message.chat_id, text="កំពុងទាញយក និងអានឯកសារ PDF... (Processing PDF...)")
            
            try:
                file = await bot.get_file(doc.file_id)
                file_path = f"/tmp/{doc.file_name}"
                await file.download_to_drive(file_path)
                
                matches = pdf_parser.process_pdf(file_path)
                
                if not matches:
                    await bot.send_message(chat_id=update.message.chat_id, text="មិនមានព័ត៌មានប្រជុំដែលទាក់ទងនឹង ការិ.សវន២ នៅក្នុងឯកសារនេះទេ។")
                else:
                    count = 0
                    response_msg = ""
                    for match in matches:
                        database.add_meeting(
                            match['date'], match['time'], match['subject'], 
                            match['chairman'], match['participants'], match['location']
                        )
                        count += 1
                        response_msg += f"📅 កាលបរិច្ឆេទ (Date): {match['date']}\n⏰ ម៉ោង (Time): {match['time']}\n📌 ប្រធានបទ (Subject): {match['subject']}\n👤 ប្រធានអង្គប្រជុំ (Chairman): {match['chairman']}\n👥 អ្នកចូលរួម (Participants): {match['participants']}\n📍 ទីកន្លែង (Location): {match['location']}\n--------------------------------------\n"
                        
                    header = f"✅ រកឃើញប្រជុំចំនួន {count} ដែលទាក់ទងនឹងលោកអ្នក៖\n\n"
                    await bot.send_message(chat_id=update.message.chat_id, text=header + response_msg)
                    
                if os.path.exists(file_path):
                    os.remove(file_path)
            except Exception as e:
                print(f"Error handling document: {e}")
                await bot.send_message(chat_id=update.message.chat_id, text=f"មានបញ្ហាក្នុងការអានឯកសារនេះ៖ {e}")

@app.route('/api/webhook', methods=['POST'])
def webhook():
    if request.method == "POST":
        update_json = request.get_json(force=True)
        asyncio.run(process_update(update_json))
        return "OK", 200
    return "Webhook is active", 200

async def process_cron():
    if not BOT_TOKEN or not TARGET_GROUP_ID:
        return
        
    async with Bot(token=BOT_TOKEN) as bot:
        print(f"[{datetime.now()}] Triggered cron check for today's meetings...")
        meetings = database.get_meetings_for_today()
        
        if not meetings:
            return
            
        message = "🔔 **ការក្រើនរំលឹកការប្រជុំថ្ងៃនេះ (Meeting Reminder for Today)** 🔔\n\n"
        for meeting in meetings:
            m_id, m_time, m_subject, m_chairman, m_participants, m_location = meeting
            message += f"📅 ម៉ោង (Time): {m_time}\n📌 ប្រធានបទ (Subject): {m_subject}\n👤 ប្រធានអង្គប្រជុំ (Chairman): {m_chairman}\n👥 អ្នកចូលរួម (Participants): {m_participants}\n📍 ទីកន្លែង (Location): {m_location}\n--------------------------------------\n"
            database.mark_as_notified(m_id)
            
        await bot.send_message(chat_id=TARGET_GROUP_ID, text=message)

@app.route('/api/cron', methods=['GET', 'POST'])
def cron():
    try:
        asyncio.run(process_cron())
        return "Notifications processed", 200
    except Exception as e:
        print(f"Failed to process cron: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/setup', methods=['GET'])
def setup():
    try:
        database.init_db()
        return "Database initialized successfully! You can now set the webhook URL using Telegram API.", 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
