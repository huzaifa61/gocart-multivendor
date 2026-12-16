#!/usr/bin/env python3
"""Marketplace demo: products, services, tasks, orders, reviews, fees, ads, support, staff roles.
India + Indonesia (INR / IDR). Zero dependencies (Python 3.8+ stdlib only).
Run: python3 server.py  ->  http://localhost:8000
"""
import hashlib, json, os, re, secrets, sqlite3, sys, time, mimetypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote

import hmac, base64
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# On Vercel the project directory is read-only: use /tmp (demo data resets on cold start)
DB = "/tmp/marketplace.db" if os.environ.get("VERCEL") else os.path.join(ROOT, "marketplace.db")
SECRET = (os.environ.get("SESSION_SECRET") or secrets.token_hex(32)).encode()
CUR = {"India": "INR", "Indonesia": "IDR"}
CITIES = {
    "India": ["Mumbai", "Delhi", "Bengaluru", "Hyderabad"],
    "Indonesia": ["Jakarta", "Bandung", "Surabaya", "Denpasar"],
}
KINDS = {"products": "seller_id", "services": "provider_id", "tasks": "client_id"}
CATEGORIES = {
    "products": ["Fashion", "Home & Living", "Food & Drink", "Electronics", "Beauty"],
    "services": ["Cleaning", "Repair", "Delivery", "Tutoring", "Skilled Work", "Wellness"],
    "tasks": ["Delivery", "Errands", "Assembly", "Moving", "Tutoring"],
}
ROLE_PERMS = {  # staff roles -> permissions
    "admin": ["users", "listings", "disputes", "tickets", "orders", "fees", "ads", "permissions"],
    "moderator": ["listings", "disputes"],
    "support": ["disputes", "tickets"],
    "finance": ["orders", "fees", "users"],
    "user": [],
}
DEFAULT_SETTINGS = {
    "commission_free": 6, "commission_plus": 4, "commission_pro": 2,
    "limit_free": 5, "limit_plus": 20, "limit_pro": 1000,
    "featured_days": 7, "featured_inr": 99, "featured_idr": 20000,
    "plus_inr": 499, "plus_idr": 99000, "pro_inr": 1499, "pro_idr": 299000,
}
SESSION_TTL = 24 * 3600
FAILS = {}  # email -> [timestamps]

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, pw TEXT, salt TEXT,
  country TEXT, city TEXT, role TEXT DEFAULT 'user', mode TEXT DEFAULT 'buyer', store_name TEXT DEFAULT '',
  bio TEXT DEFAULT '', membership TEXT DEFAULT 'free', created REAL);
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY, seller_id INT, title TEXT, description TEXT, price REAL,
  country TEXT, city TEXT, category TEXT, stock INT DEFAULT 1, featured_until REAL DEFAULT 0,
  moderation TEXT DEFAULT 'visible', created REAL);
CREATE TABLE IF NOT EXISTS services(id INTEGER PRIMARY KEY, provider_id INT, title TEXT, description TEXT, price REAL,
  country TEXT, city TEXT, category TEXT, featured_until REAL DEFAULT 0, moderation TEXT DEFAULT 'visible', created REAL);
CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY, client_id INT, title TEXT, description TEXT, price REAL,
  country TEXT, city TEXT, category TEXT, status TEXT DEFAULT 'open', moderation TEXT DEFAULT 'visible', created REAL);
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, service_id INT, client_id INT, date TEXT, note TEXT,
  status TEXT DEFAULT 'pending', created REAL);
CREATE TABLE IF NOT EXISTS offers(id INTEGER PRIMARY KEY, task_id INT, helper_id INT, price REAL, message TEXT,
  status TEXT DEFAULT 'pending', created REAL);
CREATE TABLE IF NOT EXISTS disputes(id INTEGER PRIMARY KEY, reporter_id INT, ref_type TEXT, ref_id INT, reason TEXT,
  details TEXT, status TEXT DEFAULT 'open', created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS dispute_notes(id INTEGER PRIMARY KEY, dispute_id INT, admin_id INT, note TEXT, created REAL);
CREATE TABLE IF NOT EXISTS favorites(user_id INT, kind TEXT, item_id INT, created REAL, PRIMARY KEY(user_id,kind,item_id));
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY, user_id INT, kind TEXT, item_id INT, rating INT, comment TEXT,
  created REAL, UNIQUE(user_id,kind,item_id));
CREATE TABLE IF NOT EXISTS inquiries(id INTEGER PRIMARY KEY, kind TEXT, item_id INT, from_id INT, to_id INT, message TEXT,
  reply TEXT, created REAL);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY, buyer_id INT, product_id INT, seller_id INT, qty INT, total REAL,
  fee REAL, currency TEXT, status TEXT DEFAULT 'placed', tracking TEXT DEFAULT '', address TEXT, created REAL, updated REAL);
CREATE TABLE IF NOT EXISTS order_events(id INTEGER PRIMARY KEY, order_id INT, status TEXT, note TEXT, created REAL);
CREATE TABLE IF NOT EXISTS ledger(id INTEGER PRIMARY KEY, user_id INT, type TEXT, amount REAL, currency TEXT, ref TEXT, created REAL);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value REAL);
CREATE TABLE IF NOT EXISTS ads(id INTEGER PRIMARY KEY, title TEXT, text TEXT, emoji TEXT, link_kind TEXT, active INT DEFAULT 1, created REAL);
CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, user_id INT, type TEXT, subject TEXT, message TEXT,
  status TEXT DEFAULT 'open', reply TEXT DEFAULT '', created REAL, updated REAL);
"""


def db():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def hash_pw(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 50000).hex()


def q(sql, args=()):
    c = db()
    try:
        return [dict(r) for r in c.execute(sql, args).fetchall()]
    finally:
        c.close()


def q1(sql, args=()):
    r = q(sql, args)
    return r[0] if r else None


def ex(sql, args=()):
    c = db()
    try:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid
    finally:
        c.close()


def add_user(name, email, pw, country, city, role="user", mode="buyer", store="", bio="", plan="free"):
    salt = secrets.token_hex(8)
    return ex("INSERT INTO users(name,email,pw,salt,country,city,role,mode,store_name,bio,membership,created) "
              "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
              (name, email.lower(), hash_pw(pw, salt), salt, country, city, role, mode, store, bio, plan, time.time()))


def settings():
    s = dict(DEFAULT_SETTINGS)
    for r in q("SELECT key,value FROM settings"):
        s[r["key"]] = r["value"]
    return s


def seed():
    c = db()
    c.executescript(SCHEMA)
    for k, v in DEFAULT_SETTINGS.items():
        c.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
    c.commit()
    n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    c.close()
    if n:
        return
    t = time.time()
    DAY = 86400
    add_user("Admin", "admin@marketplace.demo", "admin123", "India", "Mumbai", "admin")
    add_user("Maya Moderator", "moderator@marketplace.demo", "staff123", "India", "Delhi", "moderator")
    add_user("Sam Support", "support@marketplace.demo", "staff123", "India", "Delhi", "support")
    add_user("Fiona Finance", "finance@marketplace.demo", "staff123", "India", "Mumbai", "finance")
    asha = add_user("Asha Rao", "asha@marketplace.demo", "demo123", "India", "Bengaluru", "user", "seller",
                    "Asha's Handmade", "Handloom textiles and home goods from Bengaluru. Family run since 2015.", "plus")
    budi = add_user("Budi Santoso", "budi@marketplace.demo", "demo123", "Indonesia", "Jakarta", "user", "seller",
                    "Toko Budi Nusantara", "Batik, kopi and rattan crafts from across Indonesia.", "pro")
    riya = add_user("Riya Mehta", "riya@marketplace.demo", "demo123", "India", "Mumbai")
    sari = add_user("Sari Putri", "sari@marketplace.demo", "demo123", "Indonesia", "Bandung")
    dev = add_user("Dev Kumar", "dev@marketplace.demo", "demo123", "India", "Delhi", "user", "seller",
                   "Dev Tutors", "Maths and science tutor, 8 years of experience.")
    for kind, names in CATEGORIES.items():
        pass  # categories are constants shared by client and server

    prods = [  # seller, title, desc, price, country, city, category, stock, featured
        (asha, "Handloom cotton saree", "Hand-woven, natural dyes.", 3200, "India", "Bengaluru", "Fashion", 8, 1),
        (asha, "Copper water bottle (1L)", "Pure copper, leak-proof lid.", 850, "India", "Bengaluru", "Home & Living", 25, 0),
        (asha, "Masala chai gift box", "6 blends from Assam and Kerala.", 1200, "India", "Bengaluru", "Food & Drink", 40, 0),
        (asha, "Jute market tote", "Sturdy handmade tote bag.", 450, "India", "Bengaluru", "Fashion", 30, 0),
        (budi, "Batik tulis shirt", "Hand-drawn batik from Solo.", 450000, "Indonesia", "Jakarta", "Fashion", 12, 1),
        (budi, "Kopi Gayo 250g", "Single-origin Aceh arabica.", 95000, "Indonesia", "Jakarta", "Food & Drink", 60, 0),
        (budi, "Rattan woven basket", "Handmade storage basket.", 180000, "Indonesia", "Jakarta", "Home & Living", 15, 0),
        (budi, "Sambal gift set", "Three small-batch sambals.", 120000, "Indonesia", "Jakarta", "Food & Drink", 35, 0),
    ]
    for p in prods:
        ex("INSERT INTO products(seller_id,title,description,price,country,city,category,stock,featured_until,created) "
           "VALUES(?,?,?,?,?,?,?,?,?,?)", p[:8] + (t + 30 * DAY if p[8] else 0, t))
    servs = [
        (asha, "Home deep cleaning", "2-person crew, 4 hours, supplies included.", 2500, "India", "Bengaluru", "Cleaning", 1),
        (asha, "Bicycle repair at home", "Tune-up and puncture fix.", 600, "India", "Bengaluru", "Repair", 0),
        (dev, "Maths tutoring (grades 8-12)", "One-to-one online or at home, 60 minutes.", 700, "India", "Delhi", "Tutoring", 1),
        (dev, "Same-day parcel delivery", "Bike courier within Delhi NCR.", 250, "India", "Delhi", "Delivery", 0),
        (budi, "Pijat panggilan (home massage)", "60-minute licensed therapist.", 250000, "Indonesia", "Jakarta", "Wellness", 0),
        (budi, "Jasa servis AC", "AC cleaning and gas refill.", 300000, "Indonesia", "Jakarta", "Skilled Work", 1),
        (budi, "Les privat Bahasa Inggris", "Private English lessons for adults.", 200000, "Indonesia", "Jakarta", "Tutoring", 0),
    ]
    for s in servs:
        ex("INSERT INTO services(provider_id,title,description,price,country,city,category,featured_until,created) "
           "VALUES(?,?,?,?,?,?,?,?,?)", s[:7] + (t + 30 * DAY if s[7] else 0, t))
    tasks = [
        (riya, "Assemble IKEA wardrobe", "PAX wardrobe, 2 doors. Tools provided.", 1500, "India", "Mumbai", "Assembly"),
        (riya, "Grocery run and passport office queue", "Saturday morning errands.", 800, "India", "Mumbai", "Errands"),
        (sari, "Pindahan kos: bantu angkut barang", "Pindah 2 km, sekitar 15 kardus.", 350000, "Indonesia", "Bandung", "Moving"),
        (sari, "Antar dokumen ke kantor pajak", "Pengantaran dokumen, sekali jalan.", 90000, "Indonesia", "Bandung", "Delivery"),
    ]
    for k in tasks:
        ex("INSERT INTO tasks(client_id,title,description,price,country,city,category,created) VALUES(?,?,?,?,?,?,?,?)", k + (t,))
    ex("INSERT INTO bookings(service_id,client_id,date,note,status,created) VALUES(1,?,?,?,?,?)",
       (riya, "2026-12-03", "Flat is 2BHK, please bring own mop.", "pending", t))
    ex("INSERT INTO bookings(service_id,client_id,date,note,status,created) VALUES(3,?,?,?,?,?)",
       (riya, "2026-11-10", "Algebra revision.", "completed", t - 10 * DAY))
    ex("INSERT INTO offers(task_id,helper_id,price,message,created) VALUES(1,?,?,?,?)",
       (asha, 1400, "I have assembled these before; can come Sunday.", t))
    ex("INSERT INTO offers(task_id,helper_id,price,message,created) VALUES(1,?,?,?,?)",
       (dev, 1300, "Available Saturday afternoon.", t))
    # orders in various states
    rate = {"free": 6, "plus": 4, "pro": 2}
    def order(buyer, pid, qty, status, tracking, address, days_ago):
        p = q1("SELECT * FROM products WHERE id=?", (pid,))
        sel = q1("SELECT membership FROM users WHERE id=?", (p["seller_id"],))
        total = p["price"] * qty
        fee = round(total * rate[sel["membership"]] / 100, 2)
        cur = CUR[p["country"]]
        ts = t - days_ago * DAY
        oid = ex("INSERT INTO orders(buyer_id,product_id,seller_id,qty,total,fee,currency,status,tracking,address,created,updated) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?,?,?)", (buyer, pid, p["seller_id"], qty, total, fee, cur, status, tracking, address, ts, ts))
        steps = ["placed", "confirmed", "shipped", "delivered"]
        for s_ in steps[: steps.index(status) + 1] if status in steps else ["placed", "cancelled"]:
            ex("INSERT INTO order_events(order_id,status,note,created) VALUES(?,?,?,?)", (oid, s_, "", ts))
        if status == "delivered":
            ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)",
               (p["seller_id"], "commission", fee, cur, "order #%d" % oid, ts))
        return oid
    order(riya, 1, 1, "delivered", "BLR778812", "12 Linking Rd, Bandra, Mumbai", 14)
    order(riya, 2, 2, "shipped", "BLR778990", "12 Linking Rd, Bandra, Mumbai", 3)
    order(sari, 5, 1, "delivered", "JNE55102", "Jl. Dago 45, Bandung", 12)
    order(sari, 6, 3, "placed", "", "Jl. Dago 45, Bandung", 0)
    ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)", (asha, "membership", 499, "INR", "Plus plan", t - 20 * DAY))
    ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)", (budi, "membership", 299000, "IDR", "Pro plan", t - 25 * DAY))
    ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)", (asha, "featured", 99, "INR", "Featured listing", t - 5 * DAY))
    for u, kind, iid, rating, comment in [
        (riya, "products", 1, 5, "Beautiful weave, true to the photos."),
        (sari, "products", 5, 4, "Lovely shirt. Shipping took a little longer than expected."),
        (riya, "services", 3, 5, "Patient and clear. My exam scores went up."),
    ]:
        ex("INSERT INTO reviews(user_id,kind,item_id,rating,comment,created) VALUES(?,?,?,?,?,?)", (u, kind, iid, rating, comment, t - 2 * DAY))
    for u, kind, iid in [(riya, "products", 5), (riya, "services", 6), (sari, "products", 1), (sari, "services", 1)]:
        ex("INSERT INTO favorites(user_id,kind,item_id,created) VALUES(?,?,?,?)", (u, kind, iid, t))
    ex("INSERT INTO inquiries(kind,item_id,from_id,to_id,message,reply,created) VALUES(?,?,?,?,?,?,?)",
       ("products", 1, riya, asha, "Does the saree come in blue?", "Yes, indigo is available. I can list it separately.", t - DAY))
    ex("INSERT INTO inquiries(kind,item_id,from_id,to_id,message,reply,created) VALUES(?,?,?,?,?,?,?)",
       ("services", 5, sari, budi, "Is a female therapist available?", "", t))
    for a in [("Free shipping weekend", "Orders from featured sellers ship free this weekend.", "\U0001F69A", "products"),
              ("Learn something new", "Book a tutor from IDR 200,000 or INR 700.", "\U0001F4DA", "services"),
              ("Earn on your free time", "Become a helper and take tasks near you.", "\U0001F4AA", "tasks")]:
        ex("INSERT INTO ads(title,text,emoji,link_kind,created) VALUES(?,?,?,?,?)", a + (t,))
    ex("INSERT INTO disputes(reporter_id,ref_type,ref_id,reason,details,created,updated) VALUES(?,?,?,?,?,?,?)",
       (sari, "product", 5, "Item not as described", "Batik looks printed, not hand-drawn as the listing says.", t, t))
    ex("INSERT INTO tickets(user_id,type,subject,message,created,updated) VALUES(?,?,?,?,?,?)",
       (riya, "suggestion", "Add wishlist sharing", "Would love to share my favorites with friends.", t, t))
    ex("INSERT INTO tickets(user_id,type,subject,message,created,updated) VALUES(?,?,?,?,?,?)",
       (sari, "complaint", "Refund took too long", "My last refund took 9 days.", t - DAY, t - DAY))


# ---------------------------------------------------------------- helpers
class Err(Exception):
    def __init__(self, msg, code=400):
        self.msg, self.code = msg, code


def need(cond, msg, code=400):
    if not cond:
        raise Err(msg, code)


def num(v, name="price", mx=1e10):
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise Err(name + " must be a number")
    need(0 <= f <= mx, name + " is out of range")
    return f


def text(v, name, mx, required=False):
    s = str(v or "").strip()
    need(not required or s, name + " is required")
    need(len(s) <= mx, name + " is too long (max %d)" % mx)
    return s


def clean_listing(kind, b):
    title = text(b.get("title"), "Title", 120, True)
    country, city = b.get("country"), b.get("city")
    need(country in CUR, "Country must be India or Indonesia")
    need(city in CITIES[country], "Pick a city in " + country)
    cat = b.get("category")
    need(cat in CATEGORIES[kind], "Pick a category")
    stock = 1
    if kind == "products":
        stock = int(num(b.get("stock", 1), "Stock", 100000))
    return title, text(b.get("description"), "Description", 2000), num(b.get("price")), country, city, cat, stock


def rate_for(plan, s=None):
    s = s or settings()
    return s["commission_" + plan]


def decorate(kind, rows, uid=None):
    owner = KINDS[kind]
    ids = {r[owner] for r in rows}
    names = {}
    if ids:
        for u in q("SELECT id,name,store_name,membership FROM users WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids)):
            names[u["id"]] = u
    now = time.time()
    favs = set()
    if uid:
        favs = {r["item_id"] for r in q("SELECT item_id FROM favorites WHERE user_id=? AND kind=?", (uid, kind))}
    for r in rows:
        r["currency"] = CUR[r["country"]]
        r["owner_id"] = r[owner]
        u = names.get(r[owner], {})
        r["owner_name"] = u.get("store_name") or u.get("name", "?")
        r["owner_plan"] = u.get("membership", "free")
        r["featured"] = bool(r.get("featured_until") and r["featured_until"] > now)
        r["fav"] = r["id"] in favs
        if kind in ("products", "services"):
            a = q1("SELECT AVG(rating) a, COUNT(*) n FROM reviews WHERE kind=? AND item_id=?", (kind, r["id"]))
            r["rating"] = round(a["a"], 1) if a["n"] else None
            r["reviews"] = a["n"]
    return rows


def get_item(kind, iid):
    return q1("SELECT * FROM %s WHERE id=?" % kind, (iid,))


# ---------------------------------------------------------------- API
class API:
    def __init__(self, user, body, query):
        self.user, self.body, self.query = user, body, query

    def me_required(self):
        need(self.user, "Please log in", 401)
        return self.user

    def perms(self):
        return ROLE_PERMS.get(self.user["role"], []) if self.user else []

    def perm(self, name):
        self.me_required()
        need(name in self.perms(), "You don't have permission (%s)" % name, 403)

    def mode_required(self, mode):
        u = self.me_required()
        need(u["mode"] == mode, "Switch to %s mode to do this" % ("Buyer/Client" if mode == "buyer" else "Seller/Helper"), 403)
        return u

    def pub(self, uid):
        r = q1("SELECT id,name,email,country,city,role,mode,store_name,bio,membership FROM users WHERE id=?", (uid,))
        r["currency"] = CUR[r["country"]]
        r["perms"] = ROLE_PERMS.get(r["role"], [])
        return r


H = []  # (method, regex, fn)


def route(method, pattern):
    def deco(fn):
        H.append((method, re.compile("^" + pattern + "$"), fn))
        return fn
    return deco


# --- account -------------------------------------------------------
def make_token(uid):
    """Stateless signed token (works across serverless instances)."""
    payload = "%d.%d" % (uid, int(time.time() + SESSION_TTL))
    sig = hmac.new(SECRET, payload.encode(), hashlib.sha256).hexdigest()[:40]
    return payload + "." + sig


def check_token(tok):
    try:
        uid, exp, sig = tok.split(".")
        good = hmac.new(SECRET, ("%s.%s" % (uid, exp)).encode(), hashlib.sha256).hexdigest()[:40]
        if hmac.compare_digest(sig, good) and int(exp) > time.time():
            return int(uid)
    except Exception:
        pass
    return None


def start_session(a, uid):
    return {"token": make_token(uid), "user": a.pub(uid)}


@route("POST", r"/api/register")
def register(a):
    b = a.body
    name, email, pw = text(b.get("name"), "Name", 80, True), text(b.get("email"), "Email", 120).lower(), b.get("password") or ""
    need(re.match(r"[^@\s]+@[^@\s]+\.[^@\s]+$", email), "Valid email required")
    need(6 <= len(pw) <= 100, "Password must be 6 to 100 characters")
    need(b.get("country") in CUR and b.get("city") in CITIES[b["country"]], "Pick country and city")
    need(not q("SELECT 1 FROM users WHERE email=?", (email,)), "Email already registered")
    return start_session(a, add_user(name, email, pw, b["country"], b["city"]))


@route("POST", r"/api/login")
def login(a):
    email, pw = (a.body.get("email") or "").lower()[:120], str(a.body.get("password") or "")[:100]
    now = time.time()
    FAILS[email] = [x for x in FAILS.get(email, []) if now - x < 600]
    need(len(FAILS[email]) < 5, "Too many failed attempts. Try again in 10 minutes.", 429)
    u = q1("SELECT * FROM users WHERE email=?", (email,))
    if not (u and hash_pw(pw, u["salt"]) == u["pw"]):
        FAILS[email].append(now)
        raise Err("Wrong email or password", 401)
    FAILS.pop(email, None)
    return start_session(a, u["id"])


@route("POST", r"/api/logout")
def logout(a):
    return {"ok": True}


@route("GET", r"/api/me")
def me(a):
    s = settings()
    return {"user": a.pub(a.user["id"]) if a.user else None, "cities": CITIES, "currencies": CUR,
            "categories": CATEGORIES, "settings": s, "roles": list(ROLE_PERMS)}


@route("POST", r"/api/mode")
def set_mode(a):
    u = a.me_required()
    need(a.body.get("mode") in ("buyer", "seller"), "Invalid mode")
    ex("UPDATE users SET mode=? WHERE id=?", (a.body["mode"], u["id"]))
    return {"user": a.pub(u["id"])}


@route("PUT", r"/api/profile")
def profile(a):
    u = a.me_required()
    b = a.body
    name = text(b.get("name"), "Name", 80, True)
    need(b.get("country") in CUR and b.get("city") in CITIES[b["country"]], "Pick country and city")
    ex("UPDATE users SET name=?,store_name=?,bio=?,country=?,city=? WHERE id=?",
       (name, text(b.get("store_name"), "Store name", 80), text(b.get("bio"), "Bio", 600), b["country"], b["city"], u["id"]))
    return {"user": a.pub(u["id"])}


@route("GET", r"/api/stores/(\d+)")
def store(a, uid):
    u = q1("SELECT id,name,store_name,bio,city,country,membership,created FROM users WHERE id=?", (int(uid),))
    need(u, "Store not found", 404)
    out = {"seller": u, "currency": CUR[u["country"]]}
    for kind in ("products", "services"):
        rows = q("SELECT * FROM %s WHERE %s=? AND moderation='visible' ORDER BY id DESC" % (kind, KINDS[kind]), (u["id"],))
        out[kind] = decorate(kind, rows, a.user and a.user["id"])
    rr = [x for k in ("products", "services") for it in out[k] for x in [it["rating"]] * it["reviews"] if x]
    out["rating"] = round(sum(rr) / len(rr), 1) if rr else None
    out["review_count"] = len(rr)
    out["sales"] = q1("SELECT COUNT(*) n FROM orders WHERE seller_id=? AND status='delivered'", (u["id"],))["n"]
    return out


# --- listings ------------------------------------------------------
def list_kind(a, kind):
    owner = KINDS[kind]
    sql, args = "SELECT * FROM %s WHERE 1=1" % kind, []
    if a.query.get("mine"):
        sql += " AND %s=?" % owner
        args.append(a.me_required()["id"])
    else:
        sql += " AND moderation='visible'"
    for f in ("country", "city", "category"):
        if a.query.get(f):
            sql += " AND %s=?" % f
            args.append(a.query[f])
    if a.query.get("q"):
        sql += " AND (title LIKE ? OR description LIKE ?)"
        args += ["%" + a.query["q"][:80] + "%"] * 2
    if a.query.get("min"):
        sql += " AND price>=?"; args.append(num(a.query["min"], "min"))
    if a.query.get("max"):
        sql += " AND price<=?"; args.append(num(a.query["max"], "max"))
    sort = a.query.get("sort", "")
    order = {"price_asc": "price ASC", "price_desc": "price DESC", "new": "id DESC"}.get(sort)
    if not order:
        order = ("featured_until>%f DESC, id DESC" % time.time()) if kind != "tasks" else "id DESC"
    rows = decorate(kind, q(sql + " ORDER BY " + order, tuple(args)), a.user and a.user["id"])
    if sort == "rating":
        rows.sort(key=lambda r: (r.get("rating") or 0), reverse=True)
    return {"items": rows}


def item_detail(a, kind, iid):
    r = get_item(kind, iid)
    need(r, "Not found", 404)
    uid = a.user and a.user["id"]
    staff = bool(a.perms() and "listings" in a.perms())
    need(r["moderation"] == "visible" or staff or (uid and r[KINDS[kind]] == uid), "Not found", 404)
    item = decorate(kind, [r], uid)[0]
    out = {"item": item, "reviews": [], "can_review": False}
    if kind in ("products", "services"):
        out["reviews"] = q("""SELECT v.rating, v.comment, v.created, u.name FROM reviews v JOIN users u ON u.id=v.user_id
                              WHERE v.kind=? AND v.item_id=? ORDER BY v.id DESC""", (kind, iid))
        if uid and item["owner_id"] != uid and not q1("SELECT 1 FROM reviews WHERE user_id=? AND kind=? AND item_id=?", (uid, kind, iid)):
            if kind == "products":
                out["can_review"] = bool(q1("SELECT 1 FROM orders WHERE buyer_id=? AND product_id=? AND status='delivered'", (uid, iid)))
            else:
                out["can_review"] = bool(q1("SELECT 1 FROM bookings WHERE client_id=? AND service_id=? AND status='completed'", (uid, iid)))
    out["seller"] = q1("SELECT id,name,store_name,city,country,membership FROM users WHERE id=?", (item["owner_id"],))
    return out


def create_kind(a, kind):
    u = a.mode_required("buyer" if kind == "tasks" else "seller")
    title, desc, price, country, city, cat, stock = clean_listing(kind, a.body)
    if kind != "tasks":
        s = settings()
        used = q1("SELECT (SELECT COUNT(*) FROM products WHERE seller_id=?)+(SELECT COUNT(*) FROM services WHERE provider_id=?) n", (u["id"], u["id"]))["n"]
        lim = s["limit_" + u["membership"]]
        need(used < lim, "Listing limit reached on your %s plan (%d). Upgrade your membership to add more." % (u["membership"], lim), 403)
    owner = KINDS[kind]
    if kind == "products":
        i = ex("INSERT INTO products(seller_id,title,description,price,country,city,category,stock,created) VALUES(?,?,?,?,?,?,?,?,?)",
               (u["id"], title, desc, price, country, city, cat, stock, time.time()))
    else:
        i = ex("INSERT INTO %s(%s,title,description,price,country,city,category,created) VALUES(?,?,?,?,?,?,?,?)" % (kind, owner),
               (u["id"], title, desc, price, country, city, cat, time.time()))
    return {"id": i}


def own_row(a, kind, rid):
    u = a.me_required()
    r = get_item(kind, rid)
    need(r, "Not found", 404)
    need(r[KINDS[kind]] == u["id"] or "listings" in a.perms(), "Not yours", 403)
    return r


def update_kind(a, kind, rid):
    own_row(a, kind, rid)
    title, desc, price, country, city, cat, stock = clean_listing(kind, a.body)
    if kind == "products":
        ex("UPDATE products SET title=?,description=?,price=?,country=?,city=?,category=?,stock=? WHERE id=?",
           (title, desc, price, country, city, cat, stock, rid))
    else:
        ex("UPDATE %s SET title=?,description=?,price=?,country=?,city=?,category=? WHERE id=?" % kind,
           (title, desc, price, country, city, cat, rid))
    return {"ok": True}


def delete_kind(a, kind, rid):
    own_row(a, kind, rid)
    ex("DELETE FROM %s WHERE id=?" % kind, (rid,))
    return {"ok": True}


def feature_kind(a, kind, rid):
    u = a.me_required()
    r = own_row(a, kind, rid)
    need(r[KINDS[kind]] == u["id"], "Only the owner can promote a listing", 403)
    s = settings()
    cur = CUR[r["country"]]
    free = u["membership"] == "pro"
    price = 0 if free else s["featured_" + cur.lower()]
    start = max(time.time(), r["featured_until"] or 0)
    ex("UPDATE %s SET featured_until=? WHERE id=?" % kind, (start + s["featured_days"] * 86400, rid))
    ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)",
       (u["id"], "featured", price, cur, "Featured %s #%d%s" % (kind[:-1], rid, " (Pro plan, free)" if free else ""), time.time()))
    return {"ok": True, "charged": price, "currency": cur}


for _k in KINDS:
    route("GET", r"/api/(%s)" % _k)(lambda a, k: list_kind(a, k))
    route("POST", r"/api/(%s)" % _k)(lambda a, k: create_kind(a, k))
    route("GET", r"/api/(%s)/(\d+)" % _k)(lambda a, k, i: item_detail(a, k, int(i)))
    route("PUT", r"/api/(%s)/(\d+)" % _k)(lambda a, k, i: update_kind(a, k, int(i)))
    route("DELETE", r"/api/(%s)/(\d+)" % _k)(lambda a, k, i: delete_kind(a, k, int(i)))
for _k in ("products", "services"):
    route("POST", r"/api/(%s)/(\d+)/feature" % _k)(lambda a, k, i: feature_kind(a, k, int(i)))


# --- favorites / reviews / inquiries -------------------------------
@route("POST", r"/api/favorites")
def toggle_fav(a):
    u = a.me_required()
    kind, iid = a.body.get("kind"), int(a.body.get("item_id") or 0)
    need(kind in KINDS and get_item(kind, iid), "Not found", 404)
    if q1("SELECT 1 FROM favorites WHERE user_id=? AND kind=? AND item_id=?", (u["id"], kind, iid)):
        ex("DELETE FROM favorites WHERE user_id=? AND kind=? AND item_id=?", (u["id"], kind, iid))
        return {"fav": False}
    ex("INSERT INTO favorites(user_id,kind,item_id,created) VALUES(?,?,?,?)", (u["id"], kind, iid, time.time()))
    return {"fav": True}


@route("GET", r"/api/favorites")
def list_favs(a):
    u = a.me_required()
    out = []
    for kind in KINDS:
        ids = [r["item_id"] for r in q("SELECT item_id FROM favorites WHERE user_id=? AND kind=?", (u["id"], kind))]
        if ids:
            rows = q("SELECT * FROM %s WHERE id IN (%s) AND moderation='visible'" % (kind, ",".join("?" * len(ids))), tuple(ids))
            for r in decorate(kind, rows, u["id"]):
                r["kind"] = kind
                out.append(r)
    return {"items": out}


@route("POST", r"/api/reviews")
def post_review(a):
    u = a.me_required()
    kind, iid = a.body.get("kind"), int(a.body.get("item_id") or 0)
    need(kind in ("products", "services"), "Only products and services can be reviewed")
    it = get_item(kind, iid)
    need(it, "Not found", 404)
    need(it[KINDS[kind]] != u["id"], "You can't review your own listing")
    if kind == "products":
        ok = q1("SELECT 1 FROM orders WHERE buyer_id=? AND product_id=? AND status='delivered'", (u["id"], iid))
    else:
        ok = q1("SELECT 1 FROM bookings WHERE client_id=? AND service_id=? AND status='completed'", (u["id"], iid))
    need(ok, "You can review after a delivered order or completed booking", 403)
    need(not q1("SELECT 1 FROM reviews WHERE user_id=? AND kind=? AND item_id=?", (u["id"], kind, iid)), "You already reviewed this")
    rating = int(num(a.body.get("rating"), "Rating", 5))
    need(rating >= 1, "Pick a rating from 1 to 5")
    ex("INSERT INTO reviews(user_id,kind,item_id,rating,comment,created) VALUES(?,?,?,?,?,?)",
       (u["id"], kind, iid, rating, text(a.body.get("comment"), "Comment", 1000), time.time()))
    return {"ok": True}


@route("GET", r"/api/my/reviews")
def my_reviews(a):
    u = a.me_required()
    rows = q("SELECT * FROM reviews WHERE user_id=? ORDER BY id DESC", (u["id"],))
    for r in rows:
        it = get_item(r["kind"], r["item_id"])
        r["title"] = it["title"] if it else "(removed)"
    return {"items": rows}


@route("POST", r"/api/inquiries")
def ask(a):
    u = a.me_required()
    kind, iid = a.body.get("kind"), int(a.body.get("item_id") or 0)
    need(kind in ("products", "services"), "Inquiries are for products and services")
    it = get_item(kind, iid)
    need(it, "Not found", 404)
    need(it[KINDS[kind]] != u["id"], "That's your own listing")
    ex("INSERT INTO inquiries(kind,item_id,from_id,to_id,message,created) VALUES(?,?,?,?,?,?)",
       (kind, iid, u["id"], it[KINDS[kind]], text(a.body.get("message"), "Message", 1000, True), time.time()))
    return {"ok": True}


@route("GET", r"/api/inquiries")
def list_inq(a):
    u = a.me_required()
    box = a.query.get("box", "sent")
    col = "to_id" if box == "received" else "from_id"
    rows = q("""SELECT i.*, f.name from_name, t.name to_name FROM inquiries i JOIN users f ON f.id=i.from_id
                JOIN users t ON t.id=i.to_id WHERE i.%s=? ORDER BY i.id DESC""" % col, (u["id"],))
    for r in rows:
        it = get_item(r["kind"], r["item_id"])
        r["title"] = it["title"] if it else "(removed)"
    return {"items": rows}


@route("POST", r"/api/inquiries/(\d+)/reply")
def reply_inq(a, iid):
    u = a.me_required()
    i = q1("SELECT * FROM inquiries WHERE id=?", (int(iid),))
    need(i and i["to_id"] == u["id"], "Not found", 404)
    ex("UPDATE inquiries SET reply=? WHERE id=?", (text(a.body.get("reply"), "Reply", 1000, True), i["id"]))
    return {"ok": True}


# --- orders --------------------------------------------------------
ORDER_FLOW = {"placed": ["confirmed", "cancelled"], "confirmed": ["shipped", "cancelled"], "shipped": ["delivered"]}


@route("POST", r"/api/orders")
def place_order(a):
    u = a.mode_required("buyer")
    pid = int(a.body.get("product_id") or 0)
    p = q1("SELECT * FROM products WHERE id=? AND moderation='visible'", (pid,))
    need(p, "Product not found", 404)
    need(p["seller_id"] != u["id"], "You can't buy your own product")
    qty = int(num(a.body.get("qty", 1), "Quantity", 1000))
    need(qty >= 1, "Quantity must be at least 1")
    need(p["stock"] >= qty, "Only %d in stock" % p["stock"])
    addr = text(a.body.get("address"), "Delivery address", 300, True)
    seller = q1("SELECT membership FROM users WHERE id=?", (p["seller_id"],))
    total = p["price"] * qty
    fee = round(total * rate_for(seller["membership"]) / 100, 2)
    now = time.time()
    ex("UPDATE products SET stock=stock-? WHERE id=?", (qty, pid))
    oid = ex("INSERT INTO orders(buyer_id,product_id,seller_id,qty,total,fee,currency,address,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
             (u["id"], pid, p["seller_id"], qty, total, fee, CUR[p["country"]], addr, now, now))
    ex("INSERT INTO order_events(order_id,status,note,created) VALUES(?,?,?,?)", (oid, "placed", "Order placed", now))
    return {"id": oid, "total": total}


def order_rows(where, args):
    rows = q("""SELECT o.*, p.title product_title, b.name buyer_name, s.name seller_name, s.store_name
                FROM orders o JOIN products p ON p.id=o.product_id JOIN users b ON b.id=o.buyer_id JOIN users s ON s.id=o.seller_id
                WHERE %s ORDER BY o.id DESC""" % where, args)
    for r in rows:
        r["events"] = q("SELECT status,note,created FROM order_events WHERE order_id=? ORDER BY id", (r["id"],))
    return rows


@route("GET", r"/api/orders")
def list_orders(a):
    u = a.me_required()
    col = "o.seller_id" if a.query.get("role") == "seller" else "o.buyer_id"
    return {"items": order_rows(col + "=?", (u["id"],))}


@route("POST", r"/api/orders/(\d+)/status")
def order_status(a, oid):
    u = a.me_required()
    o = q1("SELECT * FROM orders WHERE id=?", (int(oid),))
    need(o, "Not found", 404)
    new = a.body.get("status")
    is_seller, is_buyer = u["id"] == o["seller_id"], u["id"] == o["buyer_id"]
    need(is_seller or is_buyer, "Not your order", 403)
    need(new in ORDER_FLOW.get(o["status"], []), "Can't change a %s order to %s" % (o["status"], new), 403)
    if is_buyer and not is_seller:
        need(new == "cancelled" and o["status"] == "placed", "Buyers can only cancel before the seller confirms", 403)
    tracking = o["tracking"]
    if new == "shipped":
        tracking = text(a.body.get("tracking"), "Tracking number", 60) or "TRK%06d" % o["id"]
    now = time.time()
    ex("UPDATE orders SET status=?, tracking=?, updated=? WHERE id=?", (new, tracking, now, o["id"]))
    ex("INSERT INTO order_events(order_id,status,note,created) VALUES(?,?,?,?)",
       (o["id"], new, text(a.body.get("note"), "Note", 300) or ("Tracking " + tracking if new == "shipped" else ""), now))
    if new == "cancelled":
        ex("UPDATE products SET stock=stock+? WHERE id=?", (o["qty"], o["product_id"]))
    if new == "delivered":
        ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)",
           (o["seller_id"], "commission", o["fee"], o["currency"], "order #%d" % o["id"], now))
    return {"ok": True}


# --- bookings ------------------------------------------------------
@route("POST", r"/api/bookings")
def create_booking(a):
    u = a.mode_required("buyer")
    s = q1("SELECT * FROM services WHERE id=? AND moderation='visible'", (int(a.body.get("service_id") or 0),))
    need(s, "Service not found", 404)
    need(s["provider_id"] != u["id"], "You can't book your own service")
    date = text(a.body.get("date"), "Date", 20, True)
    i = ex("INSERT INTO bookings(service_id,client_id,date,note,created) VALUES(?,?,?,?,?)",
           (s["id"], u["id"], date, text(a.body.get("note"), "Note", 600), time.time()))
    return {"id": i}


@route("GET", r"/api/bookings")
def list_bookings(a):
    u = a.me_required()
    col = "s.provider_id" if a.query.get("role") == "provider" else "b.client_id"
    rows = q("""SELECT b.*, s.title service_title, s.price, s.country, s.provider_id, c.name client_name, p.name provider_name
                FROM bookings b JOIN services s ON s.id=b.service_id JOIN users c ON c.id=b.client_id
                JOIN users p ON p.id=s.provider_id WHERE %s=? ORDER BY b.id DESC""" % col, (u["id"],))
    for r in rows:
        r["currency"] = CUR[r["country"]]
    return {"items": rows}


@route("POST", r"/api/bookings/(\d+)/status")
def booking_status(a, bid):
    u = a.me_required()
    b = q1("SELECT b.*, s.provider_id FROM bookings b JOIN services s ON s.id=b.service_id WHERE b.id=?", (int(bid),))
    need(b, "Not found", 404)
    new, allowed = a.body.get("status"), {}
    if u["id"] == b["provider_id"]:
        allowed = {"pending": ["accepted", "declined"], "accepted": ["completed"]}
    elif u["id"] == b["client_id"]:
        allowed = {"pending": ["cancelled"], "accepted": ["cancelled"]}
    need(new in allowed.get(b["status"], []), "Can't change a %s booking to %s" % (b["status"], new), 403)
    ex("UPDATE bookings SET status=? WHERE id=?", (new, b["id"]))
    return {"ok": True}


# --- tasks & offers ------------------------------------------------
@route("POST", r"/api/tasks/(\d+)/offers")
def make_offer(a, tid):
    u = a.mode_required("seller")
    t = q1("SELECT * FROM tasks WHERE id=? AND moderation='visible'", (int(tid),))
    need(t, "Task not found", 404)
    need(t["status"] == "open", "Task is no longer open")
    need(t["client_id"] != u["id"], "You can't offer on your own task")
    need(not q1("SELECT 1 FROM offers WHERE task_id=? AND helper_id=?", (t["id"], u["id"])), "You already made an offer")
    return {"id": ex("INSERT INTO offers(task_id,helper_id,price,message,created) VALUES(?,?,?,?,?)",
                     (t["id"], u["id"], num(a.body.get("price")), text(a.body.get("message"), "Message", 600), time.time()))}


@route("GET", r"/api/tasks/(\d+)/offers")
def list_offers(a, tid):
    u = a.me_required()
    t = q1("SELECT * FROM tasks WHERE id=?", (int(tid),))
    need(t, "Not found", 404)
    sql = "SELECT o.*, h.name helper_name FROM offers o JOIN users h ON h.id=o.helper_id WHERE o.task_id=?"
    args = [t["id"]]
    if t["client_id"] != u["id"]:
        sql += " AND o.helper_id=?"
        args.append(u["id"])
    rows = q(sql + " ORDER BY o.id", tuple(args))
    for r in rows:
        r["currency"] = CUR[t["country"]]
    return {"items": rows, "task_status": t["status"]}


@route("POST", r"/api/offers/(\d+)/accept")
def accept_offer(a, oid):
    u = a.me_required()
    o = q1("SELECT o.*, t.client_id, t.status tstatus FROM offers o JOIN tasks t ON t.id=o.task_id WHERE o.id=?", (int(oid),))
    need(o, "Not found", 404)
    need(o["client_id"] == u["id"], "Only the task owner can accept", 403)
    need(o["tstatus"] == "open", "Task already assigned")
    ex("UPDATE offers SET status='rejected' WHERE task_id=? AND status='pending'", (o["task_id"],))
    ex("UPDATE offers SET status='accepted' WHERE id=?", (o["id"],))
    ex("UPDATE tasks SET status='assigned' WHERE id=?", (o["task_id"],))
    return {"ok": True}


@route("GET", r"/api/my/offers")
def my_offers(a):
    u = a.me_required()
    rows = q("SELECT o.*, t.title task_title, t.country FROM offers o JOIN tasks t ON t.id=o.task_id WHERE o.helper_id=? ORDER BY o.id DESC", (u["id"],))
    for r in rows:
        r["currency"] = CUR[r["country"]]
    return {"items": rows}


# --- fees & memberships --------------------------------------------
@route("GET", r"/api/fees")
def my_fees(a):
    u = a.me_required()
    s = settings()
    cur = CUR[u["country"]].lower()
    ledger = q("SELECT * FROM ledger WHERE user_id=? ORDER BY id DESC", (u["id"],))
    sales = q1("SELECT COALESCE(SUM(total),0) gross, COUNT(*) n FROM orders WHERE seller_id=? AND status='delivered'", (u["id"],))
    used = q1("SELECT (SELECT COUNT(*) FROM products WHERE seller_id=?)+(SELECT COUNT(*) FROM services WHERE provider_id=?) n", (u["id"], u["id"]))["n"]
    return {"ledger": ledger, "plan": u["membership"], "commission": s["commission_" + u["membership"]],
            "limit": s["limit_" + u["membership"]], "used": used, "gross": sales["gross"], "delivered": sales["n"],
            "plans": [{"id": p, "price": 0 if p == "free" else s["%s_%s" % (p, cur)], "commission": s["commission_" + p],
                       "limit": s["limit_" + p]} for p in ("free", "plus", "pro")],
            "featured_price": s["featured_" + cur], "featured_days": s["featured_days"], "currency": CUR[u["country"]]}


@route("POST", r"/api/membership")
def set_membership(a):
    u = a.me_required()
    plan = a.body.get("plan")
    need(plan in ("free", "plus", "pro"), "Unknown plan")
    need(plan != u["membership"], "You're already on that plan")
    s = settings()
    cur = CUR[u["country"]]
    price = 0 if plan == "free" else s["%s_%s" % (plan, cur.lower())]
    if plan == "free":
        used = q1("SELECT (SELECT COUNT(*) FROM products WHERE seller_id=?)+(SELECT COUNT(*) FROM services WHERE provider_id=?) n", (u["id"], u["id"]))["n"]
        need(used <= s["limit_free"], "Remove listings first: the Free plan allows %d." % s["limit_free"])
    ex("UPDATE users SET membership=? WHERE id=?", (plan, u["id"]))
    if price:
        ex("INSERT INTO ledger(user_id,type,amount,currency,ref,created) VALUES(?,?,?,?,?,?)",
           (u["id"], "membership", price, cur, plan.capitalize() + " plan", time.time()))
    return {"user": a.pub(u["id"]), "charged": price, "currency": cur}


# --- marketing: ads & recommendations ------------------------------
@route("GET", r"/api/ads")
def ads(a):
    return {"items": q("SELECT * FROM ads WHERE active=1 ORDER BY id")}


@route("GET", r"/api/recommendations")
def recommendations(a):
    uid = a.user and a.user["id"]
    cats = {"products": {}, "services": {}}
    country = a.user["country"] if a.user else a.query.get("country")
    if uid:
        for kind in cats:
            for r in q("SELECT category c FROM %s WHERE id IN (SELECT item_id FROM favorites WHERE user_id=? AND kind=?)" % kind, (uid, kind)):
                cats[kind][r["c"]] = cats[kind].get(r["c"], 0) + 2
        for r in q("SELECT p.category c FROM orders o JOIN products p ON p.id=o.product_id WHERE o.buyer_id=?", (uid,)):
            cats["products"][r["c"]] = cats["products"].get(r["c"], 0) + 3
        for r in q("SELECT s.category c FROM bookings b JOIN services s ON s.id=b.service_id WHERE b.client_id=?", (uid,)):
            cats["services"][r["c"]] = cats["services"].get(r["c"], 0) + 3
    out = []
    for kind in cats:
        rows = decorate(kind, q("SELECT * FROM %s WHERE moderation='visible'" % kind), uid)
        for r in rows:
            if uid and r["owner_id"] == uid:
                continue
            score = cats[kind].get(r["category"], 0) + (r["rating"] or 3) + (1 if r["featured"] else 0) + (1.5 if country and r["country"] == country else 0)
            if uid and r["fav"]:
                score -= 1.5  # already saved: show it lower
            r["kind"], r["score"] = kind, score
            out.append(r)
    out.sort(key=lambda r: -r["score"])
    return {"items": out[:8], "personal": bool(uid and any(cats[k] for k in cats))}


# --- disputes / reports --------------------------------------------
@route("POST", r"/api/disputes")
def create_dispute(a):
    u = a.me_required()
    b = a.body
    need(b.get("ref_type") in ("product", "service", "task", "booking", "order", "other"), "Choose what this is about")
    rid = int(b["ref_id"]) if str(b.get("ref_id") or "").isdigit() else 0
    now = time.time()
    return {"id": ex("INSERT INTO disputes(reporter_id,ref_type,ref_id,reason,details,created,updated) VALUES(?,?,?,?,?,?,?)",
                     (u["id"], b["ref_type"], rid, text(b.get("reason"), "Reason", 120, True), text(b.get("details"), "Details", 2000), now, now))}


def disputes_for(a, admin):
    sql = "SELECT d.*, u.name reporter_name, u.email reporter_email FROM disputes d JOIN users u ON u.id=d.reporter_id WHERE 1=1"
    args = []
    if admin:
        a.perm("disputes")
        if a.query.get("status"):
            sql += " AND d.status=?"
            args.append(a.query["status"])
    else:
        sql += " AND d.reporter_id=?"
        args.append(a.me_required()["id"])
    rows = q(sql + " ORDER BY d.updated DESC", tuple(args))
    for r in rows:
        r["notes"] = q("SELECT n.note, n.created, x.name admin_name FROM dispute_notes n JOIN users x ON x.id=n.admin_id WHERE n.dispute_id=? ORDER BY n.id", (r["id"],))
    return {"items": rows}


route("GET", r"/api/disputes")(lambda a: disputes_for(a, False))
route("GET", r"/api/admin/disputes")(lambda a: disputes_for(a, True))


@route("POST", r"/api/admin/disputes/(\d+)")
def update_dispute(a, did):
    a.perm("disputes")
    need(q1("SELECT 1 FROM disputes WHERE id=?", (int(did),)), "Not found", 404)
    st, note = a.body.get("status"), text(a.body.get("note"), "Note", 1000)
    if st:
        need(st in ("open", "in_review", "resolved", "rejected"), "Invalid status")
        ex("UPDATE disputes SET status=?, updated=? WHERE id=?", (st, time.time(), int(did)))
    if note:
        ex("INSERT INTO dispute_notes(dispute_id,admin_id,note,created) VALUES(?,?,?,?)", (int(did), a.user["id"], note, time.time()))
        ex("UPDATE disputes SET updated=? WHERE id=?", (time.time(), int(did)))
    return {"ok": True}


# --- support tickets (complaints, suggestions) ----------------------
@route("POST", r"/api/tickets")
def create_ticket(a):
    u = a.me_required()
    need(a.body.get("type") in ("complaint", "suggestion", "question"), "Choose a type")
    now = time.time()
    return {"id": ex("INSERT INTO tickets(user_id,type,subject,message,created,updated) VALUES(?,?,?,?,?,?)",
                     (u["id"], a.body["type"], text(a.body.get("subject"), "Subject", 120, True), text(a.body.get("message"), "Message", 2000, True), now, now))}


@route("GET", r"/api/tickets")
def my_tickets(a):
    return {"items": q("SELECT * FROM tickets WHERE user_id=? ORDER BY id DESC", (a.me_required()["id"],))}


@route("GET", r"/api/admin/tickets")
def admin_tickets(a):
    a.perm("tickets")
    sql, args = "SELECT t.*, u.name user_name, u.email user_email FROM tickets t JOIN users u ON u.id=t.user_id", ()
    if a.query.get("status"):
        sql, args = sql + " WHERE t.status=?", (a.query["status"],)
    return {"items": q(sql + " ORDER BY t.updated DESC", args)}


@route("POST", r"/api/admin/tickets/(\d+)")
def update_ticket(a, tid):
    a.perm("tickets")
    need(q1("SELECT 1 FROM tickets WHERE id=?", (int(tid),)), "Not found", 404)
    st, reply = a.body.get("status"), text(a.body.get("reply"), "Reply", 2000)
    if st:
        need(st in ("open", "in_progress", "closed"), "Invalid status")
        ex("UPDATE tickets SET status=? WHERE id=?", (st, int(tid)))
    if reply:
        ex("UPDATE tickets SET reply=? WHERE id=?", (reply, int(tid)))
    ex("UPDATE tickets SET updated=? WHERE id=?", (time.time(), int(tid)))
    return {"ok": True}


# --- admin backend ---------------------------------------------------
@route("GET", r"/api/admin/stats")
def admin_stats(a):
    me_perms = a.me_required() and a.perms()
    need(me_perms, "Staff only", 403)
    one = lambda sql: q1(sql)["n"]
    return {
        "perms": me_perms,
        "users": one("SELECT COUNT(*) n FROM users"),
        "listings": one("SELECT (SELECT COUNT(*) FROM products)+(SELECT COUNT(*) FROM services)+(SELECT COUNT(*) FROM tasks) n"),
        "orders": one("SELECT COUNT(*) n FROM orders"),
        "open_disputes": one("SELECT COUNT(*) n FROM disputes WHERE status IN ('open','in_review')"),
        "open_tickets": one("SELECT COUNT(*) n FROM tickets WHERE status!='closed'"),
        "gmv": {r["currency"]: r["s"] for r in q("SELECT currency, SUM(total) s FROM orders WHERE status!='cancelled' GROUP BY currency")},
        "revenue": {r["currency"]: r["s"] for r in q("SELECT currency, SUM(amount) s FROM ledger GROUP BY currency")},
    }


@route("GET", r"/api/admin/users")
def admin_users(a):
    a.perm("users")
    return {"items": q("""SELECT id,name,email,country,city,role,mode,membership,created,
        (SELECT COUNT(*) FROM products WHERE seller_id=users.id) products,
        (SELECT COUNT(*) FROM services WHERE provider_id=users.id) services,
        (SELECT COUNT(*) FROM tasks WHERE client_id=users.id) tasks,
        (SELECT COUNT(*) FROM orders WHERE buyer_id=users.id) orders FROM users ORDER BY id"""),
        "can_edit_roles": "permissions" in a.perms(), "roles": ROLE_PERMS}


@route("POST", r"/api/admin/users/(\d+)/role")
def set_role(a, uid):
    a.perm("permissions")
    need(int(uid) != a.user["id"], "You can't change your own role")
    need(a.body.get("role") in ROLE_PERMS, "Unknown role")
    need(q1("SELECT 1 FROM users WHERE id=?", (int(uid),)), "Not found", 404)
    ex("UPDATE users SET role=? WHERE id=?", (a.body["role"], int(uid)))
    return {"ok": True}


@route("GET", r"/api/admin/listings")
def admin_listings(a):
    a.perm("listings")
    out = []
    for kind in KINDS:
        for r in decorate(kind, q("SELECT * FROM %s ORDER BY id DESC" % kind)):
            r["kind"] = kind
            out.append(r)
    return {"items": out}


@route("POST", r"/api/admin/listings/(products|services|tasks)/(\d+)")
def moderate(a, kind, rid):
    a.perm("listings")
    need(a.body.get("moderation") in ("visible", "removed"), "Invalid moderation state")
    ex("UPDATE %s SET moderation=? WHERE id=?" % kind, (a.body["moderation"], int(rid)))
    return {"ok": True}


@route("GET", r"/api/admin/orders")
def admin_orders(a):
    a.perm("orders")
    return {"items": order_rows("1=1", ())}


@route("GET", r"/api/admin/fees")
def admin_fees(a):
    a.perm("fees")
    return {"settings": settings(),
            "totals": q("SELECT type, currency, SUM(amount) total, COUNT(*) n FROM ledger GROUP BY type, currency ORDER BY type"),
            "ledger": q("SELECT l.*, u.name user_name FROM ledger l JOIN users u ON u.id=l.user_id ORDER BY l.id DESC LIMIT 100"),
            "can_edit": "fees" in a.perms()}


@route("POST", r"/api/admin/settings")
def save_settings(a):
    a.perm("fees")
    for k, v in a.body.items():
        need(k in DEFAULT_SETTINGS, "Unknown setting " + str(k))
        v = num(v, k, 1e9)
        if k.startswith("commission_"):
            need(v <= 50, "Commission can't exceed 50%")
        ex("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (k, v))
    return {"settings": settings()}


@route("GET", r"/api/admin/ads")
def admin_ads(a):
    a.perm("ads")
    return {"items": q("SELECT * FROM ads ORDER BY id DESC")}


@route("POST", r"/api/admin/ads")
def create_ad(a):
    a.perm("ads")
    need(a.body.get("link_kind") in KINDS, "Pick where the ad links to")
    return {"id": ex("INSERT INTO ads(title,text,emoji,link_kind,created) VALUES(?,?,?,?,?)",
                     (text(a.body.get("title"), "Title", 60, True), text(a.body.get("text"), "Text", 160), text(a.body.get("emoji"), "Emoji", 8) or "\U0001F4E3",
                      a.body["link_kind"], time.time()))}


@route("POST", r"/api/admin/ads/(\d+)")
def toggle_ad(a, aid):
    a.perm("ads")
    ex("UPDATE ads SET active=? WHERE id=?", (1 if a.body.get("active") else 0, int(aid)))
    return {"ok": True}


@route("DELETE", r"/api/admin/ads/(\d+)")
def delete_ad(a, aid):
    a.perm("ads")
    ex("DELETE FROM ads WHERE id=?", (int(aid),))
    return {"ok": True}


# ---------------------------------------------------------------- HTTP
class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        if os.environ.get("QUIET") != "1":
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    def headers_common(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                         "font-src https://fonts.gstatic.com; img-src 'self' data:")

    def send_json(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.headers_common()
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self, method):
        url = urlparse(self.path)
        qs = parse_qs(url.query)
        path = url.path
        # Vercel rewrites every /api/* request to /api/index?__p=<original path>
        if path in ("/api/index", "/api/index.py") and "__p" in qs:
            path = "/api/" + qs.pop("__p")[0].lstrip("/")
        if not path.startswith("/api/"):
            if method != "GET":
                return self.send_json(405, {"error": "Method not allowed"})
            public_root = os.path.realpath(os.path.join(ROOT, "public"))
            candidate = os.path.realpath(os.path.join(public_root, unquote(path).lstrip("/")))
            if os.path.commonpath([public_root, candidate]) != public_root:
                return self.send_json(403, {"error": "Forbidden"})
            filename = candidate if os.path.isfile(candidate) else os.path.join(public_root, "index.html")
            if not os.path.isfile(candidate) and os.path.splitext(path)[1]:
                return self.send_json(404, {"error": "File not found"})
            with open(filename, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", (mimetypes.guess_type(filename)[0] or "application/octet-stream") + ("; charset=utf-8" if filename.endswith((".html", ".js", ".css", ".json")) else ""))
            self.send_header("Content-Length", str(len(data)))
            self.headers_common()
            self.end_headers()
            self.wfile.write(data)
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            need(n <= 100000, "Request too large", 413)
            body = json.loads(self.rfile.read(n) or b"{}") if n else {}
            need(isinstance(body, dict), "Body must be a JSON object")
            auth = self.headers.get("Authorization", "")
            uid = check_token(auth[7:]) if auth.startswith("Bearer ") else None
            user = q1("SELECT * FROM users WHERE id=?", (uid,)) if uid else None
            query = {k: v[0] for k, v in qs.items()}
            for m, rx, fn in H:
                mt = rx.match(path)
                if m == method and mt:
                    return self.send_json(200, fn(API(user, body, query), *mt.groups()))
            raise Err("Not found", 404)
        except Err as e:
            self.send_json(e.code, {"error": e.msg})
        except (json.JSONDecodeError, ValueError):
            self.send_json(400, {"error": "Invalid request"})
        except Exception as e:  # keep demo alive
            sys.stderr.write("ERROR %s %s: %r\n" % (method, self.path, e))
            self.send_json(500, {"error": "Server error"})

    def do_GET(self): self.handle_any("GET")
    def do_POST(self): self.handle_any("POST")
    def do_PUT(self): self.handle_any("PUT")
    def do_DELETE(self): self.handle_any("DELETE")


def main():
    seed()
    port = int(os.environ.get("PORT", "8000"))
    print("GoCart on http://localhost:%d" % port)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()


if os.environ.get("VERCEL"):
    seed()  # serverless cold start: create and seed the /tmp database