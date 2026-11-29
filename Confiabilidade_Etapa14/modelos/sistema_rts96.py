
"""Parque gerador de uma area do IEEE RTS-96."""

from modelos.parametros_rts96 import criar_unidades_rts96


# Quantidades de cada grupo do sistema de referencia.
QUANTIDADES_RTS96 = {
    "U12": 5,
    "U20": 4,
    "U50": 6,
    "U76": 4,
    "U100": 3,
    "U155": 4,
    "U197": 3,
    "U350": 1,
    "U400": 2
}


def criar_parque_rts96():
    """
    Cria as 32 unidades geradoras de uma area
    do IEEE RTS-96.

    Utiliza MTTF e MTTR do catalogo local.
    """

    geradores = []

    for codigo, quantidade in QUANTIDADES_RTS96.items():

        unidades = criar_unidades_rts96(
            codigo,
            quantidade=quantidade
        )

        geradores.extend(unidades)

    if len(geradores) != 32:
        raise RuntimeError(
            "O parque RTS-96 deve possuir 32 unidades."
        )

    capacidade = sum(
        g.potencia_mw for g in geradores
    )

    if abs(capacidade - 3405.0) > 1e-9:
        raise RuntimeError(
            "Capacidade instalada RTS-96 inconsistente."
        )

    return geradores
