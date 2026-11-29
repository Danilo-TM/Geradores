
import numpy as np


def calcular_indices_exatos(demanda_mw, estados, delta_h=1.0):
    """
    Calcula os índices de confiabilidade por enumeração
    exata dos estados probabilísticos de geração.

    demanda_mw: vetor com as demandas de cada intervalo.
    estados: lista obtida por calcular_estados().
    delta_h: duração de cada intervalo, em horas.
    """

    demanda = np.asarray(demanda_mw, dtype=float)

    if demanda.ndim != 1 or demanda.size == 0:
        raise ValueError("A demanda deve ser um vetor não vazio.")

    if not np.all(np.isfinite(demanda)) or np.any(demanda < 0):
        raise ValueError("A demanda deve ser finita e não negativa.")

    if not np.isfinite(delta_h) or delta_h <= 0:
        raise ValueError("delta_h deve ser finito e positivo.")

    if not estados:
        raise ValueError("A lista de estados está vazia.")

    # Potência e probabilidade de cada estado de geração.
    geracoes = np.array([
        e["potencia_mw"] for e in estados
    ], dtype=float)

    probabilidades = np.array([
        e["probabilidade"] for e in estados
    ], dtype=float)

    if not np.all(np.isfinite(geracoes)) or np.any(geracoes < 0):
        raise ValueError("As potências dos estados devem ser finitas e não negativas.")

    if (not np.all(np.isfinite(probabilidades))
            or np.any(probabilidades < 0)
            or np.any(probabilidades > 1)
            or not np.isclose(probabilidades.sum(), 1.0, rtol=0, atol=1e-10)):
        raise ValueError("As probabilidades devem estar entre 0 e 1 e somar 1.")

    # Matriz: linhas = horas; colunas = estados.
    # Cada célula contém o déficit de potência (MW).
    deficits = np.maximum(
        demanda[:, None] - geracoes[None, :],
        0.0
    )

    # Probabilidade de haver déficit em cada hora.
    prob_deficit_hora = (
        (deficits > 0) @ probabilidades
    )

    # Potência esperada não suprida em cada hora (MW).
    edns_hora = deficits @ probabilidades

    horas_totais = demanda.size * delta_h

    # Índices para todo o período.
    lolp = np.mean(prob_deficit_hora)
    lole = np.sum(prob_deficit_hora) * delta_h
    edns = np.mean(edns_hora)
    eens = np.sum(edns_hora) * delta_h

    energia_demandada = np.sum(demanda) * delta_h

    risco_energia = (
        eens / energia_demandada
        if energia_demandada > 0 else 0.0
    )

    return {
        "LOLP": float(lolp),
        "LOLE_h": float(lole),
        "EDNS_mw": float(edns),
        "EENS_mwh": float(eens),
        "energia_demandada_mwh": float(energia_demandada),
        "risco_energia": float(risco_energia)
    }
