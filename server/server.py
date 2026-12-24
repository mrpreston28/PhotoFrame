"""Minimal slideshow relay for one Immich shared album. The share key never reaches the browser."""
import functools, hashlib, hmac, io, json, os, socketserver, time, threading, urllib.request
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
BASE = os.environ["IMMICH_URL"].rstrip("/"); KEY = os.environ["SHARE_KEY"]
TOKEN = os.environ["FRAME_TOKEN"]
if len(TOKEN) < 24: raise SystemExit("FRAME_TOKEN must be at least 24 characters")
HOST = os.environ.get("HOST", "127.0.0.1"); PORT = int(os.environ.get("PORT", "8099"))
SECONDS = int(os.environ.get("SECONDS_PER_PHOTO", "20"))
WIDE, TALL = (1280, 800), (800, 1280)  # the frame can lie on its side or stand upright
FILL = os.environ.get("FILL", "auto")  # auto, crop (zoom whenever faces allow), fit (never trim) or bars
PAIR = os.environ.get("PAIR", "1") == "1"  # photos the other way round from the screen may share it; the page picks partners at random
WIDE_HALF, TALL_HALF = (638, 800), (800, 638)  # one half of a shared screen, leaving a 4px white line between
MODEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "yunet.onnx")
lock = threading.Lock(); cache = {"t": 0, "ids": None, "ok": False}  # ok: Immich answered last time. ids: None until Immich has answered once

def api(path):
    sep = "&" if "?" in path else "?"
    with urllib.request.urlopen(f"{BASE}/api{path}{sep}key={KEY}", timeout=20) as r:
        return r.headers.get("Content-Type"), r.read()

def photos():
    with lock:
        if time.time() - cache["t"] > 300:
            try:
                album = json.loads(api("/shared-links/me")[1])["album"]["id"]
                ids = []
                for b in json.loads(api(f"/timeline/buckets?albumId={album}")[1]):
                    d = json.loads(api(f"/timeline/bucket?albumId={album}&timeBucket={b['timeBucket']}")[1])
                    ids += [(i, r or 1) for i, img, r in zip(d["id"], d["isImage"], d.get("ratio") or [None] * len(d["id"])) if img]
                cache["ids"] = ids; cache["ok"] = True
            except Exception as e:  # keep showing the last good list
                cache["ok"] = False
                print("album refresh failed:", type(e).__name__, flush=True)
            cache["t"] = time.time() if cache["ids"] is not None else time.time() - 270  # retry sooner until first success
        return cache["ids"]

face_lock = threading.Lock()

def faces(im):
    """Boxes (left, top, right, bottom) around every face, with room for hair and chin. None if detection failed."""
    try:
        import cv2, numpy
        found = []
        with face_lock:
            for size in (1280, 480):  # large pass finds small faces, small pass finds close-ups
                k = min(1, size / max(im.size)); w, h = round(im.width * k), round(im.height * k)
                det = cv2.FaceDetectorYN.create(MODEL, "", (w, h), 0.5)
                _, rows = det.detect(numpy.ascontiguousarray(numpy.asarray(im.resize((w, h), Image.BILINEAR))[:, :, ::-1]))
                for x, y, fw, fh in ([] if rows is None else [q[:4] / k for q in rows]):
                    found.append((max(0, x - fw * .25), max(0, y - fh * .4), min(im.width, x + fw * 1.25), min(im.height, y + fh * 1.2)))
        return found
    except Exception as e:
        print("face detection failed:", type(e).__name__, e, flush=True)
        return None

def window(length, size, spans):
    """Where to start a cut of `size` so every span stays inside it, or None if impossible."""
    lo = max([0] + [end - size for _, end in spans]); hi = min([length - size] + [start for start, _ in spans])
    return None if lo > hi else min(max((length - size) * 0.4, lo), hi)

def layout(im, screen):
    """Fill the screen by trimming only if every face stays in; otherwise show the whole photo over a blurred copy."""
    sw, sh = screen
    kept = min(im.width * sh, im.height * sw) / max(im.width * sh, im.height * sw)
    if FILL == "crop" or (FILL == "auto" and kept >= 0.7):
        boxes = faces(im)
        cw, ch = min(im.width, im.height * sw / sh), min(im.height, im.width * sh / sw)
        if boxes is not None:
            x = window(im.width, cw, [(b[0], b[2]) for b in boxes]); y = window(im.height, ch, [(b[1], b[3]) for b in boxes])
            if x is not None and y is not None:
                return im.resize(screen, Image.LANCZOS, box=(x, y, x + cw, y + ch))
    front = ImageOps.contain(im, screen, Image.LANCZOS)
    if FILL == "bars":
        return front
    back = ImageOps.fit(im, (sw // 8, sh // 8), Image.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    back = ImageEnhance.Brightness(back.resize(screen, Image.BICUBIC)).enhance(0.55)
    back.paste(front, ((sw - front.width) // 2, (sh - front.height) // 2))
    return back

@functools.lru_cache(maxsize=64)
def picture(asset, size):
    """Preview shrunk to the size it is shown at, so the frame's slow chip can fade it smoothly."""
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(api(f"/assets/{asset}/thumbnail?size=preview")[1]))).convert("RGB")
    im = layout(im, size)
    buf = io.BytesIO(); im.save(buf, "JPEG", quality=88)
    return "image/jpeg", buf.getvalue()

def public_id(asset, size):
    """Stable name for a laid-out photo. Changes with the layout settings, so the frame refetches after a change."""
    return hmac.new(TOKEN.encode(), f"{asset}|{FILL}|{size}|layout2".encode(), hashlib.sha256).hexdigest()[:24]

def versions(ratio):
    """Sizes to make of a photo: whole and half screen lying down, then whole and half standing up. None where it is never paired."""
    return [WIDE, WIDE_HALF if PAIR and ratio < 0.9 else None, TALL, TALL_HALF if PAIR and ratio > 1 / 0.9 else None]

def files():
    """Every picture the frame should hold: id -> (asset, size)."""
    return {public_id(a, size): (a, size) for a, r in photos() or [] for size in versions(r) if size}

PAGE = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width"><title>Photos</title>
<style>html,body{margin:0;height:100%;background:#000;overflow:hidden;user-select:none}:fullscreen{cursor:none}.s{position:absolute;top:0;left:0;width:100%;height:100%;opacity:0;transition:opacity 1.5s;will-change:opacity}.s img{position:absolute;top:0;left:0;width:100%;height:100%;object-fit:contain}.two img{width:49.84375%}.two img+img{left:50.15625%}.two:after{content:'';position:absolute;top:0;bottom:0;left:49.84375%;width:.3125%;background:#fff}@media(orientation:portrait){.two img{width:100%;height:49.84375%}.two img+img{left:0;top:50.15625%}.two:after{left:0;right:0;width:auto;top:49.84375%;bottom:auto;height:.3125%}}#msg{position:absolute;left:50%;bottom:36px;transform:translateX(-50%);padding:10px 24px;border-radius:24px;background:rgba(0,0,0,.6);color:#fff;font:24px sans-serif;opacity:0;transition:opacity .3s;pointer-events:none}.s.on,#msg.on{opacity:1}</style>
<div class=s id=a></div><div class=s id=b></div><div id=msg></div><script>
var VERSION='@VERSION@',SECS=@SECS@,STORE='photos-v1',el=[a,b],cur=0,ids=[],pics=[],order=[],lastId='',canStore=!!(window.caches&&navigator.serviceWorker),started=false,busy=false,seen=[],pos=-1,paused=false,moving=false,timer=0,sayTimer=0,resumeTimer=0,turnTimer=0,upright=tall();
function tall(){return innerHeight>innerWidth}
function url(p){return new URL(p,location.href.split(/[?#]/)[0]).href}
function get(p){var c=new AbortController(),t=setTimeout(function(){c.abort()},30000);return fetch(url(p),{signal:c.signal,cache:'no-store',headers:{'X-Sync':'1'}}).then(function(r){if(!r.ok)throw Error(r.status);return r.blob().then(function(b){clearTimeout(t);return new Response(b,{headers:{'Content-Type':r.headers.get('Content-Type')}})})})}
function has(s){return s.split('+').every(function(i){return ids.indexOf(i)>=0})}
function use(list,p){ids=list;pics=p||list.map(function(i){return [i,null,i,null]});order=order.filter(has);if(!started&&ids.length){started=true;step(1)}}
// Tell the frame's home app how things stand, for its pull-down panel. Only on the frame: the app listens on the device itself.
var APP=/; wv\\)|Fully/.test(navigator.userAgent)?'http://127.0.0.1:8098/':'',retry=0;
function tell(state,n,pct){if(APP)fetch(APP+'status?state='+state+'&n='+(n||0)+'&pct='+(pct||0)).catch(function(){})}
// The app answers this when the panel is opened, so the panel shows a fresh check.
async function asked(){for(;;){try{var r=await fetch(APP+'ask');if(await r.text()==='check')sync()}catch(e){await new Promise(function(f){setTimeout(f,30000)})}}}
// Copy the album onto this device: add what is new, then drop what has left the album.
async function sync(){
  if(busy)return;busy=true;clearTimeout(retry);
  try{
    var res=await get('list'),d=await res.clone().json();
    if(d.version!==VERSION){if(canStore){var pg=await get('./');await (await caches.open(STORE)).put(url('./'),pg)}location.reload();return}
    if(!canStore){use(d.ids,d.photos);tell(d.immich?'ok':'immich',d.count);return}
    var store=await caches.open(STORE),have={};(await store.keys()).forEach(function(q){have[q.url]=1});
    // The saved page must be this version too: after an update the frame may have loaded this page fresh while still holding an old copy for offline starts.
    var kept=await store.match(url('./'));
    if(!kept||(await kept.text()).indexOf("VERSION='"+VERSION+"'")<0)await store.put(url('./'),await get('./'));
    use(d.ids,d.photos);var complete=true,want=d.ids.filter(function(i){return !have[url('img/'+i)]}),fresh=d.photos.filter(function(p){return p.some(function(i){return want.indexOf(i)>=0})}).length,done=0;
    for(var i of want){tell('busy',fresh,Math.floor(100*done++/want.length));try{await store.put(url('img/'+i),await get('img/'+i))}catch(e){complete=false}}
    await store.put(url('list'),res);
    if(complete)for(var q of await store.keys()){var m=q.url.match(/\\/img\\/([0-9a-f]+)$/);if(m&&d.ids.indexOf(m[1])<0)await store.delete(q)}
    if(!complete)retry=setTimeout(sync,60000);
    tell(!complete?'partial':d.immich?'ok':'immich',d.count);
    fetch(url('stat?stored='+(await store.keys()).length+'&photos='+d.ids.length)).catch(function(){});
  }catch(e){tell('offline');retry=setTimeout(sync,60000)}finally{busy=false}
}
async function stored(){try{var s=await caches.open(STORE),r=await s.match(url('list'));if(!r)return;var d=await r.json(),ok=[];for(var i of d.ids)if(await s.match(url('img/'+i)))ok.push(i);use(ok,d.photos&&d.photos.map(function(p){return [0,1,2,3].map(function(k){return ok.indexOf(p[k])>=0?p[k]:null})}))}catch(e){}}
function mix(o){o=o.slice();for(var i=o.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=o[i];o[i]=o[j];o[j]=t}return o}
// Each photo is [whole, half] for a frame lying down, then the same for one standing up. Until the right one has arrived, use the other.
function whole(p){return upright?p[2]||p[0]:p[0]||p[2]}
function half(p){return p[upright?3:1]}
// One round of screens, dealt afresh each time: of the photos shaped the other way from the screen, about one in three gets it to itself, the rest get a random partner.
function deal(){var out=[],w=null;mix(pics.filter(whole)).forEach(function(p){if(!half(p)||Math.random()<1/3)out.push(whole(p));else if(!w)w=p;else{out.push(half(w)+'+'+half(p));w=null}});if(w)out.push(whole(w));var o=mix(out);if(o.length>1&&o[o.length-1]===lastId)o.unshift(o.pop());return o}
// The frame was turned: show the same photo again in its version for this way up, and deal new screens.
function turned(){
  clearTimeout(turnTimer);if(tall()===upright)return;if(moving){turnTimer=setTimeout(turned,200);return}
  upright=tall();order=[];seen=[];pos=-1;var first=lastId.split('+')[0],p=pics.filter(function(p){return p.indexOf(first)>=0})[0];
  if(p&&whole(p))order=[whole(p)];if(started)step(1,true);
}
addEventListener('resize',function(){clearTimeout(turnTimer);turnTimer=setTimeout(turned,300)});
async function source(id){if(canStore){var r=await (await caches.open(STORE)).match(url('img/'+id));if(r)return URL.createObjectURL(await r.blob())}return url('img/'+id)}
function free(im){if(im.src.indexOf('blob:')===0)URL.revokeObjectURL(im.src)}
// A screen is one photo, or two sharing it. They are placed by the page, not merged on a canvas: this frame's graphics chip draws merged ones solid green.
async function show(id,quick){
  var box=el[1-cur],ims=[];
  try{for(var p of id.split('+')){var im=new Image();ims.push(im);im.src=await source(p);await im.decode()}}catch(e){ims.forEach(free);return false}
  Array.from(box.children).forEach(free);box.textContent='';ims.forEach(function(im){box.appendChild(im)});
  box.className=ims.length>1?'s two':'s';
  el[0].style.transitionDuration=el[1].style.transitionDuration=quick?'.3s':'1.5s';lastId=id;
  el[cur].classList.remove('on');box.classList.add('on');cur=1-cur;return true;
}
function arm(ms){clearTimeout(timer);if(!paused)timer=setTimeout(function(){step(1)},ms)}
// d is 1 for forward or -1 for back. Back walks through the photos already shown.
async function step(d,quick){
  if(moving)return;moving=true;clearTimeout(timer);var wait=SECS*1000,p=pos+d;
  while(p>=0&&p<seen.length&&!has(seen[p])){seen.splice(p,1);if(d<0){pos--;p--}}
  if(p>=seen.length){if(!order.length)order=deal();if(order.length){seen.push(order.pop());p=seen.length-1}else{p=-1;wait=5000}}
  if(p>=0){if(await show(seen[p],quick))pos=p;else{seen.splice(p,1);if(p<pos)pos--;wait=2000}}
  if(seen.length>300){seen.shift();pos--}
  moving=false;arm(wait);
}
function say(s){msg.textContent=s;msg.className='on';clearTimeout(sayTimer);if(!paused)sayTimer=setTimeout(function(){msg.className=''},1200)}
function pause(on){paused=on;clearTimeout(resumeTimer);if(on){clearTimeout(timer);resumeTimer=setTimeout(function(){pause(false)},1800000);say('Paused')}else{say('Playing');arm(1500)}}
function act(k){if(k==='pause')pause(!paused);else{var n=k==='back'?-1:1;if(n<0&&pos<=0){say(paused?'Paused':'First photo');return}step(n,true)}}
addEventListener('click',function(e){var x=e.clientX/innerWidth;act(x<1/3?'back':x>2/3?'forward':'pause')});
addEventListener('keydown',function(e){var k={ArrowLeft:'back',ArrowRight:'forward',' ':'pause'}[e.key];if(k&&!e.repeat){e.preventDefault();act(k)}});
addEventListener('dblclick',function(e){var x=e.clientX/innerWidth;if(x<1/3||x>2/3)return;if(document.fullscreenElement)document.exitFullscreen();else if(document.documentElement.requestFullscreen)document.documentElement.requestFullscreen().catch(function(){})});
(async function(){
  if(canStore){try{await navigator.serviceWorker.register(url('sw.js'),{scope:url('./')})}catch(e){}await stored()}
  sync();if(APP)asked();setInterval(sync,300000);addEventListener('online',function(){setTimeout(sync,3000)});
})();
</script>"""

# Lets the page open with no network: try the server briefly, then fall back to the copy on the device.
WORKER = """
self.addEventListener('install',function(e){self.skipWaiting()});
self.addEventListener('activate',function(e){e.waitUntil(self.clients.claim())});
self.addEventListener('fetch',function(e){
  if(e.request.mode!=='navigate')return;
  var page=self.registration.scope,c=new AbortController(),t=setTimeout(function(){c.abort()},8000);
  e.respondWith(fetch(page,{signal:c.signal,cache:'no-store'}).then(function(r){clearTimeout(t);if(!r.ok)throw Error(r.status);return r}).catch(function(){
    return caches.open('photos-v1').then(function(s){return s.match(page)}).then(function(r){return r||Response.error()})}));
});
"""
PAGE = PAGE.replace("@SECS@", str(SECONDS))
VERSION = hashlib.sha256((PAGE + WORKER).encode()).hexdigest()[:12]
PAGE = PAGE.replace("@VERSION@", VERSION)

class H(BaseHTTPRequestHandler):
    timeout = 30
    def out(self, code, ctype, body):
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store"); self.send_header("Referrer-Policy", "no-referrer"); self.send_header("X-Robots-Tag", "noindex"); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        path, _, q = self.path.partition("?")
        # Every address must start with the secret token; anything else looks like an empty site.
        token, slash, rest = path[1:].partition("/")
        if not hmac.compare_digest(token.encode("utf-8", "replace"), TOKEN.encode()) or not slash:
            return self.out(404, "text/plain", b"not found")
        path = "/" + rest
        try:
            if path == "/": self.out(200, "text/html", PAGE.encode())
            elif path == "/sw.js": self.out(200, "text/javascript", WORKER.encode())
            elif path == "/list":
                items = photos()
                if items is None: self.out(503, "text/plain", b"album not loaded yet")  # never report an empty album by mistake
                else: self.out(200, "application/json", json.dumps({"version": VERSION, "immich": cache["ok"], "count": len(items), "ids": list(files()), "photos": [[size and public_id(a, size) for size in versions(r)] for a, r in items]}).encode())
            elif path == "/stat": print("stat", q[:100], flush=True); self.out(200, "text/plain", b"ok")
            elif path.startswith("/img/"):
                found = files().get(path[5:])
                self.out(200, *picture(*found)) if found else self.out(404, "text/plain", b"not found")
            else: self.out(404, "text/plain", b"not found")
        except (BrokenPipeError, ConnectionError): pass
        except Exception as e: print("error", type(e).__name__, flush=True); self.out(502, "text/plain", b"photo unavailable")
    def log_message(self, *a): pass
class Server(ThreadingHTTPServer):
    def server_bind(self):
        # The stock version does a reverse DNS lookup here, which can hang once Tailscale manages DNS.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = HOST, PORT

server = Server((HOST, PORT), H)
print("slideshow listening on port", PORT, flush=True)
if hasattr(os, "getuid") and os.getuid() == 0:  # drop root once started
    os.setgroups([]); os.setgid(65534); os.setuid(65534)
server.serve_forever()
