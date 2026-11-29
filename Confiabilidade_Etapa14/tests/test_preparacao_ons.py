"""Testes sinteticos de infraestrutura, sem dados ONS inventados."""
import csv
import hashlib
from itertools import product

import numpy as np
import pytest

from modelos.geradores import Gerador
from modelos.geradores_sequenciais import GeradorSequencial
from modelos.parametros_ons import (COLUNAS, carregar_catalogo_ons,
                                     estimar_tempos_por_eventos)
from simulacao.copt import construir_copt, calcular_indices_exatos_copt
from analise.expansao_unica import (selecionar_expansoes, criar_parque_expandido,
    _copt_densa, _preparar_perfil, _indices_preparados)
from scripts.registrar_fonte_ons import registrar


def test_copt_fracionaria_contra_enumeracao():
    gs = [Gerador('x', 1.125, .1), Gerador('y', 2.375, .2)]
    demandas = np.array([0, 1.125, np.nextafter(1.125, np.inf), 1.6, 2.375, 3.5, 4.0])
    esperado = {0: .02, 1.125: .18, 2.375: .08, 3.5: .72}
    assert construir_copt(gs) == pytest.approx(esperado)
    lole = eens = 0.
    for estados in product((0, 1), repeat=2):
        p = np.prod([g.disponibilidade if e else g.for_taxa for g, e in zip(gs, estados)])
        capacidade = sum(g.potencia_mw * e for g, e in zip(gs, estados))
        lole += p * np.sum(demandas > capacidade)
        eens += p * np.sum(np.maximum(demandas-capacidade, 0))
    copt = calcular_indices_exatos_copt(demandas, gs)
    assert copt['LOLE_h'] == pytest.approx(lole)
    assert copt['EENS_mwh'] == pytest.approx(eens)
    d = _copt_densa(gs, 1000)
    l, e, r = _indices_preparados(np.r_[0, np.cumsum(d)],
        np.r_[0, np.cumsum(d*np.arange(len(d))/1000)], _preparar_perfil(demandas, 1000))
    assert (l, e, r) == pytest.approx((lole, eens, eens/demandas.sum()))


def test_copt_nao_arredonda_potencia():
    with pytest.raises(ValueError, match='precisao'):
        construir_copt([Gerador('x', 1.1234, .1)])


def test_catalogo_generico_e_par_comparavel():
    base = [Gerador('base', 10.125, 0)]
    catalogo = {'P': Gerador('modelo_p', 10.125, .01),
                'G': Gerador('modelo_g', 20.25, .01)}
    # Ambos os pares atendem; menor capacidade com A/B comparaveis.
    demanda = np.full(8760, 15.0)
    r = selecionar_expansoes(base, demanda, [0.0], 0, 1,
         limite_lole_h=100, catalogo=catalogo, max_diferenca_potencia_pct=0)
    assert r['total_avaliadas'] == 14
    assert r['A']['numero_unidades'] == r['B']['numero_unidades']//2
    assert r['A']['potencia_adicional_mw'] == r['B']['potencia_adicional_mw']
    for alt in (r['A'], r['B']):
        parque = criar_parque_expandido(base, alt, catalogo=catalogo)
        assert len(parque) == 1+alt['numero_unidades']
        assert len({g.nome for g in parque}) == len(parque)
        assert sum(g.potencia_mw for g in parque) == pytest.approx(10.125 + alt['potencia_adicional_mw'])
        assert calcular_indices_exatos_copt(demanda, parque)['LOLE_h'] <= 100
    assert len(base) == 1


def test_sem_par_comparavel():
    with pytest.raises(RuntimeError, match='par A/B'):
        selecionar_expansoes([Gerador('base', 10, 0)], np.ones(8760), [], 0, 0,
            catalogo={'X': Gerador('X', 10, .01)}, max_diferenca_potencia_pct=0)


def test_dez_modelos_mil_combinacoes():
    catalogo = {str(i): Gerador(str(i), 10+i, .01) for i in range(10)}
    r = selecionar_expansoes([Gerador('base', 10, 0)], np.ones(8760), [], 0, 0, catalogo=catalogo)
    assert r['total_avaliadas'] == 1000
    assert r['B']['numero_unidades'] >= 2


def _csv_catalogo(tmp_path, potencias):
    p = tmp_path/'catalogo.csv'
    with p.open('w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(COLUNAS)
        for i, potencia in enumerate(potencias):
            w.writerow([f'T{i}', 'sintetica', potencia, 950, 50, f'CEG{i}', f'UG{i}', 'teste', 'fixture', 'teste'])
    return p


def test_leitor_catalogo(tmp_path):
    catalogo = carregar_catalogo_ons(
        _csv_catalogo(tmp_path, [1, 5.125, 10])
    )
    assert len(catalogo) == 3
    assert catalogo['T1'].potencia_mw == 5.125
    assert catalogo['T1'].for_equivalente == pytest.approx(.05)
    assert 'CEG1' in catalogo['T1'].fonte

@pytest.mark.parametrize(
    'potencias',
    [[], [0.99], [10.01], [1]*11, [1.1234]]
)
def test_catalogo_rejeita_fora_escopo(tmp_path, potencias):
    with pytest.raises(ValueError):
        carregar_catalogo_ons(_csv_catalogo(tmp_path, potencias))


def test_estimativa_por_exposicao():
    assert estimar_tempos_por_eventos(9500, 500, 10) == (950, 50)
    with pytest.raises(ValueError):
        estimar_tempos_por_eventos(9500, 500, 0)


def test_registro_de_fonte(tmp_path):
    brutos = tmp_path/'brutos'; brutos.mkdir()
    p = brutos/'amostra.csv'; p.write_bytes(b'fixture')
    argumentos = ('capacidade'
    , p, 'https://example.org/fixture.csv', '2020-01-01', 'teste', 'nao informada', tmp_path)
    assert registrar(*argumentos) == hashlib.sha256(b'fixture').hexdigest()
    registrar(*argumentos)
    with (tmp_path/'fontes.csv').open() as f:
        assert len(list(csv.DictReader(f))) == 1
    p.write_bytes(b'alterado')
    with pytest.raises(ValueError, match='outro hash'):
        registrar(*argumentos)


def test_distribuicao_controlada():
    from scripts.comparar_distribuicao_potencia import (POTENCIAS_A, POTENCIAS_B,
        criar_unidades_hipoteticas, variancia_capacidade, ANOS_APOS_EXPANSAO)
    a = criar_unidades_hipoteticas(POTENCIAS_A, 'A')
    b = criar_unidades_hipoteticas(POTENCIAS_B, 'B')
    assert len(a) == 2 and len(b) == 4
    assert sum(g.potencia_mw for g in a) == sum(g.potencia_mw for g in b) == 649
    assert all(g.for_equivalente == pytest.approx(.05) for g in a+b)
    assert variancia_capacidade(b) < variancia_capacidade(a)
    assert ANOS_APOS_EXPANSAO == 11