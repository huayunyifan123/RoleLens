"""Serve RoleLens on loopback. Semantic mode persists a local vector index."""
import base64
import io
import json
import zipfile
import webbrowser
import argparse
import threading
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from http.client import HTTPException
import agents

HOST = "127.0.0.1"
PORT = 8787
ROOT = Path(__file__).resolve().parent
FILES = {"/hybrid.js":"hybrid.js","/notetrace.js":"notetrace.js","/":"index.html", "/index.html":"index.html", "/style.css":"style.css",
         "/app.js":"app.js", "/engine.js":"engine.js"}
TYPES = {".html":"text/html", ".css":"text/css", ".js":"text/javascript"}
SLOTS = threading.BoundedSemaphore(2)


def extract(ext, raw):
    if not raw or len(raw)>5_000_000:
        raise ValueError("请导入 5 MB 以内的非空文档。")
    if ext=="pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(raw))
        if reader.is_encrypted or len(reader.pages)>20:
            raise ValueError("请使用未加密且不超过 20 页的 PDF。")
        pieces = [page.extract_text() or "" for page in reader.pages]
    elif ext=="docx":
        from docx import Document
        from docx.table import Table
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            if len(archive.infolist())>800 or sum(f.file_size for f in archive.infolist())>30_000_000:
                raise ValueError("Word 文档解压后过大。")
        doc = Document(io.BytesIO(raw))
        pieces=[]
        for node in doc.iter_inner_content():
            if isinstance(node,Table):
                for row in node.rows:
                    pieces.append(" | ".join(dict.fromkeys(cell.text for cell in row.cells)))
            else:
                pieces.append(node.text)
    else:
        raise ValueError("仅解析 PDF 或 DOCX。")
    text="\n".join(pieces).strip()
    if not text:
        raise ValueError("没有提取到正文，扫描件请先 OCR。")
    if len(text)>40000:
        raise ValueError("正文超过 4 万字，请复制选段。")
    return text


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, code, body, mime="application/json"):
        if not isinstance(body,bytes):
            body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'; base-uri 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; form-action 'none'")
        self.send_header("Cache-Control","no-store")
        self.end_headers()
        self.wfile.write(body)

    def allowed(self,post=False):
        authority = f"{HOST}:{self.server.server_port}"
        return self.headers.get("Host")==authority and (not post or (
          self.headers.get("Origin")=="http://"+authority and
          self.headers.get_content_type()=="application/json" and
          not self.headers.get("Transfer-Encoding")))

    def do_GET(self):
        if not self.allowed():
            return self.send(403,{})
        if self.path=="/api/status":
            return self.send(200,agents.status())
        if self.path not in FILES:
            return self.send(404,{})
        file=ROOT/FILES[self.path]
        self.send(200,file.read_bytes(),TYPES[file.suffix])

    def do_POST(self):
        if not self.allowed(True):
            return self.send(403,{"error":"请在指定的本机地址访问。"})
        if self.path not in ("/api/agent","/api/parse","/api/semantic"):
            return self.send(404,{})
        try:
            n=int(self.headers.get("Content-Length","0"))
        except ValueError:
            return self.send(400,{})
        if not 0<n<=(6_700_000 if self.path in ("/api/parse","/api/semantic") else 50000):
            return self.send(413,{"error":"请求体大小不符合要求。"})
        if not SLOTS.acquire(blocking=False):
            return self.send(429,{"error":"正在处理其他请求，请稍后重试。"})
        try:
            self.connection.settimeout(15)
            try:
                data=json.loads(self.rfile.read(n))
                if not isinstance(data,dict):
                    raise ValueError()
            except (ValueError,RecursionError):
                return self.send(400,{"error":"请求格式错误。"})
            if self.path=="/api/semantic":
                import semantic
                try:
                    return self.send(200,{"hits":semantic.search(data.get("query"),data.get("docs"))[:3]})
                except ValueError as e:
                    return self.send(422,{"error":str(e)})
                except Exception:
                    return self.send(503,{"error":"语义模型运行失败，请检查本机依赖和缓存。"})
            if self.path=="/api/parse":
                try:
                    text=extract(data["ext"],base64.b64decode(data["data"],validate=True))
                except ImportError:
                    return self.send(503,{"error":"请先安装 requirements.txt 中的解析依赖。"})
                except Exception as e:
                    msg=str(e) if type(e)==ValueError and str(e).endswith("。") else "解析失败，请检查格式或粘贴纯文本。"
                    return self.send(422,{"error":msg})
                return self.send(200,{"text":text})
            try:
                if not agents.ready():
                    return self.send(503,{"error":"本地模型未就绪，请查看页面右上角的模型状态。"})
                result=agents.run(data)
            except (OSError,KeyError,HTTPException,TypeError,json.JSONDecodeError,AttributeError):
                return self.send(503,{"error":"本机模型暂不可用。请启动 Ollama 并检查模型名；仍可用规则练习。"})
            except ValueError as e:
                return self.send(422,{"error":str(e)})
            self.send(200,result)
        finally:
            SLOTS.release()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--open",action="store_true")
    args=parser.parse_args()
    url=f"http://{HOST}:{PORT}"
    with ThreadingHTTPServer((HOST,PORT),Handler) as server:
        print("RoleLens",url,flush=True)
        if args.open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
