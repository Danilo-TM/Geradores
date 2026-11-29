"""Entrada do projeto — preparacao da etapa 14 (ONS/Tefe)."""
from pathlib import Path
import csv

RAIZ = Path(__file__).resolve().parent


def main():
    manifesto = RAIZ / "dados/ons/fontes.csv"
    with manifesto.open(encoding="utf-8-sig", newline="") as f:
        fontes = list(csv.DictReader(f))
    print("=== PROJETO CONFIABILIDADE — ETAPA 14 ===")
    print("Sistema-alvo: Tefe (AM)")
    print(f"Recursos ONS registrados: {len(fontes)}")
    print("Catalogo de expansao: 8 modelos selecionados, faixa admissivel de 1 a 10 MW por unidade.")
    print("Consulte dados/ons/README.md para coleta e registro de fontes.")
    print("A simulacao de Tefe depende de dados locais e catalogo validados.")
    print("Referencias reproduziveis: python -m scripts.comparar_expansoes_rts96")
    print("Experimento controlado: python -m scripts.comparar_distribuicao_potencia")


if __name__ == "__main__":
    main()
