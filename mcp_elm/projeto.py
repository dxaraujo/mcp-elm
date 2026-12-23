"""Arquivo do projeto: <projeto>/.sabia/config/elm/pa_<nome>.json, um por project area.

Leitura procura em PASTAS, nesta ordem, e para na primeira pasta onde achar (o pa pedido ou, sem nome, algum pa_*.json); gravação vai sempre para PASTA.

Validado pelo pa.schema.json (em schemas/; o build o leva para dentro do pacote). O caminho do projeto vem em cada chamada:
o Kiro não inicia o MCP de um power no workspace.
"""
from __future__ import annotations

import copy
import json
import os
import re
from pathlib import Path

import jsonschema

from .contrato import Erro

PASTA = Path(".sabia") / "config" / "elm"
PASTAS = (PASTA, Path(".kiro") / "config" / "elm", Path(".kiro") / "config" / "sdd")  # as duas últimas: projetos anteriores
_ONDE = ", ".join(map(str, PASTAS))
# no pacote instalado o schema vem ao lado do módulo (force-include do build); rodando da fonte, em schemas/
_SCHEMA = next(p for p in (Path(__file__).with_name("pa.schema.json"), Path(__file__).parents[1] / "schemas" / "pa.schema.json") if p.exists())
_VALIDADOR = jsonschema.Draft202012Validator(json.loads(_SCHEMA.read_text("utf-8")))
_cache: dict[Path, tuple[int, dict]] = {}


def _raiz(projeto: str) -> Path:
    if not projeto or not os.path.isabs(projeto):
        raise Erro("entrada", "projeto precisa ser o caminho absoluto do workspace", "projeto")
    if not os.path.isdir(projeto):
        raise Erro("entrada", f"pasta do projeto não existe: {projeto}", "projeto")
    return Path(projeto)


def _achados(projeto: str) -> dict[str, Path]:
    """nome → arquivo da primeira pasta de PASTAS que tem algum pa_*.json; as seguintes não são lidas."""
    raiz = _raiz(projeto)
    for pasta in PASTAS:
        achados = {p.stem[3:]: p for p in sorted((raiz / pasta).glob("pa_*.json"))}
        if achados:
            return achados
    return {}


def nomes(projeto: str) -> list[str]:
    return sorted(_achados(projeto))


def arquivo(projeto: str, pa: str | None) -> Path:
    if pa is not None:
        # pelo nome: a primeira pasta de PASTAS que tem o arquivo; achou, para
        raiz = _raiz(projeto)
        achado = next((raiz / pasta / f"pa_{pa}.json" for pasta in PASTAS if (raiz / pasta / f"pa_{pa}.json").is_file()), None)
        if achado is None:
            raise Erro("config", f"{PASTA}/pa_{pa}.json não existe (procurado em: {_ONDE}; há: {', '.join(nomes(projeto)) or 'nenhum'})",
                       "pa")
        return achado
    achados = _achados(projeto)
    if not achados:
        raise Erro("config", f"nenhum {PASTA}/pa_<nome>.json no projeto (procurado em: {_ONDE})", "pa")
    if len(achados) > 1:
        raise Erro("entrada", f"vários pa em {next(iter(achados.values())).parent.relative_to(_raiz(projeto))}: "
                              f"{', '.join(sorted(achados))}; informe pa", "pa")
    return next(iter(achados.values()))


def faltando(dados) -> list[str]:
    """Campos ausentes ou inválidos segundo o schema, em caminho com ponto: ['ccm.horas.time-code']."""
    out = set()
    if isinstance(dados, dict) and not {"ccm", "rm"} & set(dados):
        out.add("ccm ou rm")  # os itens de trabalho, os requisitos ou os dois
    for e in _VALIDADOR.iter_errors(dados):
        path = ".".join(str(p) for p in e.absolute_path)
        if e.validator == "anyOf" and not path:
            continue  # nem ccm nem rm: já dito acima
        if e.validator in ("required", "additionalProperties") and (m := re.search(r"'([^']+)'", e.message)):
            path = f"{path}.{m.group(1)}" if path else m.group(1)
        out.add(path or "pa")
    return sorted(out)


def ler(arq: Path) -> dict:
    """JSON do arquivo, com cache pelo mtime."""
    mtime = arq.stat().st_mtime_ns
    hit = _cache.get(arq)
    if hit is None or hit[0] != mtime:
        try:
            hit = _cache[arq] = (mtime, json.loads(arq.read_text("utf-8")))
        except ValueError as exc:
            raise Erro("config", f"{arq.name} não é JSON válido: {exc}", "pa") from exc
    return hit[1]


def siglas(dados) -> list[str]:
    """Siglas de ccm.equipes; vazio no formato anterior (time em ccm) ou num pa que não é válido."""
    ccm = dados.get("ccm") if isinstance(dados, dict) else None
    equipes = ccm.get("equipes") if isinstance(ccm, dict) else None
    return sorted(equipes) if isinstance(equipes, dict) else []


def _da_equipe(cfg: dict, equipe: str | None, exige: bool) -> None:
    """Põe em ccm o time, o backlog e as iterações da equipe. Com uma só, é ela; com várias, quem depende da equipe
    (`exige`) precisa dizer qual: nunca grava no time de outra."""
    ccm, todas = cfg["ccm"], siglas(cfg)
    if not todas:
        if equipe:
            raise Erro("config", "o pa está no formato anterior, sem ccm.equipes: passe time, backlog e iteracoes para "
                                 f"ccm.equipes.{equipe.strip().casefold()}", "ccm.equipes")
        return
    sigla = equipe.strip().casefold() if equipe else todas[0] if len(todas) == 1 else None
    if sigla is None:
        if exige:
            raise Erro("entrada", f"o pa tem várias equipes ({', '.join(todas)}): informe equipe", "equipe")
        return
    if sigla not in todas:
        raise Erro("entrada", f"a equipe '{sigla}' não está em ccm.equipes do pa (há: {', '.join(todas)})", "equipe")
    ccm.update(ccm["equipes"][sigla])
    cfg["_equipe"], cfg["_varias"] = sigla, len(todas) > 1


def carregar(projeto: str, pa: str | None = None, equipe: str | None = None, exige_equipe: bool = False) -> dict:
    """pa validado (cópia) + `_arquivo` e `_projeto`, com os dados da equipe em ccm (e `_equipe`, `_varias`). Erro
    `config` com o primeiro campo faltando."""
    arq = arquivo(projeto, pa)
    dados = ler(arq)
    if erros := faltando(dados):
        raise Erro("config", f"{arq.name}: ausente ou inválido: {', '.join(erros)}", erros[0])
    cfg = {**copy.deepcopy(dados), "_arquivo": str(arq), "_projeto": projeto}
    if "ccm" in cfg:
        _da_equipe(cfg, equipe, exige_equipe)
    return cfg


def com_ccm(cfg: dict) -> dict:
    """O mesmo cfg, se o pa tem os itens de trabalho; senão, erro antes de qualquer chamada ao EWM."""
    if "ccm" not in cfg:
        raise Erro("config", "pa sem a seção ccm: os itens de trabalho (EWM) não estão configurados neste projeto", "ccm")
    return cfg


def gravar_ccm(cfg: dict, chave: str, valor, sub: str | None = None) -> None:
    """Grava ccm.<chave> (ou ccm.<chave>[sub]), dentro de ccm.equipes.<sigla> quando o pa tem equipes, no arquivo, relido agora (indent=2, ordem das chaves preservada), e
    no cfg. Sempre em PASTA: um pa lido de pasta antiga passa a existir lá (o antigo fica, mas perde a precedência)."""
    origem = Path(cfg["_arquivo"])
    dados = json.loads(origem.read_text("utf-8"))
    arq = Path(cfg["_projeto"]) / PASTA / origem.name
    arq.parent.mkdir(parents=True, exist_ok=True)
    alvo = dados["ccm"]["equipes"][cfg["_equipe"]] if cfg.get("_equipe") else dados["ccm"]
    for ccm in (alvo, cfg["ccm"]):
        if sub is None:
            ccm[chave] = valor
        else:
            ccm.setdefault(chave, {})[sub] = valor
    arq.write_text(json.dumps(dados, indent=2, ensure_ascii=False) + "\n", "utf-8")
    cfg["_arquivo"] = str(arq)


def gravar_iteracao(cfg: dict, nome: str, iteracao_id: str, planos: dict[str, str]) -> None:
    gravar_ccm(cfg, "iteracoes", {"id": iteracao_id, "planos": planos}, nome)
