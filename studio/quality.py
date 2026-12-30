"""Contratos configuráveis, leitores polimórficos e motor de qualidade."""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field, asdict
from pathlib import Path
from datetime import date
from decimal import Decimal, InvalidOperation
import csv, json, re, math
from collections import Counter
from .domain import StudioError

MAX_BYTES=10*1024*1024
MAX_ROWS=100_000
KINDS=("string","integer","number","date","boolean")

@dataclass(frozen=True)
class Field:
    name: str
    type: str = "string"
    required: bool = True
    unique: bool = False
    pattern: str | None = None
    minimum: float | None = None
    maximum: float | None = None
    allowed: list | None = None
    reference: str | None = None

    def __post_init__(self):
        if not isinstance(self.name,str) or not self.name.strip() or self.type not in KINDS:
            raise StudioError("Nome ou tipo do campo inválido.")
        if type(self.required) is not bool or type(self.unique) is not bool:
            raise StudioError("required e unique devem ser booleanos.")
        if self.pattern is not None:
            if self.type!="string" or not isinstance(self.pattern,str):
                raise StudioError("Expressão regular somente em campos de texto.")
            try: re.compile(self.pattern)
            except re.error as e: raise StudioError("Expressão regular inválida.") from e
        for value in (self.minimum,self.maximum):
            if value is not None and (self.type not in ("integer","number") or type(value) not in (int,float) or not math.isfinite(value)):
                raise StudioError("Limites devem ser números finitos em campos numéricos.")
        if self.minimum is not None and self.maximum is not None and self.minimum>self.maximum:
            raise StudioError("Limite mínimo superior ao máximo.")
        if self.allowed is not None:
            if not isinstance(self.allowed,list) or not self.allowed or any(v is None or not accepts(self.type,v) for v in self.allowed):
                raise StudioError("Valores permitidos incompatíveis com o tipo.")
        if self.reference is not None and (not isinstance(self.reference,str) or not self.reference.strip()):
            raise StudioError("Referência deve ser um nome não vazio.")

@dataclass
class Contract:
    name: str
    fields: list[Field]
    extra_columns: str = "reject"

    def __post_init__(self):
        if not isinstance(self.name,str) or not self.name.strip():
            raise StudioError("Nome do contrato obrigatório.")
        if not self.fields or len({f.name for f in self.fields})!=len(self.fields):
            raise StudioError("Contrato deve possuir campos com nomes únicos.")
        if self.extra_columns not in ("reject","warn","allow"):
            raise StudioError("Política de colunas extras inválida.")

    @classmethod
    def from_dict(cls,obj):
        try:
            return cls(name=obj["name"],fields=[Field(**f) for f in obj["fields"]],
                       extra_columns=obj.get("extra_columns","reject"))
        except (TypeError,KeyError,AttributeError) as e:
            raise StudioError("Estrutura de contrato inválida.") from e

    def to_dict(self):
        return {"name":self.name,"fields":[{k:v for k,v in asdict(f).items() if v is not None} for f in self.fields],
                "extra_columns":self.extra_columns}

class Reader(ABC):
    @abstractmethod
    def read(self,path:Path)->tuple[list[str],list[dict]]:
        raise NotImplementedError

class DelimitedReader(Reader):
    delimiter=","
    def read(self,path):
        with path.open(encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f,delimiter=self.delimiter,strict=True)
            cols=reader.fieldnames or []
            if not cols or len(set(cols))!=len(cols) or any(not c.strip() for c in cols):
                raise StudioError("Cabeçalho ausente, duplicado ou vazio.")
            rows=[]
            for row in reader:
                if len(rows)>=MAX_ROWS: raise StudioError("Limite de registros excedido.")
                if None in row or any(v is None for v in row.values()):
                    raise StudioError(f"Linha {reader.line_num} possui quantidade incorreta de colunas.")
                rows.append(row)
            return cols,rows

class CsvReader(DelimitedReader): pass
class TxtReader(DelimitedReader):
    delimiter="|"

def unique_object(pairs):
    result={}
    for k,v in pairs:
        if k in result: raise StudioError(f"Chave JSON duplicada: {k}")
        result[k]=v
    return result

class JsonReader(Reader):
    def read(self,path):
        def reject_constant(x): raise StudioError(f"Valor JSON não finito: {x}")
        def finite_float(x):
            v=float(x)
            if not math.isfinite(v): reject_constant(x)
            return v
        rows=json.loads(path.read_text(encoding="utf-8-sig"),object_pairs_hook=unique_object,
                        parse_constant=reject_constant,parse_float=finite_float)
        if not isinstance(rows,list) or not all(isinstance(r,dict) for r in rows):
            raise StudioError("JSON deve conter uma lista de objetos.")
        if len(rows)>MAX_ROWS: raise StudioError("Limite de registros excedido.")
        return sorted({k for row in rows for k in row}),rows

def read_records(path):
    path=Path(path)
    readers={".csv":CsvReader(),".txt":TxtReader(),".json":JsonReader()}
    if path.suffix.lower() not in readers: raise StudioError("Formato não suportado: use CSV, TXT ou JSON.")
    try:
        if path.stat().st_size>MAX_BYTES: raise StudioError("Arquivo excede 10 MiB.")
        return readers[path.suffix.lower()].read(path)
    except (OSError,UnicodeError,csv.Error,json.JSONDecodeError,RecursionError) as e:
        raise StudioError(f"Falha na leitura: {e}") from e

def empty(v):
    return v is None or (isinstance(v,str) and not v.strip())

def accepts(kind,v):
    if kind=="string": return isinstance(v,str)
    if kind=="boolean": return type(v) is bool or (isinstance(v,str) and v.lower() in ("true","false"))
    if kind=="integer": return type(v) is int or (isinstance(v,str) and bool(re.fullmatch(r"[+-]?\d+",v)))
    if kind=="number":
        if isinstance(v,bool) or not isinstance(v,(int,float,str)): return False
        try: return Decimal(str(v)).is_finite()
        except InvalidOperation: return False
    if kind=="date":
        try: return isinstance(v,str) and date.fromisoformat(v).isoformat()==v
        except ValueError: return False
    return False

def canonical(kind,v):
    if kind in ("integer","number"): return Decimal(str(v))
    if kind=="boolean": return v if isinstance(v,bool) else v.lower()=="true"
    return v

@dataclass(frozen=True)
class Issue:
    row: int | None
    field: str
    code: str
    severity: str
    message: str

@dataclass
class ValidationResult:
    contract: str
    total: int
    accepted: list[dict] = field(default_factory=list)
    quarantined: list[dict] = field(default_factory=list)
    issues: list[Issue] = field(default_factory=list)

    @property
    def summary(self):
        return {"contrato":self.contract,"total":self.total,"aprovados":len(self.accepted),
                "quarentena":len(self.quarantined),"taxa_aprovacao":round(100*len(self.accepted)/self.total,2) if self.total else None,
                "erros":sum(i.severity=="erro" for i in self.issues),"avisos":sum(i.severity=="aviso" for i in self.issues),
                "status":"BLOQUEADO" if any(i.severity=="erro" for i in self.issues) else "APROVADO_COM_AVISOS" if self.issues else "APROVADO",
                "por_regra":dict(sorted(Counter(i.code for i in self.issues).items()))}

class Validator:
    """Mantém o arquivo de origem intacto e classifica cada registro uma vez."""
    def __init__(self,contract, references=None):
        self.contract=contract
        self.references=references or {}

    def validate(self,columns,rows):
        result=ValidationResult(self.contract.name,len(rows))
        expected={f.name for f in self.contract.fields}
        present=set(columns)
        def issue(row,field,code,msg,severity="erro"):
            result.issues.append(Issue(row,field,code,severity,msg))
        for f in self.contract.fields:
            if f.name not in present and f.required:
                issue(None,f.name,"SCHEMA_MISSING","Coluna obrigatória ausente.")
        if self.contract.extra_columns!="allow":
            for name in sorted(present-expected):
                issue(None,name,"SCHEMA_EXTRA","Coluna não prevista no contrato.",
                      "erro" if self.contract.extra_columns=="reject" else "aviso")
        if not rows:
            issue(None,"*","EMPTY_BATCH","Lote vazio.")
        reference_sets={}
        for f in self.contract.fields:
            if f.reference:
                if f.reference not in self.references:
                    issue(None,f.name,"REFERENCE_MISSING","Referência não fornecida.")
                else:
                    values=self.references[f.reference]
                    if not isinstance(values,list) or not values or any(empty(v) or not accepts(f.type,v) for v in values):
                        issue(None,f.name,"REFERENCE_INVALID","Referência vazia ou incompatível.")
                    else:
                        reference_sets[f.name]={canonical(f.type,v) for v in values}
        blocked=any(i.severity=="erro" for i in result.issues)
        counts={}
        for f in self.contract.fields:
            if f.unique:
                counts[f.name]=Counter(canonical(f.type,r[f.name]) for r in rows
                  if f.name in r and not empty(r[f.name]) and accepts(f.type,r[f.name]))
        for n,row in enumerate(rows,1):
            before=len(result.issues)
            for f in self.contract.fields:
                v=row.get(f.name)
                if empty(v):
                    if f.required: issue(n,f.name,"REQUIRED","Valor obrigatório ausente.")
                    continue
                if not accepts(f.type,v):
                    issue(n,f.name,"TYPE","Tipo incompatível.")
                    continue
                val=canonical(f.type,v)
                if f.unique and counts[f.name][val]>1:
                    issue(n,f.name,"DUPLICATE","Valor repetido no lote.")
                if f.pattern is not None and not re.fullmatch(f.pattern,v):
                    issue(n,f.name,"PATTERN","Formato inválido.")
                if (f.minimum is not None and val<Decimal(str(f.minimum))) or (f.maximum is not None and val>Decimal(str(f.maximum))):
                    issue(n,f.name,"RANGE","Valor fora dos limites.")
                if f.allowed is not None and val not in {canonical(f.type,a) for a in f.allowed}:
                    issue(n,f.name,"ALLOWED","Valor não permitido.")
                if f.name in reference_sets and val not in reference_sets[f.name]:
                    issue(n,f.name,"REFERENCE","Chave não localizada na referência.")
            errors=[i.code for i in result.issues[before:] if i.severity=="erro"]
            if blocked or errors:
                result.quarantined.append({"linha":n,"dados":row,"motivos":(["BLOQUEIO_LOTE"] if blocked else [])+errors})
            else:
                result.accepted.append(row.copy())
        return result
