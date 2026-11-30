import logging, os, uuid
from flask import Flask, request, session, send_file
from invoicer.settings import UPLOAD_DIR
from invoicer.render import render_pdf

app = Flask(__name__)
app.secret_key = "dev-not-secret"
logging.basicConfig(filename="/var/log/invoicer/app.log", level=logging.INFO)

_drafts = {}   # draft invoices being edited, keyed by session id

@app.post("/drafts")
def new_draft():
    sid = session.setdefault("sid", str(uuid.uuid4()))
    _drafts[sid] = request.json
    return {"ok": True}

@app.post("/drafts/logo")
def upload_logo():
    f = request.files["logo"]
    path = os.path.join(UPLOAD_DIR, f.filename)
    f.save(path)
    _drafts[session["sid"]]["logo"] = path
    return {"ok": True}

@app.post("/drafts/send")
def send():
    draft = _drafts.pop(session["sid"])
    pdf = render_pdf(draft)
    logging.info("rendered invoice for %s", draft.get("customer"))
    return send_file(pdf)
