
"""Reconstrucao da demanda cronologica IEEE RTS-96."""

from pathlib import Path
import re

import numpy as np


PASTA_RTS = (
    Path(__file__).resolve().parent.parent
    / "dados"
    / "rts96"
)

DIAS = [
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday"
]


def _ler_semanas():
    """Le os 52 percentuais de pico semanal."""

    arquivo = PASTA_RTS / "Table-02.txt"

    semanas = {}

    for linha in arquivo.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        partes = linha.split()

        if len(partes) != 2:
            continue

        if not partes[0].isdigit():
            continue

        semana = int(partes[0])
        percentual = float(partes[1])

        semanas[semana] = percentual

    if set(semanas) != set(range(1, 53)):
        raise ValueError(
            "Tabela 2 deve conter 52 semanas."
        )

    return semanas


def _ler_dias():
    """Le os percentuais de pico diario."""

    arquivo = PASTA_RTS / "Table-03.txt"

    dias = {}

    for linha in arquivo.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        partes = linha.split()

        if (
            len(partes) == 2
            and partes[0] in DIAS
        ):
            dias[partes[0]] = float(partes[1])

    if set(dias) != set(DIAS):
        raise ValueError(
            "Tabela 3 deve conter os 7 dias."
        )

    return dias


def _ler_horas():
    """
    Retorna matriz 24 x 6.

    Colunas:
    0 - Inverno, dia util
    1 - Inverno, fim de semana
    2 - Verao, dia util
    3 - Verao, fim de semana
    4 - Primavera/outono, dia util
    5 - Primavera/outono, fim de semana
    """

    arquivo = PASTA_RTS / "Table-04.txt"

    perfis = []

    for linha in arquivo.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        # O arquivo original separa suas
        # colunas com dois ou mais espacos.
        partes = re.split(
            r"\s{2,}",
            linha.strip()
        )

        if len(partes) != 7:
            continue

        try:
            percentuais = [
                float(v) for v in partes[1:]
            ]
        except ValueError:
            continue

        perfis.append(percentuais)

    matriz = np.asarray(
        perfis,
        dtype=float
    )

    if matriz.shape != (24, 6):
        raise ValueError(
            "Tabela 4 deve possuir matriz 24 x 6."
        )

    return matriz


def _estacao(semana):
    """Identifica a estacao conforme o RTS-96."""

    if semana <= 8 or semana >= 44:
        return 0  # Inverno

    if 18 <= semana <= 30:
        return 1  # Verao

    return 2  # Primavera/outono


def criar_demanda_rts96(
    pico_anual_mw=2850.0,
    completar_ano=False
):
    """
    Constroi 52 semanas cronologicas de demanda.

    52 x 7 x 24 = 8736 horas.

    O pico pode ser reescalado para estudar
    sistemas reduzidos com o mesmo perfil relativo.
    """

    pico = float(pico_anual_mw)

    if not np.isfinite(pico) or pico <= 0:
        raise ValueError(
            "Pico anual deve ser finito e positivo."
        )

    semanas = _ler_semanas()
    dias = _ler_dias()
    horas = _ler_horas()

    demanda = []

    for semana in range(1, 53):

        percentual_semana = (
            semanas[semana] / 100
        )

        estacao = _estacao(semana)

        for indice_dia, nome_dia in enumerate(DIAS):

            percentual_dia = (
                dias[nome_dia] / 100
            )

            fim_semana = indice_dia >= 5

            coluna = (
                2 * estacao + int(fim_semana)
            )

            for hora in range(24):

                percentual_hora = (
                    horas[hora, coluna] / 100
                )

                carga = (
                    pico
                    * percentual_semana
                    * percentual_dia
                    * percentual_hora
                )

                demanda.append(carga)

    resultado = np.asarray(
        demanda,
        dtype=float
    )

    if resultado.size != 8736:
        raise RuntimeError(
            "Quantidade de horas inesperada."
        )

        if not np.all(np.isfinite(resultado)):
            raise RuntimeError(
            "Curva gerada contem valores invalidos."
        )

# ==========================================
# COMPLEMENTACAO DO ANO CIVIL
# ==========================================

    if completar_ano:

        # Reproduz o primeiro dia da curva
        # como o dia adicional do ano.
        dia_adicional = resultado[:24].copy()

        resultado = np.concatenate(
            [resultado, dia_adicional]
        )

        if resultado.size != 8760:
            raise RuntimeError(
                "Ano complementado deve conter 8760 horas."
            )

    return resultado
