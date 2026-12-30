from pathlib import Path
import hashlib,json,csv,sqlite3,subprocess,sys
import pytest
from studio.demo import generate,validate_demo
from studio.domain import StudioError,impact_summary
from studio.quality import Contract,Field,Validator,read_records
from studio.storage import export_result,History,safe_cell
from studio.cli import main

def test_export_and_history(tmp_path):
    project=generate(tmp_path/"demo");p=tmp_path/"demo/data/matriculas.csv"
    original=p.read_bytes()
    _,result=validate_demo(tmp_path/"demo")
    dest=export_result(result,tmp_path/"out",impact_summary(project,"b_matriculas"))
    assert set(x.name for x in dest.iterdir())=={"resumo.json","aprovados.json","quarentena.json","impacto.json","ocorrencias.csv","aprovados.csv"}
    assert len(json.loads((dest/"aprovados.json").read_text()))==109
    assert len(json.loads((dest/"quarentena.json").read_text()))==11
    assert json.loads((dest/"impacto.json").read_text())["total"]==5
    with (dest/"ocorrencias.csv").open(encoding="utf8") as f:assert len(list(csv.DictReader(f)))==11
    h=History(tmp_path/"audit.sqlite");h.record("b_matriculas",p,result);h.record("b_matriculas",p,result)
    assert h.list()[0]["id"]==2 and h.list(1)[0]["sha256"]==hashlib.sha256(original).hexdigest()
    assert p.read_bytes()==original
    with pytest.raises(StudioError):export_result(result,dest)

@pytest.mark.parametrize("value,expected",[("=1+1","'=1+1"),("  @X","'  @X"),("-5","'-5"),("OK","OK"),(5,5),({"x":1},'{"x": 1}')])
def test_safe_cell(value,expected):assert safe_cell(value)==expected

def test_cli_entrypoint(tmp_path):
    demo=tmp_path/"demo"
    assert main(["demo",str(demo)])==0
    args=["validate",str(demo/"projeto.json"),str(demo/"data/matriculas.csv"),str(tmp_path/"out"),"--node","b_matriculas","--references",str(demo/"data/referencias.json"),"--history",str(tmp_path/"hist.sqlite")]
    assert main(args)==2
    assert main(args)==1
    assert main(["impact",str(demo/"projeto.json"),"b_matriculas"])==0
    assert main(["impact",str(demo/"projeto.json"),"bad"])==1

def test_cli_subprocess(tmp_path):
    p=subprocess.run([sys.executable,"-m","studio.cli","demo",str(tmp_path/"fixture")],capture_output=True,text=True)
    assert p.returncode==0 and "12 recursos" in p.stdout

def test_valid_courses(tmp_path):
    p=generate(tmp_path)
    r=Validator(Contract.from_dict(p.contracts["b_cursos"])).validate(*read_records(tmp_path/"data/cursos.csv"))
    assert r.summary["status"]=="APROVADO" and r.summary["taxa_aprovacao"]==100

def test_aprovado_cli(tmp_path):
    p=generate(tmp_path/"demo")
    assert main(["validate",str(tmp_path/"demo/projeto.json"),str(tmp_path/"demo/data/cursos.csv"),str(tmp_path/"out"),"--node","b_cursos"])==0

def test_schema_batch_export_empty(tmp_path):
    r=Validator(Contract("c",[Field("x")])).validate(["z"],[{"z":"bad"}])
    out=export_result(r,tmp_path/"export")
    assert (out/"aprovados.csv").read_text()=="" and json.loads((out/"quarentena.json").read_text())[0]["linha"]==1

def test_gui_module_entrypoint(tmp_path):
    import os
    env=os.environ.copy();env["QT_QPA_PLATFORM"]="offscreen"
    p=subprocess.run([sys.executable,"-m","studio","--demo","--smoke-test","--history",str(tmp_path/"audit.sqlite"),
                      "--demo-root",str(tmp_path/"demo")],capture_output=True,text=True,env=env,timeout=30)
    assert p.returncode==0, p.stderr
    assert "Smoke Qt" in p.stdout and (tmp_path/"audit.sqlite").exists()

def test_csv_formula_safety(tmp_path):
    c=Contract("c",[Field("=COL")])
    r=Validator(c).validate(["=COL"],[{"=COL":"=FORMULA"},{"=COL":""}])
    target=export_result(r,tmp_path/"out")
    with (target/"aprovados.csv").open(encoding="utf8") as f:
        assert list(csv.reader(f))==[["'=COL"],["'=FORMULA"]]
    with (target/"ocorrencias.csv").open(encoding="utf8") as f:
        assert list(csv.DictReader(f))[0]["field"]=="'=COL"
    assert json.loads((target/"aprovados.json").read_text())==[{"=COL":"=FORMULA"}]
