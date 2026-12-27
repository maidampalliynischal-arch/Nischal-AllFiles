"""Civic Sense backend. Python 3.9+, standard library only.
Run:  python server.py   then open http://localhost:8800
Needs Ollama running with a vision model:  ollama pull llava
"""
import base64, json, os, re, smtplib, threading, time, urllib.request
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
for d in ("evidence", "outbox", "petitions"):
    (DATA / d).mkdir(parents=True, exist_ok=True)
DB = DATA / "reports.json"
PORT = int(os.environ.get("CIVIC_PORT", "8800"))
OLLAMA = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
MODEL = os.environ.get("CIVIC_VISION_MODEL", "llava")
# While this is set, EVERY complaint goes to this address instead of the department (safe for demos).
TEST_TO = os.environ.get("CIVIC_TEST_EMAIL", "")
NO_REPLY_DAYS = float(os.environ.get("CIVIC_NO_REPLY_DAYS", "7"))
SMTP = {k: os.environ.get("SMTP_" + k.upper(), "") for k in ("host", "port", "user", "password", "sender")}
LOCK = threading.Lock()

# category: (level, department, email, typical time). Replace the example emails with real ones.
DEPTS = {
    "police": ("State", "Local Police Station", "police@example.gov.in", "1 day"),
    "garbage": ("Municipal", "Sanitation Department", "sanitation@example.gov.in", "2 to 3 weeks"),
    "water": ("Municipal", "Water and Sewerage Board", "water@example.gov.in", "1 to 2 weeks"),
    "transport": ("State", "State Road Transport Department", "transport@example.gov.in", "3 to 4 weeks"),
    "highway": ("National", "National Highways Authority", "highways@example.gov.in", "3 to 4 weeks"),
    "road": ("Municipal", "Road Maintenance Department", "roads@example.gov.in", "3 to 4 weeks"),
    "other": ("Municipal", "Municipal Grievance Cell", "grievance@example.gov.in", "3 to 4 weeks"),
}
KEYWORDS = [("police", r"bar|noise|loud|liquor|parking|night"), ("garbage", r"garbage|litter|waste|dump|trash"),
            ("water", r"water|sewage|sewer|leak|pipe"), ("transport", r"\bbus\b|metro|transport|auto"),
            ("highway", r"highway|toll|railway|flyover"), ("road", r"pothole|road|footpath|streetlight|drain")]


def load():
    return json.loads(DB.read_text()) if DB.exists() else {}


def save(db):
    DB.write_text(json.dumps(db, indent=1))


def analyse(image_b64, text):
    """Ask the local vision model; fall back to keyword rules if Ollama is unavailable."""
    prompt = ("You review a photo of a public problem in India. Citizen's note: " + text +
              "\nReply ONLY with JSON: {\"category\": one of " + str(list(DEPTS)) +
              ", \"severity\": \"low|medium|high\", \"summary\": one factual sentence describing what is visible}.")
    body = {"model": MODEL, "stream": False, "format": "json",
            "messages": [{"role": "user", "content": prompt, "images": [image_b64]}]}
    try:
        req = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=180) as r:
            out = json.loads(json.loads(r.read())["message"]["content"])
        cat = out.get("category") if out.get("category") in DEPTS else "other"
        return cat, str(out.get("severity", "medium")), str(out.get("summary", "")), True
    except Exception as e:
        print("[AI unavailable, using keywords]", e)
        cat = next((c for c, rx in KEYWORDS if re.search(rx, text, re.I)), "other")
        return cat, "medium", "", False


def draft(r):
    lvl, dept, email, eta = DEPTS[r["category"]]
    maps = f"https://maps.google.com/?q={r['lat']},{r['lng']}"
    r.update(level=lvl, dept=dept, email_to=email, eta=eta, maps=maps,
             subject=f"Complaint {r['id']}: {r['description'][:60]}")
    r["body"] = (f"To the {dept},\n\nI am reporting a public issue at {r['lat']}, {r['lng']} ({maps}).\n\n"
                 f"Issue: {r['description']}\n" + (f"Observed in the photo: {r['summary']}\n" if r["summary"] else "") +
                 f"Severity: {r['severity']}\n\nEvidence {r['id']} was captured live on {r['iso']}. Its QR code carries "
                 f"the time, location and file hash, and an unaltered copy is stored on the Civic Sense platform.\n\n"
                 f"Please reply with the time you need to resolve this (typical for this type of issue: {eta}). "
                 f"If it is not resolved in the stated time, a public petition may be filed on behalf of the "
                 f"community, with the reporter's permission.\n\nCivic Sense Platform")


def send_email(r, to, subject, body, attach=True):
    m = EmailMessage()
    m["Subject"], m["To"] = subject, to
    m["From"] = SMTP["sender"] or SMTP["user"] or "civicsense@localhost"
    m.set_content(body)
    if attach:
        m.add_attachment((DATA / "evidence" / (r["id"] + ".jpg")).read_bytes(), maintype="image",
                         subtype="jpeg", filename=r["id"] + ".jpg")
    if SMTP["host"]:
        with smtplib.SMTP(SMTP["host"], int(SMTP["port"] or 587), timeout=30) as s:
            s.starttls()
            s.login(SMTP["user"], SMTP["password"])
            s.send_message(m)
        return "Email sent to " + to
    (DATA / "outbox" / (r["id"] + "-" + str(int(time.time())) + ".eml")).write_bytes(bytes(m))
    return "SMTP is not set up, so the email was saved in data/outbox instead of being sent."


def view(r):
    now = time.time()
    overdue = (r["status"] == "accepted" and now > r["due"]) or (r["status"] == "sent" and now > r["sent_at"] + NO_REPLY_DAYS * 86400)
    return {**r, "overdue": overdue}


class H(BaseHTTPRequestHandler):
    def log_message(self, f, *a):
        print("[civic]", f % a)

    def out(self, code, obj, ctype="application/json"):
        b = obj if isinstance(obj, bytes) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p in ("/", "/index.html"):
            return self.out(200, (ROOT / "index.html").read_bytes(), "text/html; charset=utf-8")
        m = re.fullmatch(r"/evidence/(CS-[A-Z0-9]{4,20})\.jpg", p)
        if m and (DATA / "evidence" / (m[1] + ".jpg")).exists():
            return self.out(200, (DATA / "evidence" / (m[1] + ".jpg")).read_bytes(), "image/jpeg")
        if p == "/api/reports":
            with LOCK:
                return self.out(200, [view(r) for r in sorted(load().values(), key=lambda x: -x["created"])])
        self.out(404, {"error": "Not found"})

    def do_POST(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            q = json.loads(self.rfile.read(n)) if 0 < n < 15_000_000 else {}
            rid = q.get("id", "")
            if not re.fullmatch(r"CS-[A-Z0-9]{4,20}", rid):
                return self.out(400, {"error": "Bad report id."})
            with LOCK:
                db = load()
                code, res = getattr(self, "r_" + self.path.strip("/").replace("api/", "").replace("-", "_"))(q, rid, db)
                save(db)
            self.out(code, res)
        except AttributeError:
            self.out(404, {"error": "Not found"})
        except Exception as e:
            print("[error]", e)
            self.out(500, {"error": str(e)})

    # 1. photo + description -> AI analysis -> DRAFT (nothing is sent yet)
    def r_analyze(self, q, rid, db):
        b64 = q["image"].split(",", 1)[-1]
        (DATA / "evidence" / (rid + ".jpg")).write_bytes(base64.b64decode(b64))
        cat, sev, summ, ai = analyse(b64, q["description"])
        r = dict(id=rid, iso=q["iso"], lat=q["lat"], lng=q["lng"], description=q["description"], category=cat,
                 severity=sev, summary=summ, ai=ai, status="draft", created=time.time(), sent_at=None, due=None)
        draft(r)
        db[rid] = r
        return 200, view(r)

    # 2. user pressed Confirm -> email with the photo attached
    def r_confirm_send(self, q, rid, db):
        r = db[rid]
        if r["status"] != "draft":
            return 400, {"error": "Already sent."}
        msg = send_email(r, TEST_TO or r["email_to"], r["subject"], r["body"])
        r.update(status="sent", sent_at=time.time())
        return 200, {"message": msg}

    # 3. department replied with a resolution time (manual for now; could be fed by an inbox reader later)
    def r_department_reply(self, q, rid, db):
        db[rid].update(status="accepted", due=time.time() + float(q["days"]) * 86400)
        return 200, {"ok": True}

    def r_demo_backdate(self, q, rid, db):  # demo helper: pretend a year has passed
        r = db[rid]
        r["sent_at"] = (r["sent_at"] or time.time()) - 365 * 86400
        r["due"] = (r["due"] or time.time()) - 365 * 86400
        return 200, {"ok": True}

    # 4. overdue or ignored -> petition DRAFT; filed only after the user confirms
    def r_petition_draft(self, q, rid, db):
        r = db[rid]
        stated = "no reply was received" if r["status"] == "sent" else "the stated resolution date passed"
        text = (f"PETITION (draft)\nAgainst: {r['dept']}\nOn behalf of the community near {r['maps']}\n\n"
                f"With the reporter's permission, we petition for action on complaint {r['id']}: {r['description']}\n"
                f"The complaint was sent on {time.ctime(r['sent_at'])} and {stated}. Evidence {r['id']} was captured "
                f"live on {r['iso']}; the stored copy and its verification QR are on the Civic Sense platform.\n\n"
                f"SOCIAL POST\nComplaint {r['id']} to the {r['dept']} is unresolved. Issue: {r['description']} "
                f"Location: {r['maps']} #CivicSense")
        return 200, {"text": text}

    def r_confirm_petition(self, q, rid, db):
        r = db[rid]
        (DATA / "petitions" / (rid + ".txt")).write_text(q["text"], encoding="utf-8")
        msg = "Petition and social post text saved in data/petitions."
        if os.environ.get("PETITION_TO"):
            msg += " " + send_email(r, os.environ["PETITION_TO"], "Petition regarding complaint " + rid, q["text"])
        r["status"] = "petition_filed"
        return 200, {"message": msg}


if __name__ == "__main__":
    print(f"Civic Sense is running at http://localhost:{PORT}  (AI model: {MODEL})")
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
