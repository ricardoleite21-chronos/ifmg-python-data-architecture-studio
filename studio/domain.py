"""Modelo de domínio do laboratório: grafo dirigido acíclico e impacto."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from collections import deque
from pathlib import Path
import json
import re
import math
import tempfile
import os

STAGES = ("Bronze", "Silver", "Gold", "Consumo")
CRITICALITIES = ("Baixa", "Média", "Alta", "Crítica")
ID = re.compile(r"^[a-z][a-z0-9_]{0,63}$")

class StudioError(ValueError):
    """Entrada inválida ou operação que viola uma regra do domínio."""

def atomic_json(path: Path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
            temp = Path(f.name)
            json.dump(obj, f, indent=2, ensure_ascii=False, allow_nan=False)
            f.write("\n")
        os.replace(temp, path)
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)

@dataclass
class Node:
    id: str
    label: str
    stage: str
    criticality: str = "Média"
    x: float = 0
    y: float = 0

    def __post_init__(self):
        if not isinstance(self.id, str) or not ID.fullmatch(self.id):
            raise StudioError("ID deve iniciar com letra minúscula e conter até 64 letras, dígitos ou _.")
        if not isinstance(self.label, str) or not self.label.strip() or len(self.label)>120:
            raise StudioError("Informe um nome de até 120 caracteres.")
        if self.stage not in STAGES or self.criticality not in CRITICALITIES:
            raise StudioError("Camada ou criticidade inválida.")
        if not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) for v in (self.x,self.y)):
            raise StudioError("Posição inválida.")

@dataclass(frozen=True)
class Edge:
    source: str
    target: str

@dataclass(frozen=True)
class Impact:
    id: str
    label: str
    stage: str
    criticality: str
    distance: int
    path: tuple[str, ...]

class Project:
    def __init__(self, name="Novo projeto"):
        if not isinstance(name,str) or not name.strip():
            raise StudioError("Nome do projeto obrigatório.")
        self.name = name
        self._nodes: dict[str,Node] = {}
        self._edges: set[Edge] = set()
        self.contracts: dict[str,dict] = {}

    @property
    def nodes(self):
        return tuple(self._nodes.values())

    @property
    def edges(self):
        return tuple(sorted(self._edges,key=lambda e:(e.source,e.target)))

    def node(self, key):
        try:
            return self._nodes[key]
        except KeyError as e:
            raise StudioError(f"Nó não encontrado: {key}") from e

    def add_node(self, node):
        if not isinstance(node,Node):
            raise StudioError("Nó inválido.")
        if node.id in self._nodes:
            raise StudioError(f"ID já existe: {node.id}")
        self._nodes[node.id] = node

    def remove_node(self, key):
        self.node(key)
        del self._nodes[key]
        self._edges = {e for e in self._edges if key not in (e.source,e.target)}
        self.contracts.pop(key,None)

    def successors(self,key):
        self.node(key)
        return sorted(e.target for e in self._edges if e.source == key)

    def impact(self, key):
        self.node(key)
        paths = {key:(key,)}
        queue = deque([key])
        while queue:
            parent = queue.popleft()
            for child in self.successors(parent):
                if child not in paths:
                    paths[child] = paths[parent] + (child,)
                    queue.append(child)
        return [Impact(k,self.node(k).label,self.node(k).stage,self.node(k).criticality,len(p)-1,p)
                for k,p in sorted(paths.items(),key=lambda item:(len(item[1]),item[0])) if k != key]

    def add_edge(self, source,target):
        self.node(source); self.node(target)
        e = Edge(source,target)
        if source==target or source in {r.id for r in self.impact(target)}:
            raise StudioError("Dependência circular não permitida.")
        if e in self._edges:
            raise StudioError("Dependência já cadastrada.")
        if STAGES.index(self.node(source).stage)>STAGES.index(self.node(target).stage):
            raise StudioError("Fluxo inverso entre camadas não permitido.")
        self._edges.add(e)

    def remove_edge(self,source,target):
        e=Edge(source,target)
        if e not in self._edges:
            raise StudioError("Dependência não encontrada.")
        self._edges.remove(e)

    def set_contract(self,key,contract):
        self.node(key)
        from .quality import Contract
        checked=Contract.from_dict(contract)
        self.contracts[key]=checked.to_dict()

    def as_dict(self):
        return {"version":1,"name":self.name,"nodes":[asdict(n) for n in self.nodes],
                "edges":[asdict(e) for e in self.edges],"contracts":self.contracts}

    def save(self,path):
        atomic_json(Path(path),self.as_dict())

    @classmethod
    def from_dict(cls,data):
        if not isinstance(data,dict) or data.get("version")!=1:
            raise StudioError("Formato de projeto incompatível (versão 1 esperada).")
        try:
            p=cls(data["name"])
            for n in data["nodes"]:
                p.add_node(Node(**n))
            for e in data["edges"]:
                p.add_edge(**e)
            for key,c in data.get("contracts",{}).items():
                p.set_contract(key,c)
            return p
        except (KeyError,TypeError,AttributeError) as e:
            raise StudioError("Estrutura de projeto inválida.") from e

    @classmethod
    def load(cls,path):
        try:
            return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))
        except (OSError,ValueError) as e:
            if isinstance(e,StudioError): raise
            raise StudioError(f"Não foi possível abrir projeto: {e}") from e

def impact_summary(project,key):
    impacts=project.impact(key)
    return {"origem":key,"total":len(impacts),
            "criticos":sum(i.criticality=="Crítica" for i in impacts),
            "gold":sum(i.stage=="Gold" for i in impacts),
            "consumo":sum(i.stage=="Consumo" for i in impacts),
            "detalhes":[asdict(i) for i in impacts]}
