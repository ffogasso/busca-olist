import queue
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from urllib.request import build_opener, ProxyHandler
from unittest.mock import patch
from busca_olist import fluxo as app
from busca_olist.relatorio import parse, read, process, write
from busca_olist import api
from openpyxl import load_workbook


class Teste(unittest.TestCase):
    def setUp(self):
        self.stop = threading.Event()
        self.client = api.Client("teste", "teste", self.stop, lambda m: None)

    def test_oauth_local(self):

        def browser(link):
            params = parse_qs(urlsplit(link).query)
            assert params["redirect_uri"] == [api.REDIRECT]
            assert params["code_challenge_method"] == ["S256"]

            def send():
                with build_opener(ProxyHandler({})).open(api.REDIRECT + "?state=" + params["state"][0] + "&code=ficticio", timeout=5) as res:
                    self.assertEqual(res.status, 200)
            threading.Thread(target=send).start()
            return True
        with patch("busca_olist.api.webbrowser.open", browser), patch("busca_olist.api.request_json", return_value={"access_token": "ok"}) as req:
            self.client.connect()
            self.assertEqual(self.client.access, "ok")
            self.assertIn(b"code=ficticio", req.call_args.args[0].data)

    def test_paginas(self):

        def page(offset, name):
            return {"itens": [{"nome": name, "telefone": "(00) 1234-0000"}], "paginacao": {"offset": offset, "total": 2}}
        with patch.object(self.client, "get", side_effect=[page(0, "Ana"), page(1, "ANA")]):
            self.assertEqual(self.client.lookup("Ana"), ("", "Nome repetido"))
        with patch.object(self.client, "get", side_effect=[page(0, "Ana Lima"), page(1, "ANA")]):
            self.assertEqual(self.client.lookup("Ana")[0], "(00) 1234-0000")
        with patch.object(self.client, "get", return_value={"itens": [], "paginacao": {"offset": 0, "total": 0}}):
            self.assertEqual(self.client.lookup("Ana")[0], "")

    def test_get(self):
        self.client.expires = float("inf")
        self.client.access = "teste"
        with patch("busca_olist.api.request_json", return_value={"itens": [{"nome": "João N", "telefone": "0000-1234", "celular": "+55 00 90000-0001"}], "paginacao": {"offset": 0, "total": 1}}) as req:
            self.assertEqual(self.client.lookup("JOÃO N")[0], "+55 00 90000-0001")
            request = req.call_args.args[0]
            self.assertEqual(request.get_method(), "GET")
            self.assertEqual(parse_qs(urlsplit(request.full_url).query)["nome"], ["JOÃO N"])

    def test_arquivos(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "vendas.csv"
            path.write_text("Nome;Pedido;Frete;Total\nAna Teste;30;0;30\nJoana Exemplo;20;0;20\nJoana   Exemplo;40;5;45\nTotal Geral;90;5;95", encoding="utf-8-sig")
            header, idx, rows, names = parsed = parse(read(path))
            self.assertEqual(len(names), 2)
            answers = process(parsed, app.example, lambda s: None, self.stop)
            self.assertEqual(answers[0][-1], "Nome repetido")
            self.assertEqual(answers[1][-2], answers[2][-2])
            self.assertFalse(answers[3][-2])
            answers[0][0] = "=2+2"
            out = write(path, header, answers)
            self.assertEqual(read(out)[1:], [tuple(v or None for v in row) for row in answers])
            self.assertEqual(load_workbook(out).active["A2"].data_type, "s")
            q = queue.Queue()
            app.run(q, self.stop, Path(d) / "demo.xlsx", True, "", "", "", "", False)
            records = list(q.queue)
            self.assertEqual(records[-1][0], "done")
            self.assertEqual(records[-1][1][1:3], (5, 2))
            result = read(records[-1][1][0])
            self.assertEqual([list(r[:4]) for r in result], app.DEMO)
            self.assertEqual(result[5][-1], "Sem número válido")
            self.assertEqual(result[3][-1], "Nome não encontrado")

    def test_cabecalho(self):
        self.assertEqual(parse([["título"], ["Vendas", "Pessoa"], [100, "Aline"]], "B", "2")[3], {"aline": "Aline"})
        with self.assertRaises(api.Aviso):
            parse([["Sem títulos"]])
        self.assertEqual(api.match("Lia", [{"nome": "Lia", "celular": "***0000"}])[0], "")
        self.assertEqual(api.match("Lia", [{"nome": "Lia", "situacao": "I", "celular": "(00) 90123-1234"}])[0], "")


if __name__ == "__main__":
    unittest.main()
