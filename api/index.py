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

bot = Bot(token=BOT_TOKEN) if BOT_TOKEN else None

async def handle_update(update: Update):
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
            # Use Vercel's /tmp directory for temporary files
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
                    response_msg += f"📅 កាលបរិច្ឆេទ (Date): {match['date']}\n"
                    response_msg += f"⏰ ម៉ោង (Time): {match['time']}\n"
                    response_msg += f"📌 ប្រធានបទ (Subject): {match['subject']}\n"
                    response_msg += f"👤 ប្រធានអង្គប្រជុំ (Chairman): {match['chairman']}\n"
                    response_msg += f"👥 អ្នកចូលរួម (Participants): {match['participants']}\n"
                    response_msg += f"📍 ទីកន្លែង (Location): {match['location']}\n"
                    response_msg += "--------------------------------------\n"
                    
                header = f"✅ រកឃើញប្រជុំចំនួន {count} ដែលទាក់ទងនឹងលោកអ្នក៖\n\n"
                await bot.send_message(chat_id=update.message.chat_id, text=header + response_msg)
                
            if os.path.exists(file_path):
                os.remove(file_path)
        except Exception as e:
            print(f"Error handling document: {e}")
            await bot.send_message(chat_id=update.message.chat_id, text="មានបញ្ហាក្នុងការអានឯកសារនេះ។")

@app.route('/api/webhook', methods=['POST'])
def webhook():
    if request.method == "POST":
        if not bot:
            return jsonify({"error": "Bot token not configured"}), 500
        
        # Parse Telegram's JSON update
        update = Update.de_json(request.get_json(force=True), bot)
        asyncio.run(handle_update(update))
        return "OK", 200
    return "Webhook is active", 200

@app.route('/api/cron', methods=['GET', 'POST'])
def cron():
    """Triggered by Vercel Cron every day at 8:00 AM Cambodia time"""
    if not bot or not TARGET_GROUP_ID:
        return jsonify({"error": "Bot token or target group not configured"}), 500
        
    print(f"[{datetime.now()}] Triggered cron check for today's meetings...")
    meetings = database.get_meetings_for_today()
    
    if not meetings:
        return "No meetings for today", 200
        
    message = "🔔 **ការក្រើនរំលឹកការប្រជុំថ្ងៃនេះ (Meeting Reminder for Today)** 🔔\n\n"
    
    for meeting in meetings:
        m_id, m_time, m_subject, m_chairman, m_participants, m_location = meeting
        message += f"📅 ម៉ោង (Time): {m_time}\n"
        message += f"📌 ប្រធានបទ (Subject): {m_subject}\n"
        message += f"👤 ប្រធានអង្គប្រជុំ (Chairman): {m_chairman}\n"
        message += f"👥 អ្នកចូលរួម (Participants): {m_participants}\n"
        message += f"📍 ទីកន្លែង (Location): {m_location}\n"
        message += "--------------------------------------\n"
        
        database.mark_as_notified(m_id)
        
    try:
        asyncio.run(bot.send_message(chat_id=TARGET_GROUP_ID, text=message))
        return "Notifications sent", 200
    except Exception as e:
        print(f"Failed to send: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/setup', methods=['GET'])
def setup():
    """Run this URL once to create the PostgreSQL tables"""
    try:
        database.init_db()
        return "Database initialized successfully! You can now set the webhook URL using Telegram API.", 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
