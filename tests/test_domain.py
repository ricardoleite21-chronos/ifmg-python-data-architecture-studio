from pathlib import Path
import json
import pytest
from studio.domain import Project,Node,StudioError,impact_summary
from studio.demo import build_project

@pytest.mark.parametrize("kwargs",[
 {"id":"A"},{"id":"bad-id"},{"id":"a"*65},{"label":""},{"stage":"Stage"},
 {"criticality":"Urgent"},{"x":float("inf")},{"y":"1"}])
def test_bad_node(kwargs):
    with pytest.raises(StudioError): Node(**({"id":"a","label":"A","stage":"Bronze"}|kwargs))

def test_demo_topology():
    p=build_project()
    assert len(p.nodes)==12 and len(p.edges)==14 and len(p.contracts)==3

def test_impact_dedup_and_path():
    s=impact_summary(build_project(),"b_matriculas")
    assert s["total"]==5 and s["criticos"]==2 and s["gold"]==2 and s["consumo"]==2
    assert len({i["id"] for i in s["detalhes"]})==5
    e=next(d for d in s["detalhes"] if d["id"]=="d_executivo")
    assert e["distance"]==3 and e["path"][0]=="b_matriculas"

def test_empty_impact():
    assert impact_summary(build_project(),"d_oferta")["total"]==0

def test_unknown_node():
    with pytest.raises(StudioError): build_project().impact("missing")

def test_duplicate_node():
    p=build_project()
    with pytest.raises(StudioError):p.add_node(p.nodes[0])

def test_edges():
    p=Project()
    for x in "abc":p.add_node(Node(x,x,"Bronze"))
    p.add_edge("a","b");p.add_edge("b","c")
    for pair in [("a","a"),("c","a"),("a","b"),("a","z")]:
        with pytest.raises(StudioError):p.add_edge(*pair)
    p.remove_edge("b","c")
    assert [i.id for i in p.impact("a")]==["b"]
    with pytest.raises(StudioError):p.remove_edge("b","c")

def test_backwards_stage():
    p=build_project()
    with pytest.raises(StudioError):p.add_edge("g_oferta","b_matriculas")

def test_remove_node_cascade():
    p=build_project();p.remove_node("b_matriculas")
    assert len(p.edges)==13 and "b_matriculas" not in p.contracts
    assert "b_matriculas" not in {e.source for e in p.edges}

def test_save_load(tmp_path):
    p=build_project();p.node("b_cursos").x=133.5
    path=tmp_path/"project.json";p.save(path);r=Project.load(path)
    assert r.as_dict()==p.as_dict()

@pytest.mark.parametrize("obj",[{},{"version":2},{"version":1},{"version":1,"name":"","nodes":[],"edges":[]},
 {"version":1,"name":"x","nodes":[{"id":"foo"}],"edges":[]}])
def test_bad_project(obj):
    with pytest.raises(StudioError):Project.from_dict(obj)

def test_corrupt_project(tmp_path):
    path=tmp_path/"bad.json";path.write_text("!!!")
    with pytest.raises(StudioError):Project.load(path)

def test_invalid_contract():
    p=build_project()
    with pytest.raises(StudioError):p.set_contract("b_matriculas",{"name":"bad","fields":[]})

def test_atomic_json_serialize_error(tmp_path):
    from studio.domain import atomic_json
    p=tmp_path/"object.json";atomic_json(p,{"ok":True})
    with pytest.raises(ValueError):atomic_json(p,{"invalid":float("nan")})
    assert json.loads(p.read_text())=={"ok":True}
    assert list(tmp_path.iterdir())==[p]
