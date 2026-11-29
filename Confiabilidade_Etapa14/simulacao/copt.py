
"""Distribuicao probabilistica de capacidade disponivel.

Calcula os indices exatos de adequacao da geracao
sem enumerar explicitamente todas as combinacoes
individuais dos geradores.
"""

from collections import defaultdict
from decimal import Decimal, InvalidOperation
from numbers import Integral

import numpy as np


def potencia_em_passos(potencia_mw, escala):
    """Converte MW em passos inteiros, sem arredondar a capacidade."""
    if isinstance(escala, bool) or not isinstance(escala, Integral) or escala not in (1, 10, 100, 1000):
        raise ValueError("Escala deve ser 1, 10, 100 ou 1000 passos/MW.")
    try:
        valor = Decimal(str(potencia_mw)) * int(escala)
    except (InvalidOperation, ValueError) as erro:
        raise ValueError("Potencia invalida.") from erro
    if not valor.is_finite() or valor <= 0 or valor != valor.to_integral_value():
        raise ValueError("Potencia positiva deve ser representavel na escala, sem arredondamento.")
    return int(valor)


def escolher_escala(geradores):
    """Menor escala decimal exata ate 1 kW (0,001 MW)."""
    geradores = list(geradores)
    if not geradores:
        raise ValueError("Lista de geradores vazia.")
    for escala in (1, 10, 100, 1000):
        try:
            for g in geradores:
                potencia_em_passos(g.potencia_mw, escala)
        except ValueError:
            continue
        return escala
    raise ValueError("Potencias invalidas ou com precisao superior a 1 kW. Revise os dados de origem.")


def for_do_gerador(gerador):
    """FOR em fracao, para ambos os modelos de gerador."""
    q = float(gerador.for_equivalente if hasattr(gerador, "for_equivalente") else gerador.for_taxa)
    if not np.isfinite(q) or not 0 <= q <= 1:
        raise ValueError("FOR invalido.")
    return q


def construir_copt_passos(geradores, escala=None):
    """Distribuicao esparsa indexada por passos inteiros de capacidade."""
    geradores = list(geradores)
    if not geradores:
        raise ValueError("Lista de geradores vazia.")
    if escala is None:
        escala = escolher_escala(geradores)
    distribuicao = {0: 1.0}
    for gerador in geradores:
        potencia = potencia_em_passos(gerador.potencia_mw, escala)
        q = for_do_gerador(gerador)
        nova = defaultdict(float)
        for capacidade, probabilidade in distribuicao.items():
            if q > 0:
                nova[capacidade] += probabilidade * q
            if q < 1:
                nova[capacidade + potencia] += probabilidade * (1 - q)
        distribuicao = nova
    total = sum(distribuicao.values())
    if not np.isclose(total, 1.0, rtol=0, atol=1e-10):
        raise RuntimeError("Probabilidades da COPT nao somam 1.")
    return {c: p / total for c, p in sorted(distribuicao.items()) if p > 0}, escala


def construir_copt(geradores, escala=None):
    """Retorna capacidade em MW -> probabilidade, com precisao ate 1 kW.

    Nao arredonda potencias. Unidades independentes de dois estados.
    """
    distribuicao, escala = construir_copt_passos(geradores, escala)
    return {c / escala: p for c, p in distribuicao.items()}


def calcular_indices_exatos_copt(
    demanda_mw,
    geradores,
    delta_h=1.0
):
    """
    Calcula LOLP, LOLE, EDNS e EENS por COPT.

    A demanda deve ser uma serie de valores
    nao negativos, em MW.

    delta_h representa a duracao de cada amostra.
    """

    demanda = np.asarray(
        demanda_mw,
        dtype=float
    )

    if (
        demanda.ndim != 1
        or demanda.size == 0
        or not np.all(np.isfinite(demanda))
        or np.any(demanda < 0)
    ):
        raise ValueError("Demanda invalida.")

    if (
        not np.isfinite(delta_h)
        or delta_h <= 0
    ):
        raise ValueError("delta_h invalido.")

    distribuicao = construir_copt(geradores)

    capacidades = np.array(
        list(distribuicao.keys()),
        dtype=float
    )

    probabilidades = np.array(
        list(distribuicao.values()),
        dtype=float
    )

    # Probabilidades acumuladas.
    prob_acumulada = np.concatenate([
        [0.0],
        np.cumsum(probabilidades)
    ])

    # Soma acumulada de capacidade ponderada.
    capacidade_ponderada = np.concatenate([
        [0.0],
        np.cumsum(
            capacidades * probabilidades
        )
    ])

    # Busca os estados nos quais a capacidade
    # disponivel e MENOR que a demanda.
    #
    # Se capacidade == demanda, nao ha deficit.
    indices = np.searchsorted(
        capacidades,
        demanda,
        side="left"
    )

    prob_deficit = prob_acumulada[indices]

    # E[max(D - G, 0)] por hora.
    deficit_esperado = (
        demanda * prob_deficit
        - capacidade_ponderada[indices]
    )

    # Elimina pequenos residuos numericos negativos.
    deficit_esperado = np.maximum(
        deficit_esperado,
        0.0
    )

    horas_periodo = demanda.size * delta_h

    lole = float(
        np.sum(prob_deficit) * delta_h
    )

    eens = float(
        np.sum(deficit_esperado) * delta_h
    )

    energia_demandada = float(
        np.sum(demanda) * delta_h
    )

    return {
        "LOLP": lole / horas_periodo,
        "LOLE_h": lole,
        "EDNS_mw": eens / horas_periodo,
        "EENS_mwh": eens,
        "energia_demandada_mwh": energia_demandada,
        "risco_energia": (
            eens / energia_demandada
            if energia_demandada > 0
            else 0.0
        ),
        "estados_copt": len(distribuicao)
    }
