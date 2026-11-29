"""Parque hipotetico heterogeneo de Tefe; analogia, nao medicao local."""
import csv
from pathlib import Path
from modelos.geradores_sequenciais import GeradorSequencial
from modelos.parametros_ons import estimar_tempos_por_eventos

RAIZ = Path(__file__).resolve().parents[1]
HISTORICO = RAIZ / 'dados/ons/processados/historico_catalogo_ons_1a10.csv'
GRUPOS = {'T1': (8, ('ONS01',)), 'T2': (8, ('ONS02',)), 'T3': (7, ('ONS03','ONS04'))}
POTENCIA_MW = 1.059


def parametros_tefe(caminho=HISTORICO):
    """Agrega exposicoes/eventos originais; nao faz media aritmetica dos tempos."""
    with Path(caminho).open(encoding='utf-8-sig', newline='') as f:
        linhas = list(csv.DictReader(f))
    parametros = {}
    for modelo, (quantidade, codigos) in GRUPOS.items():
        selecionadas = [r for r in linhas if r['codigo'] in codigos]
        chaves = [(r['codigo'], r['din_ano']) for r in selecionadas]
        if set(r['codigo'] for r in selecionadas) != set(codigos) or len(set(chaves)) != len(chaves):
            raise ValueError(f'Historico incompleto ou duplicado: {modelo}')
        for codigo in codigos:
            anos = {int(r['din_ano']) for r in selecionadas if r['codigo'] == codigo}
            esperados = set(range(2016, 2024 if codigo in ('ONS01','ONS02') else 2026))
            if anos != esperados:
                raise ValueError(f'Periodo incorreto: {codigo}')
        td = sum(float(r['Td_h']) for r in selecionadas)
        tf = sum(float(r['Tf_h']) for r in selecionadas)
        n = sum(int(float(r['N_estimado'])) for r in selecionadas)
        mttf, mttr = estimar_tempos_por_eventos(td, tf, n)
        parametros[modelo] = dict(modelo=modelo, quantidade=quantidade,
            potencia_individual_mw=POTENCIA_MW, referencias='+'.join(codigos),
            Td_h=td, Tf_h=tf, falhas=n, mttf_h=mttf, mttr_h=mttr,
            for_equivalente=mttr/(mttf+mttr))
    return parametros


def criar_parque_tefe(caminho=HISTORICO):
    parque = []
    for modelo, r in parametros_tefe(caminho).items():
        for i in range(r['quantidade']):
            parque.append(GeradorSequencial(f'TEFE_{modelo}_{i+1:02}', POTENCIA_MW,
                r['mttf_h'], r['mttr_h'], 'Analogia ONS '+r['referencias']+'; composicao hipotetica'))
    return parque
