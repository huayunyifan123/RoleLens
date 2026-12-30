"""Install portable Ollama on Windows x64 and verify RoleLens via local HTTP."""
from __future__ import annotations

import argparse
import contextlib
import hashlib
from http.client import HTTPConnection, HTTPException
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from uuid import uuid4
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile

import agents
import server

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".runtime"
VERSION = "v0.40.26"
ZIP = "ollama-windows-amd64.zip"
URL = f"https://github.com/ollama/ollama/releases/download/{VERSION}/{ZIP}"
# Digest published with the corresponding Windows x64 ZIP in ollama/ollama.
SHA256 = "29af00634c3e9122d0c48bc4973b96b5a1fd62ce359b0a25043c36c522bfc891"
INSTALL = CACHE / ("ollama-" + VERSION)
MODEL = "qwen2.5:1.5b"
SITE = "http://127.0.0.1:8787"
MIB = 1024 * 1024


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as reader:
        for block in iter(lambda: reader.read(4 * MIB), b""):
            h.update(block)
    return h.hexdigest()


def fetch_archive(target, url=URL, expected=SHA256, attempts=6, opener=None, delay=time.sleep):
    """Verify the whole release, including resumed data. Do not trust a partial response."""
    opener = opener or urllib.request.urlopen
    if target.is_file() and checksum(target) == expected:
        return target
    partial = target.with_suffix(".part")
    if partial.is_file() and checksum(partial) == expected:
        partial.replace(target)
        return target
    last = "传输未完成"
    # A large file may arrive in many short but valid ranges. Limit both
    # consecutive stalls and total connections, resuming from the saved offset.
    stalls = 0
    high_water = partial.stat().st_size if partial.exists() else 0
    max_connections = 512
    for attempt in range(max_connections):
        offset = partial.stat().st_size if partial.exists() else 0
        headers = {"Accept-Encoding": "identity", "User-Agent": "RoleLens-Setup/1.0"}
        if offset:
            headers["Range"] = f"bytes={offset}-"
        try:
            with opener(urllib.request.Request(url, headers=headers), timeout=50) as response:
                if not response.geturl().lower().startswith("https://"):
                    raise RuntimeError("不接受非 HTTPS 下载。")
                if response.status == 206:
                    span = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
                    if not span or int(span[1]) != offset or not offset <= int(span[2]) < int(span[3]):
                        raise RuntimeError("服务器返回的续传区间不正确。")
                    total = int(span[3])
                    limit = int(span[2]) + 1
                elif response.status == 200:
                    offset = 0
                    total = int(response.headers.get("Content-Length", "0"))
                    limit = total or 4_000_000_000
                else:
                    raise RuntimeError(f"下载服务返回 HTTP {response.status}")
                if total > 4_000_000_000:
                    raise RuntimeError("安装文件大小超出预期。")
                with partial.open("ab" if offset else "wb") as out:
                    count = offset
                    last_print = 0.0
                    while True:
                        chunk = response.read(MIB)
                        if not chunk:
                            break
                        count += len(chunk)
                        if count > limit:
                            raise RuntimeError("文件长度不符合预期。")
                        out.write(chunk)
                        if time.monotonic()-last_print > 1:
                            print(f"\rOllama  {count/MIB:.1f} / {total/MIB:.1f} MiB    ",end="",flush=True)
                            last_print = time.monotonic()
            if (not total or count == total) and checksum(partial) == expected:
                partial.replace(target)
                print("\n下载完成，官方 SHA-256 校验通过。")
                return target
            if total and count == total:
                raise RuntimeError("文件校验失败，未解压也未执行。请移走 .runtime 内的 .part 文件后重试。")
            last = "下载未完成"
        except urllib.error.HTTPError as exc:
            if exc.code == 416 and partial.exists():
                partial.replace(partial.with_suffix(".incomplete"))
            last = f"HTTP {exc.code}"
        except (OSError, HTTPException) as exc:
            last = type(exc).__name__
        size = partial.stat().st_size if partial.exists() else 0
        stalls = 0 if size > high_water else stalls + 1
        high_water = max(high_water, size)
        if stalls >= attempts or attempt + 1 == max_connections:
            break
        print(f"\n连接中断（{last}），从 {size/MIB:.1f} MiB 重试。", flush=True)
        delay(min(2**max(stalls-1, 0), 12))
    raise RuntimeError(f"下载中断（{last}）。已写入的进度会保留，重新启动即可续传。")


@contextlib.contextmanager
def scratch_dir(parent):
    # Inherit the containing directory's normal access rules on Windows.
    folder = Path(parent).resolve() / ("rolelens-" + uuid4().hex)
    folder.mkdir()
    try:
        yield folder
    finally:
        if folder.is_dir() and folder.parent == Path(parent).resolve() and not folder.is_symlink():
            shutil.rmtree(folder)


def extract_verified(archive, folder, expected=SHA256):
    if checksum(archive) != expected:
        raise RuntimeError("安装文件未通过校验。")
    with scratch_dir(folder.parent) as scratch:
        stage = Path(scratch) / "stage"
        stage.mkdir()
        with zipfile.ZipFile(archive) as z:
            for item in z.infolist():
                dest = (stage / item.filename).resolve()
                if not dest.is_relative_to(stage.resolve()):
                    raise RuntimeError("安装包包含越界路径。")
            z.extractall(stage)
        if not (stage / "ollama.exe").is_file():
            raise RuntimeError("安装包内缺少 ollama.exe。")
        stage.rename(folder)
    return folder / "ollama.exe"


def portable():
    path = INSTALL / "ollama.exe"
    if path.is_file():
        return path
    if platform.system() != "Windows" or platform.machine().lower() not in ("amd64","x86_64"):
        raise RuntimeError("自动安装支持 Windows x64。其他平台请先启动 Ollama。")
    CACHE.mkdir(exist_ok=True)
    if shutil.disk_usage(CACHE).free < 9_000_000_000:
        raise RuntimeError("请确保项目所在磁盘还有 9 GB 可用空间。")
    archive = CACHE / ZIP
    for candidate in (ROOT / ZIP, Path.home() / "Downloads" / ZIP):
        if candidate.is_file() and checksum(candidate) == SHA256:
            archive = candidate
            break
    else:
        archive = fetch_archive(archive)
    return extract_verified(archive, INSTALL)


def endpoint(port,path,seconds=3):
    conn = HTTPConnection("127.0.0.1",port,timeout=seconds)
    try:
        conn.request("GET",path)
        resp = conn.getresponse()
        body = resp.read(1_000_001)
        if resp.status != 200 or len(body)>1_000_000:
            raise RuntimeError(f"端口 {port} 的服务响应异常。")
        return json.loads(body)
    finally:
        conn.close()


def version():
    try:
        value = endpoint(11434,"/api/version")
    except ConnectionRefusedError:
        return None
    if not isinstance(value,dict) or not isinstance(value.get("version"),str):
        raise RuntimeError("11434 已被其他服务占用。")
    return value["version"]


@contextlib.contextmanager
def inference():
    existing = version()
    if existing:
        print("使用已启动的 Ollama", existing)
        yield
        return
    app = Path(os.environ.get("LOCALAPPDATA",Path.home()/"AppData"/"Local"))/"Programs"/"Ollama"/"ollama.exe"
    if not app.is_file():
        print("检查官方 Windows x64 便携包",VERSION,flush=True)
        app = portable()
    env = dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NO_CLOUD="1")
    if app.parent == INSTALL:
        env["OLLAMA_MODELS"] = str(CACHE/"models")
    with (CACHE/"ollama.log").open("wb") as log:
        proc = subprocess.Popen([str(app),"serve"],env=env,stdin=subprocess.DEVNULL,
                                stdout=log,stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        try:
            for _ in range(90):
                if proc.poll() is not None:
                    raise RuntimeError("Ollama 启动失败，请查看 .runtime/ollama.log。")
                try:
                    if version():
                        break
                except TimeoutError:
                    # The new process can bind before its API is ready.
                    pass
                time.sleep(.5)
            else:
                raise RuntimeError("Ollama 启动超时。")
            yield
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def pull_model():
    if agents.MODEL != MODEL:
        raise RuntimeError("本启动器只安装本机 qwen2.5:1.5b。请清除 ROLELENS_MODEL 自定义值后再运行。")
    if agents.ready():
        return
    print("下载本地模型",MODEL,flush=True)
    for i in range(3):
        conn = HTTPConnection("127.0.0.1",11434,timeout=240)
        try:
            conn.request("POST","/api/pull",json.dumps({"model":MODEL,"stream":True}),
                         {"Content-Type":"application/json"})
            resp=conn.getresponse()
            if resp.status!=200:
                raise RuntimeError(f"拉取模型失败，HTTP {resp.status}")
            previous=-1
            for line in resp:
                data=json.loads(line)
                if data.get("error"):
                    break
                if data.get("status")=="success" and agents.ready():
                    print("\n本地模型已就绪。")
                    return
                if data.get("total"):
                    pct=100*int(data.get("completed",0))//int(data["total"])
                    if pct!=previous:
                        print(f"\rQwen2.5 · 当前分层 {pct}%   ",end="",flush=True)
                        previous=pct
        except (OSError,HTTPException,ValueError,RuntimeError):
            pass
        finally:
            conn.close()
        if agents.ready():
            return
        if i<2:
            print("\n拉取未完成，重试中。",flush=True)
            time.sleep(3+i*3)
    raise RuntimeError("模型未下载完成。检查磁盘和网络后再次启动，可复用已有分层。")


@contextlib.contextmanager
def webserver():
    try:
        httpd=server.ThreadingHTTPServer((server.HOST,server.PORT),server.Handler)
    except OSError as exc:
        try:
            status=endpoint(server.PORT,"/api/status",8)
        except Exception:
            raise RuntimeError("8787 端口被占用，请关闭原服务后重试。") from exc
        if status.get("app")!="RoleLens" or status.get("model")!=MODEL:
            raise RuntimeError("8787 端口已运行不同的服务，未向它提交任何内容。")
        yield
        return
    thread=threading.Thread(target=httpd.serve_forever,daemon=True)
    thread.start()
    try:
        yield
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(4)


def verify():
    print("正在用虚构样例测试出题、两轮追问与改写…",flush=True)
    start=time.monotonic()
    result=subprocess.run([sys.executable,"-X","utf8",str(ROOT/"test_live.py")],
                          cwd=ROOT,timeout=420,check=False,capture_output=True,encoding="utf8")
    if result.returncode:
        (CACHE/"live-error.txt").write_text(result.stdout+"\n"+result.stderr,encoding="utf8")
        raise RuntimeError("真实模型自检未通过，请查看 .runtime/live-error.txt。")
    outputs=[json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    running=endpoint(11434,"/api/ps")["models"]
    item=next((m for m in running if m.get("name")==MODEL or m.get("model")==MODEL),None)
    if len(outputs)!=3 or not item or any(r.get("model")!=MODEL for r in outputs):
        raise RuntimeError("未核实目标模型已在本机加载。")
    first = outputs[1]
    second = first.get("next_turn", {})
    if (second.get("model") != MODEL or not first.get("focus") or not second.get("focus")
            or second["focus"] == first["focus"] or "原句核对" not in second.get("trace", [])):
        raise RuntimeError("未核实第二轮追问的模型、原句和方向。")
    vram=item.get("size_vram")
    device="未知" if vram is None else (f"占用显存 {vram/MIB:.0f} MiB" if vram else "CPU")
    record={"time":time.strftime("%Y-%m-%d %H:%M:%S"),"ollama":version(),"model":MODEL,
            "seconds":round(time.monotonic()-start,2),"device":device,"results":outputs}
    (CACHE/"last-success.json").write_text(json.dumps(record,ensure_ascii=False,indent=2),encoding="utf8")
    print("出题、两轮追问与改写均通过",MODEL,device,record["seconds"],"秒",flush=True)
    return record


def main():
    parser=argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--diagnose", action="store_true")
    modes.add_argument("--test-only", action="store_true", help="Check an existing model and exit")
    modes.add_argument("--setup-test", action="store_true", help="Install if needed, verify and exit")
    parser.add_argument("--no-browser",action="store_true")
    args=parser.parse_args()
    if args.diagnose:
        print(json.dumps(agents.status(),ensure_ascii=False))
        return
    if agents.MODEL!=MODEL:
        raise RuntimeError("请先移除自定义的 ROLELENS_MODEL 环境变量。")
    CACHE.mkdir(exist_ok=True)
    with contextlib.ExitStack() as stack:
        if not args.test_only:
            stack.enter_context(inference())
            pull_model()
        elif not agents.ready():
            raise RuntimeError("未检测到正在运行的目标模型服务。")
        stack.enter_context(webserver())
        verify()
        if args.test_only or args.setup_test:
            return
        print("打开", SITE, "。请保留本窗口，退出请按 Ctrl+C。",flush=True)
        if not args.no_browser:
            webbrowser.open(SITE)
        while True:
            time.sleep(1)


if __name__=="__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n服务已停止。")
    except Exception as exc:
        print("\n未完成本机 AI 启动。",exc,flush=True)
        sys.exit(1)
