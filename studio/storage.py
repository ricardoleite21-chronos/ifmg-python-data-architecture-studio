"""Exportação explícita para pastas novas e histórico local sem dados brutos."""
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
import csv, json, sqlite3, hashlib, shutil, tempfile
from .domain import atomic_json, StudioError

def export_result(result,destination,impact=None):
    dest=Path(destination)
    if dest.exists(): raise StudioError("A pasta de exportação precisa ser nova.")
    dest.parent.mkdir(parents=True,exist_ok=True)
    tmp=Path(tempfile.mkdtemp(prefix=".studio-",dir=dest.parent))
    try:
        atomic_json(tmp/"resumo.json",result.summary)
        atomic_json(tmp/"aprovados.json",result.accepted)
        atomic_json(tmp/"quarentena.json",result.quarantined)
        atomic_json(tmp/"impacto.json",impact or {})
        with (tmp/"ocorrencias.csv").open("w",newline="",encoding="utf-8") as f:
            w=csv.DictWriter(f,fieldnames=["row","field","code","severity","message"])
            w.writeheader()
            w.writerows({k:safe_cell(v) for k,v in asdict(x).items()} for x in result.issues)
        cols=sorted({k for row in result.accepted for k in row})
        with (tmp/"aprovados.csv").open("w",newline="",encoding="utf-8") as f:
            if cols:
                w=csv.writer(f)
                w.writerow([safe_cell(k) for k in cols])
                for row in result.accepted:
                    w.writerow([safe_cell(row.get(k)) for k in cols])
        tmp.rename(dest)
    finally:
        if tmp.exists(): shutil.rmtree(tmp)
    return dest

def safe_cell(value):
    # Neutraliza fórmulas em CSV aberto em planilhas; JSON preserva dados literais.
    if isinstance(value,(list,dict)):
        value=json.dumps(value,ensure_ascii=False)
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")): return "'"+value
    return value

class History:
    def __init__(self,path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with sqlite3.connect(self.path) as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS runs(
                id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, node TEXT NOT NULL,
                filename TEXT NOT NULL, sha256 TEXT NOT NULL, summary TEXT NOT NULL)""")

    def record(self,node,path,result):
        data=Path(path).read_bytes()
        with sqlite3.connect(self.path) as conn:
            cur=conn.execute("INSERT INTO runs(timestamp,node,filename,sha256,summary) VALUES(?,?,?,?,?)",
                (datetime.now(timezone.utc).isoformat(),node,Path(path).name,hashlib.sha256(data).hexdigest(),
                 json.dumps(result.summary,ensure_ascii=False)))
            return cur.lastrowid

    def list(self,limit=100):
        with sqlite3.connect(self.path) as conn:
            conn.row_factory=sqlite3.Row
            return [dict(r)|{"summary":json.loads(r["summary"])} for r in conn.execute(
                "SELECT * FROM runs ORDER BY id DESC LIMIT ?",(limit,))]
