"""Create a portable HTML with the same front end as the Python app."""
import sys
from pathlib import Path
from argparse import ArgumentParser

base=Path(__file__).resolve().parent
def build():
    text=(base/"index.html").read_text(encoding="utf8")
    text=text.replace('<link rel="stylesheet" href="style.css">','<style>'+(base/'style.css').read_text(encoding='utf8')+'</style>')
    for f in ('notetrace.js','hybrid.js','engine.js','app.js'):
        text=text.replace(f'<script src="{f}"></script>','<script>'+(base/f).read_text(encoding='utf8')+'</script>')
    return text.replace("const local=location.origin==='http://127.0.0.1:8787';","const local=false;")

if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument("path",nargs="?",default="RoleLens.html")
    path=Path(parser.parse_args().path)
    if path.resolve() == (base/'index.html').resolve():
        sys.exit("Choose a different name from index.html")
    path.write_text(build(),encoding="utf8")
