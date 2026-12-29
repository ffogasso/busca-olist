"""Exemplo reproduzível que não usa a conta da loja."""

from pathlib import Path
from threading import Event

from .api import match
from .relatorio import parse, process, write

DEMO = [
    ["Nome", "Valor do pedido", "Frete", "Total"],
    ["Joana Exemplo", 80, 15, 95],
    ["ANA TESTE", 120, 10, 130],
    ["Beto Modelo", 50, 0, 50],
    ["Joana Exemplo", 10, 2, 12],
    ["Lua Modelo", 90, 0, 90],
]

CONTACTS = [
    {"nome": "Joana Exemplo", "celular": "(00) 90000-0001"},
    {"nome": "Ana Teste", "telefone": "(00) 0000-0002"},
    {"nome": "Ana Teste", "telefone": "(00) 0000-0003"},
    {"nome": "Lua Modelo"},
]


def example(name):
    return match(name, CONTACTS)


def generate(folder: Path) -> Path:
    """Executa o mesmo processamento da interface com contatos fictícios."""
    folder.mkdir(parents=True, exist_ok=True)
    parsed = parse(DEMO)
    result = process(parsed, example, print, Event())
    return write(folder / "Exemplo.xlsx", parsed[0], result)
