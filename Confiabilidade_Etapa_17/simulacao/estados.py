
from itertools import product
from collections import defaultdict


def calcular_estados(geradores):
    """
    Calcula todas as combinações possíveis dos geradores
    e suas probabilidades exatas.
    """

    estados = []

    # False = indisponível; True = disponível
    combinacoes = product(
        [False, True], repeat=len(geradores)
    )

    for combinacao in combinacoes:

        potencia_total = 0.0
        probabilidade = 1.0

        for gerador, disponivel in zip(
            geradores, combinacao
        ):

            if disponivel:
                potencia_total += gerador.potencia_mw
                probabilidade *= gerador.disponibilidade
            else:
                probabilidade *= gerador.for_taxa

        estados.append({
            "combinacao": combinacao,
            "potencia_mw": potencia_total,
            "probabilidade": probabilidade
        })

    return estados


def agrupar_estados(estados):
    """
    Agrupa estados que possuem a mesma
    potência disponível.
    """

    distribuicao = defaultdict(float)

    for estado in estados:
        potencia = estado["potencia_mw"]
        distribuicao[potencia] += estado["probabilidade"]

    return dict(sorted(distribuicao.items()))