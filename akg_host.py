"""AKG HOST: Telegram ko storage ki tarah use karne wala web app + bot."""
import asyncio
import hashlib
import hmac
import html
import logging
import mimetypes
import os
import re
import tempfile
import time
from pathlib import Path
from urllib.parse import quote, unquote

from aiohttp import web
from pyrogram import Client, filters, idle, utils

# Pyrogram 2.0.106 naye channel IDs par "Peer id invalid" deta hai; ye uska fix hai.
utils.MIN_CHANNEL_ID = -1007852516352

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("akg-host")


def env(name, default=""):
    return os.environ.get(name, default).strip()


API_ID = int(env("API_ID", "0") or 0)
API_HASH = env("API_HASH")
BOT_TOKEN = env("BOT_TOKEN")
BIN_CHANNEL = int(env("BIN_CHANNEL", "0") or 0)
SECRET_KEY = env("SECRET_KEY")
ADMIN_PASSWORD = env("ADMIN_PASSWORD")
BASE_URL = (env("BASE_URL") or env("RENDER_EXTERNAL_URL") or "http://localhost:8080").rstrip("/")
PORT = int(env("PORT", "8080") or 8080)
ALLOWED_USERS = {int(x) for x in re.split(r"[,\s]+", env("ALLOWED_USERS")) if x.isdigit()}

CHUNK = 1024 * 1024
MAX_UPLOAD = 2000 * CHUNK  # bot account ki per-file limit
SESSION_SECONDS = 7 * 24 * 3600

bot = None
files = {}  # message_id -> info (Telegram se dobara ban jata hai)
upload_lock = asyncio.Semaphore(2)


# ---------- home page (premium UI) ----------
HOME_PAGE = r"""<!doctype html>
<html lang="hi">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AKG HOST</title>
<style>
*{box-sizing:border-box;margin:0}
[hidden]{display:none!important}
body{font-family:system-ui,sans-serif;color:#eef1ff;min-height:100vh;padding:20px;
 background:radial-gradient(900px 500px at 10% -10%,#3b2a8f66,transparent),radial-gradient(800px 500px at 100% 0,#0a6f8f55,transparent),#080b14}
main{max-width:860px;margin:auto}
header{display:flex;justify-content:space-between;align-items:center;margin-bottom:28px}
.logo{font-weight:800;font-size:22px;background:linear-gradient(90deg,#a78bfa,#38bdf8);-webkit-background-clip:text;background-clip:text;color:transparent}
.card{background:#ffffff0a;border:1px solid #ffffff1a;border-radius:22px;padding:24px;backdrop-filter:blur(12px)}
h1{font-size:clamp(26px,6vw,40px);margin-bottom:8px}
.muted{color:#9aa4c4;font-size:14px}
button,.btn{border:0;border-radius:12px;padding:10px 16px;font:600 14px system-ui;cursor:pointer;color:#eef1ff;background:#ffffff14;text-decoration:none}
.primary{background:linear-gradient(90deg,#7c3aed,#0ea5e9)}
input{width:100%;padding:13px;border-radius:12px;border:1px solid #ffffff22;background:#0005;color:#fff;font-size:15px}
#login{max-width:400px;margin:10vh auto;display:grid;gap:14px}
#drop{display:block;text-align:center;border:2px dashed #7c8cff66;border-radius:20px;padding:44px 16px;margin:22px 0;cursor:pointer;transition:.2s}
#drop.over{background:#7c3aed22;border-color:#38bdf8}
#drop b{display:block;font-size:19px;margin-bottom:6px}
.stats{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:18px}
.stats b{display:block;font-size:26px}
.row{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:14px 0;border-top:1px solid #ffffff12}
.name{flex:1;min-width:200px;word-break:break-all}
.actions{display:flex;gap:8px;flex-wrap:wrap}
.bar{height:8px;background:#ffffff14;border-radius:9px;overflow:hidden;width:100%}
.bar i{display:block;height:100%;width:0;background:linear-gradient(90deg,#7c3aed,#38bdf8)}
#search{margin-bottom:8px}
.logo{font-size:26px;letter-spacing:2px}
h1{background:linear-gradient(90deg,#fff,#c4b5fd,#7dd3fc);-webkit-background-clip:text;background-clip:text;color:transparent}
.card{box-shadow:0 18px 50px #0006}
button,.btn{transition:transform .15s,filter .15s}
button:hover,.btn:hover,#drop:hover{transform:translateY(-2px);filter:brightness(1.2)}
</style>
</head>
<body>
<main>
<header><span class="logo">◆ AKG HOST</span><button id="logout" hidden>Logout</button></header>

<form id="login" class="card" hidden>
 <h2>Welcome back</h2><p class="muted">Admin password daaliye</p>
 <input id="password" type="password" placeholder="Password" required autocomplete="current-password">
 <button class="primary">Login</button><p id="error" class="muted" role="alert"></p>
</form>

<section id="app" hidden>
 <h1>AKG HOST Cloud</h1><p class="muted">Files upload karein, link share karein.</p>
 <label id="drop" class="card"><b>⬆ Files yahan drop karein</b>
  <span class="muted">ya tap karke chunein · jitni chaho files, har ek 2 GB tak</span>
  <input id="picker" type="file" multiple hidden></label>
 <div id="queue"></div>
 <div class="stats"><div class="card"><span class="muted">Total files</span><b id="count">0</b></div>
  <div class="card"><span class="muted">Used storage</span><b id="used">0 B</b></div></div>
 <div class="card"><input id="search" placeholder="🔍 File dhoondein"><div id="list"></div></div>
</section>
</main>
<script>
const $ = id => document.getElementById(id);
let files = [];
const size = n => { const u=['B','KB','MB','GB','TB']; let i=0; while(n>=1024&&i<4){n/=1024;i++} return n.toFixed(i?1:0)+' '+u[i] };
const el = (tag, cls, text) => { const e=document.createElement(tag); if(cls)e.className=cls; if(text!==undefined)e.textContent=text; return e };

function show(logged){ $('app').hidden=!logged; $('logout').hidden=!logged; $('login').hidden=logged }

async function load(){
  const r = await fetch('/api/files');
  if(!r.ok) return show(false);
  files = await r.json(); show(true); render();
}

function render(){
  $('count').textContent = files.length;
  $('used').textContent = size(files.reduce((a,f)=>a+f.size,0));
  const q = $('search').value.toLowerCase();
  const rows = files.filter(f=>f.name.toLowerCase().includes(q)).map(f=>{
    const row=el('div','row'), info=el('div','name'), act=el('div','actions');
    info.append(el('div','',f.name), el('div','muted',size(f.size)));
    const link=(t,u)=>{const a=el('a','btn',t); a.href=u; a.target='_blank'; a.rel='noopener'; act.append(a)};
    if(/^(video|audio)\//.test(f.mime)) link('▶ Play',f.watch);
    link('⬇ Download',f.download);
    const copy=el('button','','Copy link');
    copy.onclick=()=>navigator.clipboard.writeText(f.download).then(()=>copy.textContent='✓ Copied');
    const del=el('button','','🗑');
    del.title='Delete';
    del.onclick=async()=>{ if(!confirm(f.name+' delete karein?'))return;
      const r=await fetch('/api/files/'+f.id,{method:'DELETE',headers:{'X-Requested-With':'nh'}});
      r.ok ? load() : alert('Delete nahi hua') };
    act.append(copy,del); row.append(info,act); return row;
  });
  $('list').replaceChildren(...(rows.length ? rows : [el('p','muted','Abhi koi file nahi hai.')]));
}

function send(file){
  const box=el('div','card'), label=el('div','',file.name), bar=el('div','bar'), fill=el('i');
  bar.append(fill); box.append(label,bar); box.style.marginBottom='10px'; $('queue').append(box);
  if(file.size > 2000*1024*1024){ label.textContent=file.name+': 2 GB se badi hai'; return Promise.resolve() }
  return new Promise(done=>{
    const x=new XMLHttpRequest();
    x.open('PUT','/api/upload'); x.setRequestHeader('X-File-Name',encodeURIComponent(file.name));
    x.upload.onprogress=e=>{ const p=Math.round(e.loaded/e.total*100); fill.style.width=p+'%';
      label.textContent=file.name+(p<100?' · '+p+'%':' · Telegram par bhej rahe hain…') };
    x.onload=()=>{ if(x.status===200){ box.remove(); load() } else label.textContent=file.name+': fail ('+x.status+')'; done() };
    x.onerror=()=>{ label.textContent=file.name+': network error'; done() };
    x.send(file);
  });
}
async function sendAll(list){ for(const f of [...list]) await send(f) }

$('picker').onchange=e=>{ sendAll(e.target.files); };
['dragover','dragleave','drop'].forEach(n=>$('drop').addEventListener(n,e=>{
  e.preventDefault(); $('drop').classList.toggle('over',n==='dragover'); if(n==='drop') sendAll(e.dataTransfer.files) }));
$('search').oninput=render;
$('login').onsubmit=async e=>{ e.preventDefault();
  const r=await fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:$('password').value})});
  if(r.ok){ $('password').value=''; $('error').textContent=''; load() } else $('error').textContent=await r.text() };
$('logout').onclick=async()=>{ await fetch('/api/logout',{method:'POST'}); show(false) };
load();
</script>
</body>
</html>
"""


# ---------- security ----------
def sign(value):
    return hmac.new(SECRET_KEY.encode(), str(value).encode(), hashlib.sha256).hexdigest()[:32]


def valid(value, signature):
    return hmac.compare_digest(sign(value).encode(), signature.encode())


def make_session():
    expiry = int(time.time()) + SESSION_SECONDS
    return f"{expiry}.{sign(f'session:{expiry}:{ADMIN_PASSWORD}')}"


def logged_in(request):
    expiry, _, signature = request.cookies.get("nh_session", "").partition(".")
    if not (expiry.isdigit() and int(expiry) > time.time()):
        return False
    return valid(f"session:{expiry}:{ADMIN_PASSWORD}", signature)


def require_login(request):
    if not logged_in(request):
        raise web.HTTPUnauthorized(text="Login zaroori hai")


# ---------- files ----------
def clean_name(name):
    name = re.sub(r'[\x00-\x1f\x7f"\\/]', "_", name).strip(" .")
    return name[-150:] or "file"


def read_info(msg):
    media = msg and (msg.document or msg.video or msg.audio or msg.animation)
    if not media:
        return None
    mime = getattr(media, "mime_type", None) or "application/octet-stream"
    name = getattr(media, "file_name", None) or f"file_{msg.id}{mimetypes.guess_extension(mime) or ''}"
    guessed = mimetypes.guess_type(name)[0]
    if mime == "application/octet-stream" and guessed:
        mime = guessed
    return {"id": msg.id, "name": clean_name(name), "size": media.file_size or 0, "mime": mime}


def remember(msg):
    info = read_info(msg)
    if info:
        files[info["id"]] = info
    return info


def public(info):
    token = f"{info['id']}/{sign(info['id'])}"
    return {**info, "stream": f"{BASE_URL}/stream/{token}",
            "download": f"{BASE_URL}/dl/{token}", "watch": f"{BASE_URL}/watch/{token}"}


async def load_index():
    """Channel ke saare purane messages padhkar file list banata hai (database ki zaroorat nahi)."""
    marker = await bot.send_message(BIN_CHANNEL, "index refresh")
    last = marker.id
    await marker.delete()
    for start in range(1, last, 200):
        for msg in await bot.get_messages(BIN_CHANNEL, list(range(start, min(start + 200, last)))):
            remember(msg)
        await asyncio.sleep(0.5)
    log.info("Index ready: %d files", len(files))


# ---------- web pages & API ----------
async def home(request):
    return web.Response(text=HOME_PAGE, content_type="text/html")


async def health(request):
    return web.json_response({"status": "ok", "files": len(files)})


async def login(request):
    try:
        password = str((await request.json()).get("password", ""))
    except (ValueError, AttributeError):
        raise web.HTTPBadRequest(text="Galat request")
    if not hmac.compare_digest(password.encode(), ADMIN_PASSWORD.encode()):
        await asyncio.sleep(2)
        raise web.HTTPUnauthorized(text="Password galat hai")
    response = web.json_response({"ok": True})
    response.set_cookie("nh_session", make_session(), max_age=SESSION_SECONDS, httponly=True,
                        samesite="Strict", secure=BASE_URL.startswith("https"))
    return response


async def logout(request):
    response = web.json_response({"ok": True})
    response.del_cookie("nh_session")
    return response


async def list_files(request):
    require_login(request)
    return web.json_response([public(files[i]) for i in sorted(files, reverse=True)])


async def upload(request):
    require_login(request)
    raw_name = request.headers.get("X-File-Name")
    if not raw_name:
        raise web.HTTPBadRequest(text="File name missing")
    if (request.content_length or 0) > MAX_UPLOAD:
        raise web.HTTPRequestEntityTooLarge(max_size=MAX_UPLOAD, actual_size=request.content_length)
    name = clean_name(unquote(raw_name))
    async with upload_lock:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "upload.bin"
            size = 0
            with path.open("wb") as out:
                async for part in request.content.iter_chunked(CHUNK):
                    size += len(part)
                    if size > MAX_UPLOAD:
                        raise web.HTTPRequestEntityTooLarge(max_size=MAX_UPLOAD, actual_size=size)
                    out.write(part)
            if not size:
                raise web.HTTPBadRequest(text="Khali file")
            msg = await bot.send_document(BIN_CHANNEL, str(path), file_name=name, force_document=True)
    info = remember(msg)
    if not info:
        raise web.HTTPBadGateway(text="Telegram ne file save nahi ki")
    return web.json_response(public(info))


async def delete(request):
    require_login(request)
    if request.headers.get("X-Requested-With") != "nh":
        raise web.HTTPForbidden()
    msg_id = int(request.match_info["id"])
    if msg_id not in files:
        raise web.HTTPNotFound(text="File nahi mili")
    await bot.delete_messages(BIN_CHANNEL, msg_id)
    files.pop(msg_id, None)
    return web.json_response({"ok": True})


# ---------- streaming ----------
def check_link(request):
    msg_id = int(request.match_info["id"])
    if not valid(msg_id, request.match_info["sig"]):
        raise web.HTTPForbidden(text="Galat link")
    if msg_id not in files:
        raise web.HTTPNotFound(text="File nahi mili")
    return files[msg_id]


def parse_range(header, size):
    """(start, end, partial) deta hai; galat range par 416."""
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not match or match.groups() == ("", ""):
        return 0, size - 1, False
    first, last = match.groups()
    if first:
        start, end = int(first), min(int(last) if last else size - 1, size - 1)
    else:
        start, end = max(size - int(last), 0), size - 1
    if start > end:
        raise web.HTTPRequestRangeNotSatisfiable(headers={"Content-Range": f"bytes */{size}"})
    return start, end, True


async def serve(request, attachment):
    info = check_link(request)
    size, mime = info["size"], info["mime"]
    start, end, partial = parse_range(request.headers.get("Range"), size)
    # HTML/SVG jaisi files browser mein chalne nahi denge
    if not (mime.startswith(("video/", "audio/", "image/")) and "svg" not in mime) and mime != "application/pdf":
        attachment = True
    kind = "attachment" if attachment else "inline"
    headers = {
        "Content-Type": mime,
        "Content-Length": str(end - start + 1),
        "Accept-Ranges": "bytes",
        "X-Content-Type-Options": "nosniff",
        "Content-Disposition": f"{kind}; filename*=UTF-8''{quote(info['name'], safe='')}",
    }
    if partial:
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    status = 206 if partial else 200
    if request.method == "HEAD":
        return web.Response(status=status, headers=headers)

    msg = await bot.get_messages(BIN_CHANNEL, info["id"])
    response = web.StreamResponse(status=status, headers=headers)
    await response.prepare(request)
    skip, left = start % CHUNK, end - start + 1
    first = start // CHUNK
    try:
        async for chunk in bot.stream_media(msg, offset=first, limit=end // CHUNK - first + 1):
            chunk = chunk[skip:skip + left]
            skip = 0
            await response.write(chunk)
            left -= len(chunk)
            if left <= 0:
                break
    except ConnectionResetError:
        pass
    return response


async def stream(request):
    return await serve(request, False)


async def download(request):
    return await serve(request, True)


async def watch(request):
    info = public(check_link(request))
    name = html.escape(info["name"])
    tag = "audio" if info["mime"].startswith("audio/") else "video"
    return web.Response(content_type="text/html", text=f"""<!doctype html><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{name}</title>
<body style="margin:0;background:#080b14;color:#eef;font-family:system-ui;padding:20px;max-width:960px;margin:auto">
<h2 style="word-break:break-all">{name}</h2>
<{tag} controls playsinline style="width:100%;border-radius:16px" src="{info['stream']}"></{tag}>
<p><a style="color:#8ab4ff" href="{info['download']}">Download</a></p>""")


# ---------- bot ----------
async def on_message(client, message):
    user = message.from_user.id if message.from_user else 0
    if user not in ALLOWED_USERS:
        await message.reply_text(f"Access nahi hai. Aapki ID: {user}\nIse ALLOWED_USERS mein daalein.")
        return
    if not (message.document or message.video or message.audio or message.animation):
        await message.reply_text("File bhejiye, main link bana dunga.")
        return
    info = public(remember(await message.copy(BIN_CHANNEL)))
    await message.reply_text(f"{info['name']}\n\nWatch: {info['watch']}\n\nDownload: {info['download']}",
                             disable_web_page_preview=True)


def make_app():
    app = web.Application()
    app.add_routes([
        web.get("/", home), web.get("/health", health),
        web.post("/api/login", login), web.post("/api/logout", logout),
        web.get("/api/files", list_files), web.put("/api/upload", upload),
        web.delete(r"/api/files/{id:\d+}", delete),
        web.get(r"/stream/{id:\d+}/{sig}", stream), web.get(r"/dl/{id:\d+}/{sig}", download),
        web.get(r"/watch/{id:\d+}/{sig}", watch),
    ])
    return app


async def main():
    global bot
    missing = [n for n in ("API_ID", "API_HASH", "BOT_TOKEN", "BIN_CHANNEL", "SECRET_KEY", "ADMIN_PASSWORD")
               if not env(n)]
    if missing:
        raise SystemExit("Ye environment variables set karein: " + ", ".join(missing))
    bot = Client("akg_host", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN,
                 in_memory=True, max_concurrent_transmissions=8)
    from pyrogram.handlers import MessageHandler
    bot.add_handler(MessageHandler(on_message, filters.private))
    await bot.start()
    await load_index()
    runner = web.AppRunner(make_app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info("Server chal raha hai, port %s", PORT)
    await idle()
    await runner.cleanup()
    await bot.stop()


if __name__ == "__main__":
    # Pyrogram client ko usi event loop par banana padta hai jis par wo chalta hai
    asyncio.run(main())
