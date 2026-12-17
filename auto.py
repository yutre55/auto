"""
Automated WordSeek Game Player & Manager (auto.py) - Clean & Simplified
Target Bot: @WordSeekBot
Features:
1. Interactive Account Login via Telegram Bot command `/addacc` (Phone number -> OTP code -> 2FA).
2. Direct Session String Login via `/addsession <session_string>`.
3. Automated gameplay for /new4 and /new5 word guessing games with @WordSeekBot.
4. Automatically ends existing game (/end) and starts new game (/new4 or /new5) when needed.
5. Completes words per game and automatically restarts.
6. Unified `/autoplay` wizard: Group Selection -> Speed Selection -> Word Length Mode Selection (4 or 5 letters).
7. Stops autoplay on manual messages or Epic/Legendary/Mythic/Celestial/Eternal/Primordial card drops, sending DM notifications to owner.
8. Stats tracking (words solved, games completed).
"""

import os
import time
import asyncio
import http.server
import socketserver
import urllib.request
import json
import re
import sqlite3
import logging
import random
import threading
from typing import Dict, List, Optional, Set
from dotenv import load_dotenv

# Fix Python 3.12+ event loop error when importing Pyrogram
try:
    asyncio.get_event_loop()
except RuntimeError:
    _loop = asyncio.new_event_loop()
    asyncio.set_event_loop(_loop)

from pyrogram import Client, filters as p_filters, enums, idle
from pyrogram.types import Message as PMessage

from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters as tg_filters, ContextTypes

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

load_dotenv()

# Logging setup
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger("WordSeekAutoBot")

def run_health_server():
    port = int(os.getenv("PORT", "10000"))
    class HealthHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-type", "text/plain")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b"OK - WordSeek Auto Bot is running 24/7")
        def log_message(self, format, *args):
            pass

    try:
        server = ThreadingHTTPServer(("0.0.0.0", port), HealthHandler)
        print(f"🌐 Health check HTTP server started on port {port}")

        def keep_alive_ping():
            time.sleep(15)
            target_urls = [f"http://127.0.0.1:{port}/"]
            ext_url = os.getenv("RENDER_EXTERNAL_URL")
            if ext_url:
                if not ext_url.endswith("/"):
                    ext_url += "/"
                target_urls.append(ext_url)

            while True:
                for u in target_urls:
                    try:
                        req = urllib.request.Request(u, headers={"User-Agent": "WordSeekAutoBotKeepAlive/1.0"})
                        with urllib.request.urlopen(req, timeout=10) as resp:
                            pass
                    except Exception:
                        pass
                time.sleep(240)

        threading.Thread(target=keep_alive_ping, daemon=True).start()
        server.serve_forever()
    except Exception as e:
        print(f"❌ Failed to start health server on port {port}: {e}")

threading.Thread(target=run_health_server, daemon=True).start()

def escape_html(text: str) -> str:
    if not text:
        return ""
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

API_ID = int(os.getenv("API_ID", "24967812"))
API_HASH = os.getenv("API_HASH", "1319741088339b33a579bb8cb2e9c8ec")
BOT_TOKEN = os.getenv("BOT_TOKEN", "8641208496:AAHg-3wEKC4ogsymjHecCL6hy7sPvGbml0Q")
OWNER_ID = int(os.getenv("OWNER_ID", "5193216992"))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "auto_wordbot.db")

WORDS_4 = [
    "ABLE", "ACID", "AGED", "ALSO", "AREA", "ARMY", "AWAY", "BABY", "BACK", "BALL",
    "BAND", "BANK", "BASE", "BATH", "BEAR", "BEAT", "BEEN", "BEER", "BELL", "BELT",
    "BEST", "BIRD", "BLOW", "BLUE", "BOAT", "BODY", "BOMB", "BOND", "BONE", "BOOK",
    "BOOM", "BORN", "BOSS", "BOTH", "BOWL", "BULK", "BURN", "BUSH", "BUSY", "CALL",
    "CALM", "CAME", "CAMP", "CARD", "CARE", "CASE", "CASH", "CAST", "CELL", "CHAT",
    "CHIP", "CITY", "CLUB", "COAL", "COAT", "CODE", "COLD", "COME", "COOK", "COOL",
    "COPE", "COPY", "CORE", "COST", "CREW", "CROP", "DARK", "DATA", "DATE", "DAWN",
    "DAYS", "DEAD", "DEAL", "DEAN", "DEAR", "DEBT", "DEEP", "DENY", "DESK", "DIAL",
    "DIET", "DISC", "DISK", "DOES", "DONE", "DOOR", "DOSE", "DOWN", "DRAW", "DREW",
    "DROP", "DRUG", "DUAL", "DUCK", "DUST", "DUTY", "EACH", "EARN", "EASE", "EAST",
    "EASY", "EDGE", "ELSE", "EVEN", "EVER", "EVIL", "EXAM", "FACE", "FACT", "FAIL",
    "FAIR", "FALL", "FARM", "FAST", "FATE", "FEAR", "FEED", "FEEL", "FEET", "FELL",
    "FELT", "FILE", "FILL", "FILM", "FIND", "FINE", "FIRE", "FIRM", "FISH", "FIVE",
    "FLAT", "FLOW", "FOOD", "FOOT", "FORD", "FORM", "FORT", "FOUR", "FREE", "FROM",
    "FUEL", "FULL", "FUND", "GAIN", "GAME", "GATE", "GAVE", "GEAR", "GIFT", "GIRL",
    "GIVE", "GLAD", "GOAL", "GOAT", "GOLD", "GONE", "GOOD", "GRAY", "GREW", "GRID",
    "GROW", "GULF", "HAIR", "HALF", "HALL", "HAND", "HANG", "HARD", "HARM", "HATE",
    "HAVE", "HEAD", "HEAR", "HEAT", "HELD", "HELL", "HELP", "HERE", "HERO", "HIGH",
    "HILL", "HIRE", "HOLD", "HOLE", "HOLY", "HOME", "HOPE", "HOST", "HOUR", "HUGE",
    "HUNG", "HUNT", "HURT", "IDEA", "INCH", "INTO", "IRON", "ITEM", "JACK", "JANE",
    "JEAN", "JOIN", "JUMP", "JUST", "KEEP", "KENT", "KEPT", "KICK", "KILL", "KIND",
    "KING", "KNEE", "KNEW", "KNOW", "LACK", "LADY", "LAID", "LAKE", "LAND", "LANE",
    "LAST", "LATE", "LEAD", "LEFT", "LESS", "LIFE", "LIFT", "LIKE", "LINE", "LINK",
    "LION", "LIST", "LIVE", "LOAD", "LOAN", "LOCK", "LOGO", "LONG", "LOOK", "LORD",
    "LOSE", "LOSS", "LOST", "LOVE", "LUCK", "MADE", "MAIL", "MAIN", "MAKE", "MALE",
    "MANY", "MARK", "MASS", "MATT", "MEAL", "MEAN", "MEAT", "MEET", "MENU", "MERE",
    "MILD", "MILE", "MILK", "MIND", "MINE", "MODE", "MOON", "MORE", "MOST", "MOVE",
    "MUCH", "MUST", "NAME", "NAVY", "NEAR", "NECK", "NEED", "NEWS", "NEXT", "NICE",
    "NICK", "NIGHT", "NODE", "NONE", "NOSE", "NOTE", "OKAY", "ONCE", "ONLY", "OPEN",
    "PACK", "PAGE", "PAID", "PAIN", "PAIR", "PARK", "PART", "PASS", "PAST", "PATH",
    "PEAK", "PICK", "PINK", "PLAN", "PLAY", "PLOT", "PLUG", "PLUS", "POEM", "POET",
    "POLL", "POOL", "POOR", "PORT", "POST", "PULL", "PURE", "PUSH", "RACE", "RAIL",
    "RAIN", "RANK", "RARE", "RATE", "READ", "REAL", "REAR", "RELY", "RENT", "REST",
    "RICE", "RICH", "RIDE", "RING", "RISE", "RISK", "ROAD", "ROCK", "ROLE", "ROLL",
    "ROOF", "ROOM", "ROOT", "ROSE", "RULE", "RUSH", "SAFE", "SAID", "SAKE", "SALE",
    "SALT", "SAME", "SAND", "SAVE", "SEAT", "SEED", "SEEK", "SEEM", "SEEN", "SELF",
    "SELL", "SEND", "SENT", "SHIP", "SHOP", "SHOT", "SHOW", "SHUT", "SICK", "SIDE",
    "SIGN", "SITE", "SIZE", "SKIN", "SLIP", "SLOW", "SNOW", "SOFT", "SOIL", "SOLD",
    "SOLE", "SOME", "SONG", "SOON", "SORT", "SOUL", "SPOT", "STAR", "STAY", "STEP",
    "STOP", "SUCH", "SUIT", "SURE", "TAKE", "TALK", "TALL", "TANK", "TAPE", "TASK",
    "TEAM", "TECH", "TELL", "TEND", "TERM", "TEST", "TEXT", "THAN", "THAT", "THEM",
    "THEN", "THEY", "THIS", "THUS", "TIDE", "TIED", "TIME", "TINY", "TOLD", "TOLL",
    "TONE", "TONY", "TOOK", "TOOL", "TOUR", "TOWN", "TREE", "TRIP", "TRUE", "TUBE",
    "TURN", "TWIN", "TYPE", "UNIT", "UPON", "USED", "USER", "VARY", "VAST", "VERY",
    "VIEW", "VOTE", "WAGE", "WAIT", "WAKE", "WALK", "WALL", "WANT", "WARD", "WARM",
    "WASH", "WAVE", "WAYS", "WEAK", "WEAR", "WEEK", "WELL", "WENT", "WEST", "WHAT",
    "WHEN", "WHOM", "WIDE", "WIFE", "WILD", "WILL", "WIND", "WINE", "WING", "WISH",
    "WITH", "WOOD", "WORD", "WORK", "YARD", "YEAR", "YOUR", "ZERO", "ZONE"
]

WORDS_5 = [
    "APPLE", "BEACH", "CHAIR", "DANCE", "EAGLE", "FRUIT", "GRAPE", "HOUSE",
    "IMAGE", "JUICE", "KNIFE", "LEMON", "MOUSE", "NIGHT", "OCEAN", "PIANO",
    "QUEEN", "RIVER", "SMILE", "TIGER", "UNITY", "VOICE", "WATER", "YOUTH",
    "BREAD", "CLOCK", "DRIVE", "EARTH", "FLOUR", "GREEN", "HEART", "LIGHT",
    "WORLD", "SMART", "BRAIN", "POWER", "DREAM", "STORY", "MUSIC", "SOUND"
]

class AutoWordDatabase:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id INTEGER PRIMARY KEY,
                    account_name TEXT,
                    username TEXT,
                    phone TEXT,
                    session_string TEXT,
                    added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS auto_chats (
                    chat_id INTEGER PRIMARY KEY,
                    chat_title TEXT,
                    game_mode TEXT DEFAULT 'new4',
                    speed_mode TEXT DEFAULT '0-3',
                    is_enabled INTEGER DEFAULT 0,
                    words_solved INTEGER DEFAULT 0,
                    games_completed INTEGER DEFAULT 0
                )
            """)

            # Ensure all required columns exist in auto_chats (migration for existing databases)
            try:
                cursor.execute("PRAGMA table_info(auto_chats)")
                columns = [col[1] for col in cursor.fetchall()]
                if "speed_mode" not in columns:
                    cursor.execute("ALTER TABLE auto_chats ADD COLUMN speed_mode TEXT DEFAULT '0-3'")
                if "game_mode" not in columns:
                    cursor.execute("ALTER TABLE auto_chats ADD COLUMN game_mode TEXT DEFAULT 'new4'")
                if "is_enabled" not in columns:
                    cursor.execute("ALTER TABLE auto_chats ADD COLUMN is_enabled INTEGER DEFAULT 0")
                if "words_solved" not in columns:
                    cursor.execute("ALTER TABLE auto_chats ADD COLUMN words_solved INTEGER DEFAULT 0")
                if "games_completed" not in columns:
                    cursor.execute("ALTER TABLE auto_chats ADD COLUMN games_completed INTEGER DEFAULT 0")
            except Exception as e:
                logger.warning(f"Database migration check note: {e}")

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS stats (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    total_words INTEGER DEFAULT 0,
                    total_games INTEGER DEFAULT 0
                )
            """)
            cursor.execute("INSERT OR IGNORE INTO stats (id, total_words, total_games) VALUES (1, 0, 0)")
            conn.commit()
            conn.close()

    def add_account(self, account_id: int, account_name: str, username: str, phone: str, session_string: str):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO accounts (account_id, account_name, username, phone, session_string)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(account_id) DO UPDATE SET
                    account_name = excluded.account_name,
                    username = excluded.username,
                    phone = excluded.phone,
                    session_string = excluded.session_string
            """, (account_id, account_name, username, phone, session_string))
            conn.commit()
            conn.close()

    def get_account(self) -> Optional[Dict]:
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM accounts LIMIT 1")
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None

    def set_chat_speed(self, chat_id: int, speed_mode: str, chat_title: str = ""):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO auto_chats (chat_id, chat_title, speed_mode)
                VALUES (?, ?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET
                    speed_mode = excluded.speed_mode,
                    chat_title = COALESCE(NULLIF(excluded.chat_title, ''), auto_chats.chat_title)
            """, (chat_id, chat_title, speed_mode))
            conn.commit()
            conn.close()

    def set_chat_enabled(self, chat_id: int, chat_title: str, game_mode: str = 'new4', is_enabled: int = 1):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO auto_chats (chat_id, chat_title, game_mode, is_enabled)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(chat_id) DO UPDATE SET
                    chat_title = excluded.chat_title,
                    game_mode = excluded.game_mode,
                    is_enabled = excluded.is_enabled
            """, (chat_id, chat_title, game_mode, is_enabled))
            conn.commit()
            conn.close()

    def get_chat(self, chat_id: int) -> Optional[Dict]:
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM auto_chats WHERE chat_id = ? AND is_enabled = 1", (chat_id,))
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None

    def get_chat_raw(self, chat_id: int) -> Optional[Dict]:
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM auto_chats WHERE chat_id = ?", (chat_id,))
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else None

    def increment_stats(self, chat_id: int, solved_word: bool = False, completed_game: bool = False):
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            if solved_word:
                cursor.execute("UPDATE auto_chats SET words_solved = words_solved + 1 WHERE chat_id = ?", (chat_id,))
                cursor.execute("UPDATE stats SET total_words = total_words + 1 WHERE id = 1")
            if completed_game:
                cursor.execute("UPDATE auto_chats SET games_completed = games_completed + 1 WHERE chat_id = ?", (chat_id,))
                cursor.execute("UPDATE stats SET total_games = total_games + 1 WHERE id = 1")
            conn.commit()
            conn.close()

    def get_stats(self) -> Dict:
        with self._lock:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM stats WHERE id = 1")
            row = cursor.fetchone()
            conn.close()
            return dict(row) if row else {"total_words": 0, "total_games": 0}

db = AutoWordDatabase(DB_PATH)

userbot: Optional[Client] = None
telegram_app: Optional[Application] = None
user_states: Dict[int, dict] = {}

active_game_loops: Dict[int, asyncio.Task] = {}
used_words_per_chat: Dict[int, Set[str]] = {}
game_state_per_chat: Dict[int, str] = {}  # chat_id -> "ACTIVE" | "ENDED" | "WAITING"

def register_word_seek_handler(client: Client):
    @client.on_message(p_filters.me & p_filters.group)
    async def user_manual_message_listener(c: Client, message: PMessage):
        chat_id = message.chat.id
        chat_info = db.get_chat(chat_id)
        if not chat_info or not chat_info.get("is_enabled"):
            return

        text = (message.text or message.caption or "").strip()
        if not text:
            return

        text_upper = text.upper()
        game_mode = chat_info.get("game_mode", "new4")
        word_len = 5 if game_mode == "new5" else 4

        is_bot_command = text_upper in ["/NEW4", "/NEW5", "/END"]
        is_auto_word_guess = (len(text_upper) == word_len and text_upper.isalpha())

        if not is_bot_command and not is_auto_word_guess:
            chat_title = message.chat.title or "Group Chat"
            db.set_chat_enabled(chat_id, chat_title, game_mode, 0)
            logger.info(f"🛑 Auto-Play automatically TURNED OFF in chat {chat_title} ({chat_id}) due to manual message: '{text[:30]}'")
            if telegram_app and OWNER_ID != 0:
                try:
                    await telegram_app.bot.send_message(
                        chat_id=OWNER_ID,
                        text=f"🛑 **Auto-Play Automatically Turned OFF!**\n\n"
                             f"• **Group:** `{chat_title}`\n"
                             f"• **Reason:** Manual message detected from your account (`\"{text[:30]}\"`).",
                        parse_mode='Markdown'
                    )
                except Exception as e:
                    logger.error(f"Failed to send manual message notification to owner: {e}")

    @client.on_message(~p_filters.private)
    @client.on_edited_message(~p_filters.private)
    async def high_tier_card_listener(c: Client, message: PMessage):
        try:
            if not message or not message.chat:
                return
            if message.chat.type not in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
                return
            chat_id = message.chat.id
            chat_info = db.get_chat(chat_id)
            if not chat_info or not chat_info.get("is_enabled"):
                return

            text = (message.text or message.caption or "").strip()
            text_lower = text.lower()

            HIGH_TIERS = [
                "epic", "legendary", "heroic", "mythic", "mythical", "celestial",
                "eternal", "primordial", "mafia", "limited-time",
                "🟣", "💎", "👑", "🔮", "🌪️", "💠", "🌌", "🤵", "🔥", "🗣️"
            ]
            is_high_tier = any(ht in text_lower for ht in HIGH_TIERS)
            is_card_spawn = bool(message.photo) or any(kw in text_lower for kw in [
                "appeared", "появился", "появилась", "crew", "character", "name:", "recruit has appeared", "use /recruit"
            ])

            if is_high_tier and is_card_spawn:
                chat_title = message.chat.title or f"Group_{chat_id}"
                db.set_chat_enabled(chat_id, chat_title, chat_info.get("game_mode", "new4"), 0)
                logger.info(f"🛑 [HIGH-TIER / EPIC CARD DROP!] Auto-Play automatically turned OFF in '{chat_title}' ({chat_id})!")
                if telegram_app and OWNER_ID != 0:
                    try:
                        await telegram_app.bot.send_message(
                            chat_id=OWNER_ID,
                            text=f"🛑 **Auto-Play Automatically Turned OFF!**\n\n"
                                 f"• **Group:** `{chat_title}`\n"
                                 f"• **Reason:** High-Tier Card Drop Detected (`{text[:50]}`)! 🎴🔥",
                            parse_mode='Markdown'
                        )
                    except Exception:
                        pass
        except Exception as e:
            logger.error(f"Error in high_tier_card_listener: {e}")

    @client.on_message(~p_filters.private)
    @client.on_edited_message(~p_filters.private)
    async def word_seek_listener(c: Client, message: PMessage):
        text = message.text or message.caption or ""
        if not text:
            return

        text_lower = text.lower()
        sender = message.from_user or message.sender_chat
        sender_id = sender.id if sender else 0
        sender_uname = (getattr(sender, "username", "") or "").lower()
        sender_name = (getattr(sender, "first_name", "") or getattr(sender, "title", "") or "").lower()

        is_wordseek = (
            sender_id == 539373722
            or "wordseek" in sender_uname
            or "wordseek" in sender_name
            or any(kw in text_lower for kw in [
                "4-letter mode", "5-letter mode", "guesses", "/30",
                "already a game", "game started!", "game over", "the word was",
                "guessed it correctly", "correct word:", "start a new game",
                "end the current game", "use /end", "start with /new", "guess the 4-letter word", "guess the 5-letter word"
            ])
        )

        if is_wordseek:
            await process_word_seek_response(c, message.chat.id, text)

async def process_word_seek_response(client: Client, chat_id: int, text: str):
    chat_info = db.get_chat(chat_id)
    if not chat_info or not chat_info.get("is_enabled"):
        return

    text_lower = text.lower()
    game_mode = chat_info.get("game_mode", "new4")

    ensure_chat_game_loop(client, chat_id)

    # 1. Handle already a game / already in progress -> /end then start fresh game
    if any(kw in text_lower for kw in [
        "already a game", "use /end", "end the current game", "already in progress"
    ]):
        logger.info(f"⚠️ Game already in progress in chat {chat_id}! Resetting with /end -> /{game_mode}...")
        game_state_per_chat[chat_id] = "WAITING"
        used_words_per_chat[chat_id] = set()
        try:
            await client.send_message(chat_id, "/end")
            await asyncio.sleep(1.0)
            await client.send_message(chat_id, f"/{game_mode}")
            game_state_per_chat[chat_id] = "ACTIVE"
            logger.info(f"🔄 Reset and sent `/{game_mode}` to chat {chat_id}")
        except Exception as e:
            logger.error(f"Failed to reset game in {chat_id}: {e}")
        return

    # 2. Restart on completion / win / game over
    if any(kw in text_lower for kw in [
        "game over", "the word was", "congratulations", "congrats!",
        "guessed it correctly", "correct word:", "completed", "game ended",
        "leaderboard", "start with /new4", "start with /new5", "start with /new"
    ]):
        db.increment_stats(chat_id, solved_word=True, completed_game=True)
        logger.info(f"🏆 Game ended in {chat_id}! Resetting and restarting /{game_mode}...")
        game_state_per_chat[chat_id] = "WAITING"
        used_words_per_chat[chat_id] = set()
        try:
            await asyncio.sleep(1.0)
            await client.send_message(chat_id, "/end")
            await asyncio.sleep(1.0)
            await client.send_message(chat_id, f"/{game_mode}")
            game_state_per_chat[chat_id] = "ACTIVE"
            logger.info(f"🔄 Auto-restarted `/{game_mode}` in chat {chat_id}")
        except Exception as e:
            logger.error(f"Failed to start new game in {chat_id}: {e}")
        return

    # 3. Game Started -> Set ACTIVE state
    if any(kw in text_lower for kw in [
        "game started!", "guess the 4-letter word", "guess the 5-letter word", "4-letter mode", "5-letter mode"
    ]):
        game_state_per_chat[chat_id] = "ACTIVE"
        logger.info(f"🎮 Game ACTIVE state set in {chat_id}! Ready for continuous word guessing.")

def get_speed_delay(speed_mode: str = "0-3") -> float:
    if speed_mode == "0-1":
        return random.uniform(0.1, 1.0)
    elif speed_mode == "0-2":
        return random.uniform(0.2, 2.0)
    elif speed_mode == "0-5":
        return random.uniform(1.0, 5.0)
    else:
        return random.uniform(0.5, 3.0)

async def run_game_loop_for_chat(client: Client, chat_id: int):
    logger.info(f"🔄 Started smooth continuous word loop for chat {chat_id}")

    while True:
        try:
            chat_info = db.get_chat(chat_id)
            if not chat_info or not chat_info.get("is_enabled"):
                logger.info(f"🛑 Stopping game loop for chat {chat_id} (disabled)")
                break

            game_mode = chat_info.get("game_mode", "new4")
            speed_mode = chat_info.get("speed_mode", "0-3")
            word_len = 5 if game_mode == "new5" else 4
            word_pool = WORDS_5 if word_len == 5 else WORDS_4

            state = game_state_per_chat.get(chat_id, "ENDED")

            if state != "ACTIVE":
                game_state_per_chat[chat_id] = "WAITING"
                try:
                    logger.info(f"🔄 Starting fresh game in {chat_id} (/end -> /{game_mode})...")
                    await client.send_message(chat_id, "/end")
                    await asyncio.sleep(1.0)
                    await client.send_message(chat_id, f"/{game_mode}")
                    game_state_per_chat[chat_id] = "ACTIVE"
                    logger.info(f"🔄 Sent `/end` and `/{game_mode}` to chat {chat_id}")
                except Exception as e:
                    logger.error(f"Error starting game in {chat_id}: {e}")
                await asyncio.sleep(3.0)
                continue

            if chat_id not in used_words_per_chat:
                used_words_per_chat[chat_id] = set()

            used_set = used_words_per_chat[chat_id]

            if len(used_set) >= 30 or len(used_set) >= len(word_pool):
                db.increment_stats(chat_id, solved_word=True, completed_game=True)
                logger.info(f"🏆 Completed 30 words in chat {chat_id}! Resetting & starting new `/{game_mode}` game...")
                used_set.clear()
                game_state_per_chat[chat_id] = "WAITING"
                try:
                    await client.send_message(chat_id, "/end")
                    await asyncio.sleep(1.0)
                    await client.send_message(chat_id, f"/{game_mode}")
                    game_state_per_chat[chat_id] = "ACTIVE"
                except Exception as e:
                    logger.error(f"Error sending restart command in {chat_id}: {e}")
                await asyncio.sleep(2.0)
                continue

            available_words = [w for w in word_pool if w.capitalize() not in used_set]
            if not available_words:
                used_set.clear()
                available_words = list(word_pool)

            guess_word = random.choice(available_words).capitalize()
            used_set.add(guess_word)

            try:
                await client.send_message(chat_id, guess_word)
                logger.info(f"🎮 [Word {len(used_set)}/30] Sent '{guess_word}' to chat {chat_id} (speed: {speed_mode})")
            except Exception as e:
                logger.error(f"Error sending guess word to chat {chat_id}: {e}")
                if "FLOOD_WAIT" in str(e).upper():
                    await asyncio.sleep(5.0)

            delay = get_speed_delay(speed_mode)
            await asyncio.sleep(delay)

        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Error in game loop for chat {chat_id}: {e}")
            await asyncio.sleep(1.5)

async def watchdog_supervisor():
    logger.info("🛡️ Self-healing watchdog supervisor started (checking every 5s)...")
    while True:
        try:
            acc = db.get_account()
            if acc and acc.get("session_string"):
                global userbot
                if not userbot or not userbot.is_connected:
                    try:
                        logger.warning("⚠️ Userbot disconnected! Reconnecting automatically...")
                        userbot = Client(
                            "wordseek_userbot_session",
                            api_id=API_ID,
                            api_hash=API_HASH,
                            session_string=acc["session_string"],
                            in_memory=True
                        )
                        await userbot.start()
                        await setup_userbot_cache(userbot)
                        register_word_seek_handler(userbot)
                        start_all_enabled_game_loops(userbot)
                        logger.info("✅ Userbot successfully reconnected by watchdog!")
                    except Exception as e:
                        logger.error(f"Watchdog failed to reconnect userbot: {e}")

            if userbot and userbot.is_connected:
                start_all_enabled_game_loops(userbot)

        except Exception as e:
            logger.error(f"Error in watchdog supervisor: {e}")

        await asyncio.sleep(5.0)

def ensure_chat_game_loop(client: Client, chat_id: int):
    if chat_id not in active_game_loops or active_game_loops[chat_id].done():
        active_game_loops[chat_id] = asyncio.create_task(run_game_loop_for_chat(client, chat_id))

def start_all_enabled_game_loops(client: Client):
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT chat_id FROM auto_chats WHERE is_enabled = 1")
    rows = cursor.fetchall()
    conn.close()
    for row in rows:
        ensure_chat_game_loop(client, row["chat_id"])

async def setup_userbot_cache(client: Client):
    try:
        async for dialog in client.get_dialogs():
            pass
        logger.info("✅ Userbot dialogs cache synchronized successfully.")
    except Exception as e:
        logger.warning(f"Could not sync userbot dialogs cache: {e}")

async def init_userbot():
    global userbot
    acc = db.get_account()
    if not acc or not acc.get("session_string"):
        env_session = os.getenv("SESSION_STRING") or os.getenv("USER_SESSION")
        if env_session:
            logger.info("Found session string in environment variables. Loading and saving into database...")
            try:
                temp_client = Client(
                    f"temp_init_{int(time.time())}",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    session_string=env_session.strip(),
                    in_memory=True
                )
                await temp_client.start()
                me = await temp_client.get_me()
                acc_name = f"{me.first_name} {me.last_name or ''}".strip()
                db.add_account(me.id, acc_name, me.username or "", me.phone_number or "", env_session.strip())
                await temp_client.stop()
                acc = db.get_account()
                logger.info(f"✅ Session string from environment saved to database for account: {acc_name} (ID: {me.id})")
            except Exception as e:
                logger.error(f"Failed to load environment session string into database: {e}")

    if acc and acc.get("session_string"):
        try:
            userbot = Client(
                "wordseek_userbot_session",
                api_id=API_ID,
                api_hash=API_HASH,
                session_string=acc["session_string"],
                in_memory=True
            )
            await userbot.start()
            await setup_userbot_cache(userbot)
            register_word_seek_handler(userbot)
            start_all_enabled_game_loops(userbot)
            logger.info(f"✅ Connected Userbot account: {acc['account_name']} (ID: {acc['account_id']})")
        except Exception as e:
            logger.error(f"Failed to start saved userbot: {e}")
            userbot = None

def clear_telegram_webhook(token: str):
    if not token:
        return
    try:
        url = f"https://api.telegram.org/bot{token}/deleteWebhook?drop_pending_updates=true"
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=5) as response:
            res = json.loads(response.read().decode())
            logger.info(f"🗑️ Cleared Telegram webhook: {res}")
    except Exception as e:
        logger.warning(f"Could not clear webhook: {e}")

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        await update.message.reply_text("🚫 Access Denied!")
        return

    acc = db.get_account()
    acc_status = f"🟢 Connected ({acc['account_name']})" if acc else "🔴 Not Logged In"

    text = (
        "🤖 **WordSeek Auto Player Dashboard** 🎮\n\n"
        f"• 👤 **Userbot Account:** `{acc_status}`\n\n"
        "📋 **Available Commands:**\n"
        "• `/start` or `/help` - Show dashboard and commands.\n"
        "• `/addacc` - Interactively login with Phone & OTP.\n"
        "• `/addsession <string>` - Link account using Pyrogram Session String.\n"
        "• `/getst` - Generate Pyrogram Session String.\n"
        "• `/autoplay` - Enable/Disable Auto-Play in GCs (Group -> Speed -> Word Length wizard).\n"
        "• `/autoplay off` - Turn off Auto-Play.\n"
        "• `/mode 4` / `/mode 5` - Set WordSeek game mode (4 or 5-letter words).\n"
        "• `/chats` or `/groups` - View joined group chats.\n"
        "• `/cancel` - Cancel active wizard.\n"
        "• `/stats` - View stats (words solved & games completed).\n"
        "• `/ping` - Check if bot is alive 24/7."
    )
    await update.message.reply_text(text, parse_mode='Markdown')

async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    await update.message.reply_text("🏓 **Pong!** Bot is alive, active, and running 24/7! 🟢", parse_mode='Markdown')

async def cmd_getst(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        await update.message.reply_text("🚫 Access Denied!")
        return
    if update.message.chat.type != 'private':
        await update.message.reply_text("⚠️ Kripya `/getst` command bot ke **Private Chat** mein use karein.")
        return

    user_states[user.id] = {"step": "waiting_getst_phone"}
    await update.message.reply_text(
        "📱 **Pyrogram Session String Generator Wizard** 🔑\n\n"
        "Kripya account ka **Phone Number** country code ke sath send karein (e.g. `+919876543210`):\n\n"
        "👉 *Cancel karne ke liye `/cancel` send karein:*",
        parse_mode='Markdown'
    )

async def cmd_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    if user.id in user_states:
        user_states.pop(user.id, None)
        await update.message.reply_text("❌ **Interaction cancelled successfully.**", parse_mode='Markdown')
    else:
        await update.message.reply_text("⚠️ Koi active interaction nahi chal rahi hai.")

async def cmd_addacc(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    user_states[user.id] = {"step": "waiting_phone"}
    await update.message.reply_text(
        "📱 **Telegram Account Login Wizard**\n\n"
        "Kripya apne Telegram account ka **Phone Number** country code ke sath send karein (e.g. `+919876543210`):",
        parse_mode='Markdown'
    )

async def cmd_addsession(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global userbot
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        await update.message.reply_text("🚫 Access Denied!")
        return

    args = context.args
    if not args:
        await update.message.reply_text(
            "⚠️ **Usage:** `/addsession <pyrogram_session_string>`",
            parse_mode='Markdown'
        )
        return

    session_str = args[0].strip()
    status_msg = await update.message.reply_text("🔄 **Testing & Connecting Session String...**")

    try:
        temp_client = Client(
            f"temp_session_{int(time.time())}",
            api_id=API_ID,
            api_hash=API_HASH,
            session_string=session_str,
            in_memory=True
        )
        await temp_client.start()
        me = await temp_client.get_me()
        acc_name = f"{me.first_name} {me.last_name or ''}".strip()

        db.add_account(me.id, acc_name, me.username or "", me.phone_number or "", session_str)

        if userbot and userbot.is_connected:
            await userbot.stop()

        userbot = temp_client
        await setup_userbot_cache(userbot)
        register_word_seek_handler(userbot)

        await status_msg.edit_text(
            f"✅ **Session String Linked Successfully!** 🎉\n\n"
            f"• **Name:** `{acc_name}`\n"
            f"• **User ID:** `{me.id}`",
            parse_mode='Markdown'
        )
    except Exception as e:
        await status_msg.edit_text(f"❌ Failed to connect session string: `{e}`")

async def cmd_autoplay_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    if update.message.chat.type != 'private':
        await update.message.reply_text("⚠️ Kripya `/autoplay off` command bot ke **Private Chat** mein use karein.")
        return

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM auto_chats WHERE is_enabled = 1")
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        await update.message.reply_text("⚠️ Wahan koi autoplay nahi chal raha ha!")
        return

    enabled_chats = [dict(r) for r in rows]
    user_states[user.id] = {"step": "disabling_chat", "enabled_chats": enabled_chats}

    lines = [f"📋 **Select Group Chat to Disable Auto-Play:**\n"]
    for idx, c in enumerate(enabled_chats, 1):
        lines.append(f"{idx}. **{escape_html(c['chat_title'])}** (`/{c['game_mode']}`)")
    lines.append("\n👉 *Kripya disable karne ke liye us Group ka **Number** send karein:*")

    await update.message.reply_text("\n".join(lines), parse_mode='Markdown')

async def cmd_autoplay(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    if update.message.chat.type != 'private':
        await update.message.reply_text("⚠️ Kripya `/autoplay` command bot ke **Private Chat** mein use karein!")
        return

    args = context.args
    if args and args[0].lower() == "off":
        await cmd_autoplay_off(update, context)
        return

    if not userbot or not userbot.is_connected:
        await update.message.reply_text("🔴 Userbot connected nahi hai! Pehle account link karein using `/addacc` ya `/addsession`.")
        return

    status_msg = await update.message.reply_text("🔄 Fetching joined group chats...")
    groups = []
    try:
        async for dialog in userbot.get_dialogs():
            if dialog.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
                chat_info = db.get_chat_raw(dialog.chat.id)
                is_on = bool(chat_info and chat_info.get("is_enabled"))
                mode = chat_info.get("game_mode", "new4") if chat_info else "new4"
                groups.append({
                    "id": dialog.chat.id,
                    "title": dialog.chat.title,
                    "is_on": is_on,
                    "mode": mode
                })
    except Exception as e:
        await status_msg.edit_text(f"❌ Failed to fetch chats: `{e}`")
        return

    if not groups:
        await status_msg.edit_text("⚠️ Userbot kisi bhi Group Chat mein joined nahi hai!")
        return

    user_states[user.id] = {"step": "selecting_chat", "groups": groups}

    lines = [f"📋 **Group Chats Auto-Play Dashboard:**\n"]
    for idx, g in enumerate(groups, 1):
        badge = f"🟢 ON (`/{g['mode']}`)" if g["is_on"] else "🔴 OFF"
        lines.append(f"{idx}. **{escape_html(g['title'])}** ({badge})")
    lines.append("\n👉 *Kripya Group ka **Number** send karein (e.g. `1`):*")

    await status_msg.edit_text("\n".join(lines), parse_mode='Markdown')

async def cmd_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        return
    chat_id = update.message.chat.id
    chat_title = update.message.chat.title or "Private Chat"
    args = context.args
    val = args[0] if args else "4"
    mode = "new5" if val == "5" else "new4"
    chat_info = db.get_chat_raw(chat_id)
    enabled = chat_info.get("is_enabled", 1) if chat_info else 1
    db.set_chat_enabled(chat_id, chat_title, mode, enabled)
    await update.message.reply_text(f"✅ WordSeekBot Game Mode set to `/{mode}` (`{val}-letter words`)!", parse_mode='Markdown')

async def cmd_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    stats = db.get_stats()
    text = (
        f"📊 **WordSeekBot Auto Player Statistics** 🎮\n\n"
        f"• 🔠 **Total Words Solved:** `{stats['total_words']}`\n"
        f"• 🏆 **Total Games Completed:** `{stats['total_games']}`\n"
        f"• 🤖 **Target Bot:** `@WordSeekBot`"
    )
    await update.message.reply_text(text, parse_mode='Markdown')

async def cmd_chats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    if OWNER_ID != 0 and user.id != OWNER_ID:
        await update.message.reply_text("🚫 Access Denied!")
        return

    if not userbot or not userbot.is_connected:
        await update.message.reply_text("🔴 Userbot is not connected!", parse_mode='Markdown')
        return

    status_msg = await update.message.reply_text("🔄 Fetching joined group chats...")
    groups = []
    try:
        async for dialog in userbot.get_dialogs():
            if dialog.chat.type in [enums.ChatType.GROUP, enums.ChatType.SUPERGROUP]:
                groups.append(f"• **{dialog.chat.title}** (`{dialog.chat.id}`)")
    except Exception as e:
        await status_msg.edit_text(f"❌ Failed to fetch chats: `{e}`")
        return

    if not groups:
        await status_msg.edit_text("⚠️ Userbot kisi bhi Group Chat mein joined nahi hai!")
        return

    groups_text = "\n".join(groups[:30])
    text = (
        f"📋 **Joined Group Chats List (Total: {len(groups)})**:\n\n"
        f"{groups_text}\n\n"
        "💡 *Aap `/autoplay` use karke kisi bhi group mein autoplay enable kar sakte hain!*"
    )
    await status_msg.edit_text(text, parse_mode='Markdown')

async def handle_private_states(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global userbot
    user = update.effective_user
    if not user or (OWNER_ID != 0 and user.id != OWNER_ID):
        return
    if update.message.chat.type != 'private':
        return

    user_id = user.id
    text = (update.message.text or "").strip()
    state = user_states.get(user_id)

    logger.info(f"📩 Private message from user {user_id} ('{text}'), Current State: {state}")

    if not state:
        return

    step = state.get("step")

    try:
        if step == "waiting_phone":
            phone = text
            status_msg = await update.message.reply_text("🔄 Requesting verification code from Telegram...")
            try:
                temp_client = Client(
                    f"temp_login_{user_id}",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    in_memory=True
                )
                await temp_client.connect()
                sent_code = await temp_client.send_code(phone)

                user_states[user_id] = {
                    "step": "waiting_code",
                    "phone": phone,
                    "client": temp_client,
                    "phone_code_hash": sent_code.phone_code_hash
                }
                await status_msg.edit_text(
                    "✅ **Verification Code Sent!**\n\n"
                    "Kripya OTP Code send karein:",
                    parse_mode='Markdown'
                )
            except Exception as e:
                await status_msg.edit_text(f"❌ Failed to send code: `{e}`")
                user_states.pop(user_id, None)

        elif step == "waiting_code":
            code = text.replace(" ", "")
            phone = state.get("phone")
            temp_client = state.get("client")
            phone_code_hash = state.get("phone_code_hash")
            status_msg = await update.message.reply_text("🔄 Signing in...")

            try:
                await temp_client.sign_in(phone, phone_code_hash, code)
                me = await temp_client.get_me()
                session_str = await temp_client.export_session_string()
                await temp_client.disconnect()

                acc_name = f"{me.first_name} {me.last_name or ''}".strip()
                db.add_account(me.id, acc_name, me.username or "", me.phone_number or "", session_str)
                user_states.pop(user_id, None)

                userbot = Client(
                    "wordseek_userbot_session",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    session_string=session_str,
                    in_memory=True
                )
                await userbot.start()
                await setup_userbot_cache(userbot)
                register_word_seek_handler(userbot)

                await status_msg.edit_text(
                    f"✅ **Telegram Account Linked Successfully!** 🎉\n\n"
                    f"• **Name:** `{acc_name}`",
                    parse_mode='Markdown'
                )
            except SessionPasswordNeeded:
                user_states[user_id]["step"] = "waiting_password"
                await status_msg.edit_text(
                    "🔒 **Two-Step Verification (2FA) Required!**\n\n"
                    "Kripya apna **Cloud Password** send karein:",
                    parse_mode='Markdown'
                )
            except Exception as e:
                try:
                    await temp_client.disconnect()
                except Exception:
                    pass
                await status_msg.edit_text(f"❌ Sign in failed: `{e}`")
                user_states.pop(user_id, None)

        elif step == "waiting_password":
            password = text
            temp_client = state.get("client")
            status_msg = await update.message.reply_text("🔄 Verifying 2FA password...")

            try:
                await temp_client.check_password(password)
                me = await temp_client.get_me()
                session_str = await temp_client.export_session_string()
                await temp_client.disconnect()

                acc_name = f"{me.first_name} {me.last_name or ''}".strip()
                db.add_account(me.id, acc_name, me.username or "", me.phone_number or "", session_str)
                user_states.pop(user_id, None)

                userbot = Client(
                    "wordseek_userbot_session",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    session_string=session_str,
                    in_memory=True
                )
                await userbot.start()
                await setup_userbot_cache(userbot)
                register_word_seek_handler(userbot)

                await status_msg.edit_text(
                    f"✅ **Telegram Account Linked Successfully (2FA Verified)!** 🎉\n\n"
                    f"• **Name:** `{acc_name}`",
                    parse_mode='Markdown'
                )
            except Exception as e:
                try:
                    await temp_client.disconnect()
                except Exception:
                    pass
                await status_msg.edit_text(f"❌ Password verification failed: `{e}`")
                user_states.pop(user_id, None)

        elif step == "selecting_chat":
            num_match = re.search(r'\d+', text)
            if not num_match:
                await update.message.reply_text("⚠️ Kripya valid number send karein (e.g. `1`).")
                return
            choice = int(num_match.group(0))
            groups = state.get("groups", [])
            if choice < 1 or choice > len(groups):
                await update.message.reply_text("⚠️ Invalid number! Kripya list mein diya gaya sahi number send karein.")
                return
            selected_group = groups[choice - 1]
            chat_id = selected_group["id"]
            chat_title = selected_group["title"]

            chat_info = db.get_chat_raw(chat_id)
            is_on = bool(chat_info and chat_info.get("is_enabled"))

            if is_on:
                db.set_chat_enabled(chat_id, chat_title, chat_info.get("game_mode", "new4"), 0)
                user_states.pop(user_id, None)
                await update.message.reply_text(
                    f"🛑 **Auto-Play Turned OFF!**\n\n"
                    f"• **Group:** `{chat_title}`",
                    parse_mode='Markdown'
                )
            else:
                user_states[user_id] = {
                    "step": "selecting_autoplay_speed",
                    "chat_id": chat_id,
                    "chat_title": chat_title
                }
                await update.message.reply_text(
                    f"⚡ **Selected Group:** `{chat_title}`\n\n"
                    "Select Speed Interval:\n"
                    "1. `0-1` sec (Ultra Fast)\n"
                    "2. `0-2` sec (Super Fast)\n"
                    "3. `0-3` sec (Balanced)\n"
                    "4. `0-5` sec (Safe)\n\n"
                    "👉 *Send `1`, `2`, `3`, or `4`:*",
                    parse_mode='Markdown'
                )

        elif step == "selecting_autoplay_speed":
            chat_id = state.get("chat_id")
            chat_title = state.get("chat_title")
            val = text.strip().lower()

            num_match = re.search(r'\b([1-4])\b', val)
            num_str = num_match.group(1) if num_match else val

            if num_str == "1" or val in ["1", "0-1", "fast"] or "1" in val:
                spd = "0-1"
            elif num_str == "2" or val in ["2", "0-2"] or "2" in val:
                spd = "0-2"
            elif num_str == "3" or val in ["3", "0-3"] or "3" in val:
                spd = "0-3"
            elif num_str == "4" or val in ["4", "0-5", "slow", "5"] or "4" in val or "5" in val:
                spd = "0-5"
            else:
                spd = "0-3"

            logger.info(f"⚡ Speed selected for chat {chat_id}: '{val}' -> {spd}s")

            db.set_chat_speed(chat_id, spd, chat_title)

            user_states[user_id] = {
                "step": "selecting_autoplay_mode",
                "chat_id": chat_id,
                "chat_title": chat_title,
                "speed_mode": spd
            }
            await update.message.reply_text(
                f"⚡ **Speed Set:** `{spd}s`\n\n"
                "Select Game Mode (Word Length):\n"
                "1. `/new4` (4-Letter Words)\n"
                "2. `/new5` (5-Letter Words)\n\n"
                "👉 *Send `1` or `2` (or `4` or `5`):*",
                parse_mode='Markdown'
            )

        elif step == "selecting_autoplay_mode":
            chat_id = state.get("chat_id")
            chat_title = state.get("chat_title")
            spd = state.get("speed_mode", "0-3")
            val = text.strip().lower()

            num_match = re.search(r'\b([1245])\b', val)
            num_str = num_match.group(1) if num_match else val

            if num_str in ["1", "4"] or "4" in val or "new4" in val:
                mode = "new4"
            elif num_str in ["2", "5"] or "5" in val or "new5" in val:
                mode = "new5"
            else:
                mode = "new4"

            logger.info(f"🎮 Mode selected for chat {chat_id}: '{val}' -> /{mode}")

            db.set_chat_speed(chat_id, spd, chat_title)
            db.set_chat_enabled(chat_id, chat_title, mode, 1)
            user_states.pop(user_id, None)

            await update.message.reply_text(
                f"✅ **Auto-Play Enabled Successfully!** 🎉\n\n"
                f"• **Group:** `{chat_title}`\n"
                f"• **Speed:** `{spd}s`\n"
                f"• **Game Mode:** `/{mode}`",
                parse_mode='Markdown'
            )

            if userbot and userbot.is_connected:
                ensure_chat_game_loop(userbot, chat_id)
                try:
                    await userbot.send_message(chat_id, "/end")
                    await asyncio.sleep(1.0)
                    await userbot.send_message(chat_id, f"/{mode}")
                    logger.info(f"🚀 Started game `/{mode}` in chat {chat_title} ({chat_id}) with speed {spd}s")
                except Exception as e:
                    logger.error(f"Failed to start game in {chat_id}: {e}")

        elif step == "waiting_getst_phone":
            phone = text
            status_msg = await update.message.reply_text("🔄 Requesting verification code...")
            try:
                temp_client = Client(
                    f"temp_getst_{user_id}_{int(time.time())}",
                    api_id=API_ID,
                    api_hash=API_HASH,
                    in_memory=True
                )
                await temp_client.connect()
                sent_code = await temp_client.send_code(phone)

                user_states[user_id] = {
                    "step": "waiting_getst_code",
                    "phone": phone,
                    "client": temp_client,
                    "phone_code_hash": sent_code.phone_code_hash
                }
                await status_msg.edit_text(
                    "✅ **Verification Code Sent!** Send OTP:",
                    parse_mode='Markdown'
                )
            except Exception as e:
                await status_msg.edit_text(f"❌ Failed: `{e}`")
                user_states.pop(user_id, None)

        elif step == "waiting_getst_code":
            code = text.replace(" ", "")
            phone = state.get("phone")
            temp_client = state.get("client")
            phone_code_hash = state.get("phone_code_hash")
            status_msg = await update.message.reply_text("🔄 Signing in...")

            try:
                await temp_client.sign_in(phone, phone_code_hash, code)
                me = await temp_client.get_me()
                session_str = await temp_client.export_session_string()
                await temp_client.disconnect()
                user_states.pop(user_id, None)

                await status_msg.edit_text(
                    f"✅ **Session String Generated Successfully!** 🎉\n\n"
                    f"🔑 **Session String:**\n`{session_str}`",
                    parse_mode='Markdown'
                )
            except SessionPasswordNeeded:
                user_states[user_id]["step"] = "waiting_getst_password"
                await status_msg.edit_text("🔒 **Enter 2FA Cloud Password:**", parse_mode='Markdown')
            except Exception as e:
                try:
                    await temp_client.disconnect()
                except Exception:
                    pass
                await status_msg.edit_text(f"❌ Failed: `{e}`")
                user_states.pop(user_id, None)

        elif step == "waiting_getst_password":
            password = text
            temp_client = state.get("client")
            status_msg = await update.message.reply_text("🔄 Verifying 2FA...")

            try:
                await temp_client.check_password(password)
                me = await temp_client.get_me()
                session_str = await temp_client.export_session_string()
                await temp_client.disconnect()
                user_states.pop(user_id, None)

                await status_msg.edit_text(
                    f"✅ **Session String Generated Successfully!** 🎉\n\n"
                    f"🔑 **Session String:**\n`{session_str}`",
                    parse_mode='Markdown'
                )
            except Exception as e:
                try:
                    await temp_client.disconnect()
                except Exception:
                    pass
                await status_msg.edit_text(f"❌ Failed: `{e}`")
                user_states.pop(user_id, None)

        elif step == "disabling_chat":
            num_match = re.search(r'\d+', text)
            if not num_match:
                await update.message.reply_text("⚠️ Wahan koi autoplay nahi chal raha ha!")
                return
            choice = int(num_match.group(0))
            chats = state.get("enabled_chats", [])
            if choice < 1 or choice > len(chats):
                await update.message.reply_text("⚠️ Wahan koi autoplay nahi chal raha ha!")
                return
            target = chats[choice - 1]
            chat_id = target["chat_id"]
            chat_title = target["chat_title"]

            db.set_chat_enabled(chat_id, chat_title, target["game_mode"], 0)
            user_states.pop(user_id, None)

            await update.message.reply_text(
                f"🛑 **Auto-Play Disabled Successfully!**\n\n"
                f"• **Group:** `{chat_title}`",
                parse_mode='Markdown'
            )

    except Exception as e:
        logger.error(f"❌ Exception in handle_private_states (step: {step}): {e}", exc_info=True)
        user_states.pop(user_id, None)
        try:
            await update.message.reply_text(
                f"❌ **An error occurred in wizard:** `{e}`\n\n"
                "Please start over using `/autoplay`.",
                parse_mode='Markdown'
            )
        except Exception:
            pass

async def main():
    global telegram_app
    logger.info("Starting WordSeekBot Automation Script (auto.py)...")
    await init_userbot()

    asyncio.create_task(watchdog_supervisor())

    telegram_app = Application.builder().token(BOT_TOKEN).build() if BOT_TOKEN else None
    if telegram_app:
        clear_telegram_webhook(BOT_TOKEN)

        telegram_app.add_handler(CommandHandler(["start", "help"], cmd_start))
        telegram_app.add_handler(CommandHandler("ping", cmd_ping))
        telegram_app.add_handler(CommandHandler("cancel", cmd_cancel))
        telegram_app.add_handler(CommandHandler("getst", cmd_getst))
        telegram_app.add_handler(CommandHandler("addacc", cmd_addacc))
        telegram_app.add_handler(CommandHandler("addsession", cmd_addsession))
        telegram_app.add_handler(CommandHandler("autoplay", cmd_autoplay))
        telegram_app.add_handler(CommandHandler("mode", cmd_mode))
        telegram_app.add_handler(CommandHandler("chats", cmd_chats))
        telegram_app.add_handler(CommandHandler("groups", cmd_chats))
        telegram_app.add_handler(CommandHandler("stats", cmd_stats))
        telegram_app.add_handler(MessageHandler((tg_filters.TEXT | tg_filters.PHOTO) & ~tg_filters.COMMAND, handle_private_states))

        try:
            await telegram_app.initialize()
            await telegram_app.start()
            await telegram_app.updater.start_polling(drop_pending_updates=True)
            logger.info("WordSeek Controller Bot connected successfully with python-telegram-bot!")
        except Exception as e:
            logger.warning(f"⚠️ Failed to start python-telegram-bot (retrying in 5s): {e}")
            await asyncio.sleep(5.0)
            try:
                await telegram_app.initialize()
                await telegram_app.start()
                await telegram_app.updater.start_polling(drop_pending_updates=True)
                logger.info("WordSeek Controller Bot connected successfully on retry!")
            except Exception as e2:
                logger.error(f"❌ Failed to start python-telegram-bot on retry: {e2}")

        if OWNER_ID != 0:
            try:
                await telegram_app.bot.send_message(
                    chat_id=OWNER_ID,
                    text="🤖 **WordSeek Auto Bot started successfully!** 🚀\nType /start to view dashboard.",
                    parse_mode='Markdown'
                )
            except Exception as e:
                logger.warning(f"Could not send startup message to owner: {e}")

    await idle()

    if telegram_app:
        try:
            await telegram_app.updater.stop()
            await telegram_app.stop()
            await telegram_app.shutdown()
        except Exception:
            pass

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Bot stopped gracefully by user (Ctrl+C). Exiting...")
