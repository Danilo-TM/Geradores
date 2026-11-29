"""Testes da integracao; fixtures sinteticas nao dependem de dados externos."""
import csv
import numpy as np
import pytest
from modelos.sistema_tefe import criar_parque_tefe,parametros_tefe
from modelos.demanda_tefe import calibrar_curva
from modelos.geradores import Gerador
from analise.horizonte import avaliar_perfis_anuais,avaliar_horizonte,validar_perfis_anuais
from analise.expansao_unica import selecionar_expansoes,criar_parque_expandido
from simulacao.copt import construir_copt


def test_parque_heterogeneo(tmp_path):
    p=tmp_path/'hist.csv'
    with p.open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['codigo','din_ano','Td_h','Tf_h','N_estimado'])
        for i in range(1,5):
            for ano in range(2016,2024 if i<3 else 2026):
                w.writerow([f'ONS{i:02}',ano,100*i,10*i*i,i])
    pars=parametros_tefe(p); gs=criar_parque_tefe(p)
    assert len(gs)==23 and len({g.nome for g in gs})==23
    assert sum(g.potencia_mw for g in gs)==pytest.approx(24.357)
    assert [r['quantidade'] for r in pars.values()]==[8,8,7]
    assert pars['T3']['mttf_h']==pytest.approx(100.)
    assert pars['T3']['mttr_h']==pytest.approx((90+160)/7)
    assert len(construir_copt(gs))==24
    assert sum(construir_copt(gs).values())==pytest.approx(1)


def test_calibracao_duas_restricoes():
    x=np.linspace(5000,9000,8760)
    d,a,b=calibrar_curva(x,21.633,129770.)
    assert d.max()==pytest.approx(21.633)
    assert d.sum()==pytest.approx(129770.)
    assert np.all(d>=0) and a>0
    assert d==pytest.approx(a*x+b)


@pytest.mark.parametrize('x,p,e',[(np.ones(8760),21,100000),(np.ones(20),21,100000),
    (np.linspace(0,1,8760),21,1000),(np.linspace(0,1,8760),21,300000)])
def test_calibracao_rejeita_invalida(x,p,e):
    with pytest.raises(ValueError): calibrar_curva(x,p,e)


def test_horizonte_perfis_equivale_legado():
    gs=[Gerador('g',10,.02)]; base=np.linspace(1,9,8760)
    perfis=[base,base*1.1,base*1.1*1.2]
    a=avaliar_perfis_anuais(gs,perfis); b=avaliar_horizonte(gs,base,[.1,.2])
    assert a['primeiro_ano_inadequado']==b['primeiro_ano_inadequado']
    for x,y in zip(a['resultados'],b['resultados']):
        for k in ('LOLE_h','EENS_mwh','risco_energia'): assert x[k]==pytest.approx(y[k])


@pytest.mark.parametrize('perfis', [[],np.ones((2,24)),np.full((1,8760),-1),np.full((1,8760),np.nan)])
def test_perfis_invalidos(perfis):
    with pytest.raises(ValueError): validar_perfis_anuais(perfis)


def test_busca_com_perfis_anuais():
    gs=[Gerador('g',10,0)]
    c={'P':Gerador('P',4.8,.01),'G':Gerador('G',9.13,.01)}
    d=np.array([np.full(8760,8.),np.full(8760,11.),np.linspace(11,16,8760)])
    r=selecionar_expansoes(gs,d[0],[],1,1,catalogo=c,max_diferenca_potencia_pct=10,demandas_anuais_mw=d)
    for nome in ('A','B'):
        a=r[nome]; expandido=criar_parque_expandido(gs,a,c)
        h=avaliar_perfis_anuais(expandido,d[1:]); primeiro=h['primeiro_ano_inadequado']
        assert a['avaliacoes_adequadas']==(2 if primeiro is None else primeiro)
    with pytest.raises(ValueError): selecionar_expansoes(gs,d[0],[.1,.1],1,1,catalogo=c,demandas_anuais_mw=d)
    with pytest.raises(ValueError): selecionar_expansoes(gs,d[0],[],1,2,catalogo=c,demandas_anuais_mw=d)


def test_estudo_tefe_dados_processados(tmp_path):
    from modelos.demanda_tefe import CURVA, PROJECAO
    from modelos.sistema_tefe import HISTORICO
    from modelos.parametros_ons import CATALOGO_ONS
    from scripts.estudar_tefe import executar
    if not all(p.is_file() for p in (CURVA,PROJECAO,HISTORICO,CATALOGO_ONS)):
        pytest.skip('Dados processados de Tefe ainda nao instalados.')
    r=executar(2066,tmp_path)
    assert r['ano_expansao']==2036
    assert r['selecao']['total_avaliadas']==494
    assert r['selecao']['A']['codigos']==('ONS05',)
    assert r['selecao']['B']['codigos']==('ONS01','ONS01')
    assert r['cenarios']['A']['primeira_inadequacao']==2051
    assert r['cenarios']['B']['primeira_inadequacao']==2057
    assert r['cenarios']['Controle A']['primeira_inadequacao']==2050
    assert r['cenarios']['Controle B']['primeira_inadequacao']==2057
    assert r['cenarios']['Controle A']['capacidade_esperada_mw']==pytest.approx(r['cenarios']['Controle B']['capacidade_esperada_mw'])
    assert {a['codigos']:a['primeira_inadequacao'] for a in r['empates_A']}=={'ONS05':2051,'ONS06':2058,'ONS08':2058}
