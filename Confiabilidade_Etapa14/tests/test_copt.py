
"""Testes da tabela de capacidade disponivel."""

import numpy as np
import pytest

from modelos.geradores import criar_sistema_base
from modelos.demanda import criar_demanda_anual
from modelos.sistema_rts96 import criar_parque_rts96

from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos

from simulacao.copt import (
    construir_copt,
    calcular_indices_exatos_copt
)


def test_copt_reproduz_distribuicao_original():

    distribuicao = construir_copt(
        criar_sistema_base()
    )

    esperado = {
        0: 0.002,
        20: 0.008,
        40: 0.036,
        60: 0.144,
        80: 0.162,
        100: 0.648
    }

    assert distribuicao == pytest.approx(esperado)


def test_copt_reproduz_indices_originais():

    geradores = criar_sistema_base()
    demanda = criar_demanda_anual()

    resultado_antigo = calcular_indices_exatos(
        demanda,
        calcular_estados(geradores)
    )

    resultado_copt = calcular_indices_exatos_copt(
        demanda,
        geradores
    )

    for chave in (
        "LOLP",
        "LOLE_h",
        "EDNS_mw",
        "EENS_mwh",
        "risco_energia"
    ):

        assert resultado_copt[chave] == pytest.approx(
            resultado_antigo[chave],
            rel=1e-10,
            abs=1e-10
        )


def test_parque_rts96_completo():

    geradores = criar_parque_rts96()

    assert len(geradores) == 32

    assert sum(
        g.potencia_mw for g in geradores
    ) == pytest.approx(3405.0)

    assert sum(
        g.potencia_mw * g.disponibilidade
        for g in geradores
    ) == pytest.approx(3196.37)


def test_probabilidades_rts96_somam_um():

    distribuicao = construir_copt(
        criar_parque_rts96()
    )

    assert sum(
        distribuicao.values()
    ) == pytest.approx(1.0)

    assert max(distribuicao) == 3405
    assert min(distribuicao) == 0
    assert len(distribuicao) <= 3406
