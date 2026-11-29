
from numbers import Integral
import numpy as np

from modelos.geradores import Gerador
from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos
from analise.limite_demanda import verificar_criterios


def avaliar_expansao(
    geradores_base,
    demanda_anual,
    novos_geradores,
    limite_eens=0.05,
    limite_lole=24.0
):
    """
    Avalia a confiabilidade de uma configuracao expandida.

    Usa enumeracao exata dos estados probabilisticos.
    """

    # Materializa as colecoes uma unica vez; aceita iteraveis/generators.
    novos_geradores = list(novos_geradores)
    geradores = list(geradores_base) + novos_geradores

    # Recalcula todos os estados possiveis
    estados = calcular_estados(geradores)

    # Calcula os indicadores anuais
    indices = calcular_indices_exatos(
        demanda_anual,
        estados
    )

    # Aplica os dois criterios de adequacao
    criterios = verificar_criterios(
        indices,
        limite_risco=limite_eens,
        limite_lole_h=limite_lole
    )

    potencia_adicional = sum(
        g.potencia_mw for g in novos_geradores
    )

    return {
        "quantidade_nova": len(novos_geradores),
        "potencia_adicional_mw": potencia_adicional,
        "potencia_total_mw": sum(
            g.potencia_mw for g in geradores
        ),
        **indices,
        **criterios
    }


def buscar_expansao_unidades_iguais(
    geradores_base,
    demanda_anual,
    quantidade,
    for_novo=0.05,
    potencia_maxima_mw=150,
    passo_mw=5
):
    """
    Busca a menor potencia por unidade para uma
    quantidade fixa de novos geradores identicos.

    As potencias sao testadas em incrementos inteiros
    definidos por passo_mw.

    Retorna None se nao encontrar expansao viavel.
    """

    if not isinstance(quantidade, Integral) or isinstance(quantidade, bool) or quantidade < 1:
        raise ValueError("Quantidade deve ser inteira positiva.")

    if not np.isfinite(for_novo) or not 0 <= for_novo <= 1:
        raise ValueError("FOR deve ser finito e estar entre 0 e 1.")

    if (not isinstance(passo_mw, Integral) or isinstance(passo_mw, bool)
            or not isinstance(potencia_maxima_mw, Integral)
            or isinstance(potencia_maxima_mw, bool)
            or passo_mw < 1 or potencia_maxima_mw < passo_mw):
        raise ValueError("Passo e potencia maxima devem ser inteiros positivos.")

    for potencia in range(
        passo_mw,
        potencia_maxima_mw + 1,
        passo_mw
    ):

        novos = [
            Gerador(
                nome=f"EXP_{i + 1}",
                potencia_mw=float(potencia),
                for_taxa=for_novo
            )
            for i in range(quantidade)
        ]

        resultado = avaliar_expansao(
            geradores_base,
            demanda_anual,
            novos
        )

        if resultado["adequado"]:
            resultado["potencia_unitaria_mw"] = potencia
            resultado["for_novo"] = for_novo
            return resultado

    return None


def selecionar_menor_capacidade(resultados, campo_quantidade="quantidade_nova"):
    """
    Seleciona a menor capacidade adicional entre cenarios adequados.

    Desempates, nesta ordem: menor LOLE, menor EENS normalizada,
    menor quantidade de unidades. FOR e um parametro do cenario,
    nao uma variavel de decisao tecnologica/comercial.
    Retorna None quando nao ha alternativa adequada.
    """
    viaveis = [r for r in resultados if r["adequado"]]
    if not viaveis:
        return None
    return min(
        viaveis,
        key=lambda r: (
            r["potencia_adicional_mw"],
            r["LOLE_h"],
            r["risco_energia"],
            r[campo_quantidade],
        ),
    )
