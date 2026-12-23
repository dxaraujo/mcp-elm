import socket

from mcp_elm import http


def test_conexao_tenta_ipv4_antes_do_ipv6(monkeypatch):
    infos = [(socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("2804::1", 443, 0, 0)),
             (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("200.0.0.1", 443))]
    monkeypatch.setattr(http.socket, "getaddrinfo", lambda *a, **k: infos)
    tentados = []

    def conectar(address, *args, **kwargs):
        tentados.append(address[0])
        if address[0] == "200.0.0.1":
            raise OSError("recusado")
        return "sock"

    monkeypatch.setattr(http, "_create_connection", conectar)
    assert http._ipv4_primeiro(("alm.exemplo", 443)) == "sock"
    assert tentados == ["200.0.0.1", "2804::1"]  # IPv4 primeiro; o IPv6 ainda serve se o IPv4 falhar
