import json, os, re, time, hashlib, threading, subprocess, urllib.request
from http.cookiejar import CookieJar
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ONU = "192.168.101.1"
FILE = os.path.expanduser("~/ultimate.json")
MOD = ["pon_info","dev_info","dev_status","dev_connect","wan_confignew","wlan_config","public_info"]
try: D = json.load(open(FILE))
except (OSError, ValueError): D = {"log": [], "rx": []}
H = {i: {"up": None, "ms": None, "n": 0, "ok": 0, "r": []} for i in (ONU, "8.8.8.8")}
kunci = threading.Lock()
web, masuk = None, False

def jam(): return time.strftime("%d/%m %H:%M:%S")

def simpan(k, teks):
    with kunci:
        D[k] = [f"{jam()}  {teks}"] + D[k][:39]
        with open(FILE, "w") as f: json.dump(D, f)

def ping(ip):
    p = subprocess.run(["ping","-c","1","-W","2",ip], capture_output=True, text=True)
    m = re.search(r"time=([\d.]+)", p.stdout)
    return float(m.group(1)) if p.returncode == 0 and m else None

def pantau(ip):
    h = H[ip]
    while True:
        ms = ping(ip)
        up = ms is not None
        if up != h["up"]: simpan("log", f"{ip} {'ONLINE' if up else 'PUTUS'}")
        h.update(up=up, ms=ms, n=h["n"]+1, ok=h["ok"]+up, r=(h["r"]+[ms])[-40:])
        time.sleep(3)

def kirim(path, data=None):
    q = urllib.request.Request(f"http://{ONU}/{path}", json.dumps(data).encode() if data else None,
                               {"Content-Type": "application/json"})
    return json.loads(web.open(q, timeout=8).read())

def login(user, pw):
    global web, masuk
    web = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))
    r = kirim("post.json", {"module": "login", "username": user,
              "encryPassword": hashlib.md5(pw.encode()).hexdigest()})
    masuk = r.get("code") not in (10002, 10102)
    return "Login diterima" if masuk else f"Ditolak: {r.get('description')}. Jangan dicoba berulang."

def data_onu():
    global masuk
    hasil = {}
    for m in MOD:
        if not masuk: break
        try: r = kirim("get.json?module=" + m)
        except Exception as e: r = {"error": str(e)}
        if r.get("code") == 10102:
            if m == "pon_info": masuk = False
        hasil[m] = r
    return hasil

def scan():
    semua = [ONU.rsplit(".", 1)[0] + f".{n}" for n in range(1, 255)]
    with ThreadPoolExecutor(50) as ex:
        ada = [i for i, ms in zip(semua, ex.map(ping, semua)) if ms is not None]
    return f"{len(ada)} perangkat merespons:\n" + "\n".join(ada)

PAGE = r"""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>NetMon Ultimate</title><style>
body{margin:0;padding:12px;background:#0f1b26;color:#e8f0f6;font:15px system-ui}
section,details{background:#1a2b3a;border-radius:8px;padding:12px;margin:10px 0}summary,h3{font-weight:700;margin:0 0 6px}
input,button{font:inherit;padding:10px;margin:3px;border:0;border-radius:6px}button{background:#2a8fd0;color:#fff}
.g{display:flex;align-items:flex-end;gap:2px;height:45px}.g i{flex:0 0 2%;background:#4ccf9b}.g i.x{background:#ff7a70;height:100%}
meter{width:100%;height:24px}pre{white-space:pre-wrap;word-break:break-all}#rx{font-size:32px}
</style><h2>NetMon Ultimate</h2><div id=host></div>
<section><h3>Redaman otomatis</h3><div id=rx>Belum login</div><meter id=mt min=-35 max=-5 value=-35></meter></section>
<section><h3>Login ONU</h3><input id=u placeholder=Username autocapitalize=none><input id=p type=password placeholder=Password>
<button onclick="kirim('/login',[u.value,p.value],st)">Login</button><pre id=st></pre></section>
<div id=onu></div><label><input type=checkbox id=buka> Tampilkan password</label>
<section><h3>Perangkat</h3><button onclick="sc.textContent='Memindai...';kirim('/scan',0,sc)">Scan</button><pre id=sc></pre></section>
<section><h3>Catatan redaman manual</h3><input id=v placeholder=-27.70><button onclick="kirim('/catat',v.value,c)">Simpan</button><pre id=c></pre></section>
<section><h3>Riwayat putus/nyambung</h3><pre id=log></pre></section>
<script>
const $=i=>document.getElementById(i);
const e=v=>String(v).replace(/[&<>]/g,x=>'&#'+x.charCodeAt(0)+';');
async function kirim(u,d,el){try{el.textContent=await(await fetch(u,{method:'POST',body:JSON.stringify(d)})).text()}catch(x){el.textContent='Gagal'}}
function isi(o,k){if(o&&typeof o=='object')return Object.entries(o).map(([a,b])=>'<div style="margin-left:8px">'+e(a)+': '+isi(b,a)+'</div>').join('');
 return !$('buka').checked&&/pass|pwd|psk|key|token/i.test(k)?'••••':e(o)}
function cariRx(o){for(const[k,v]of Object.entries(o||{})){if(v&&typeof v=='object'){const h=cariRx(v);if(h!=null)return h}else if(/rx.*(pow|opt)|^rx$/i.test(k))return v}}
async function muat(){
 try{const d=await(await fetch('/data')).json();
 $('host').innerHTML=Object.entries(d.h).map(([ip,h])=>'<section><h3>'+ip+(h.up?' 🟢':' 🔴')+'</h3>Ping '+(h.ms??'-')+' ms, loss '+(100*(h.n-h.ok)/Math.max(h.n,1)).toFixed(1)+'%<div class=g>'+h.r.map(v=>v===null?'<i class=x></i>':'<i style="height:'+Math.min(100,Math.max(5,v))+'%"></i>').join('')+'</div></section>').join('');
 const buka=[...document.querySelectorAll('details[open]')].map(x=>x.id);
 $('onu').innerHTML=Object.entries(d.onu).map(([k,v])=>'<details id="'+k+'"'+(buka.includes(k)?' open':'')+'><summary>'+k+'</summary>'+isi(v,k)+'</details>').join('');
 const r=cariRx(d.onu.pon_info),n=parseFloat(r);
 $('rx').textContent=r==null?(d.masuk?'Angka Rx belum dikenali, lihat pon_info':'Belum login'):r+(n<0&&n>-40?' dBm '+(n<-27?'(LEMAH)':n<-25?'(pas-pasan)':'(aman)'):' (angka mentah)');
 $('mt').value=n<0?n:-35;
 $('log').textContent=d.log.join('\n');
 }catch(x){$('rx').textContent='Server berhenti'}
 setTimeout(muat,5000)}
muat();
</script>"""

class W(BaseHTTPRequestHandler):
    def balas(self, isi, tipe="text/plain"):
        self.send_response(200)
        self.send_header("Content-Type", tipe + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(isi.encode())
    def do_GET(self):
        if self.path == "/data":
            onu = data_onu()
            self.balas(json.dumps({"h": H, "log": D["log"], "onu": onu, "masuk": masuk}), "application/json")
        else: self.balas(PAGE, "text/html")
    def do_POST(self):
        try:
            d = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if self.path == "/login": out = login(d[0].strip(), d[1])
            elif self.path == "/scan": out = scan()
            else:
                simpan("rx", f"{float(d.replace(',', '.'))} dBm")
                out = "\n".join(D["rx"])
        except Exception as e: out = f"Gagal: {e}"
        self.balas(out)
    def log_message(self, *a): pass

server = ThreadingHTTPServer(("127.0.0.1", 8080), W)
for i in H: threading.Thread(target=pantau, args=(i,), daemon=True).start()
print("Buka http://127.0.0.1:8080")
server.serve_forever()
