
"""Testes da avaliacao plurianual da adequacao."""

import numpy as np
import pytest

from analise.horizonte import avaliar_horizonte

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from modelos.geradores import criar_sistema_base
from modelos.demanda import criar_demanda_anual

from simulacao.copt import calcular_indices_exatos_copt


@pytest.fixture(scope="module")
def sistema_rts96():

    geradores = criar_parque_rts96()

    demanda = criar_demanda_rts96(
        2850.0,
        completar_ano=True
    )

    return geradores, demanda


def test_ano_zero_reproduz_copt(sistema_rts96):

    geradores, demanda = sistema_rts96

    referencia = calcular_indices_exatos_copt(
        demanda,
        geradores
    )

    resultado = avaliar_horizonte(
        geradores,
        demanda,
        taxas_crescimento=[]
    )

    ano_zero = resultado["resultados"][0]

    assert ano_zero["LOLE_h"] == pytest.approx(
        referencia["LOLE_h"]
    )

    assert ano_zero["EENS_mwh"] == pytest.approx(
        referencia["EENS_mwh"]
    )

    assert ano_zero["adequado"] is True


def test_crescimento_composto(sistema_rts96):

    geradores, demanda = sistema_rts96

    demanda_original = demanda.copy()

    resultado = avaliar_horizonte(
        geradores,
        demanda,
        taxas_crescimento=[0.02, 0.03]
    )

    anos = resultado["resultados"]

    assert len(anos) == 3

    assert anos[0]["pico_mw"] == pytest.approx(
        2850.0
    )

    assert anos[1]["pico_mw"] == pytest.approx(
        2850.0 * 1.02
    )

    assert anos[2]["pico_mw"] == pytest.approx(
        2850.0 * 1.02 * 1.03
    )

    # Com geracao fixa e demanda crescente,
    # a LOLE nao deve diminuir.
    assert (
        anos[0]["LOLE_h"]
        <= anos[1]["LOLE_h"]
        <= anos[2]["LOLE_h"]
    )

    # A demanda original nao pode ser alterada.
    np.testing.assert_array_equal(
        demanda,
        demanda_original
    )


def test_crescimento_zero_mantem_indices(
    sistema_rts96
):

    geradores, demanda = sistema_rts96

    resultado = avaliar_horizonte(
        geradores,
        demanda,
        taxas_crescimento=[0.0, 0.0]
    )

    anos = resultado["resultados"]

    for ano in anos[1:]:

        assert ano["LOLE_h"] == pytest.approx(
            anos[0]["LOLE_h"]
        )

        assert ano["EENS_mwh"] == pytest.approx(
            anos[0]["EENS_mwh"]
        )


def test_ano_base_ja_inadequado():

    geradores = criar_sistema_base()
    demanda = criar_demanda_anual()

    resultado = avaliar_horizonte(
        geradores,
        demanda,
        taxas_crescimento=[0.02]
    )

    assert (
        resultado["primeiro_ano_inadequado"]
        == 0
    )

    assert (
        resultado["resultados"][0]["adequado"]
        is False
    )


@pytest.mark.parametrize(
    "taxas",
    [
        [-1.0],
        [np.nan],
        [np.inf],
        [True],
        ["invalida"]
    ]
)
def test_rejeita_taxas_invalidas(
    sistema_rts96,
    taxas
):

    geradores, demanda = sistema_rts96

    with pytest.raises(ValueError):

        avaliar_horizonte(
            geradores,
            demanda,
            taxas_crescimento=taxas
        )


def test_rejeita_ano_incompleto(sistema_rts96):

    geradores, demanda = sistema_rts96

    with pytest.raises(ValueError):

        avaliar_horizonte(
            geradores,
            demanda[:8736],
            taxas_crescimento=[0.02]
        )
