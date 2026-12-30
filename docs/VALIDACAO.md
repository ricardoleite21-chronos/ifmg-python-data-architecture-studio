# Relatório de validação técnica — versão 1.0.0

**Data:** 30/12/2026  
**Ambiente:** Linux, Python 3.12.16, PyQt5 5.15.13, Qt 5.15 (offscreen), pytest 9.2.0, pytest-qt 4.5.0, pytest-cov 7.1.0.  
**Natureza:** aplicação de portfólio; testes com dados fictícios; sem conexão de produção.

## 1. Testes automatizados

| Grupo | Aprovados | Total | Aprovação |
|---|---:|---:|---:|
| Domínio e grafo | 25 | 25 | 100% |
| Contratos, regras e leitores | 77 | 77 | 100% |
| Integração, persistência e entrada CLI/Qt | 14 | 14 | 100% |
| Interações da aplicação Qt | 15 | 15 | 100% |
| **Total** | **131** | **131** | **100%** |

Cobertura medida por instruções (coverage.py/pytest-cov): **838/895 = 93,63%, arredondada a 94%**.

| Módulo | Instruções | Não cobertas | Cobertura arredondada |
|---|---:|---:|---:|
| domain.py | 147 | 1 | 99% |
| quality.py | 205 | 3 | 99% |
| storage.py | 49 | 0 | 100% |
| cli.py | 35 | 0 | 100% |
| demo.py | 46 | 0 | 100% |
| gui.py | 410 | 50 | 88% |
| __main__.py | 3 | 3 | 0% no processo de cobertura |
| **Total** | **895** | **57** | **94%** |

O módulo de entrada foi verificado por subprocesso real `python -m studio --demo --smoke-test ...`. Essa execução não integra os contadores de instruções do processo pytest, portanto sua cobertura isolada aparece zero. Isso não significa que o ponto de entrada não funcionou.

## 2. Controles funcionais

| Controle | Evidência |
|---|---|
| CRUD de recursos e arestas | testes de domínio e botões Qt |
| Rejeição de ciclo, auto-conexão, duplicidade e camada inversa | casos negativos |
| Propagação com caminhos mais curtos | contagem e caminhos conhecidos |
| Persistência de posição e projeto JSON | salvar/reabrir sem perdas |
| Contratos e schemas | campos, domínios, tipos, regex, limites, chaves |
| CSV, TXT, JSON | equivalência no cenário, cabeçalhos malformados, encoding e limites |
| Quarentena e preservação da origem | hash antes/depois e reconciliação dos resultados |
| CSV seguro para planilha | valores e cabeçalhos neutralizados, JSON fiel |
| Histórico SQLite | inserções parametrizadas, métricas e hash |
| Qualidade → impacto | botão e distinção de cenário schema drift |
| UI Qt | renderização de abas, validação, filtros, seleção, edição, exportação e screenshot |
| Execução sem display | subprocesso com QApplication e loop de eventos ativo |

## 3. Reconciliação dos dados

| Cenário | Total | Aceitos | Quarentena | Erros | Taxa de aceitação |
|---|---:|---:|---:|---:|---:|
| Matrículas CSV/JSON/TXT (dados equivalentes) | 120 | 109 | 11 | 11 | 90,83% |
| Matrículas com coluna nova incompatível | 120 | 0 | 120 | 12 | 0% |
| Cursos válidos CSV | 3 | 3 | 0 | 0 | 100% |

As ocorrências previstas das matrículas são nas linhas lógicas 1, 5, 9, 16, 22, 31, 41, 52, 60, 71 e 100. O contrato identifica todas as 11 linhas e mantém as restantes. O lote com drift possui uma ocorrência a mais em nível de lote, bloqueando a classificação de todos os registros por segurança. A classificação de linhas rejeitadas e aprovadas reconcilia exatamente o total: 109 + 11 = 120.

No cenário de matrículas, a origem é Bronze `b_matriculas`. São 5 dependentes únicos de 11 outros recursos do grafo (45,45% dos demais), 2 Gold, 2 consumidores e 1 Silver. Existem 2 recursos críticos dentro desses 5. Os totais não representam dados reais, SLA ou disponibilidade.

## 4. O que foi e o que não foi validado

- **Validado:** ambiente Linux local, 131 testes, caminho CLI, motor de qualidade, arquitetura de exemplo, interface gráfica Qt offscreen, exportações, histórico e exemplos.
- **Inspeção visual:** quatro capturas de tela da aplicação real (arquitetura, contratos, impacto, histórico), e duas páginas da cópia pública do certificado.
- **Não homologado:** Windows desktop físico, launcher .bat, CI remoto, integração Databricks/Unity Catalog ou sistemas corporativos. Não existe integração remota implementada nesta versão.
- A cobertura não é um percentual de qualidade global nem prova de ausência de defeitos. Não houve teste de carga de 100 mil registros ou auditoria de segurança externa.

## Reproduzir

```bash
python -m pip install -r requirements-dev.txt
QT_QPA_PLATFORM=offscreen python -m pytest -q --cov=studio --cov-report=term-missing
```

A saída de teste local fica em [RESULTADO_TESTES.txt](RESULTADO_TESTES.txt).
