from pathlib import Path
import csv,json
import pytest
from studio.domain import StudioError
from studio.quality import (Contract,Field,Validator,accepts,canonical,read_records,empty,MAX_BYTES)
from studio.demo import generate,validate_demo

@pytest.fixture
def demo(tmp_path):
    generate(tmp_path);return tmp_path

@pytest.mark.parametrize("kind,value,valid",[
 ("integer","01",True),("integer",1,True),("integer",True,False),("integer",1.0,False),("integer","1.2",False),
 ("number","1.2",True),("number",1.2,True),("number","NaN",False),("number",float("inf"),False),("number",True,False),
 ("number","x",False),("number",{},False),("boolean",True,True),("boolean","FALSE",True),("boolean","0",False),
 ("date","2024-02-29",True),("date","2025-02-29",False),("date","20260101",False),("date",42,False),
 ("string","x",True),("string",1,False),("notype","x",False)])
def test_types(kind,value,valid):
    assert accepts(kind,value)==valid

@pytest.mark.parametrize("value,expected",[(None,True),("",True),(" ",True),(0,False),(False,False),([],False)])
def test_empty(value,expected): assert empty(value)==expected

@pytest.mark.parametrize("kwargs",[
 {"name":""},{"type":"complex"},{"required":"true"},{"unique":1},{"pattern":"["},{"type":"integer","pattern":"x"},
 {"minimum":0},{"type":"number","minimum":5,"maximum":1},{"type":"number","minimum":float("inf")},
 {"allowed":[]},{"allowed":[1]},{"reference":""}])
def test_invalid_field(kwargs):
    with pytest.raises(StudioError):Field(**({"name":"x"}|kwargs))

@pytest.mark.parametrize("kwargs",[{"name":""},{"fields":[]},{"fields":[Field("x"),Field("x")]},{"extra_columns":"unknown"}])
def test_invalid_contract(kwargs):
    with pytest.raises(StudioError): Contract(**({"name":"c","fields":[Field("x")]}|kwargs))

def test_contract_roundtrip():
    c=Contract("c",[Field("id",unique=True),Field("value","number",minimum=0,maximum=100)])
    assert Contract.from_dict(c.to_dict()).to_dict()==c.to_dict()

@pytest.mark.parametrize("ext",["csv","json","txt"])
def test_demo_formats_and_expectations(demo,ext):
    project,result=validate_demo(demo)
    refs=json.loads((demo/"data/referencias.json").read_text())
    cols,rows=read_records(demo/"data"/f"matriculas.{ext}")
    same=Validator(Contract.from_dict(project.contracts["b_matriculas"]),refs).validate(cols,rows)
    assert same.summary==result.summary
    assert same.summary["total"]==120
    assert same.summary["aprovados"]==109 and same.summary["quarentena"]==11
    assert same.summary["taxa_aprovacao"]==90.83
    assert {r["linha"] for r in same.quarantined}=={1,5,9,16,22,31,41,52,60,71,100}
    assert same.summary["por_regra"]=={"ALLOWED":1,"DUPLICATE":2,"PATTERN":1,"RANGE":1,"REFERENCE":2,"REQUIRED":1,"TYPE":3}

def test_schema_drift(demo):
    p,result=validate_demo(demo)
    c=Contract.from_dict(p.contracts["b_matriculas"])
    r=Validator(c,json.loads((demo/"data/referencias.json").read_text())).validate(*read_records(demo/"data/matriculas_drift.json"))
    assert len(r.quarantined)==120 and len(r.accepted)==0
    assert "SCHEMA_EXTRA" in r.summary["por_regra"]

@pytest.mark.parametrize("policy,status,accepted",[("reject","BLOQUEADO",0),("warn","APROVADO_COM_AVISOS",1),("allow","APROVADO",1)])
def test_extra_policy(policy,status,accepted):
    c=Contract("c",[Field("x")],policy)
    r=Validator(c).validate(["x","new"],[{"x":"ok","new":"c"}])
    assert r.summary["status"]==status and len(r.accepted)==accepted

def test_missing_column():
    c=Contract("c",[Field("x")])
    r=Validator(c).validate(["y"],[{"y":"ok"}])
    assert r.summary["por_regra"]=={"REQUIRED":1,"SCHEMA_EXTRA":1,"SCHEMA_MISSING":1}
    assert len(r.quarantined)==1

def test_optional_required_false():
    c=Contract("c",[Field("x",required=False)])
    r=Validator(c).validate([], [{}])
    assert r.summary["status"]=="APROVADO"

def test_empty_batch():
    r=Validator(Contract("c",[Field("x")])).validate(["x"],[])
    assert r.summary["status"]=="BLOQUEADO" and r.summary["taxa_aprovacao"] is None

def test_missing_reference():
    c=Contract("c",[Field("x",reference="r")])
    r=Validator(c).validate(["x"],[{"x":"a"}])
    assert r.summary["por_regra"]=={"REFERENCE_MISSING":1}
    assert r.quarantined[0]["motivos"]==["BLOQUEIO_LOTE"]

@pytest.mark.parametrize("value",[[],[""],[3],"x"])
def test_invalid_reference(value):
    c=Contract("c",[Field("x",reference="r")])
    r=Validator(c,{"r":value}).validate(["x"],[{"x":"a"}])
    assert r.summary["por_regra"]=={"REFERENCE_INVALID":1}

def test_numeric_reference_and_duplicate():
    c=Contract("c",[Field("x","integer",unique=True,reference="r")])
    r=Validator(c,{"r":[1,2]}).validate(["x"],[{"x":"01"},{"x":1},{"x":2}])
    assert len(r.accepted)==1 and len(r.quarantined)==2
    assert r.summary["por_regra"]=={"DUPLICATE":2}

@pytest.mark.parametrize("name,data",[
 ("a.csv",""),("a.csv","x,x\n1,2"),("a.csv","x,y\n1"),("a.csv","x\n1,2"),("a.csv",'x\n"ab'),
 ("a.json","{}"),("a.json","[1]"),("a.json","[{}"),("a.json",'[{"a":1,"a":2}]'),
 ("a.json",'[{"a":NaN}]'),("a.xlsx","x"),("a.txt","|\n1|2")])
def test_bad_files(tmp_path,name,data):
    path=tmp_path/name;path.write_text(data)
    with pytest.raises(StudioError):read_records(path)

def test_bad_encoding(tmp_path):
    path=tmp_path/"a.csv";path.write_bytes(b"c\n\xff")
    with pytest.raises(StudioError):read_records(path)

def test_missing_file(tmp_path):
    with pytest.raises(StudioError):read_records(tmp_path/"no.csv")

def test_size_limit(tmp_path):
    path=tmp_path/"big.csv"
    with path.open("wb") as f:f.truncate(MAX_BYTES+1)
    with pytest.raises(StudioError):read_records(path)

def test_json_overflow(tmp_path):
    path=tmp_path/"overflow.json";path.write_text('[{"x":1e999}]')
    with pytest.raises(StudioError):read_records(path)
