<div align="center">

<img src="assets/header.svg" width="100%" alt="Data Architecture &amp; Contract Studio — laboratório autoral IFMG Python Avançado">

![Python 3.12 testado](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![PyQt5](https://img.shields.io/badge/PyQt5-Interface%20Desktop-41CD52?logo=qt&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-Auditoria-003B57?logo=sqlite&logoColor=white)
![Testes locais](https://img.shields.io/badge/Testes%20locais-140%2F140-169B72)
![Cobertura](https://img.shields.io/badge/Cobertura%20local-100%25-169B72)
![Dados](https://img.shields.io/badge/Dados-100%25%20sint%C3%A9ticos-64748B)
![Curso](https://img.shields.io/badge/IFMG-Python%20Avan%C3%A7ado%20%7C%2040h-087E79)

**Ricardo Oliveira Junqueira Leite** · Engenharia de Dados · DataOps · Arquitetura · Qualidade

</div>

## Visão geral

O **Data Architecture & Contract Studio** é uma aplicação desktop autoral que integra arquitetura visual de dados, contratos de qualidade e análise preventiva de impacto. Foi desenvolvida a partir da ementa do curso **Python Avançado (40h)**, do Instituto Federal de Minas Gerais (IFMG, Campus Bambuí).

A proposta é tratar duas perguntas antes de uma mudança em um ambiente analítico:

1. **O lote recebido atende ao contrato?** Validar estrutura, tipos, completude, unicidade, domínios, limites e integridade referencial.
2. **Quais consumidores podem ser afetados?** Mapear dependências e visualizar a propagação potencial de falhas ou mudanças incompatíveis até Gold e dashboards.

O laboratório é local, com dados educacionais fictícios. Não conecta nem executa pipelines no Databricks; modela uma arquitetura Medallion compatível conceitualmente com esse tipo de plataforma.

## Demonstração visual

### 01 · Arquitetura

![Editor Qt de arquitetura com 12 recursos](assets/screenshots/01-arquitetura.png)

O editor permite adicionar, editar, excluir, arrastar recursos e criar ou remover conexões. A topologia é um grafo dirigido acíclico (DAG), com validação de dependências circulares e fluxos inversos entre camadas. Os projetos são salvos em JSON.

### 02 · Contratos e qualidade

![Tela de contratos JSON e ocorrências](assets/screenshots/02-qualidade.png)

Contratos configuráveis por recurso. O motor lê CSV, JSON e TXT delimitado por pipe, classifica cada registro, detecta mudanças no esquema e separa aprovados e quarentena. A origem permanece intacta. Há filtro de ocorrências e visualização de registros.

### 03 · Análise de impacto

![Grafo com impacto destacado](assets/screenshots/03-impacto.png)

A simulação percorre o DAG, calcula caminhos mais curtos, destaca dependências diretas e indiretas e conta os recursos críticos, Gold e de consumo. A validação bloqueada permite abrir diretamente essa análise.

### 04 · Histórico

![Histórico SQLite local](assets/screenshots/04-historico.png)

Registro de cada validação com data UTC, nó, nome do arquivo, SHA-256 e métricas. O histórico não replica os dados brutos e não é um registro à prova de adulteração.

## Arquitetura lógica

```mermaid
graph TD
    A["Arquivo CSV / JSON / TXT"] --> B["Leitores polimórficos"]
    C["Contrato JSON por recurso"] --> D["Motor de qualidade"]
    B --> D
    D --> E["Aprovados e quarentena"]
    D --> F["Ocorrências e métricas"]
    F --> G["Histórico SQLite"]
    F --> H["Motor de impacto"]
    I["DAG Bronze Silver Gold Consumo"] --> H
    H --> J["Grafo e relatório de impacto"]
    E --> K["Exportação local"]
    J --> K
```

### Tecnologias

- Python, POO, classes, encapsulamento, herança, abstração e polimorfismo.
- PyQt5, interface Qt Designer (`studio/shell.ui`), QGraphicsScene, sinais e eventos.
- Bibliotecas padrão: CSV, JSON, SQLite, collections, dataclasses, pathlib, hashlib, decimal.
- Pytest, pytest-qt, pytest-cov; fluxo de CI configurado para Windows e Ubuntu.

## Instalação e uso

Requisitos: Python 3.12 recomendado (3.12.16 foi testado), ambiente desktop com Qt; internet somente na instalação das dependências. A aplicação não faz chamadas externas.

### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m studio --demo
```

Alternativamente, execute `run_windows.bat`. Esse launcher foi incluído, mas não executado em Windows neste laboratório.

### Linux

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m studio --demo
```

Também existe `./run_linux.sh`. Em instalações Linux mínimas, pode ser necessário instalar bibliotecas de sistema do Qt para a interface física. Para testes sem display, use `QT_QPA_PLATFORM=offscreen`.

### Passo a passo

1. Carregue a demonstração ou abra um projeto JSON, como `examples/projeto.json`.
2. Examine a topologia em **Arquitetura**. Edite recursos ou conexões e salve uma cópia do projeto.
3. Em **Contratos e qualidade**, escolha `b_matriculas`. Edite o contrato JSON e aplique antes de trocar de recurso.
4. Use `examples/data/matriculas.csv` e `examples/data/referencias.json`; a demonstração já seleciona os equivalentes gerados no ambiente local.
5. Clique em **Validar lote**. Inspecione a classificação e as ocorrências; filtre por código.
6. Use **Visualizar impacto** para ver o caminho da origem aos consumidores.
7. Exporte os resultados escolhendo uma pasta. O Studio cria um novo subdiretório, evitando sobrescrever relatórios.
8. Teste também `matriculas_drift.json`, que introduz uma coluna incompatível.

A demonstração padrão gera seus arquivos em `~/.data-architecture-studio/demonstracao` e o histórico em `~/.data-architecture-studio/historico.sqlite`. Para alterar os diretórios use `--demo-root` e `--history`. Não inclua dados corporativos nesse projeto público.

### Execução por CLI

O mesmo domínio funciona sem interface gráfica:

```bash
python -m studio.cli demo ./demo-local
python -m studio.cli validate ./demo-local/projeto.json ./demo-local/data/matriculas.csv ./outputs/matriculas --node b_matriculas --references ./demo-local/data/referencias.json --history ./outputs/audit.sqlite
python -m studio.cli impact ./demo-local/projeto.json b_matriculas
```

Código de saída da validação: `0` aprovado (inclusive com avisos), `2` lote bloqueado por regras, `1` erro de configuração/leitura. O resultado é salvo inclusive quando o lote é bloqueado. O laboratório não encaminha aprovados automaticamente; a decisão de liberar a ingestão permanece externa.

## Resultados reproduzíveis

| Métrica do cenário sintético | Resultado |
|---|---:|
| Recursos modelados | 12 |
| Dependências dirigidas | 14 |
| Contratos configurados | 3 |
| Registros de matrículas | 120 |
| Registros aprovados pelas regras | 109 (90,83%) |
| Registros em quarentena | 11 (9,17%) |
| Ocorrências de erro | 11 |
| Recursos potencialmente afetados | 5 |
| Recursos críticos afetados | 2 |
| Recursos Gold afetados | 2 |
| Dashboards/consumidores afetados | 2 |
| Registros aceitos com schema drift bloqueante | 0 de 120 |

A taxa de aprovação refere-se exclusivamente aos **dados artificiais** do exemplo, e não representa desempenho observado em produção. Duas duplicidades afetam duas linhas do mesmo identificador; cada linha é classificada uma única vez.

## Validação técnica

```bash
python -m pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python -m pytest -q --cov=studio --cov-report=term-missing --cov-fail-under=100
```

No PowerShell, antes do teste, execute `$env:QT_QPA_PLATFORM="offscreen"`. Os testes incluem validação de funções do domínio, integridade de contratos, casos negativos, integração de exportação e SQLite, interações Qt e execução real do módulo `python -m studio` em modo smoke-test.

**140/140 aprovados (100%); cobertura de instruções 100% (895/895)**, medida em Linux/Python 3.12.16 em 30/12/2026. A suíte original de 131 testes foi ampliada com [nove casos de regressão](tests/test_edge_cases.py) para interações Qt, erros de entrada e exportação, contratos e execução do módulo. Confira o [relatório original da versão 1.0](docs/VALIDACAO.md) e os [resultados de demonstração](examples/resultados/). O [GitHub Actions](../../actions) exige 100% de cobertura em Linux e Windows, mas a execução remota ainda não foi confirmada. Windows nativo e homologação em Databricks permanecem pendentes. Cobertura de instruções não equivale à cobertura integral de caminhos ou à homologação em produção.

## Relação com a formação IFMG

| Semana | Ementa (10h por semana) | Evidência no projeto |
|---|---|---|
| 1 | Linguagem Python, estruturas, funções, exceções e coleções | Motor de validação, regras, filas e tratamento de entradas |
| 2 | POO, classes, encapsulamento, agregação, herança e polimorfismo | Project, Node, Contract, Validator, Reader e subclasses |
| 3 | Arquivos TXT, CSV e JSON | Leitores, persistência JSON, exportação, SHA-256, histórico |
| 4 | Interfaces gráficas, eventos e Qt Designer | PyQt5, arquivo .ui, editor de grafo, sinais, tabelas e filtros |

**Certificado:** [Python Avançado — IFMG (40 horas), emitido em maio de 2025, cópia pública protegida](certificates/IFMG_Python_Avancado_Copia_Publica.pdf).

## Estrutura

```text
studio/          aplicação desktop, domínio, qualidade, CLI e persistência
tests/           testes automatizados do domínio, regras, integração e Qt
examples/        projeto e dados fictícios; relatórios reproduzidos
assets/          header e capturas da aplicação real
docs/            guia de regras, arquitetura e evidência de validação
certificates/    cópia pública protegida do certificado
.github/         workflow de CI
```

## Limitações e próximos passos

- Não executa jobs, não chama APIs corporativas, não altera tabelas nem dashboards.
- O grafo é um modelo manual; não descobre lineage real via Unity Catalog.
- Impacto é alcance topológico conservador, não previsão de falhas, duração ou SLA.
- Não existe validação automática contra bases de dados externas; referências são listas fornecidas pelo usuário.
- Processamento local em memória com limite de 10 MiB e 100 mil registros por arquivo de dados. Expressões regulares e contratos são configurações locais confiáveis.
- O modo Qt offscreen não substitui validação física em Windows/Linux desktop.
- Exportações contêm os registros fornecidos. Use apenas pastas privadas para dados reais; não envie informações pessoais a repositórios.
- O material didático original não é redistribuído; a implementação e dados demonstrativos foram produzidos especificamente para este laboratório.

**Atribuição:** Projeto independente de portfólio, inspirado na formação continuada Python Avançado do IFMG. 
