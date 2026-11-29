
"""Testes da demanda e do cenario reduzido RTS-96."""

import numpy as np
import pytest

from modelos.demanda_rts96 import criar_demanda_rts96
from modelos.parametros_rts96 import criar_unidades_rts96
from modelos.geradores import Gerador

from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos


def test_curva_rts96_possui_52_semanas():

    demanda = criar_demanda_rts96(2850.0)

    assert demanda.size == 8736
    assert np.all(np.isfinite(demanda))
    assert np.all(demanda > 0)


def test_pico_e_primeira_hora():

    demanda = criar_demanda_rts96(65.0)

    assert np.max(demanda) == pytest.approx(65.0)

    primeira_hora = (
        65.0 * 0.862 * 0.93 * 0.67
    )

    assert demanda[0] == pytest.approx(
        primeira_hora
    )


def test_parametros_oficiais_u50():

    g = criar_unidades_rts96("U50")[0]

    assert g.potencia_mw == 50
    assert g.mttf_h == 1980
    assert g.mttr_h == 20
    assert g.for_equivalente == pytest.approx(0.01)


def test_indices_exatos_cenario_reduzido():

    unidades = (
        criar_unidades_rts96("U12")
        + criar_unidades_rts96("U20")
        + criar_unidades_rts96("U50")
    )

    geradores = [
        Gerador(
            g.nome,
            g.potencia_mw,
            g.for_equivalente
        )
        for g in unidades
    ]

    demanda = criar_demanda_rts96(65.0)

    resultado = calcular_indices_exatos(
        demanda,
        calcular_estados(geradores)
    )

    assert 0 < resultado["LOLE_h"] < 8736
    assert resultado["EENS_mwh"] > 0

    assert resultado["LOLP"] == pytest.approx(
        resultado["LOLE_h"] / 8736
    )

def test_complementacao_ano_8760_horas():

    demanda_original = criar_demanda_rts96(
        65.0,
        completar_ano=False
    )

    demanda_completa = criar_demanda_rts96(
        65.0,
        completar_ano=True
    )

    assert len(demanda_original) == 8736
    assert len(demanda_completa) == 8760

    # As primeiras 8736 horas devem permanecer
    # identicas aos dados originais.
    np.testing.assert_array_equal(
        demanda_completa[:8736],
        demanda_original
    )

    # O dia adicional deve reproduzir as
    # primeiras 24 horas do perfil.
    np.testing.assert_array_equal(
        demanda_completa[-24:],
        demanda_original[:24]
    )
