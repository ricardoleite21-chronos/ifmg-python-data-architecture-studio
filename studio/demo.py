"""Cenário fictício reproduzível de uma instituição educacional."""
from pathlib import Path
import csv, json
from .domain import Project, Node, atomic_json
from .quality import Contract, Validator, read_records
from .storage import History, export_result

def build_project():
    p=Project("Entrega de indicadores acadêmicos")
    for n in [
        Node("b_matriculas","Matrículas","Bronze","Alta",40,100),
        Node("b_cursos","Cursos","Bronze","Média",40,220),
        Node("b_unidades","Unidades","Bronze","Média",40,340),
        Node("s_matriculas","Matrículas tratadas","Silver","Alta",285,100),
        Node("s_cursos","Cursos validados","Silver","Média",285,220),
        Node("s_unidades","Unidades validadas","Silver","Média",285,340),
        Node("g_captacao","Indicador de captação","Gold","Crítica",530,100),
        Node("g_permanencia","Indicador de permanência","Gold","Alta",530,220),
        Node("g_oferta","Oferta acadêmica","Gold","Alta",530,340),
        Node("d_executivo","Painel executivo","Consumo","Crítica",775,100),
        Node("d_coordenacao","Painel de coordenação","Consumo","Alta",775,220),
        Node("d_oferta","Painel de oferta","Consumo","Média",775,340),
    ]: p.add_node(n)
    for a,b in [
        ("b_matriculas","s_matriculas"),("b_cursos","s_cursos"),("b_unidades","s_unidades"),
        ("s_matriculas","g_captacao"),("s_matriculas","g_permanencia"),
        ("s_cursos","g_captacao"),("s_cursos","g_oferta"),
        ("s_unidades","g_permanencia"),("s_unidades","g_oferta"),
        ("g_captacao","d_executivo"),("g_captacao","d_coordenacao"),
        ("g_permanencia","d_executivo"),("g_permanencia","d_coordenacao"),
        ("g_oferta","d_oferta"),
    ]: p.add_edge(a,b)
    p.set_contract("b_matriculas",{
      "name":"contrato_matriculas_v1","extra_columns":"reject","fields":[
        {"name":"matricula_id","type":"string","unique":True,"pattern":"M[0-9]{4}"},
        {"name":"curso_id","type":"string","reference":"cursos"},
        {"name":"unidade_id","type":"string","reference":"unidades"},
        {"name":"data_matricula","type":"date"},
        {"name":"status","type":"string","allowed":["ATIVA","CANCELADA","CONCLUIDA"]},
        {"name":"valor","type":"number","minimum":0,"maximum":20000},
        {"name":"bolsa","type":"boolean"}]})
    p.set_contract("b_cursos",{"name":"contrato_cursos_v1","fields":[
        {"name":"curso_id","type":"string","unique":True,"pattern":"C[0-9]{3}"},
        {"name":"nome","type":"string"},{"name":"carga_horaria","type":"integer","minimum":1}]})
    p.set_contract("b_unidades",{"name":"contrato_unidades_v1","fields":[
        {"name":"unidade_id","type":"string","unique":True,"pattern":"U[0-9]{3}"},
        {"name":"nome","type":"string"},{"name":"uf","type":"string","pattern":"[A-Z]{2}"}]})
    return p

def generate(root):
    root=Path(root)
    data=root/"data"
    data.mkdir(parents=True,exist_ok=True)
    p=build_project(); p.save(root/"projeto.json")
    rows=[{"matricula_id":f"M{i:04d}","curso_id":f"C{1+i%3:03d}","unidade_id":f"U{1+i%2:03d}",
           "data_matricula":"2026-12-01","status":"ATIVA","valor":str(500+i*10),"bolsa":"true" if i%3==0 else "false"}
          for i in range(1,121)]
    rows[4]["curso_id"]="C999"
    rows[8]["unidade_id"]="U999"
    rows[15]["data_matricula"]="2026-02-30"
    rows[21]["valor"]="-10"
    rows[30]["status"]="INDEFINIDO"
    rows[40]["matricula_id"]="M0001"
    rows[51]["bolsa"]="talvez"
    rows[59]["curso_id"]=""
    rows[70]["valor"]="indefinido"
    rows[99]["matricula_id"]="ERRADO"
    def write_csv(path,items,delimiter=","):
        with path.open("w",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(items[0]),delimiter=delimiter)
            w.writeheader();w.writerows(items)
    write_csv(data/"matriculas.csv",rows)
    atomic_json(data/"matriculas.json",rows)
    write_csv(data/"matriculas.txt",rows,"|")
    atomic_json(data/"matriculas_drift.json",[dict(r)|{"origem_nova":"teste"} for r in rows])
    write_csv(data/"cursos.csv",[
      {"curso_id":"C001","nome":"Dados","carga_horaria":1200},
      {"curso_id":"C002","nome":"Informática","carga_horaria":1000},
      {"curso_id":"C003","nome":"Administração","carga_horaria":800}])
    write_csv(data/"unidades.csv",[
      {"unidade_id":"U001","nome":"Unidade A","uf":"SP"},
      {"unidade_id":"U002","nome":"Unidade B","uf":"MG"}])
    atomic_json(data/"referencias.json",{"cursos":["C001","C002","C003"],"unidades":["U001","U002"]})
    return p

def validate_demo(root):
    root=Path(root)
    project=Project.load(root/"projeto.json")
    references=json.loads((root/"data"/"referencias.json").read_text(encoding="utf-8"))
    return project,Validator(Contract.from_dict(project.contracts["b_matriculas"]),references).validate(
           *read_records(root/"data"/"matriculas.csv"))
