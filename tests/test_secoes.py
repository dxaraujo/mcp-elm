"""O pa só com itens de trabalho (ccm), só com requisitos (rm) ou com os dois."""
import json
from pathlib import Path

import pytest

from mcp_elm import projeto as prj
from test_ewm import chamar, elm, falha, ok  # noqa: F401


def _so(projeto, *secoes, **rm):
    arq = Path(projeto, ".sabia/config/elm/pa_alfa.json")
    dados = {k: v for k, v in json.loads(arq.read_text("utf-8")).items() if k in secoes}
    if "rm" in dados and rm.get("sem_pasta"):
        dados["rm"].pop("download")
    arq.write_text(json.dumps(dados), "utf-8")


def test_so_requisitos(elm, projeto):
    _so(projeto, "rm")
    n = len(elm.fake.calls)
    d = ok(chamar("elm_status", projeto=projeto))
    assert (d["valido"], d["faltando"], d["secoes"], d["equipes"]) == (True, [], ["rm"], [])
    assert not [c.url for c in elm.fake.calls[n:] if "/ccm/" in c.url]  # quem não usa o EWM não depende dele
    for nome, args in (("elm_criar_wi", {"tipo": "ib", "titulo": "x"}), ("elm_listar_wi", {"dono": "joao"}),
                       ("elm_listar_wi", {"iteracao": "Sprint 1", "equipe": "bib"}), ("elm_ler_wi", {"id": 42}),
                       ("elm_transicao", {"id": 42, "alvo": "concluir"}), ("elm_lancar_horas", {"id": 42, "horas": 1}),
                       ("elm_comentar", {"id": 42, "texto_md": "x"}), ("elm_transicao", {"id": 42, "alvo": "assumir"}),
                       ("elm_horas", {"id": 42}), ("elm_ligar", {"wi": 42, "req": 1}), ("elm_backlog", {}), ("elm_iteracao", {"nome": "Sprint 9"})):
        e = falha(chamar(nome, projeto=projeto, **args))
        assert (e["codigo"], e.get("campo")) == ("config", "ccm"), (nome, e)
    assert not [c for c in elm.fake.calls[n:] if "/ccm/" in c.url]


def test_so_requisitos_sem_pasta_local(elm, projeto):
    _so(projeto, "rm", sem_pasta=True)
    assert ok(chamar("elm_status", projeto=projeto))["valido"]
    for nome, args in (("elm_sync", {"direcao": "plano"}), ("elm_listar_req_local", {})):
        assert falha(chamar(nome, projeto=projeto, **args))["campo"] == "rm.download"


def test_so_itens_de_trabalho(elm, projeto):
    _so(projeto, "ccm")
    d = ok(chamar("elm_status", projeto=projeto))
    assert d["valido"] and d["secoes"] == ["ccm"] and d["login"] == "joao"
    for nome, args in (("elm_buscar_req", {"texto": "x"}), ("elm_ler_req", {"id": 1}), ("elm_sync", {"direcao": "plano"}),
                       ("elm_listar_req_local", {})):
        e = falha(chamar(nome, projeto=projeto, **args))
        assert (e["codigo"], e["campo"]) == ("config", "rm"), nome


@pytest.mark.parametrize("dados", [{}, {"qm": {"nome": "T", "id": "_Q"}}])
def test_nem_um_nem_outro(elm, projeto, dados):
    Path(projeto, ".sabia/config/elm/pa_alfa.json").write_text(json.dumps(dados), "utf-8")
    d = ok(chamar("elm_status", projeto=projeto))
    assert not d["valido"] and d["faltando"] == ["ccm ou rm"]


def test_pa_incompleto_continua_dizendo_o_campo():
    assert prj.faltando({"rm": {"nome": "R", "id": "_R"}}) == ["rm.artefatos", "rm.componente", "rm.configuracao"]
    assert "ccm.id" in prj.faltando({"ccm": {"nome": "A"}})


def test_descobrir_so_o_pedido(elm):
    assert set(ok(chamar("elm_setup_descobrir", rm="zzz"))) == {"rm"}
    assert falha(chamar("elm_setup_descobrir"))["campo"] == "ccm"
