"""Regressões do sistema de geração com a curva de demanda reconstruída."""

import numpy as np
import pytest

from analise.limite_demanda import (
    avaliar_cenario,
    buscar_limite_demanda,
    buscar_limite_demanda_duplo,
    verificar_criterios,
)
from modelos.demanda import criar_demanda_anual
from modelos.geradores import Gerador, criar_sistema_base
from simulacao.estados import agrupar_estados, calcular_estados
from simulacao.indices import calcular_indices_exatos
from simulacao.monte_carlo import simular_indices_mc, simular_indices_mc_ate_convergir


@pytest.fixture
def estados_base():
    return calcular_estados(criar_sistema_base())


@pytest.fixture
def demanda_anual():
    return criar_demanda_anual()


def test_distribuicao_exata(estados_base):
    assert len(estados_base) == 8
    distribuicao = agrupar_estados(estados_base)
    assert distribuicao == pytest.approx({
        0: 0.002,
        20: 0.008,
        40: 0.036,
        60: 0.144,
        80: 0.162,
        100: 0.648,
    })
    assert sum(distribuicao.values()) == pytest.approx(1.0)


def test_potencia_instalada_e_disponivel_esperada(estados_base):
    geradores = criar_sistema_base()
    assert sum(g.potencia_mw for g in geradores) == pytest.approx(100.0)
    assert sum(g.potencia_mw * g.disponibilidade for g in geradores) == pytest.approx(88.0)
    assert sum(e["potencia_mw"] * e["probabilidade"] for e in estados_base) == pytest.approx(88.0)


def test_indices_anuais_do_caso_base(demanda_anual, estados_base):
    assert demanda_anual.shape == (8760,)
    assert demanda_anual.min() == 32.0
    assert demanda_anual.max() == 82.5

    indices = calcular_indices_exatos(demanda_anual, estados_base)
    assert indices == pytest.approx({
        "LOLP": 0.14425,
        "LOLE_h": 1263.63,
        "EDNS_mw": 2.1915,
        "EENS_mwh": 19197.54,
        "energia_demandada_mwh": 536002.50,
        "risco_energia": 19197.54 / 536002.50,
    })
    assert verificar_criterios(indices) == {
        "adequado": False,
        "atende_eens": True,
        "atende_lole": False,
    }


def test_limite_com_eens_isolada(demanda_anual, estados_base):
    resultado = buscar_limite_demanda(demanda_anual, estados_base, 0.01, 110.0)
    pico = resultado["pico_mw"]
    assert pico == pytest.approx(92.0485, rel=0, abs=0.001)
    assert resultado["risco_energia"] <= 0.05
    assert avaliar_cenario(demanda_anual, estados_base, pico + 0.001)["risco_energia"] > 0.05

    refinado = buscar_limite_demanda(
        demanda_anual, estados_base, 0.01, 110.0, tolerancia_mw=1e-6
    )
    assert refinado["pico_mw"] == pytest.approx(92.0485, rel=0, abs=0.00005)
    assert refinado["risco_energia"] == pytest.approx(0.05, rel=0, abs=1e-8)


def test_limite_com_criterio_duplo(demanda_anual, estados_base):
    busca = buscar_limite_demanda_duplo(demanda_anual, estados_base)
    assert busca["status"] == "LIMITE_ENCONTRADO"
    resultado = busca["resultado"]
    pico = resultado["pico_mw"]
    assert pico == pytest.approx(22.9167, rel=0, abs=0.001)
    assert resultado["LOLE_h"] == pytest.approx(23.36)
    assert resultado["risco_energia"] == pytest.approx(0.002074, rel=0, abs=1e-6)
    assert verificar_criterios(resultado)["adequado"]
    acima = avaliar_cenario(demanda_anual, estados_base, pico + 0.001)
    assert not verificar_criterios(acima)["adequado"]


def test_salto_do_lole_quando_demanda_ultrapassa_20_mw(demanda_anual, estados_base):
    # Seis horas por dia de 72 MW passam a coincidir com o estado de 20 MW.
    fronteira = 20.0 * 82.5 / 72.0
    assert fronteira == pytest.approx(22.9167, rel=0, abs=0.00005)
    no_limiar = avaliar_cenario(demanda_anual, estados_base, fronteira)
    acima = avaliar_cenario(demanda_anual, estados_base, fronteira + 1e-6)
    assert no_limiar["LOLE_h"] == pytest.approx(23.36)
    assert acima["LOLE_h"] == pytest.approx(40.88)
    assert acima["LOLE_h"] - no_limiar["LOLE_h"] == pytest.approx(6 * 365 * 0.008)
    assert verificar_criterios(no_limiar)["adequado"]
    assert verificar_criterios(acima) == {
        "adequado": False,
        "atende_eens": True,
        "atende_lole": False,
    }


@pytest.mark.parametrize("demanda_mw", [0.0, 15.0, 20.0], ids=["nula", "abaixo", "igual"])
def test_indices_exatos_sem_deficit(demanda_mw):
    estados = calcular_estados([Gerador("G1", 20.0, 0.0)])
    indices = calcular_indices_exatos([demanda_mw] * 8760, estados)
    assert indices == {
        "LOLP": 0.0,
        "LOLE_h": 0.0,
        "EDNS_mw": 0.0,
        "EENS_mwh": 0.0,
        "energia_demandada_mwh": demanda_mw * 8760,
        "risco_energia": 0.0,
    }


def test_monte_carlo_sem_deficit():
    geradores = [Gerador("G1", 20.0, 0.0)]
    demanda = np.full(8760, 20.0)
    fixo = simular_indices_mc(geradores, demanda, np.random.default_rng(42), n_amostras=10)
    adaptativo = simular_indices_mc_ate_convergir(
        geradores, demanda, np.random.default_rng(42),
        minimo_amostras=4, tamanho_lote=4, maximo_amostras=10,
    )
    for resultado in (fixo, adaptativo):
        for chave in ("LOLP", "LOLE_h", "EDNS_mw", "EENS_mwh", "risco_energia"):
            assert resultado[chave] == 0.0
        assert resultado["erro_relativo_LOLE"] is None
        assert resultado["erro_relativo_EENS"] is None

    assert adaptativo["convergiu"] is False
    assert adaptativo["n_amostras"] == 10
    assert adaptativo["n_lotes"] == 3


@pytest.mark.parametrize("potencia, for_taxa", [(0.0, 0.1), (20.0, -0.1), (20.0, 1.1)])
def test_rejeita_gerador_invalido(potencia, for_taxa):
    with pytest.raises(ValueError):
        Gerador("G1", potencia, for_taxa)


@pytest.mark.parametrize("perfil", [[10.0] * 23, [-1.0] * 24])
def test_rejeita_perfil_diario_invalido(perfil):
    with pytest.raises(ValueError):
        criar_demanda_anual(perfil)


@pytest.mark.parametrize("demanda", [[], [[10.0]], [-1.0]], ids=["vazia", "matriz", "negativa"])
def test_indices_exatos_rejeitam_demanda_invalida(demanda, estados_base):
    with pytest.raises(ValueError):
        calcular_indices_exatos(demanda, estados_base)


@pytest.mark.parametrize("estados", [[], [{"potencia_mw": 20.0, "probabilidade": 0.5}]])
def test_indices_exatos_rejeitam_estados_invalidos(estados):
    with pytest.raises(ValueError):
        calcular_indices_exatos([20.0], estados)


def test_indices_exatos_rejeitam_intervalo_de_duracao_nula(estados_base):
    with pytest.raises(ValueError):
        calcular_indices_exatos([20.0], estados_base, delta_h=0.0)


@pytest.mark.parametrize("demanda", [[np.nan], [np.inf]])
def test_monte_carlo_adaptativo_rejeita_demanda_nao_finita(demanda):
    with pytest.raises(ValueError):
        simular_indices_mc_ate_convergir(criar_sistema_base(), demanda, np.random.default_rng(42))


def test_busca_dupla_rejeita_intervalo_invertido(demanda_anual, estados_base):
    with pytest.raises(ValueError):
        buscar_limite_demanda_duplo(demanda_anual, estados_base, pico_min_mw=30, pico_max_mw=20)
