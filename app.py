"""SENIOR College Edition. Local, single-user teaching application."""
import csv
import hashlib
import hmac
import html
import io
import os
import re
import secrets
import sqlite3
import time
import webbrowser
from calendar import monthrange
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HOME = Path.home() / ".senior-college-v1"
STYLE = Path(__file__).with_name("style.css")
escape = html.escape


def database(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA foreign_keys=ON;
    CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB, password BLOB);
    CREATE TABLE IF NOT EXISTS staff(id INTEGER PRIMARY KEY, name TEXT UNIQUE, rate INTEGER);
    CREATE TABLE IF NOT EXISTS shifts(person INTEGER REFERENCES staff, day TEXT,
      arrival TEXT, departure TEXT, PRIMARY KEY(person,day));
    CREATE TABLE IF NOT EXISTS payments(id INTEGER PRIMARY KEY, person INTEGER REFERENCES staff,
      day TEXT, kind TEXT, amount INTEGER);
    """)
    return db


def check(condition, message):
    if not condition:
        raise ValueError(message)


def authenticate(db, password, demo=False):
    row = db.execute("SELECT * FROM admin").fetchone()
    check(10 <= len(password) <= 200, "Use a password with 10 to 200 characters.")
    salt = row["salt"] if row else secrets.token_bytes(16)
    key = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600000)
    if row:
        check(hmac.compare_digest(key, row["password"]), "Incorrect password.")
        return
    with db:
        db.execute("INSERT INTO admin VALUES(1,?,?)", (salt, key))
        if demo:
            db.executemany("INSERT INTO staff(name,rate) VALUES(?,?)",
                           [("Alex Demo",800), ("Sam Sample",960), ("Kim Example",720)])
            day = date.today().isoformat()
            db.executemany("INSERT INTO shifts VALUES(?,?,?,?)",
                           [(1,day,"08:00","16:30"), (2,day,"08:00","12:00"), (3,day,"08:00","17:30")])
            db.execute("INSERT INTO payments(person,day,kind,amount) VALUES(1,?,'Advance',200)", (day,))


def minutes(value):
    check(re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",value), "Enter a valid time.")
    return int(value[:2])*60 + int(value[3:])


def paid(start, end):
    a, b = minutes(start), minutes(end)
    check(b > a, "Check-out must follow check-in on the same day.")
    return b - a - max(0, min(b,810) - max(a,780))


def amount(value):
    check(re.fullmatch(r"[1-9]\d{0,6}",value), "Enter positive whole rupees up to 9,999,999.")
    return int(value)


def record(db, action, form):
    with db:
        if action == "staff":
            name = " ".join(form["name"].split())
            check(1 <= len(name) <= 50 and name[0].isalpha(), "Start the name with a letter. Use up to 50 characters.")
            db.execute("INSERT INTO staff(name,rate) VALUES(?,?)", (name, amount(form["rate"])))
            return
        person = int(form["person"])
        check(db.execute("SELECT 1 FROM staff WHERE id=?", (person,)).fetchone(), "Choose an employee.")
        day = date.fromisoformat(form["day"]).isoformat()
        check(day[:7] == form["month"], "Choose a date in the displayed month.")
        if action == "attendance":
            paid(form["start"], form["end"])
            db.execute("INSERT INTO shifts VALUES(?,?,?,?)", (person,day,form["start"],form["end"]))
        elif action == "payments":
            check(form["kind"] in ("Advance", "Salary"), "Invalid payment type.")
            db.execute("INSERT INTO payments(person,day,kind,amount) VALUES(?,?,?,?)",
                       (person,day,form["kind"],amount(form["amount"])))
        else:
            raise ValueError("Unknown action.")


def duration(m):
    return f"{m//60}:{m%60:02}"


def money(paise):
    return f"{paise/100:.2f}"


def report(db, month):
    rows = []
    for emp in db.execute("SELECT * FROM staff ORDER BY name"):
        args = (emp["id"], month)
        shifts = db.execute("SELECT arrival,departure FROM shifts WHERE person=? AND substr(day,1,7)=?",args)
        worked = [paid(*s) for s in shifts]
        ot = sum(max(0,n-480) for n in worked)
        earned = (sum(worked)*emp["rate"]*100 + 240)//480
        payments = dict(db.execute("SELECT kind,sum(amount)*100 FROM payments WHERE person=? AND substr(day,1,7)=? GROUP BY kind",args))
        adv, salary = payments.get("Advance",0), payments.get("Salary",0)
        rows.append([emp["name"],len(worked),duration(sum(worked)-ot),duration(ot),
                     money(earned),money(adv),money(salary),money(earned-adv-salary)])
    return rows


HEAD = ["Employee","Days","Regular h:mm","OT h:mm","Earned INR","Advances INR","Paid INR","Balance INR"]
PAGES = dict(home="Home",staff="Employees",attendance="Attendance",payments="Payments",salary="Salary & reports")


def table(labels, rows):
    if not rows:
        return "<p>No entries yet.</p>"
    head = "".join(f"<th>{escape(x)}</th>" for x in labels)
    body = "".join("<tr>"+"".join(f"<td>{escape(str(v))}</td>" for v in row)+"</tr>" for row in rows)
    return f"<div class=scroll><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def page(db, logged, token, view, month, message=""):
    title = PAGES[view]
    start = f"""<!doctype html><html lang=en><meta charset=utf-8>
    <meta name=viewport content="width=device-width,initial-scale=1">
    <title>SENIOR | {title}</title><link rel=stylesheet href="/style.css"><body>
    <aside><strong>SENIOR</strong><small>COLLEGE EDITION</small>"""
    hidden = f'<input type=hidden name=token value="{token}"><input type=hidden name=month value="{month}">'
    notice = f'<p role=alert>{escape(message)}</p>' if message else ""
    if not logged:
        first = not db.execute("SELECT 1 FROM admin").fetchone()
        label = "Create local account" if first else "Sign in"
        extra = '<label><input type=checkbox name=demo checked> Include three fictional employees</label>' if first else ""
        return start+f"""</aside><main><h1>{label}</h1>{notice}<section>
        <p>Local administrator · Use a unique demo password.</p><form method=post action="/login">{hidden}
        <label>Password<input type=password name=password minlength=10 maxlength=200 required></label>
        {extra}<button>{label}</button></form></section></main></body></html>"""
    nav = "".join(f'<a class="{"active" if k==view else ""}" href="/{k}?month={month}">{v}</a>' for k,v in PAGES.items())
    content = start+f"""{nav}<form method=post action="/logout">{hidden}<button>Sign out</button></form></aside>
    <main><header><h1>{title}</h1><form action="/{view}"><input aria-label="Month" type=month name=month value="{month}" required><button>View month</button></form></header>
    {notice}<p>Local workspace &nbsp; / &nbsp; Educational estimates only</p>"""
    staff = db.execute("SELECT * FROM staff ORDER BY name").fetchall()
    opts = "".join(f'<option value="{r[0]}">{escape(r[1])}</option>' for r in staff)
    first = date.fromisoformat(month+"-01")
    end = month+"-"+str(monthrange(first.year,first.month)[1])
    day = min(max(date.today().isoformat(),str(first)),end)
    fields = f"""<label>Employee<select name=person required>{opts}</select></label>
    <label>Date<input type=date name=day min="{first}" max="{end}" value="{day}" required></label>"""
    number = 'type=number min=1 max=9999999 required'
    if view in ("home","salary"):
        rows = report(db,month)
        if view=="home":
            total = sum(round(float(r[4])*100) for r in rows)
            content += f"""<div class=cards><article>Employees<b>{len(staff)}</b></article>
            <article>Shifts logged<b>{sum(r[1] for r in rows)}</b></article>
            <article>Estimated earnings<b>₹{money(total)}</b></article></div>"""
        content += f"""<section><h2>Monthly summary</h2><p>8 paid hours per day · Lunch overlap excluded from 13:00 to 13:30 · Same rate for overtime</p>
        {table(HEAD,rows)}<p><a href="/export?month={month}">Download CSV ↓</a></p></section>"""
    else:
        if view=="staff":
            fields = f'<label>Full name<input name=name required maxlength=50></label><label>Daily rate (₹)<input name=rate {number}></label>'
            listing = table(["ID","Employee","Daily rate (₹)"],staff)
            button = "Add employee"
        elif view=="attendance":
            fields += '<label>In<input type=time name=start value="08:00" required></label><label>Out<input type=time name=end value="16:30" required></label>'
            listing = table(["Day","Employee","In","Out","Paid h:mm"],[(*r,duration(paid(r[2],r[3]))) for r in db.execute(
                "SELECT day,name,arrival,departure FROM shifts JOIN staff ON person=id WHERE substr(day,1,7)=? ORDER BY day DESC,name",(month,))])
            button = "Save shift"
        else:
            fields += f'<label>Type<select name=kind><option>Advance</option><option>Salary</option></select></label><label>Amount (₹)<input name=amount {number}></label>'
            listing = table(["Day","Employee","Type","Amount (₹)"],db.execute(
                "SELECT day,name,kind,amount FROM payments JOIN staff ON person=staff.id WHERE substr(day,1,7)=? ORDER BY day DESC,payments.id DESC",(month,)).fetchall())
            button = "Record payment"
        if staff or view=="staff":
            content += f'<section><form method=post action="/{view}">{hidden}{fields}<button>{button}</button></form></section>'
        else:
            content += '<p>Add an employee first.</p>'
        content += f"<section><h2>Records</h2>{listing}</section>"
    return content+"</main></body></html>"


class Handler(BaseHTTPRequestHandler):
    timeout = 4

    def reply(self, body="", code=200, mime="text/html; charset=utf-8", redirect=None, cookie=None):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'none'; style-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options","nosniff")
        if redirect:
            self.send_header("Location",redirect)
        if cookie is not None:
            self.send_header("Set-Cookie",f"college_session={cookie}; Path=/; HttpOnly; SameSite=Strict")
        if mime.startswith("text/csv"):
            self.send_header("Content-Disposition",'attachment; filename="senior-'+self.month+'.csv"')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        s = self.server
        if self.headers.get("Host") != s.host:
            return self.reply("Invalid host",403)
        url = urlsplit(self.path)
        view = url.path.strip("/") or "home"
        if view=="style.css":
            return self.reply(STYLE.read_text(encoding="utf8"),mime="text/css")
        cookie = SimpleCookie(self.headers.get("Cookie","")).get("college_session")
        logged = bool(s.session and cookie and cookie.value == s.session and time.monotonic()<s.expiry)
        db = s.db
        self.month = date.today().isoformat()[:7]
        try:
            post = self.command=="POST"
            if post:
                size = int(self.headers.get("Content-Length","0"))
                if not 0<size<=4096 or self.headers.get("Origin")!="http://"+s.host:
                    return self.reply("Invalid request",403)
                query = self.rfile.read(size).decode()
            else:
                query = url.query
            form = {k:v[0] for k,v in parse_qs(query,max_num_fields=15).items()}
            month = form.get("month",self.month)
            check(re.fullmatch(r"\d{4}-\d{2}",month) and date.fromisoformat(month+"-01"),"Invalid month.")
            self.month = month
            if post:
                if form.get("token")!=s.token:
                    return self.reply("Expired form. Reopen the homepage.",403)
                if view=="login" and not logged:
                    authenticate(db,form["password"],"demo" in form)
                    s.session = secrets.token_hex(32)
                    s.expiry = time.monotonic()+3600
                    view = "home"
                elif not logged:
                    return self.reply("Sign in again.",403)
                elif view=="logout":
                    s.session = ""
                    view = "home"
                else:
                    record(db,view,form)
                s.token = secrets.token_hex(32)
                return self.reply(code=303,redirect=f"/{view}?month={month}",cookie=s.session)
            if logged and view=="export":
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(HEAD)
                writer.writerows(report(db,month))
                return self.reply("\ufeff"+buf.getvalue(),mime="text/csv; charset=utf-8")
            if view not in PAGES:
                return self.reply("Unknown page",404)
            return self.reply(page(db,logged,s.token,view,month))
        except (ValueError,KeyError,OverflowError,sqlite3.IntegrityError) as err:
            msg = "Duplicate employee or shift. Check the existing records." if isinstance(err,sqlite3.IntegrityError) else str(err)
            return self.reply(page(db,logged,s.token,view if view in PAGES else "home",self.month,msg),400)

    do_POST = do_GET


def serve(db):
    server = HTTPServer(("127.0.0.1",0),Handler)
    server.host = f"127.0.0.1:{server.server_port}"
    server.db = db
    server.token = secrets.token_hex(32)
    server.session = ""
    return server


if __name__=="__main__":
    if os.name!="nt":
        os.umask(0o077)
    HOME.mkdir(mode=0o700,exist_ok=True)
    db = database(HOME/"college.sqlite3")
    try:
        with serve(db) as server:
            url = "http://"+server.host+"/"
            print("SENIOR College Edition |",url,"| Ctrl+C to stop",flush=True)
            webbrowser.open(url)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        db.close()
