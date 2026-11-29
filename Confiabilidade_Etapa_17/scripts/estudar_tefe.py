"""Estudo NH1 de Tefe: uma expansao, sem manutencao programada ou rede."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np

from analise.expansao_unica import selecionar_expansoes, criar_parque_expandido
from analise.horizonte import avaliar_perfis_anuais
from modelos.demanda_tefe import ANO_BASE, construir_perfis_tefe
from modelos.sistema_tefe import criar_parque_tefe, parametros_tefe
from modelos.parametros_ons import carregar_catalogo_ons
from modelos.geradores_sequenciais import GeradorSequencial
from simulacao.copt import construir_copt

RAIZ = Path(__file__).resolve().parents[1]
LIMITE_LOLE = 24.0
LIMITE_EENS = 0.05
JANELA = 10  # ano de entrada + dez anos subsequentes
TOLERANCIA_PCT = 10.0  # abs(P_A-P_B)/P_B; premissa academica


def _csv(caminho, linhas):
    with caminho.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(linhas[0]))
        w.writeheader(); w.writerows(linhas)


def _primeira_inadequacao(resultados, inicio=0):
    return next((r['ano'] for r in resultados[inicio:] if not r['adequado']), None)


def _avaliar(parque, perfis, metas, nome, entrada=None, expandidos=None):
    base = avaliar_perfis_anuais(parque, perfis, LIMITE_LOLE, LIMITE_EENS)['resultados']
    if entrada is not None:
        pos = avaliar_perfis_anuais(expandidos, perfis[entrada:], LIMITE_LOLE, LIMITE_EENS)['resultados']
        base[entrada:] = pos
    linhas = []
    for i, (r,m) in enumerate(zip(base,metas)):
        ativo = parque if entrada is None or i < entrada else expandidos
        linhas.append(dict(cenario=nome, ano=m['ano'], natureza=m['natureza'],
            fase='apos_expansao' if entrada is not None and i >= entrada else 'sem_expansao',
            unidades=len(ativo), capacidade_mw=round(sum(g.potencia_mw for g in ativo), 9),
            **{k:v for k,v in r.items() if k!='ano'}))
    return linhas


def _graficos(pasta, cenarios, entrada):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    for campo, ylabel, arquivo in [('LOLE_h','LOLE (h/ano)','lole.png'),
            ('EENS_mwh','EENS (MWh/ano)','eens.png')]:
        fig, ax = plt.subplots(figsize=(10,5.5))
        for nome in ('Sem expansao','A','B','Controle A','Controle B'):
            dados=cenarios[nome]
            # Antes da expansao, todas as curvas sao iguais; mostrar so a base.
            if nome!='Sem expansao': dados=dados[entrada:]
            ax.plot([r['ano'] for r in dados], [r[campo] for r in dados],
                    label=nome, linestyle='--' if nome.startswith('Controle') else '-')
        ax.axvline(ANO_BASE+entrada, color='gray', linestyle=':', label='Ano de expansao')
        if campo=='LOLE_h': ax.axhline(LIMITE_LOLE, color='black', linestyle=':', label='Limite 24 h/ano')
        ax.set_yscale('log'); ax.set_xlabel('Ano'); ax.set_ylabel(ylabel)
        ax.set_title('Tefe — cenario teorico de adequacao da geracao')
        ax.grid(alpha=.25); ax.legend(); fig.tight_layout(); fig.savefig(pasta/arquivo,dpi=160); plt.close(fig)


def executar(ano_final=2066, pasta=RAIZ/'resultados/tefe'):
    """Janela fixa de selecao. Acompanhamento posterior nao reseleciona A/B."""
    pasta=Path(pasta); pasta.mkdir(parents=True,exist_ok=True)
    parque=criar_parque_tefe(); catalogo=carregar_catalogo_ons()
    if set(catalogo)!= {f'ONS{i:02}' for i in range(1,9)} or len(catalogo)!=8:
        raise ValueError('Esperado catalogo revisado de 8 referencias.')
    if [catalogo[f'ONS{i:02}'].potencia_mw for i in range(1,9)] != [4.8,6.24,7.47,7.47,9.13,9.13,9.13,9.13]:
        raise ValueError('Potencias do catalogo divergentes da revisao.')
    perfis, metas=construir_perfis_tefe(ano_final)
    inicial=avaliar_perfis_anuais(parque,perfis,LIMITE_LOLE,LIMITE_EENS)
    entrada=inicial['primeiro_ano_inadequado']
    if entrada is None:
        raise RuntimeError('Nao houve inadequacao no horizonte; nenhuma expansao necessaria.')
    if entrada+JANELA >= len(perfis):
        raise ValueError('Estenda o horizonte para completar a janela fixa de selecao.')
    selecao=selecionar_expansoes(parque,perfis[0],[],entrada,JANELA,
        limite_lole_h=LIMITE_LOLE,limite_eens=LIMITE_EENS,catalogo=catalogo,
        max_diferenca_potencia_pct=TOLERANCIA_PCT,demandas_anuais_mw=perfis)
    cenarios={'Sem expansao':_avaliar(parque,perfis,metas,'Sem expansao')}
    parques={'Sem expansao':parque}
    for nome in ('A','B'):
        parques[nome]=criar_parque_expandido(parque,selecao[nome],catalogo)
        cenarios[nome]=_avaliar(parque,perfis,metas,nome,entrada,parques[nome])
    # Controle independente: capacidade de B dividida igualmente, FOR ONS01 em ambas.
    # Neste caso A=1 x 9.6 MW hipotetica, B=2 x 4.8 MW; nao e oferta comercial.
    ref=catalogo['ONS01']; pot=selecao['B']['potencia_adicional_mw']
    for nome, n in [('Controle A',selecao['A']['numero_unidades']),('Controle B',selecao['B']['numero_unidades'])]:
        # A capacidade por unidade deve caber exatamente na malha de 1 kW.
        unidades=[GeradorSequencial(f'{nome}_{i+1}',pot/n,ref.mttf_h,ref.mttr_h,
                   'Controle hipotetico: capacidade total B e FOR ONS01') for i in range(n)]
        parques[nome]=parque+unidades
        cenarios[nome]=_avaliar(parque,perfis,metas,nome,entrada,parques[nome])
    # Conferencia entre o horizonte da busca densa e a avaliacao esparsa final.
    for nome in ('A','B'):
        janela=cenarios[nome][entrada:entrada+JANELA+1]
        cont=next((i for i,r in enumerate(janela) if not r['adequado']),len(janela))
        if cont!=selecao[nome]['avaliacoes_adequadas']:
            raise RuntimeError('Divergencia entre busca e avaliacao final.')
    resumo={'ano_base':ANO_BASE,'ano_expansao':ANO_BASE+entrada,'fim_selecao':ANO_BASE+entrada+JANELA,
        'fim_acompanhamento':ano_final,'limite_lole_h':LIMITE_LOLE,'limite_eens_fracao':LIMITE_EENS,
        'tolerancia_potencia_pct':TOLERANCIA_PCT,'selecao':selecao,'cenarios':{}}
    for nome, linhas in cenarios.items():
        inicio=0 if nome=='Sem expansao' else entrada
        falha=_primeira_inadequacao(linhas,inicio)
        ativo=parques[nome]; q=np.array([g.for_equivalente for g in ativo]); p=np.array([g.potencia_mw for g in ativo])
        resumo['cenarios'][nome]=dict(primeira_inadequacao=falha,
            censurado=falha is None, anos_adequados=(falha-(ANO_BASE+inicio) if falha is not None else ano_final-(ANO_BASE+inicio)+1),
            unidades=len(ativo), capacidade_mw=round(float(p.sum()),9), capacidade_esperada_mw=float(p@(1-q)),
            variancia_mw2=float((p*p)@(q*(1-q))), estados_copt=len(construir_copt(ativo)))
    # Auditoria de empate: todos os A com mesma diferenca de potencia e
    # mesmo horizonte na janela. Nao reseleciona apos conhecer o futuro.
    a0=selecao['A']; pb=selecao['B']['potencia_adicional_mw']
    empates=[]
    for a in selecao['empates_A']:
        if (abs(a['potencia_adicional_mw']-pb) != abs(a0['potencia_adicional_mw']-pb)
                or a['avaliacoes_adequadas'] != a0['avaliacoes_adequadas']):
            continue
        gs=criar_parque_expandido(parque,a,catalogo)
        linhas=_avaliar(parque,perfis,metas,'Auditoria A',entrada,gs)
        falha=_primeira_inadequacao(linhas,entrada)
        empates.append(dict(codigos='+'.join(a['codigos']),potencia_adicional_mw=a['potencia_adicional_mw'],
            escolhido=a['codigos']==a0['codigos'],avaliacoes_adequadas_janela=a['avaliacoes_adequadas'],
            primeira_inadequacao=falha,censurado=falha is None))
    resumo['empates_A'] = empates
    _csv(pasta/'auditoria_empates_A.csv',empates)
    _csv(pasta/'parametros_parque.csv',list(parametros_tefe().values()))
    _csv(pasta/'projecao_calibrada.csv',metas)
    _csv(pasta/'indices_anuais.csv',[r for linhas in cenarios.values() for r in linhas])
    _csv(pasta/'composicao_parques.csv',[dict(cenario=nome,nome=g.nome,potencia_mw=g.potencia_mw,
        mttf_h=g.mttf_h,mttr_h=g.mttr_h,for_equivalente=g.for_equivalente,fonte=g.fonte)
        for nome,gs in parques.items() for g in gs])
    (pasta/'resumo.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=2),encoding='utf-8')
    _graficos(pasta,cenarios,entrada)
    return resumo


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ano-final',type=int,default=2066)
    args=parser.parse_args()
    r=executar(args.ano_final)
    print('=== TEFE — ESTUDO DE ADEQUACAO ===')
    print('Ano de expansao:',r['ano_expansao'],'| Janela de selecao ate:',r['fim_selecao'])
    print('Combinacoes:',r['selecao']['total_avaliadas'],'| Adequadas na entrada:',r['selecao']['total_validas'])
    for nome in ('A','B'):
        a=r['selecao'][nome]; print(nome,':',a['codigos'],'| MW adicionais:',a['potencia_adicional_mw'])
    for nome,c in r['cenarios'].items():
        print(nome,'| primeira inadequacao:',c['primeira_inadequacao'] if not c['censurado'] else f'nao observada ate {args.ano_final}', '| anos adequados:',c['anos_adequados'])
    print('Resultados: resultados/tefe/')


if __name__=='__main__': main()
