"""Entrada da interface gráfica e da demonstração offline."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Busca Olist para relatórios de pedidos")
    parser.add_argument("--demo", action="store_true", help="Usa apenas dados fictícios.")
    parser.add_argument("--saida", type=Path, help="Pasta para o resultado da demonstração.")
    args = parser.parse_args()
    if args.demo:
        from .demo import generate

        result = generate(args.saida or Path("saida"))
        print(f"Exemplo gerado em {result.resolve()}")
    elif args.saida:
        parser.error("Use --saida junto com --demo")
    else:
        from .gui import main as launch

        launch()


if __name__ == "__main__":
    main()
