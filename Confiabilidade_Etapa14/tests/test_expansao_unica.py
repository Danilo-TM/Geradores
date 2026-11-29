
"""Testes da expansao unica do IEEE RTS-96.

Metodologia atual:

Alternativa A:
    Geracao concentrada, com metade inteira
    da quantidade de unidades da alternativa B,
    buscando a potencia adicional mais proxima.

Alternativa B:
    Maior horizonte de adequacao, com menor
    potencia adicional como desempate.
"""

from collections import Counter

import numpy as np
import pytest

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96
from modelos.parametros_rts96 import criar_unidades_rts96

from simulacao.copt import (
    construir_copt,
    calcular_indices_exatos_copt
)

from analise.horizonte import avaliar_horizonte

from analise.expansao_unica import (
    _copt_densa,
    _adicionar_unidade,
    _preparar_perfil,
    _indices_preparados,
    selecionar_expansoes,
    criar_parque_expandido
)


# ==========================================
# CONFIGURACAO DO CENARIO DE REFERENCIA
# ==========================================

@pytest.fixture(scope="module")
def cenario():
    """Parque completo e curva anual do RTS-96."""

    geradores = criar_parque_rts96()

    demanda = criar_demanda_rts96(
        pico_anual_mw=2850.0,
        completar_ano=True
    )

    return geradores, demanda


# ==========================================
# TESTE 1 - CONVOLUCAO PROBABILISTICA
# ==========================================

def test_convolucao_reproduz_copt(cenario):
    """Adicionar uma unidade deve reproduzir a COPT."""

    geradores, _ = cenario

    unidade = criar_unidades_rts96(
        "U20",
        quantidade=1
    )[0]

    distribuicao = _copt_densa(geradores)

    nova = _adicionar_unidade(
        distribuicao,
        int(unidade.potencia_mw),
        unidade.for_equivalente
    )

    referencia = construir_copt(
        geradores + [unidade]
    )

    # Probabilidade total deve permanecer igual a 1.
    assert np.sum(nova) == pytest.approx(1.0)

    # Compara todos os estados, incluindo os de
    # probabilidade nula.
    for capacidade in range(len(nova)):

        probabilidade_esperada = referencia.get(
            capacidade,
            0.0
        )

        assert nova[capacidade] == pytest.approx(
            probabilidade_esperada,
            abs=1e-12
        )


# ==========================================
# TESTE 2 - INDICES RAPIDOS E COPT
# ==========================================

def test_indices_rapidos_reproduzem_copt(cenario):
    """O calculo otimizado deve reproduzir a COPT."""

    geradores, demanda = cenario

    distribuicao = _copt_densa(geradores)

    prob_acumulada = np.concatenate((
        [0.0],
        np.cumsum(distribuicao)
    ))

    potencia_acumulada = np.concatenate((
        [0.0],
        np.cumsum(
            np.arange(len(distribuicao))
            * distribuicao
        )
    ))

    perfil = _preparar_perfil(demanda)

    lole, eens, risco = _indices_preparados(
        prob_acumulada,
        potencia_acumulada,
        perfil
    )

    referencia = calcular_indices_exatos_copt(
        demanda,
        geradores
    )

    assert lole == pytest.approx(
        referencia["LOLE_h"],
        rel=1e-9,
        abs=1e-9
    )

    assert eens == pytest.approx(
        referencia["EENS_mwh"],
        rel=1e-9,
        abs=1e-6
    )

    assert risco == pytest.approx(
        referencia["risco_energia"],
        rel=1e-9,
        abs=1e-9
    )


# ==========================================
# TESTE 3 - NOVAS ALTERNATIVAS A E B
# ==========================================

def test_selecao_a_e_b(cenario):
    """Verifica a selecao e a adequacao das expansoes."""

    geradores, demanda = cenario

    resultado = selecionar_expansoes(
        geradores_base=geradores,
        demanda_base_mw=demanda,
        taxas_crescimento=[0.02] * 13,
        ano_expansao=3,
        anos_pos_expansao=10,
        max_novas_unidades=4,
        limite_lole_h=24.0,
        limite_eens=0.05
    )

    # --------------------------------------
    # 3.1 - QUANTIDADE DE COMBINACOES
    # --------------------------------------

    assert resultado["total_avaliadas"] == 714
    assert resultado["total_validas"] > 0

    assert resultado["ano_expansao"] == 3
    assert resultado["ano_final"] == 13

    a = resultado["A"]
    b = resultado["B"]

    # --------------------------------------
    # 3.2 - ALTERNATIVA B
    # --------------------------------------

    # B permanece sendo selecionada pelo
    # maior horizonte de adequacao.

    assert b["numero_unidades"] == 4

    assert b["potencia_adicional_mw"] == 649

    assert Counter(b["codigos"]) == Counter({
        "U100": 1,
        "U155": 1,
        "U197": 2
    })

    # B atende todos os anos de 3 ate 13.
    assert b["avaliacoes_adequadas"] == 11

    assert b["primeiro_ano_inadequado"] is None

    # --------------------------------------
    # 3.3 - ALTERNATIVA A
    # --------------------------------------

    # A utiliza metade inteira da quantidade
    # de unidades de B.

    assert a["numero_unidades"] == (
        b["numero_unidades"] // 2
    )

    # Para este catalogo, a combinacao
    # adequada mais proxima de 649 MW
    # e formada por duas unidades U350.

    assert Counter(a["codigos"]) == Counter({
        "U350": 2
    })

    assert a["potencia_adicional_mw"] == 700

    # --------------------------------------
    # 3.4 - COMPARACAO DAS ALTERNATIVAS
    # --------------------------------------

    assert (
        resultado["diferenca_potencia_mw"]
        == 51
    )

    assert resultado[
        "diferenca_potencia_pct"
    ] == pytest.approx(
        100.0 * 51 / 649
    )

    # A e B precisam solucionar a inadequacao
    # no ano da expansao.

    assert a["avaliacoes_adequadas"] >= 1
    assert b["avaliacoes_adequadas"] >= 1

    # B deve oferecer horizonte de adequacao
    # igual ou superior ao de A.

    assert (
        b["avaliacoes_adequadas"]
        >= a["avaliacoes_adequadas"]
    )

    # --------------------------------------
    # 3.5 - VALIDACAO DOS PARQUES AMPLIADOS
    # --------------------------------------

    demanda_ano_3 = demanda * (1.02 ** 3)

    for alternativa in (a, b):

        parque = criar_parque_expandido(
            geradores,
            alternativa
        )

        # Verifica quantidade de geradores.
        assert len(parque) == (
            len(geradores)
            + alternativa["numero_unidades"]
        )

        # Verifica capacidade instalada total.
        potencia_instalada = sum(
            g.potencia_mw for g in parque
        )

        assert potencia_instalada == pytest.approx(
            3405
            + alternativa["potencia_adicional_mw"]
        )

        # Calcula a confiabilidade do parque
        # expandido, do ano 3 ate o ano 13.

        previsao = avaliar_horizonte(
            geradores=parque,
            demanda_base_mw=demanda_ano_3,
            taxas_crescimento=[0.02] * 10,
            limite_lole_h=24.0,
            limite_eens=0.05
        )

        anos = previsao["resultados"]

        assert len(anos) == 11

        # Ambas as alternativas devem
        # atender aos criterios no ano 3.
        assert anos[0]["adequado"] is True

        # Compara o numero de avaliacoes
        # adequadas encontrado na busca.
        quantidade_adequada = sum(
            registro["adequado"]
            for registro in anos
        )

        assert quantidade_adequada == (
            alternativa["avaliacoes_adequadas"]
        )

        # Verifica o primeiro ano inadequado.
        primeira_falha_local = previsao[
            "primeiro_ano_inadequado"
        ]

        primeira_falha_absoluta = (
            None
            if primeira_falha_local is None
            else 3 + primeira_falha_local
        )

        assert primeira_falha_absoluta == (
            alternativa["primeiro_ano_inadequado"]
        )


# ==========================================
# TESTE 4 - HORIZONTE INSUFICIENTE
# ==========================================

def test_exige_taxas_ate_ano_final(cenario):
    """A busca exige taxas ate o ultimo ano avaliado."""

    geradores, demanda = cenario

    with pytest.raises(ValueError):

        selecionar_expansoes(
            geradores_base=geradores,
            demanda_base_mw=demanda,
            taxas_crescimento=[0.02] * 12,
            ano_expansao=3,
            anos_pos_expansao=10
        )
