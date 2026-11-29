"""Regressões da expansão e da integridade das entradas do modelo teórico."""

import numpy as np
import pytest

from analise.expansao import (
    avaliar_expansao,
    buscar_expansao_unidades_iguais,
    selecionar_menor_capacidade,
)
from analise.sensibilidade import analisar_sensibilidade
from modelos.demanda import criar_demanda_anual
from modelos.geradores import Gerador, criar_sistema_base
from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos
from simulacao.monte_carlo import (
    simular_estados,
    simular_indices_mc,
    simular_indices_mc_ate_convergir,
)


@pytest.fixture(scope="module")
def caso_base():
    return criar_sistema_base(), criar_demanda_anual()


@pytest.mark.parametrize(
    "quantidade, potencia_mw, lole_esperado",
    [
        (2, 35, 15.850125),
        (3, 25, 7.389425),
        (4, 15, 22.9519984375),
    ],
)
def test_expansao_minima_por_quantidade(caso_base, quantidade, potencia_mw, lole_esperado):
    geradores, demanda = caso_base
    resultado = buscar_expansao_unidades_iguais(
        geradores, demanda, quantidade=quantidade, for_novo=0.05,
        potencia_maxima_mw=150, passo_mw=5,
    )
    assert resultado is not None
    assert resultado["adequado"] is True
    assert resultado["potencia_unitaria_mw"] == potencia_mw
    assert resultado["potencia_adicional_mw"] == quantidade * potencia_mw
    assert resultado["LOLE_h"] == pytest.approx(lole_esperado)
    assert resultado["risco_energia"] <= 0.05

    # O multiplo imediatamente anterior nao deve atender a ambos os criterios.
    anteriores = [
        Gerador(f"EXP_{i+1}", potencia_mw - 5, 0.05)
        for i in range(quantidade)
    ]
    assert not avaliar_expansao(geradores, demanda, anteriores)["adequado"]


def test_uma_unidade_for_cinco_porcento_nao_atende(caso_base):
    geradores, demanda = caso_base
    assert buscar_expansao_unidades_iguais(
        geradores, demanda, quantidade=1, for_novo=0.05,
        potencia_maxima_mw=150, passo_mw=5,
    ) is None


def test_menor_capacidade_entre_ate_quatro_unidades(caso_base):
    geradores, demanda = caso_base
    solucoes = [
        buscar_expansao_unidades_iguais(geradores, demanda, quantidade=n)
        for n in range(1, 5)
    ]
    escolhida = selecionar_menor_capacidade([r for r in solucoes if r is not None])
    assert escolhida is not None
    assert escolhida["potencia_adicional_mw"] == 60.0
    assert escolhida["quantidade_nova"] == 4
    assert escolhida["potencia_unitaria_mw"] == 15


def test_desempate_por_lole_e_depois_eens():
    candidatos = [
        dict(adequado=True, potencia_adicional_mw=60, LOLE_h=20,
             risco_energia=0.01, quantidade_nova=2),
        dict(adequado=True, potencia_adicional_mw=60, LOLE_h=18,
             risco_energia=0.03, quantidade_nova=4),
        dict(adequado=True, potencia_adicional_mw=60, LOLE_h=18,
             risco_energia=0.02, quantidade_nova=3),
        dict(adequado=False, potencia_adicional_mw=50, LOLE_h=25,
             risco_energia=0.01, quantidade_nova=1),
    ]
    assert selecionar_menor_capacidade(candidatos) is candidatos[2]
    assert selecionar_menor_capacidade([candidatos[3]]) is None


def test_sensibilidade_corresponde_a_busca_e_respeita_multiplo_de_cinco(caso_base):
    geradores, demanda = caso_base
    resultados = analisar_sensibilidade(
        geradores, demanda, quantidades=range(1, 5),
        taxas_for=(0.05,), potencia_maxima_mw=150, passo_mw=5,
    )
    assert len(resultados) == 4
    assert [r["potencia_adicional_mw"] for r in resultados] == [None, 70, 75, 60]
    for r in resultados[1:]:
        assert r["adequado"]
        assert r["potencia_unitaria_mw"] % 5 == 0
        assert r["LOLE_h"] <= 24.0
        assert r["risco_energia"] <= 0.05
    escolhido = selecionar_menor_capacidade(resultados, campo_quantidade="quantidade")
    assert escolhido["quantidade"] == 4
    assert escolhido["potencia_adicional_mw"] == 60


def test_expansao_aceita_iteravel_de_novos_geradores(caso_base):
    geradores, demanda = caso_base
    iterable = (Gerador(f"EXP_{i}", 15.0, 0.05) for i in range(4))
    resultado = avaliar_expansao(geradores, demanda, iterable)
    assert resultado["quantidade_nova"] == 4
    assert resultado["potencia_adicional_mw"] == 60.0


@pytest.mark.parametrize("potencia, for_taxa", [
    (np.nan, 0.05), (np.inf, 0.05), (20, np.nan), (20, np.inf),
])
def test_gerador_rejeita_nao_finitos(potencia, for_taxa):
    with pytest.raises(ValueError):
        Gerador("G", potencia, for_taxa)


@pytest.mark.parametrize("perfil", [
    [np.nan] * 24, [np.inf] * 24, 50, [[1.0] * 24],
])
def test_demanda_diaria_rejeita_nao_finitos_ou_formato_invalido(perfil):
    with pytest.raises(ValueError):
        criar_demanda_anual(perfil)


@pytest.mark.parametrize("demanda", [[np.nan], [np.inf], [-np.inf]])
def test_indices_exatos_rejeitam_demanda_nao_finita(demanda):
    with pytest.raises(ValueError):
        calcular_indices_exatos(demanda, calcular_estados([Gerador("G", 20, 0.1)]))


@pytest.mark.parametrize("estado", [
    {"potencia_mw": np.nan, "probabilidade": 1.0},
    {"potencia_mw": np.inf, "probabilidade": 1.0},
    {"potencia_mw": -1.0, "probabilidade": 1.0},
    {"potencia_mw": 10.0, "probabilidade": np.nan},
    {"potencia_mw": 10.0, "probabilidade": -0.1},
])
def test_indices_exatos_rejeitam_estado_invalido(estado):
    with pytest.raises(ValueError):
        calcular_indices_exatos([10], [estado])


@pytest.mark.parametrize("delta_h", [np.nan, np.inf, -np.inf])
def test_indices_exatos_rejeitam_delta_h_nao_finito(delta_h):
    with pytest.raises(ValueError):
        calcular_indices_exatos(
            [10], calcular_estados([Gerador("G", 20, 0.1)]), delta_h=delta_h
        )


@pytest.mark.parametrize("demanda", [[np.nan], [np.inf]])
def test_monte_carlo_fixo_rejeita_demanda_nao_finita(demanda):
    with pytest.raises(ValueError):
        simular_indices_mc(criar_sistema_base(), demanda, np.random.default_rng(42))


def test_simular_estados_rejeita_amostra_zero():
    with pytest.raises(ValueError):
        simular_estados(criar_sistema_base(), np.random.default_rng(42), n_simulacoes=0)


@pytest.mark.parametrize("quantidade", [0, 1.5, np.nan])
def test_busca_expansao_rejeita_quantidade_invalida(caso_base, quantidade):
    geradores, demanda = caso_base
    with pytest.raises(ValueError):
        buscar_expansao_unidades_iguais(geradores, demanda, quantidade)


def test_busca_expansao_rejeita_for_nao_finito(caso_base):
    geradores, demanda = caso_base
    with pytest.raises(ValueError):
        buscar_expansao_unidades_iguais(geradores, demanda, 2, for_novo=np.nan)


def test_sensibilidade_rejeita_passo_e_for_invalidos(caso_base):
    geradores, demanda = caso_base
    with pytest.raises(ValueError):
        analisar_sensibilidade(geradores, demanda, passo_mw=0)
    with pytest.raises(ValueError):
        analisar_sensibilidade(geradores, demanda, taxas_for=(np.nan,))


def test_monte_carlo_adaptativo_rejeita_contagens_nao_inteiras():
    with pytest.raises(ValueError):
        simular_indices_mc_ate_convergir(
            criar_sistema_base(), [20.0], np.random.default_rng(42),
            minimo_amostras=2.5,
        )
