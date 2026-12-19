"""Várias equipes no mesmo pa (ccm.equipes): cada uma com o time, o backlog e as sprints dela."""
import json
import os

import pytest
from conftest import SERVER as S, chamar, xml
from elm_fake import Elm

from mcp_elm import projeto as prj

BACKLOG = "com.ibm.team.apt.plantype.product.backlog"


@pytest.fixture
def elm(fake):
    return Elm(fake)


def elm_dono(elm, plano):
    return elm.donos.get(plano, "_TA")


def ok(r):
    assert r["ok"], r
    return r["dados"]


def falha(r):
    assert not r["ok"], r
    return r["erro"]


def _arq(projeto):
    return os.path.join(projeto, ".sabia/config/elm/pa_alfa.json")


def _ler(projeto):
    with open(_arq(projeto), encoding="utf-8") as f:
        return json.load(f)


def _gravar(projeto, pa):
    with open(_arq(projeto), "w", encoding="utf-8") as f:
        json.dump(pa, f)


def _backlog(id_, plano):
    return {"nome": "Backlog", "id": id_, "plano": {"nome": "Backlog", "id": plano}}


@pytest.fixture
def duas(elm, projeto):
    """cor e pag, cada uma na sua timeline, as duas com <base>/Backlog e a cor com a 2026/Sprint 7."""
    pa = _ler(projeto)
    time_ = pa["ccm"].pop("time")
    pa["ccm"].pop("iteracoes")
    pa["ccm"]["equipes"] = {
        "cor": {"time": time_, "backlog": _backlog("_BC", "_PBC")},
        "pag": {"time": {"nome": "Time P", "id": "_TP", "categoria": {"nome": "Cat P", "id": "_CP"}}, "backlog": _backlog("_BP", "_PBP")}}
    _gravar(projeto, pa)
    elm.topo = [("Base Cor", "_BASEC")]
    elm.filhos["_BASEC"] = [("Backlog", "_BC"), ("2026", "_AC")]
    elm.filhos["_AC"] = [("Sprint 7", "_S7C")]
    elm.filhos["_BASEP"] = [("Backlog", "_BP")]
    tl = "".join(f"<jp:timeline><jp:url>{S}/ccm/process/project-areas/_PA1/timelines/{i}</jp:url><jp:iterations-url>{S}/ccm/tl/{u}</jp:iterations-url></jp:timeline>"
                 for i, u in (("_TL1", "its"), ("_TL2", "its2")))
    elm.r[("GET", S + "/ccm/process/project-areas/_PA1/timelines")] = xml(
        f'<jp:timelines xmlns:jp="http://jazz.net/xmlns/prod/jazz/process/1.0/">{tl}</jp:timelines>')
    elm.r[("GET", S + "/ccm/tl/its2")] = lambda req: elm._its([("Base Pag", "_BASEP")])
    elm.planos += [("Backlog", "_PBC", BACKLOG, "_BC")]
    return elm


def test_criar_usa_a_categoria_e_o_backlog_da_equipe(duas, projeto):
    d = ok(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x", iteracao="backlog", equipe="PAG"))
    assert d["valores_usados"]["categoria"] == "Cat P" and "iterations/_BP" in duas.criado and "_CP" in duas.criado
    ok(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x", iteracao="backlog", equipe="cor"))
    assert "iterations/_BC" in duas.criado and "_C1" in duas.criado


def test_sem_equipe_ou_com_outra_nada_e_gravado(duas, projeto):
    for tool, args in (("elm_criar_wi", {"tipo": "tarefa", "titulo": "x"}), ("elm_iteracao", {"nome": "2026/Sprint 7"}), ("elm_backlog", {}),
                       ("elm_listar_wi", {"iteracao": "backlog"}), ("elm_horas", {"iteracao": "backlog"}), ("elm_atualizar_wi", {"ids": [1], "iteracao": "backlog"})):
        e = falha(chamar(tool, projeto=projeto, **args))
        assert (e["codigo"], e["campo"]) == ("entrada", "equipe") and "cor, pag" in e["detalhe"], tool
        assert falha(chamar(tool, projeto=projeto, equipe="xyz", **args))["campo"] == "equipe"
    assert prj.carregar(projeto)["ccm"]["nome"]  # o que é do id do item não pede a equipe


def test_a_sprint_de_outra_equipe_nunca_serve(duas, projeto):
    assert falha(chamar("elm_listar_wi", projeto=projeto, iteracao="2026/Sprint 7", equipe="pag"))["codigo"] == "nao_encontrado"
    ok(chamar("elm_listar_wi", projeto=projeto, iteracao="2026/Sprint 7", equipe="cor"))
    d = ok(chamar("elm_iteracao", projeto=projeto, nome="2026/Sprint 7", inicio="2026-12-07", fim="2026-12-18", equipe="pag"))
    assert d["criados"][:2] == ["2026", "Sprint 7"] and d["id"] != "_S7C"
    assert ok(chamar("elm_iteracao", projeto=projeto, nome="2026/Sprint 7", equipe="cor"))["id"] == "_S7C"
    eqs = _ler(projeto)["ccm"]["equipes"]
    assert [eqs[s]["iteracoes"]["2026/Sprint 7"]["id"] for s in ("cor", "pag")] == ["_S7C", d["id"]]
    assert "iteracoes" not in _ler(projeto)["ccm"]


def test_backlog_da_equipe(duas, projeto):
    pa = _ler(projeto)
    del pa["ccm"]["equipes"]["pag"]["backlog"]
    _gravar(projeto, pa)
    for tool, args in (("elm_criar_wi", {"tipo": "tarefa", "titulo": "x", "iteracao": "2026/Sprint 7"}), ("elm_iteracao", {"nome": "2026/Sprint 7", "inicio": "2026-12-07"})):
        assert falha(chamar(tool, projeto=projeto, equipe="pag", **args))["campo"] == "ccm.equipes.pag.backlog"
    assert ok(chamar("elm_backlog", projeto=projeto, equipe="pag")) == {"atual": None, "candidatos": []}  # o plano da cor não é oferecido
    assert falha(chamar("elm_backlog", projeto=projeto, equipe="pag", plano="_PBC"))["campo"] == "plano"
    assert falha(chamar("elm_backlog", projeto=projeto, equipe="pag", nome="Backlog"))["campo"] == "pai"
    d = ok(chamar("elm_backlog", projeto=projeto, equipe="pag", nome="Backlog", pai="Base Pag"))
    assert d["id"] == "_BP" and d["criados"] == ["Backlog"] and elm_dono(duas, d["plano"]["id"]) == "_TP"  # o plano é do time dela
    ccm = _ler(projeto)["ccm"]
    assert ccm["equipes"]["pag"]["backlog"]["id"] == "_BP" and ccm["equipes"]["cor"]["backlog"]["id"] == "_BC" and "backlog" not in ccm


def test_uma_equipe_dispensa_o_parametro_e_o_formato_anterior_continua(elm, projeto):
    e = falha(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x", equipe="cor"))
    assert (e["codigo"], e["campo"]) == ("config", "ccm.equipes")  # formato anterior com a sigla: converter
    ok(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x"))
    pa = _ler(projeto)
    ccm = pa["ccm"]
    ccm["equipes"] = {"cor": {k: ccm.pop(k) for k in ("time", "iteracoes")}}
    _gravar(projeto, pa)
    ok(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x", iteracao="Sprint 1"))
    d = ok(chamar("elm_status", projeto=projeto))
    assert d["equipes"] == ["cor"] and d["valido"]


def test_schema_recusa_os_dois_formatos_juntos_e_aponta_o_campo(projeto):
    pa = _ler(projeto)
    pa["ccm"]["equipes"] = {"cor": {"time": pa["ccm"]["time"]}}
    assert prj.faltando(pa) == ["ccm.iteracoes", "ccm.time"]
    for k in ("time", "iteracoes"):
        del pa["ccm"][k]
    assert prj.faltando(pa) == []
    pa["ccm"]["equipes"] = {"cor": {}}
    assert prj.faltando(pa) == ["ccm.equipes.cor.time"]
    pa["ccm"]["equipes"] = {"COR": {"time": {"nome": "T", "id": "_T", "categoria": {"nome": "C", "id": "_C"}}}}
    assert prj.faltando(pa) == ["ccm.equipes"]
    del pa["ccm"]["equipes"]
    assert prj.faltando(pa) == ["ccm.time"]


def test_sprint_com_a_meta_no_nome_e_a_mesma_sprint(duas, projeto):
    duas.filhos["_AC"] = [("Sprint 7 - Exportar", "_S7C"), ("Sprint 70 - Outra", "_S70")]
    assert ok(chamar("elm_iteracao", projeto=projeto, nome="2026/Sprint 7", inicio="2026-12-07", equipe="cor"))["id"] == "_S7C"
    assert duas.filhos["_AC"] == [("Sprint 7 - Exportar", "_S7C"), ("Sprint 70 - Outra", "_S70")]  # não criou outra
    pa = _ler(projeto)
    pa["ccm"]["equipes"]["cor"].pop("iteracoes")
    _gravar(projeto, pa)
    ok(chamar("elm_criar_wi", projeto=projeto, tipo="tarefa", titulo="x", iteracao="2026/Sprint 7", equipe="cor"))
    assert "iterations/_S7C" in duas.criado
    duas.filhos["_AC"].append(("Sprint 7 - Repetida", "_S7D"))  # duas candidatas: nunca escolhe nem cria
    for tool, args in (("elm_listar_wi", {"iteracao": "2026/Sprint 7"}), ("elm_iteracao", {"nome": "2026/Sprint 7", "inicio": "2026-12-07"})):
        e = falha(chamar(tool, projeto=projeto, equipe="cor", **args))
        assert e["codigo"] == "entrada" and "ambígua" in e["detalhe"]
    duas.filhos["_AC"].append(("Sprint 7", "_S7"))  # a de nome igual vem antes
    assert ok(chamar("elm_iteracao", projeto=projeto, nome="2026/Sprint 7", equipe="cor"))["id"] == "_S7"


@pytest.mark.parametrize("sigla, vale", [("cor", True), ("cob2", True), ("cobranca20", True), ("123", True),
                                         ("co", False), ("cobrancas20", False), ("COR", False), ("co-r", False)])
def test_sigla_de_3_a_10_letras_e_numeros_em_minusculas(projeto, sigla, vale):
    pa = _ler(projeto)
    pa["ccm"].pop("iteracoes", None)
    pa["ccm"].pop("backlog", None)
    pa["ccm"]["equipes"] = {sigla: {"time": pa["ccm"].pop("time")}}
    assert prj._VALIDADOR.is_valid(pa) is vale
