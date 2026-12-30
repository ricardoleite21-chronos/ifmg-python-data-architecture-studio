# Arquitetura e decisões técnicas

## Camadas lógicas

- `domain.py`: entidade Node, aresta Edge, Project como agregado; validação e persistência do grafo. Caminhos são calculados por busca em largura (BFS) com conjunto de visitados, evitando duplicar consumidores.
- `quality.py`: contrato e campos validam configuração. Reader define uma interface abstrata; CSV e TXT reutilizam DelimitedReader, JSON usa implementação própria. Validator classifica registros e preserva originais.
- `storage.py`: gravação de JSON, CSV, exportação por diretório temporário, histórico SQLite local com consultas parametrizadas.
- `gui.py`: Qt Designer fornece a janela inicial; abas e editor QGraphicsView são construídos em Python. Sinais/eventos conectam UI e domínio. O processo é local e síncrono.
- `cli.py`: operações reproduzíveis sem display; retorna códigos de saída que distinguem erro de entrada e bloqueio por qualidade.

## Invariantes

- Identificadores únicos e estáveis; nós com nomes, camada, criticidade e posição.
- Conexões referenciam nós existentes. Auto-conexão, duplicidades, ciclos e fluxo de camada superior para inferior são rejeitados. Conexões da mesma camada são permitidas se acíclicas.
- Excluir um nó remove suas arestas e contrato associado.
- Cada nó afetado é contado uma única vez. A tabela mostra um caminho mais curto (não enumera todos os caminhos).
- A classificação de criticidade é cadastrada pelo usuário. A simulação representa impacto potencial pela existência de dependências, não uma medição operacional. Falha e alteração de esquema usam o mesmo alcance topológico; a recomendação muda com o cenário.

## Privacidade e operação

Não há credenciais, dados reais, acesso de rede, carregamento do material didático original, execução de código arbitrário a partir de contratos nem conexão externa. O histórico SQLite registra o hash do arquivo no momento do registro, nome e métricas, mas não é um registro imutável ou controle de segurança empresarial. Não use o relatório como autorização automática de produção. Arquivos de exportação incluem dados aprovados e rejeitados; mantenha-os em locais apropriados, jamais em repositório público se contiverem informações reais.

O certificado foi convertido em cópia de consulta (imagem rasterizada) com assinatura e identificador individual suprimidos. O original não é distribuído.

## Trilha de evolução

1. Integração de descoberta de metadados via Unity Catalog apenas em ambiente de teste e com autorização.
2. Gestão de contratos versionados, diff entre versões e aprovações.
3. Execução assíncrona para arquivos maiores e carregamento por lotes.
4. Integração opcional de testes de contrato ao CI/CD.
