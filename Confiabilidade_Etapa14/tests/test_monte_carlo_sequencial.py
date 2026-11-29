
"""Testes do modelo Monte Carlo sequencial."""

import numpy as np
import pytest

from modelos.demanda import criar_demanda_anual
from modelos.geradores import criar_sistema_base

from modelos.geradores_sequenciais import (
    GeradorSequencial,
    criar_sistema_base_sequencial_validacao,
    criar_unidades_rts96_u20
)

from modelos.parametros_rts96 import (
    carregar_catalogo_rts96,
    criar_unidades_rts96
)

from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos

from simulacao.monte_carlo_sequencial import (
    _simular_trajetoria,
    simular_indices_sequenciais
)


# ==========================================
# 1. VALIDACAO DOS PARAMETROS
# ==========================================

def test_parametros_unidade_u20():

    g = criar_unidades_rts96_u20()[0]

    assert g.potencia_mw == 20.0
    assert g.mttf_h == 450.0
    assert g.mttr_h == 50.0

    assert g.taxa_falha_h == pytest.approx(1 / 450)
    assert g.taxa_reparo_h == pytest.approx(1 / 50)
    assert g.for_equivalente == pytest.approx(0.10)


def test_calibracao_preserva_for_original():

    geradores = (
        criar_sistema_base_sequencial_validacao()
    )

    assert [
        g.potencia_mw for g in geradores
    ] == [40, 40, 20]

    assert [
        g.for_equivalente for g in geradores
    ] == pytest.approx([0.10, 0.10, 0.20])


# ==========================================
# 2. ENTRADAS INVALIDAS
# ==========================================

@pytest.mark.parametrize(
    "potencia,mttf,mttr",
    [
        (np.nan, 10, 10),
        (10, np.inf, 10),
        (10, 10, 0),
        (-5, 10, 10),
        (10, 10, np.nan),
        (10, -1, 10)
    ]
)
def test_rejeita_parametros_invalidos(
    potencia,
    mttf,
    mttr
):

    with pytest.raises(ValueError):

        GeradorSequencial(
            "G",
            potencia,
            mttf,
            mttr
        )


# ==========================================
# 3. SITUACOES EXTREMAS
# ==========================================

def test_demanda_nula():

    resultado = simular_indices_sequenciais(
        [GeradorSequencial("G", 20, 450, 50)],
        [0.0] * 24,
        np.random.default_rng(10),
        n_anos=3
    )

    assert resultado["LOLE_h"] == 0.0
    assert resultado["EENS_mwh"] == 0.0
    assert resultado["LOLF_eventos_ano"] == 0.0
    assert resultado["LOLD_h_evento"] is None


def test_deficit_permanente():

    resultado = simular_indices_sequenciais(
        [GeradorSequencial("G", 20, 450, 50)],
        [50.0] * 24,
        np.random.default_rng(3),
        n_anos=3
    )

    assert resultado["LOLE_h"] == pytest.approx(24)
    assert resultado["LOLF_eventos_ano"] == 0.0

    assert resultado["EENS_mwh"] >= 24 * 30


# ==========================================
# 4. REPRODUTIBILIDADE
# ==========================================

def test_reprodutibilidade_e_indices():

    geradores = (
        criar_sistema_base_sequencial_validacao()
    )

    demanda = criar_demanda_anual()[:240]

    r1 = simular_indices_sequenciais(
        geradores,
        demanda,
        np.random.default_rng(42),
        n_anos=5
    )

    r2 = simular_indices_sequenciais(
        geradores,
        demanda,
        np.random.default_rng(42),
        n_anos=5
    )

    assert r1 == r2

    assert r1["LOLP"] == pytest.approx(
        r1["LOLE_h"] / len(demanda)
    )

    assert r1["EDNS_mw"] == pytest.approx(
        r1["EENS_mwh"] / len(demanda)
    )

    if r1["LOLF_eventos_ano"] > 0:

        assert r1["LOLD_h_evento"] == pytest.approx(
            r1["LOLE_h"] /
            r1["LOLF_eventos_ano"]
        )


# ==========================================
# 5. VALIDACAO DAS ENTRADAS DA SIMULACAO
# ==========================================

def test_simulacao_rejeita_entradas_invalidas():

    geradores = [
        GeradorSequencial("G", 20, 450, 50)
    ]

    with pytest.raises(ValueError):
        simular_indices_sequenciais(
            geradores,
            [np.nan],
            np.random.default_rng(42),
            n_anos=2
        )

    with pytest.raises(ValueError):
        simular_indices_sequenciais(
            geradores,
            [10],
            np.random.default_rng(42),
            n_anos=1
        )

    with pytest.raises(ValueError):
        simular_indices_sequenciais(
            [],
            [10],
            np.random.default_rng(42),
            n_anos=3
        )


# ==========================================
# 6. CATALOGO IEEE RTS-96
# ==========================================

def test_catalogo_rts96():

    catalogo = carregar_catalogo_rts96()

    codigos_esperados = {
        "U12", "U20", "U50",
        "U76", "U100", "U155",
        "U197", "U350", "U400"
    }

    assert set(catalogo) == codigos_esperados

    for codigo, parametros in catalogo.items():

        unidade = criar_unidades_rts96(
            codigo
        )[0]

        assert unidade.potencia_mw == (
            parametros["potencia_mw"]
        )

        assert unidade.for_equivalente == (
            pytest.approx(
                parametros["for_publicado"],
                abs=5e-4
            )
        )

    assert len(
        criar_unidades_rts96(
            "U20",
            quantidade=3
        )
    ) == 3


# ==========================================
# 7. FALHAS DENTRO DE UMA HORA
# ==========================================

def test_evento_subhorario():

    class RngDeterministico:

        def random(self, size):
            return np.zeros(size)

        def exponential(self, scale):

            if isinstance(scale, np.ndarray):
                return np.array([0.5])

            return 100.0

    geradores = [
        GeradorSequencial("G", 10, 100, 100)
    ]

    lole, eens, lolf = _simular_trajetoria(
        geradores,
        np.array([5.0, 5.0]),
        RngDeterministico()
    )

    # Falha apos 0,5 h, sem reparo
    # dentro do horizonte de 2 h.

    assert lole == pytest.approx(1.5)
    assert eens == pytest.approx(7.5)
    assert lolf == 1


# ==========================================
# 8. COMPARACAO COM O MODELO ANALITICO
# ==========================================

def test_sequencial_contra_modelo_analitico():

    demanda = criar_demanda_anual()

    estados = calcular_estados(
        criar_sistema_base()
    )

    resultado_exato = calcular_indices_exatos(
        demanda,
        estados
    )

    resultado_seq = simular_indices_sequenciais(
        criar_sistema_base_sequencial_validacao(),
        demanda,
        np.random.default_rng(42),
        n_anos=120
    )

    # Tolerancia estatistica para uma simulacao
    # de 120 trajetorias. Nao exige igualdade exata.

    assert resultado_seq["LOLE_h"] == (
        pytest.approx(
            resultado_exato["LOLE_h"],
            rel=0.12
        )
    )

    assert resultado_seq["EENS_mwh"] == (
        pytest.approx(
            resultado_exato["EENS_mwh"],
            rel=0.12
        )
    )
