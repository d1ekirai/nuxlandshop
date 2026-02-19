from fastapi import FastAPI
import pymysql
import base64
import re
import json
import os
import time
import random
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="Minecraft OLX API")

# --- Shop DB ---
DB_HOST = "mysql4.joinserver.xyz"
DB_USER = "u475091_7uXzWpa84r"
DB_PASS = "mydAIR!4Okm04L!LkBvQRZEG"
DB_NAME = "s475091_minecraft_shop"

# --- Nlogin DB ---
NLOGIN_DB_HOST = "mysql3.joinserver.xyz"
NLOGIN_DB_USER = "u475091_qeuUKIbe9C"
NLOGIN_DB_PASS = "ZzLxfUeZ2Q+lJO+fQCI+RrL9"
NLOGIN_DB_NAME = "s475091_nlogin"

def get_db_connection():
    return pymysql.connect(
        host=DB_HOST,
        port=3306,
        user=DB_USER,
        password=DB_PASS,
        database=DB_NAME,
        cursorclass=pymysql.cursors.DictCursor
    )

def get_nlogin_connection():
    return pymysql.connect(
        host=NLOGIN_DB_HOST,
        port=3306,
        user=NLOGIN_DB_USER,
        password=NLOGIN_DB_PASS,
        database=NLOGIN_DB_NAME,
        cursorclass=pymysql.cursors.DictCursor
    )

def get_nlogin_name_map():
    """Fetch all player names from Nlogin DB, returns {uuid_with_dashes: name}"""
    try:
        conn = get_nlogin_connection()
        with conn.cursor() as cursor:
            cursor.execute("SELECT unique_id, last_name FROM `nlogin`")
            rows = cursor.fetchall()
        conn.close()
        result = {}
        for row in rows:
            uid = row["unique_id"]
            if uid and len(uid) == 32:
                # Add dashes to match shop format
                dashed = f"{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:]}"
                result[dashed] = row["last_name"]
            elif uid:
                result[uid] = row["last_name"]
        return result
    except Exception as e:
        print(f"Error loading Nlogin names: {e}")
        return {}

# --- МАГІЧНІ ФУНКЦІЇ ---

def decode_item(base64_string):
    """Витягує назву предмета із зашифрованого рядка Java"""
    try:
        # Декодуємо Base64
        decoded_bytes = base64.b64decode(base64_string)
        # Перетворюємо на текст, ігноруючи технічні символи
        decoded_text = decoded_bytes.decode('latin1', errors='ignore')
        
        # Шукаємо слова великими літерами з підкресленнями (напр. DIAMOND_SWORD)
        # Прибираємо \b, бо в Java серіалізації текст може бути склеєний з іншими байтами
        matches = re.findall(r'[A-Z_]{3,}', decoded_text)
        
        # Ігноруємо системні слова Java/Bukkit
        ignore_list = ['SRG', 'ORG', 'BUKKIT', 'INVENTORY', 'ITEMSTACK', 'META', 'JAVA', 'LANG', 'UNSPECIFIC']
        for match in matches:
            if match not in ignore_list:
                return match # Повертаємо знайдену назву!
                
        return "UNKNOWN_ITEM"
    except:
        return "UNKNOWN_ITEM"

def get_enchantments(base64_string):
    """Витягує список зачарувань з предмета з рівнями"""
    import struct
    
    known_enchants = {
        'DIG_SPEED': 'Efficiency',
        'DURABILITY': 'Unbreaking', 
        'DAMAGE_ALL': 'Sharpness',
        'DAMAGE_ARTHROPODS': 'Bane of Arthropods',
        'DAMAGE_UNDEAD': 'Smite',
        'KNOCKBACK': 'Knockback',
        'FIRE_ASPECT': 'Fire Aspect',
        'LOOT_BONUS_MOBS': 'Looting',
        'SILK_TOUCH': 'Silk Touch',
        'LOOT_BONUS_BLOCKS': 'Fortune',
        'ARROW_DAMAGE': 'Power',
        'ARROW_KNOCKBACK': 'Punch',
        'ARROW_FIRE': 'Flame',
        'ARROW_INFINITE': 'Infinity',
        'LUCK': 'Luck of the Sea',
        'LURE': 'Lure',
        'PROTECTION_ENVIRONMENTAL': 'Protection',
        'PROTECTION_EXPLOSIONS': 'Blast Protection',
        'PROTECTION_FALL': 'Feather Falling',
        'PROTECTION_FIRE': 'Fire Protection',
        'PROTECTION_PROJECTILE': 'Projectile Protection',
        'OXYGEN': 'Respiration',
        'WATER_WORKER': 'Aqua Affinity',
        'THORNS': 'Thorns',
        'DEPTH_STRIDER': 'Depth Strider',
        'FROST_WALKER': 'Frost Walker',
        'BINDING_CURSE': 'Curse of Binding',
        'MENDING': 'Mending',
        'VANISHING_CURSE': 'Curse of Vanishing',
        'SWEEPING_EDGE': 'Sweeping Edge',
        'LOYALTY': 'Loyalty',
        'IMPALING': 'Impaling',
        'RIPTIDE': 'Riptide',
        'CHANNELING': 'Channeling',
        'MULTISHOT': 'Multishot',
        'QUICK_CHARGE': 'Quick Charge',
        'PIERCING': 'Piercing',
        'SOUL_SPEED': 'Soul Speed',
        'SWIFT_SNEAK': 'Swift Sneak'
    }
    
    try:
        decoded_bytes = base64.b64decode(base64_string)
        decoded_text = decoded_bytes.decode('latin1', errors='ignore')
        
        # Знаходимо ВСІ слова
        all_matches = re.findall(r'[A-Z_]{3,}', decoded_text)
        
        # Фільтруємо лише зачарування (зберігаємо порядок)
        enchant_names = []
        for match in all_matches:
            if match in known_enchants and match not in enchant_names:
                enchant_names.append(match)
        
        if not enchant_names:
            return []
        
        # Знаходимо позицію ОСТАННЬОГО зачарування в тексті
        last_enchant = enchant_names[-1]
        last_pos = decoded_text.rfind(last_enchant) + len(last_enchant)
        
        # Після останнього ключа йде values array з Integer об'єктами
        # Шукаємо всі java.lang.Integer значення (патерн: sq\x00~ або q\x00~)
        remaining = decoded_bytes[last_pos:]
        levels = []
        i = 0
        while i < len(remaining) - 4:
            # sq (0x73 0x71) = new object with class reference
            if remaining[i] == 0x73 and remaining[i+1] == 0x71:
                # sq\x00~\x00\xNN = 6 bytes header, then 4 bytes int value
                if i + 10 <= len(remaining):
                    try:
                        val = struct.unpack('>i', remaining[i+6:i+10])[0]
                        if 1 <= val <= 255:
                            levels.append(val)
                    except:
                        pass
                i += 10
            else:
                i += 1
        
        # Збираємо результат: зачарування + рівень (по індексу)
        result = []
        for idx, ench in enumerate(enchant_names):
            level = levels[idx] if idx < len(levels) else 1
            result.append({
                "name": known_enchants[ench],
                "level": level
            })
        
        return result
    except:
        return []

def parse_location(loc_string):
    """Робить з рядка 'W:world,X:23.0,Y:63.0,Z:-15.0' зручний словник"""
    try:
        parts = loc_string.split(',')
        return {
            "world": parts[0].split(':')[1],
            "x": int(float(parts[1].split(':')[1])),
            "y": int(float(parts[2].split(':')[1])),
            "z": int(float(parts[3].split(':')[1]))
        }
    except:
        return loc_string

# --- RCON Config ---
RCON_HOST = "s22.joinserver.xyz"
RCON_PORT = 25705
RCON_PASSWORD = "7771488999"

def send_rcon_command(command: str):
    """Відправляє команду на сервер через RCON"""
    try:
        from mcrcon import MCRcon
        with MCRcon(RCON_HOST, RCON_PASSWORD, port=RCON_PORT, timeout=5) as mcr:
            response = mcr.command(command)
            return response
    except Exception as e:
        print(f"RCON Error: {e}")
        return None

# --- AUTHENTICATION & SESSIONS ---
from pydantic import BaseModel
import hashlib
import secrets
from typing import Optional

# Simple in-memory session storage (token -> {username, uuid})
SESSIONS = {}

# Pending verification codes: {username_lower: {"code": "123456", "uuid": "...", "expires": timestamp}}
PENDING_CODES = {}
CODE_TTL = 300  # 5 minutes

class CodeRequest(BaseModel):
    username: str

class CodeVerify(BaseModel):
    username: str
    code: str
    password: str

class UserLogin(BaseModel):
    username: str
    password: str

def hash_password(password: str) -> str:
    """Simple SHA256 hash with fixed salt"""
    salt = "minecraft_shop_secret_salt"
    return hashlib.sha256((password + salt).encode()).hexdigest()

def cleanup_expired_codes():
    """Remove expired verification codes"""
    now = time.time()
    expired = [k for k, v in PENDING_CODES.items() if v["expires"] < now]
    for k in expired:
        del PENDING_CODES[k]

@app.post("/api/register/request-code")
def request_code(req: CodeRequest):
    """Step 1: Validate player in Nlogin, generate code, send via RCON"""
    try:
        cleanup_expired_codes()
        username = req.username.strip()
        if not username:
            return {"status": "error", "message": "Введіть нікнейм"}

        # Check if player exists in Nlogin
        nlogin_conn = get_nlogin_connection()
        with nlogin_conn.cursor() as cursor:
            cursor.execute("SELECT unique_id, last_name FROM `nlogin` WHERE last_name = %s", (username,))
            nlogin_player = cursor.fetchone()
        nlogin_conn.close()

        if not nlogin_player:
            return {"status": "error", "message": "Гравець не знайдений. Спочатку зайди в гру та зареєструйся через Nlogin!"}

        # Check if already registered on site
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM web_users WHERE username = %s", (username,))
            if cursor.fetchone():
                connection.close()
                return {"status": "error", "message": "Цей гравець вже зареєстрований на сайті"}
        connection.close()

        # Generate 6-digit code
        code = str(random.randint(100000, 999999))
        uid = nlogin_player["unique_id"]
        # Convert to dashed UUID for storage
        if uid and len(uid) == 32:
            uuid_dashed = f"{uid[:8]}-{uid[8:12]}-{uid[12:16]}-{uid[16:20]}-{uid[20:]}"
        else:
            uuid_dashed = uid

        PENDING_CODES[username.lower()] = {
            "code": code,
            "uuid": uuid_dashed,
            "username": nlogin_player["last_name"],  # Original case
            "expires": time.time() + CODE_TTL
        }

        # Insert code into DB for plugin to deliver
        try:
            db = get_db_connection()
            with db.cursor() as cursor:
                # Ensure table exists (in case plugin hasn't run yet)
                cursor.execute("""
                    CREATE TABLE IF NOT EXISTS web_verify_codes (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      player_name VARCHAR(64) NOT NULL,
                      code VARCHAR(10) NOT NULL,
                      delivered TINYINT DEFAULT 0,
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                # Insert code
                cursor.execute(
                    "INSERT INTO web_verify_codes (player_name, code, delivered) VALUES (%s, %s, 0)",
                    (nlogin_player["last_name"], code)
                )
            db.commit()
            db.close()
            print(f"Verification code {code} for {nlogin_player['last_name']} written to DB")
        except Exception as e:
            print(f"DB Write Error: {e}")

        # Return success (without code)
        return {"status": "success", "message": "Код відправлено в гру! Введіть його на сайті."}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

@app.post("/api/register/verify")
def verify_code(req: CodeVerify):
    """Step 2: Verify code and create account"""
    try:
        cleanup_expired_codes()
        username = req.username.strip()
        key = username.lower()

        if not username or not req.code or not req.password:
            return {"status": "error", "message": "Заповніть всі поля"}

        if len(req.password) < 4:
            return {"status": "error", "message": "Пароль має бути мінімум 4 символи"}

        pending = PENDING_CODES.get(key)
        if not pending:
            return {"status": "error", "message": "Спочатку отримайте код верифікації"}

        if time.time() > pending["expires"]:
            del PENDING_CODES[key]
            return {"status": "error", "message": "Код протермінований. Запросіть новий"}

        if req.code.strip() != pending["code"]:
            return {"status": "error", "message": "Невірний код"}

        # Create web_users entry
        hashed_pw = hash_password(req.password)
        connection = get_db_connection()
        with connection.cursor() as cursor:
            cursor.execute("SELECT id FROM web_users WHERE username = %s", (pending["username"],))
            if cursor.fetchone():
                connection.close()
                del PENDING_CODES[key]
                return {"status": "error", "message": "Цей гравець вже зареєстрований"}

            cursor.execute(
                "INSERT INTO web_users (username, password_hash, uuid) VALUES (%s, %s, %s)",
                (pending["username"], hashed_pw, pending["uuid"])
            )
            connection.commit()
        connection.close()

        del PENDING_CODES[key]
        return {"status": "success", "message": "Акаунт створено! Тепер увійдіть."}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

@app.post("/api/login")
def login(user: UserLogin):
    try:
        connection = get_db_connection()
        hashed_pw = hash_password(user.password)

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username, uuid FROM web_users WHERE username = %s AND password_hash = %s",
                (user.username, hashed_pw)
            )
            db_user = cursor.fetchone()

            if db_user:
                token = secrets.token_hex(16)
                SESSIONS[token] = {"username": db_user["username"], "uuid": db_user.get("uuid", "")}
                return {
                    "status": "success",
                    "token": token,
                    "username": db_user["username"],
                    "uuid": db_user.get("uuid", "")
                }
            else:
                return {"status": "error", "message": "Невірний логін або пароль"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        if 'connection' in locals() and connection.open:
            connection.close()

@app.get("/api/me")
def get_current_user(token: str):
    session = SESSIONS.get(token)
    if not session:
        return {"status": "error", "message": "Invalid token"}
    return {"status": "success", "username": session["username"], "uuid": session.get("uuid", "")}

@app.post("/api/logout")
def logout(token: str):
    if token in SESSIONS:
        del SESSIONS[token]
    return {"status": "success"}

# --- НАШІ ВЕБ-ШЛЯХИ ---

@app.get("/api/shops")
def get_all_shops():
    try:
        connection = get_db_connection()

        # Load player names from Nlogin
        uuid_map = get_nlogin_name_map()

        with connection.cursor() as cursor:
            cursor.execute("SELECT location, owner, item, buyPrice, sellPrice FROM ecs_shopdata;")
            raw_shops = cursor.fetchall()

            clean_shops = []
            for shop in raw_shops:
                clean_shop = {
                    "owner_uuid": shop["owner"],
                    "owner_name": uuid_map.get(shop["owner"], None),
                    "item_name": decode_item(shop["item"]),
                    "enchants": get_enchantments(shop["item"]),
                    "buy_price": shop["buyPrice"],
                    "sell_price": shop["sellPrice"],
                    "location": parse_location(shop["location"])
                }
                clean_shops.append(clean_shop)

            return {"status": "success", "total_shops": len(clean_shops), "shops": clean_shops}
    except Exception as e:
        return {"status": "error", "message": str(e)}
    finally:
        if 'connection' in locals() and connection.open:
            connection.close()

def normalize_uuid(uuid_str: str) -> str:
    """Нормалізує UUID у формат з дефісами"""
    clean = uuid_str.replace("-", "").lower()
    if len(clean) == 32:
        return f"{clean[:8]}-{clean[8:12]}-{clean[12:16]}-{clean[16:20]}-{clean[20:]}"
    return uuid_str

@app.get("/api/balance/{uuid}")
def get_player_balance(uuid: str):
    """Читає баланс гравця з Essentials userdata"""
    import yaml
    
    # Пробуємо обидва формати UUID
    dashed_uuid = normalize_uuid(uuid)
    
    userdata_path = os.path.join("Essentials", "userdata", f"{dashed_uuid}.yml")
    
    # Якщо не знайшли — шукаємо за cleaned UUID серед усіх файлів
    if not os.path.exists(userdata_path):
        clean_target = uuid.replace("-", "").lower()
        userdata_dir = os.path.join("Essentials", "userdata")
        if os.path.exists(userdata_dir):
            for fname in os.listdir(userdata_dir):
                if fname.endswith(".yml"):
                    file_uuid_clean = fname.replace(".yml", "").replace("-", "").lower()
                    if file_uuid_clean == clean_target:
                        userdata_path = os.path.join(userdata_dir, fname)
                        break
    
    try:
        if os.path.exists(userdata_path):
            with open(userdata_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            
            money = data.get("money", "0")
            last_name = data.get("last-account-name", None)
            
            return {
                "status": "success",
                "uuid": dashed_uuid,
                "balance": float(money),
                "last_name": last_name
            }
        else:
            return {"status": "error", "message": "Player not found"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


# --- Notification API ---
from pydantic import BaseModel

class NotifyRequest(BaseModel):
    seller_uuid: str
    buyer_name: str
    item_name: str
    item_display_name: str = ""

@app.post("/api/notify")
def send_notification(req: NotifyRequest):
    """Відправляє сповіщення продавцю"""
    try:
        # Нормалізуємо UUID продавця
        seller_uuid = normalize_uuid(req.seller_uuid)
        
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO notifications (seller_uuid, buyer_name, item_name) VALUES (%s, %s, %s)",
                (seller_uuid, req.buyer_name, req.item_name)
            )
            connection.commit()
        connection.close()

        # Спроба надіслати повідомлення в гру через RCON
        display = req.item_display_name or req.item_name
        seller_name = None
        # Шукаємо ім'я продавця в Essentials
        userdata_path = os.path.join("Essentials", "userdata", f"{seller_uuid}.yml")
        
        # Якщо не знайшли за прямим шляхом, шукаємо перебором (на випадок якщо нормалізація не допомогла)
        if not os.path.exists(userdata_path):
            clean_target = req.seller_uuid.replace("-", "").lower()
            userdata_dir = os.path.join("Essentials", "userdata")
            if os.path.exists(userdata_dir):
                for fname in os.listdir(userdata_dir):
                    if fname.endswith(".yml"):
                        file_uuid_clean = fname.replace(".yml", "").replace("-", "").lower()
                        if file_uuid_clean == clean_target:
                            userdata_path = os.path.join(userdata_dir, fname)
                            break

        if os.path.exists(userdata_path):
            import yaml
            with open(userdata_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f)
            seller_name = data.get("last-account-name")
        
        if seller_name and RCON_PASSWORD:
            # Use tellraw for Paper compatibility (JSON text components)
            import json
            tellraw_msg = json.dumps([
                {"text": "[Маркет] ", "color": "yellow", "bold": True},
                {"text": req.buyer_name, "color": "white"},
                {"text": " хоче купити ", "color": "green"},
                {"text": display, "color": "white", "bold": True},
                {"text": "! Перевір свій магазин.", "color": "green"}
            ])
            rcon_result = send_rcon_command(f'tellraw {seller_name} {tellraw_msg}')
            print(f"RCON tellraw to {seller_name}: result={rcon_result}")
            return {"status": "success", "message": "Сповіщення відправлено!", "rcon_sent": True, "rcon_result": str(rcon_result)}
        else:
            print(f"RCON skipped: seller_name={seller_name}, RCON_PASSWORD={'set' if RCON_PASSWORD else 'empty'}")
            return {"status": "success", "message": "Сповіщення збережено (гравець офлайн)", "rcon_sent": False}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"status": "error", "message": str(e)}

@app.get("/api/notifications/{uuid}")
def get_notifications(uuid: str):
    """Отримати сповіщення для гравця"""
    try:
        target_uuid = normalize_uuid(uuid)
        
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, buyer_name, item_name, created_at, is_read FROM notifications WHERE seller_uuid = %s ORDER BY created_at DESC LIMIT 50",
                (target_uuid,)
            )
            notifs = cursor.fetchall()
            # Convert datetime to string
            for n in notifs:
                n['created_at'] = str(n['created_at'])
        connection.close()
        
        unread = sum(1 for n in notifs if not n['is_read'])
        return {"status": "success", "notifications": notifs, "unread": unread}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/notifications/read/{uuid}")
def mark_notifications_read(uuid: str):
    """Позначити сповіщення як прочитані"""
    try:
        target_uuid = normalize_uuid(uuid)
        
        connection = get_db_connection()

        with connection.cursor() as cursor:
            cursor.execute("UPDATE notifications SET is_read = 1 WHERE seller_uuid = %s", (target_uuid,))
            connection.commit()
        connection.close()
        return {"status": "success"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

# Заміни стару функцію read_root() на цю:
@app.get("/", response_class=HTMLResponse)
def read_root():
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"<h1>Помилка</h1><p>Не вдалося знайти файл index.html. Перевір, чи він у тій самій папці!</p>"

@app.get("/profile", response_class=HTMLResponse)
def read_profile():
    try:
        with open("profile.html", "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        return f"<h1>Помилка</h1><p>Не вдалося знайти файл profile.html.</p>"