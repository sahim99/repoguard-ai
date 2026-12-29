"""Loopback review worker. Only explicit fixed POST /audit and GET /health."""
import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from repoguard import audit, ReviewError

SLOTS=threading.BoundedSemaphore(2)

def strict_object(pairs):
    obj={}
    for key,value in pairs:
        if key in obj: raise ValueError("Duplicate JSON member")
        obj[key]=value
    return obj

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)
    def private_request(self):
        # Same-machine n8n makes a server-side request with no browser Origin.
        # Reject cross-site forms, DNS rebinding and forwarded/proxied calls.
        port=self.server.server_port
        host=self.headers.get("Host","").lower()
        denied=("origin","forwarded","x-forwarded-for","x-forwarded-host","x-forwarded-proto","sec-fetch-site")
        return (host in {f"127.0.0.1:{port}",f"localhost:{port}"}
                and self.client_address[0]=="127.0.0.1"
                and not any(self.headers.get(h) is not None for h in denied)
                and self.headers.get("Transfer-Encoding") is None
                and len(self.headers.get_all("Host",[]))==1
                and len(self.headers.get_all("Content-Length",[]))<=1
                and self.headers.get("Expect") is None)
    def reply(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Connection","close")
        self.close_connection=True
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self,*args):
        pass
    def do_GET(self):
        if not self.private_request():
            self.reply(403,{"status":"rejected","reason":"Loopback server-to-server access only."})
            return
        if self.path == "/health":
            self.reply(200,{"status":"ok","scope":"read-only review"})
        else:
            self.reply(404,{"status":"rejected"})
    def do_POST(self):
        if not self.private_request():
            self.reply(403,{"status":"rejected","reason":"Loopback server-to-server access only."})
            return
        if self.path!="/audit":
            self.reply(404,{"status":"rejected"})
            return
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=4096 or self.headers.get("Content-Type","").split(";",1)[0].strip().lower()!="application/json":
                self.reply(400,{"status":"rejected","reason":"Expected bounded JSON payload."})
                return
            raw=self.rfile.read(length)
            if len(raw)!=length: raise ValueError("Incomplete request")
            payload=json.loads(raw,object_pairs_hook=strict_object,parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
            if not SLOTS.acquire(blocking=False):
                self.reply(200,{"status":"unavailable","reason":"Worker busy; retry later."})
                return
            try: result=audit(payload)
            finally:SLOTS.release()
            self.reply(200,result)
        except (ValueError,UnicodeError):
            self.reply(400,{"status":"rejected","reason":"Invalid JSON."})
        except ReviewError as error:
            self.reply(200,{"status":"rejected","reason":str(error)})
        except Exception:
            self.reply(503,{"status":"unavailable","reason":"Review failed; no result inferred."})

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--port",type=int,default=8765)
    args=ap.parse_args()
    app=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
    print(f"RepoGuard worker: http://127.0.0.1:{args.port}",flush=True)
    app.serve_forever()
