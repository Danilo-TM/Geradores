import pytest

from modelos.geradores_sequenciais import criar_unidades_rts96_u20


def test_cria_unidade_u20_do_catalogo():
    unidade, = criar_unidades_rts96_u20()

    assert unidade.nome == "U20_1"
    assert unidade.potencia_mw == 20
    assert unidade.mttf_h == 450
    assert unidade.mttr_h == 50
    assert unidade.for_equivalente == pytest.approx(0.10)
