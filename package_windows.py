"""Build the Windows distribution from an explicit, reproducible list of files."""
from pathlib import Path
import hashlib
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
FILES = (
    'vector_store.py', 'semantic.py', 'semantic_eval.py', 'test_semantic.py', 'semantic-requirements.txt', 'SEMANTIC.md',
    "RoleLens-AI.cmd", "本机运行说明.md", "local_ai.py", "start.cmd",
    "server.py", "agents.py", "README.md", "requirements.txt", "LICENSE",
    "notetrace.js", "hybrid.js", "evaluate.js", "RETRIEVAL.md", "app.js", "style.css", "engine.js", "index.html", "WALKTHROUGH.md",
    "test_agents.py", "test_engine.js", "test_local_ai.py", "test_live.py",
    "build.py", "test_browser.py", ".gitignore", "package_windows.py",
)


def build(destination):
    with ZipFile(destination, "w") as archive:
        for name in FILES:
            data = (ROOT / name).read_text(encoding="utf-8-sig")
            if name.endswith(".cmd"):
                data = data.replace("\n", "\r\n")
            entry = ZipInfo("RoleLens-Windows/" + name)
            entry.create_system = 0
            entry.external_attr = 0x20
            archive.writestr(entry, data.encode("utf-8"), compress_type=ZIP_DEFLATED)
    with ZipFile(destination) as archive:
        if archive.testzip() or len(archive.namelist()) != len(FILES):
            raise RuntimeError("Windows distribution failed verification")
    return hashlib.sha256(destination.read_bytes()).hexdigest()


if __name__ == "__main__":
    output = ROOT / "RoleLens-Windows.zip"
    print(output.name, build(output))
