# Especificação de contratos e regras

Cada recurso pode possuir um contrato. O formato JSON é:

```json
{
  "name": "contrato_cursos_v1",
  "extra_columns": "reject",
  "fields": [
    {"name":"curso_id","type":"string","required":true,"unique":true,"pattern":"C[0-9]{3}"},
    {"name":"carga_horaria","type":"integer","minimum":1,"maximum":3000},
    {"name":"uf","type":"string","reference":"ufs"}
  ]
}
```

Referências: um objeto JSON como `{"ufs":["SP","MG"]}`. São listas manuais ou exportações de chaves previamente aprovadas, sem conexão a sistemas remotos. O mecanismo compara tipos canônicos, portanto "01" e 1 são iguais quando o tipo é inteiro. String preserva o valor literal, sem alterar espaços.

| Código | Significado | Nível |
|---|---|---|
| SCHEMA_MISSING | Coluna obrigatória ausente | Lote |
| SCHEMA_EXTRA | Coluna não prevista | Lote (reject), aviso (warn) ou ignorado (allow) |
| EMPTY_BATCH | Nenhum registro | Lote |
| REFERENCE_MISSING | Referência requerida não fornecida | Lote |
| REFERENCE_INVALID | Lista vazia ou incompatível | Lote |
| REQUIRED | Valor obrigatório ausente/vazio | Registro |
| TYPE | Tipo incompatível | Registro |
| DUPLICATE | Chave repetida em todo lote, todas as ocorrências | Registro |
| PATTERN | Regex não corresponde ao valor inteiro | Registro |
| RANGE | Valor numérico abaixo/acima do limite inclusivo | Registro |
| ALLOWED | Fora do domínio permitido | Registro |
| REFERENCE | Chave inexistente na lista de referência | Registro |

Tipos: string, integer, number, date (ISO YYYY-MM-DD), boolean (true/false literal JSON ou texto). CSV requer vírgula e TXT pipe, ambos com cabeçalho UTF-8, inclusive BOM. JSON aceita lista de objetos; detecta chaves duplicadas e números não finitos. Campos opcionais podem estar ausentes/vazios.

Se existir erro de lote, todos os registros ficam em quarentena. Se houver erros apenas de registro, os registros válidos permanecem classificados como aprovados, porém o status global é BLOQUEADO para revisão. Não há ingestão automática. Avisos isolados retornam APROVADO_COM_AVISOS.

Taxa = aprovados / total * 100. Lote vazio exibe N/D. Cada registro é contado uma vez, ainda que tenha várias violações. O número de ocorrências pode superar a quantidade de registros.

CSV exportado neutraliza prefixos potencialmente interpretados como fórmulas em planilhas, incluindo cabeçalhos. JSON mantém dados literais. Nenhuma alteração no arquivo de entrada. Exportação integral em uma pasta nova; a UI limita apenas a visualização a 5.000 ocorrências e 500 registros.
