"""Casos de integração, privacidade e falhas recuperáveis, sem acesso à loja."""

import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

from busca_olist import api, demo
from busca_olist.relatorio import parse, process, read


class TesteRelatorio(unittest.TestCase):
    def test_pedidos_repetidos_usam_a_mesma_consulta(self):
        lookup = Mock(side_effect=demo.example)
        parsed = parse(demo.DEMO)
        result = process(parsed, lookup, lambda msg: None, threading.Event())
        self.assertEqual(lookup.call_count, 4)
        self.assertEqual([row[:4] for row in result], demo.DEMO[1:])
        self.assertEqual(result[0][-2], result[3][-2])

    def test_cancelamento_interrompe_antes_da_proxima_consulta(self):
        stop = threading.Event()
        stop.set()
        lookup = Mock()
        with self.assertRaises(api.Aviso):
            process(parse(demo.DEMO), lookup, print, stop)
        lookup.assert_not_called()

    def test_resumos_e_linhas_vazias(self):
        parsed = parse([["Nome", "Total"], ["", 9], ["Lia", 9], ["Total geral", 18]])
        self.assertEqual(parsed[3], {"lia": "Lia"})

    def test_demo_sem_rede_e_sem_sobrescrever_arquivo(self):
        with tempfile.TemporaryDirectory() as folder, patch("busca_olist.api.request_json") as request:
            a = demo.generate(Path(folder))
            b = demo.generate(Path(folder))
            request.assert_not_called()
            self.assertNotEqual(a, b)
            self.assertEqual(read(a), read(b))
            self.assertEqual(len(read(a)), 6)

    def test_csv_com_acentos_e_virgula_decimal(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pedidos.csv"
            path.write_bytes("Cliente;Total\nJoão;14,90\n".encode("cp1252"))
            self.assertEqual(read(path)[1], ["João", "14,90"])


class TesteAPI(unittest.TestCase):
    def setUp(self):
        self.client = api.Client("demo", "demo", threading.Event(), lambda msg: None)
        self.client.expires = float("inf")
        self.client.access = "teste"
        self.client.wait = Mock()

    def test_pagina_vazia_no_meio_nao_gera_sugestao(self):
        pag1 = {"itens": [{"nome": "Lia", "telefone": "12345678"}],
                "paginacao": {"offset": 0, "total": 2}}
        pag2 = {"itens": [], "paginacao": {"offset": 1, "total": 2}}
        with patch.object(self.client, "get", side_effect=[pag1, pag2]):
            self.assertEqual(self.client.lookup("Lia"), ("", "Consulta incompleta"))

    def test_nao_faz_correspondencia_parcial_ou_sem_acento(self):
        for name in ("João Silva", "Joao"):
            self.assertEqual(api.match("João", [{"nome": name, "telefone": "12345678"}])[0], "")

    def test_limite_de_requisicoes_repete_a_consulta(self):
        err = HTTPError(api.CONTACTS, 429, "", {"Retry-After": "12"}, None)
        empty = {"paginacao": {"total": 0}, "itens": []}
        with patch("busca_olist.api.request_json", side_effect=[err, empty]) as request:
            self.assertEqual(self.client.lookup("Lia"), ("", "Nome não encontrado"))
            self.client.wait.assert_any_call(12)
            self.assertEqual(request.call_count, 2)

    def test_token_expirado_renova_e_repete_uma_vez(self):
        self.client.refresh = "exemplo"
        err = HTTPError(api.CONTACTS, 401, "", {}, None)
        pages = [err, {"access_token": "novo"}, {"paginacao": {"total": 0}, "itens": []}]
        with patch("busca_olist.api.request_json", side_effect=pages) as request:
            self.client.lookup("Pessoa Exemplo")
            calls = [call.args[0] for call in request.call_args_list]
            self.assertEqual([r.get_method() for r in calls], ["GET", "POST", "GET"])
            self.assertEqual(urlsplit(calls[1].full_url).hostname, "accounts.tiny.com.br")
            self.assertEqual(calls[2].get_header("Authorization"), "Bearer novo")

    def test_falta_de_permissao_interrompe_a_consulta(self):
        err = HTTPError(api.CONTACTS, 403, "", {}, None)
        with patch("busca_olist.api.request_json", side_effect=err):
            with self.assertRaisesRegex(api.Aviso, "Contatos"):
                self.client.lookup("Lia")

    @unittest.skipUnless(os.name == "nt", "A proteção de chaves usa o Windows.")
    def test_armazenamento_apenas_no_perfil_windows(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "teste.bin"
            with patch.object(api, "SAVED", target):
                api.save_config("demo", "segredo de exemplo")
                self.assertNotIn(b"segredo de exemplo", target.read_bytes())
                self.assertEqual(api.load_config(), ["demo", "segredo de exemplo"])
