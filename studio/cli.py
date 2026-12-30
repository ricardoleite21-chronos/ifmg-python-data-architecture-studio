"""Interface de linha de comando para reproduzir validações sem interface gráfica."""
from pathlib import Path
from argparse import ArgumentParser
import json
from .domain import Project,StudioError,impact_summary
from .quality import Contract,Validator,read_records
from .demo import generate
from .storage import export_result,History

def main(argv=None):
    parser=ArgumentParser(description=__doc__)
    subs=parser.add_subparsers(dest="cmd",required=True)
    demo=subs.add_parser("demo");demo.add_argument("directory",type=Path)
    validate=subs.add_parser("validate")
    for name in ("project","data","output"):validate.add_argument(name,type=Path)
    validate.add_argument("--node",required=True);validate.add_argument("--references",type=Path);validate.add_argument("--history",type=Path)
    impact=subs.add_parser("impact");impact.add_argument("project",type=Path);impact.add_argument("node")
    args=parser.parse_args(argv)
    try:
        if args.cmd=="demo":
            if args.directory.exists(): raise StudioError("Escolha uma pasta nova.")
            p=generate(args.directory);print(f"{len(p.nodes)} recursos; {len(p.edges)} dependências.");return 0
        p=Project.load(args.project)
        if args.cmd=="impact":
            print(json.dumps(impact_summary(p,args.node),ensure_ascii=False,indent=2));return 0
        if args.node not in p.contracts:raise StudioError("Recurso sem contrato.")
        refs=json.loads(args.references.read_text(encoding="utf-8")) if args.references else {}
        if not isinstance(refs,dict):raise StudioError("Referências devem ser um objeto JSON.")
        result=Validator(Contract.from_dict(p.contracts[args.node]),refs).validate(*read_records(args.data))
        impact_data=impact_summary(p,args.node) if result.summary["status"]=="BLOQUEADO" else None
        export_result(result,args.output,impact_data)
        if args.history:History(args.history).record(args.node,args.data,result)
        print(json.dumps(result.summary,ensure_ascii=False,indent=2))
        return 2 if result.summary["status"]=="BLOQUEADO" else 0
    except (OSError,ValueError,StudioError) as e:
        print(f"Erro: {e}");return 1

if __name__=="__main__": raise SystemExit(main())
