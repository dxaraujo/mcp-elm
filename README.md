# mcp-elm

Servidor MCP do IBM ELM — **EWM** (work items), **DOORS Next** (requisitos) e **ETM** (casos de teste). Expõe **operações**: o servidor lê a configuração da project area no projeto (`pa_<nome>.json`) e a
LLM passa só ids e conteúdo. Manual: [docs/manual-mcp-elm.md](docs/manual-mcp-elm.md).

## Instalação

Publicado no [PyPI](https://pypi.org/project/mcp-elm/); requer o
[uv](https://docs.astral.sh/uv/). Em outro cliente MCP:

```json
{
  "mcpServers": {
    "elm": {
      "type": "stdio",
      "command": "uvx",
      "args": ["mcp-elm@latest"],
      "env": {
        "ELM_SERVER": "https://elm.SEU-SERVIDOR",
        "ELM_USER": "${ELM_USER}",
        "ELM_PASSWORD": "${ELM_PASSWORD}",
        "UV_SYSTEM_CERTS": "true"
      }
    }
  }
}
```

**Como passar as variáveis:** defina-as no bloco `env` do servidor MCP, como no exemplo. Para não gravar segredos em
texto puro, use referências: `${VAR}` no Kiro IDE, `${env:VAR}` no Kiro CLI e `{env:VAR}` no opencode, e deixe o valor
no gerenciador de segredos ou no ambiente de onde a ferramenta é aberta. Não há arquivo de configuração nem caminho padrão.
No macOS, um app aberto pelo Dock não herda o `export` do shell: abra a ferramenta pelo terminal ou defina a variável no
ambiente da sessão. Evite `export` no perfil do shell quando o agente puder rodar comandos, porque ele conseguiria ler o valor.

Desenvolvimento:

```bash
uv sync
uv run mcp dev mcp_elm/server.py   # depuração com o MCP Inspector
```

## Credenciais

Só por variáveis de ambiente, no `env` do servidor MCP. O login usa o form Jazz, com Basic se o servidor pedir.

| Variável | Obrigatória | O que é |
|---|---|---|
| `ELM_SERVER`, `ELM_USER`, `ELM_PASSWORD` | sim | Servidor, usuário e senha |
| `ELM_PROVIDER_URL`, `ELM_PROVIDER_API_KEY` | para a busca semântica | API OpenAI-compatível (a mesma base e key para embedding e rerank); não há modelo local |
| `ELM_PROVIDER_EMBED_MODEL` | não | Modelo de embedding; trocar exige reindexar (`elm_indexar_local`) |
| `ELM_PROVIDER_RERANK_MODEL` | não | Modelo de rerank (cross-encoder) na busca |
| `ELM_CA_BUNDLE` | não | Caminho de um arquivo PEM com a cadeia do servidor, somada às CAs da máquina |

## Configuração do projeto

`<projeto>/.sabia/config/elm/pa_<nome>.json`, um por project area, gravado pela skill `sa-elm.setup`. Projetos anteriores
continuam lidos: o MCP procura em `.sabia/config/elm/`, depois `.kiro/config/elm/`, depois `.kiro/config/sdd/`, e para na
primeira pasta onde achar (as seguintes não são lidas). Toda gravação (ex.: `elm_iteracao`) vai para `.sabia/config/elm/`. O schema é o do
Sabiá ([pa.schema.json](https://raw.githubusercontent.com/dxaraujo/mcp-elm/main/schemas/pa.schema.json)); ele mora neste repositório, em
`schemas/pa.schema.json`, e o build o leva para dentro do pacote.

Toda tool (menos `elm_setup_descobrir`) recebe `projeto` (caminho **absoluto** do workspace: o Kiro não inicia o MCP
de um power no workspace) e `pa` (o `<nome>`; omitido só quando há um arquivo).

**Só itens de trabalho ou só requisitos (4.4.0).** O pa precisa de `ccm` (itens de trabalho, EWM), de `rm` (requisitos,
DOORS Next) ou dos dois. A tool que depende da seção que falta devolve erro `config` com o `campo` `ccm` ou `rm`, e o
`elm_status` diz em `secoes` o que está configurado. O `rm.download`, a pasta do bundle, é opcional: sem ele, só as
`_local` e o `elm_sync` ficam de fora. As versões anteriores à 4.4.0 não abrem um pa sem `ccm`.

## Resposta

Um único TextContent, sem `structuredContent`:

```json
{"ok":true,"dados":{...}}
{"ok":false,"erro":{"codigo":"precondicao","detalhe":"...","campo":"Estimativa"}}
```

`elm_ler_wi` e `elm_ler_req` devolvem Markdown (YAML + corpo); erro nelas sai no envelope. Códigos: `config`,
`credencial`, `indisponivel` (rede ou timeout: tente de novo), `nao_encontrado`, `permissao`, `precondicao`, `conflito`, `entrada`.

## Tools

| Tool | Faz | `dados` |
|---|---|---|
| `elm_status` | confere conexão e pa | `login, servidor, pas[], valido, faltando[], embedder?, rerank?` |
| `elm_ler_wi` | lê um work item | Markdown |
| `elm_listar_wi` | lista por iteração, dono, tipo, pai, prefixo, estado | `itens[], truncado, total` |
| `elm_criar_wi` | cria com padrões do pa | `id, url, valores_usados` |
| `elm_atualizar_wi` | atualiza um ou vários | `atualizados[], falhas[]` |
| `elm_transicao` | assumir · concluir · reabrir · cancelar | `id, estado, dono, ja_estava, pai?` |
| `elm_comentar` | comenta | `id` |
| `elm_anexo` | listar · enviar · baixar | `anexos[]` · `nome` · `caminho` |
| `elm_horas` | horas do WI ou da iteração | `lancamentos[], total_h` · `linhas[], total_h` |
| `elm_lancar_horas` | lança horas (só o dono) | `lancado, total_h` |
| `elm_remover_horas` | remove os seus lançamentos numa data | `id, data?` |
| `elm_ligar` | implementa, rastreia, afeta, testado por, valida, depende, relacionado | `ja_existia` |
| `elm_buscar_req` | busca requisitos por texto | `itens[], truncado` |
| `elm_ler_req` | lê um requisito | Markdown |
| `elm_publicar_req` | cria ou atualiza requisito | `id, url, acao` |
| `elm_criar_ct` | cria caso de teste já ligado | `id, url` |
| `elm_iteracao` | acha ou cria a iteração da sprint e o plano dela (`plano`, só ao criar; padrão: o nome da sprint; caminho `<pai>/<sprint>` relativo à linha de base; o pai nasce se faltar) | `id, pai, planos, criados[]` |
| `elm_backlog` | lista, usa ou cria o backlog do produto (padrão: iteração `<linha de base>/Backlog` com o plano `Backlog`) e grava no pa | `atual, candidatos[]` ou `nome, id, plano, criados[]` |
| `elm_sync` | bundle do DOORS Next (plano, baixar, enviar) | `baixar[], enviar[], conflitos[]` · `feitos[], conflitos[]` |
| `elm_buscar_req_local` | busca no bundle baixado (sentido + palavra, rerank opcional, type-boost e piso de título no ranking) | `itens[], indexando?, restantes?, erro_rerank?` |
| `elm_ler_req_local` | lê documento do bundle ou de `.sabia/planejamento/requisitos/` (id, `REG-2101` ou path) com links | `path, markdown, links` |
| `elm_listar_req_local` | inventário do bundle | `itens[]` |
| `elm_indexar_local` | indexa o bundle em segundo plano; responde na hora com o progresso | `documentos, restantes, indexando` |
| `elm_explorar_local` | gera o `explorar.html` (grafo 3D do bundle) na pasta do bundle | `path, documentos, chunks, links, semanticos, gerado_em` |
| `elm_setup_descobrir` | dados para montar o pa | `ccm?, rm?, qm?` (ao menos um) `, valores_de?` |

**Várias equipes no mesmo pa (4.2.0).** O que é de cada equipe fica em `ccm.equipes.<sigla>` (a sigla do Sabiá: 3 a 10
letras e números, em minúsculas; até a 4.2.0, só 3 a 5 letras), no mesmo formato que antes ficava direto em `ccm`; `tipos`, `links`, `horas` e `rm` valem para todas:

```json
{ "ccm": { "nome": "Projeto Alfa", "id": "_PA1",
    "equipes": {
      "cor": { "time": { "nome": "Time Core", "id": "_T1", "categoria": { "nome": "Core", "id": "_C1" } },
               "backlog": { "nome": "Backlog", "id": "_B1", "plano": { "nome": "Backlog", "id": "_P1" } },
               "iteracoes": {} },
      "pag": { "time": { "nome": "Time Pagamentos", "id": "_T2", "categoria": { "nome": "Pagamentos", "id": "_C2" } } }
    },
    "tipos": {}, "horas": {} } }
```

- `elm_criar_wi`, `elm_iteracao`, `elm_backlog`, `elm_listar_wi` e `elm_horas` (com `iteracao`) e `elm_atualizar_wi` (com
  `iteracao` ou `campos`) recebem `equipe`. Com uma equipe, pode faltar; com várias, sem ela o erro é `entrada`, com as
  siglas. `elm_backlog` e `elm_iteracao` gravam dentro da equipe.
- Com várias, a sprint é procurada só na linha de base da equipe, e o `elm_backlog` exige `pai` ao criar pelo `nome`.
- O formato anterior (`time`, `backlog` e `iteracoes` em `ccm`) continua lido, para uma equipe só e sem `equipe` na
  chamada; os dois formatos juntos são erro `config`. As versões anteriores à 4.2.0 não abrem um pa com `equipes`.

**Estrutura padrão no EWM.** Cada sprint é uma iteração com o seu plano; o backlog é uma iteração irmã dos pais:

```
<linha de base>          (a iteração do projeto na timeline, sem datas)
├── Backlog              plano "Backlog" (product backlog) — ccm.backlog do pa
├── 2026                 iteração pai (nome livre)
│   ├── Sprint 01        plano "Sprint 01 - <meta>" (parâmetro plano; padrão: o nome da sprint)
│   └── Sprint 02
└── 2027
```

A linha de base é o pai da iteração do `ccm.backlog`; o `elm_iteracao` e toda tool que recebe `iteracao` leem o
caminho `<pai>/<sprint>` a partir dela (cache do pa primeiro; espaços nas pontas são ignorados, parte vazia é
erro). Na linha de base, `2026/Sprint 02` também acha a `Sprint 02 - <meta>`, o nome que a equipe dá à sprint no EWM;
a de nome igual vem antes, e duas com meta são erro. Duas iterações com o mesmo nome no mesmo pai são erro `entrada`: o MCP nunca escolhe nem cria uma terceira. Dois planos na mesma iteração mostram os mesmos itens (o plano é a consulta do
"Planejado para" da iteração), por isso a sprint é uma iteração e não um plano a mais no pai.

As `_local` leem o bundle em `<projeto>/<rm.download>` (índice em `<bundle>/sqlite3/okf.db`) e, desde a 4.4.0, os requisitos
oficiais do projeto em `.sabia/planejamento/requisitos/<funcionalidade>/` (na 4.3.0, em `docs/requisitos/`): o mesmo requisito nos dois lugares fica com o do
projeto, e a `situacao` do cabeçalho dele vai no resultado, porque o texto pode estar aprovado e ainda não implementado. Depois do
`elm_sync baixar`, indexe com `elm_indexar_local`. O vetor vem da API OpenAI-compatível de `ELM_PROVIDER_URL`
(com `ELM_PROVIDER_API_KEY`, obrigatórios para a busca; rerank opcional em `ELM_PROVIDER_RERANK_MODEL`). Trocar
as chaves do provider exige reiniciar o servidor MCP (a config fica em cache) e reindexar o bundle
(`elm_indexar_local`): vetores de outro modelo não coexistem no índice. `elm_explorar_local`
gera um `explorar.html` autocontido na pasta do bundle: grafo 3D simples (3d-force-graph/three.js,
nó = documento, cor por tipo; libs do CDN jsDelivr); o combobox do header alterna as arestas entre os links dos
artefatos e as semânticas (vizinhos por cosseno dos embeddings do índice).
Sem nada baixado devolvem `nao_encontrado` com `campo: "bundle"`: baixe com `elm_sync` ou pesquise no
ELM remoto (`elm_buscar_req`/`elm_ler_req`). Detalhes no manual.

## Testes

```bash
uv run --with pytest python -m pytest -q
```
