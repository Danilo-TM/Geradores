
"""Leitura do catalogo IEEE RTS-96."""

import csv

from itertools import dropwhile
from pathlib import Path
from numbers import Integral

from modelos.geradores_sequenciais import GeradorSequencial


_CSV = (
    Path(__file__).resolve().parent.parent
    / "dados"
    / "ieee_rts96_tabela6_geradores.csv"
)


def carregar_catalogo_rts96():

    with _CSV.open(
    encoding="utf-8-sig",
    newline=""
    ) as arquivo:

        # A primeira linha nao vazia contem os nomes das colunas.
        linhas = dropwhile(lambda linha: not linha.strip(), arquivo)
        leitor = csv.DictReader(linhas)
        catalogo = {}

        for linha in leitor:

            codigo = linha["codigo"]

            catalogo[codigo] = {
                "codigo": codigo,
                "tecnologia": linha["tecnologia"],

                "potencia_mw": float(
                    linha["potencia_mw"]
                ),

                "for_publicado": float(
                    linha["for_publicado"]
                ),

                "mttf_h": float(
                    linha["mttf_h"]
                ),

                "mttr_h": float(
                    linha["mttr_h"]
                ),

                "manutencao_programada_semanas_ano": int(
                    linha["manutencao_programada_semanas_ano"]
                )
            }

        return catalogo


def criar_unidades_rts96(codigo, quantidade=1):

    if not isinstance(codigo, str):
        raise ValueError("Codigo RTS-96 invalido.")

    if (
        not isinstance(quantidade, Integral)
        or isinstance(quantidade, bool)
        or quantidade < 1
    ):
        raise ValueError(
            "Quantidade deve ser inteiro positivo."
        )

    catalogo = carregar_catalogo_rts96()

    if codigo not in catalogo:
        raise ValueError(
            f"Unidade RTS-96 desconhecida: {codigo}"
        )

    item = catalogo[codigo]

    unidades = [
        GeradorSequencial(
            nome=f"{codigo}_{i + 1}",
            potencia_mw=item["potencia_mw"],
            mttf_h=item["mttf_h"],
            mttr_h=item["mttr_h"],
            fonte=(
                f"IEEE RTS-96 Tabela 6, "
                f"{codigo} {item['tecnologia']}"
            )
        )
        for i in range(quantidade)
    ]

    # Aceita pequenas diferencas de arredondamento
    # entre o FOR publicado e o calculado.
    diferenca = abs(
        unidades[0].for_equivalente
        - item["for_publicado"]
    )

    if diferenca > 5e-4:
        raise ValueError(
            "FOR inconsistente no catalogo RTS-96."
        )

    return unidades
