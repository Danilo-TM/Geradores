"""Roteiro cronologico de reproducao da pesquisa, sem novos cenarios.

python main_teorico.py           # todas as etapas e log
python main_teorico.py --pausar  # pausa entre etapas para apresentacao
python main_teorico.py --somente-graficos # galeria dos resultados existentes
python main_teorico.py --sem-graficos # apenas demonstracao textual
"""
import argparse
import calendar
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime

RAIZ = Path(__file__).resolve().parent


def ler(p, separador=','):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f, delimiter=separador))


def conferir(condicao, mensagem):
    if not condicao:
        raise RuntimeError('FALHA: '+mensagem)
    print('[OK] '+mensagem)


def tabela(linhas, campos):
    # campos: (chave, rotulo, formatador); a largura se adapta ao conteudo.
    valores = [[fmt(r[k]) for k, _, fmt in campos] for r in linhas]
    titulos = [t for _, t, _ in campos]
    larguras = [max(len(t), *(len(v[i]) for v in valores)) if valores else len(t)
                for i,t in enumerate(titulos)]
    def linha(v): return ' | '.join(x.rjust(w) for x,w in zip(v,larguras))
    print(linha(titulos)); print('-+-'.join('-'*w for w in larguras))
    for v in valores: print(linha(v))


def num(n=3): return lambda x: f'{float(x):.{n}f}'
def pct(n=4): return lambda x: f'{100*float(x):.{n}f}%'


def auditoria_dados():
    import numpy as np
    from modelos.parametros_ons import carregar_catalogo_ons
    from modelos.sistema_tefe import criar_parque_tefe, parametros_tefe
    from modelos.demanda_tefe import carregar_referencia, construir_perfis_tefe
    from simulacao.copt import construir_copt, escolher_escala
    ons = RAIZ/'dados/ons'; tefe = RAIZ/'dados/tefe'; proc=tefe/'processados'
    print('--- Integridade e proveniencia dos seis recursos originais ---')
    for registro, base, sep in [(ons/'fontes.csv', ons, ','),
                                (tefe/'fontes_curva_carga.csv',tefe/'brutos/ons',';')]:
        for r in ler(registro,sep):
            p=base/r['arquivo']; h=hashlib.sha256(p.read_bytes()).hexdigest()
            conferir(h.lower()==r['sha256'].lower(), f'{p.name} | SHA-256 | extracao {r["data_extracao"]}')
            print('    '+h+' | '+r.get('url_recurso',r.get('url','')))
    capacidade=ler(ons/'brutos/2026-11-28/CAPACIDADE_GERACAO.csv',';')
    indicadores=ler(ons/'brutos/2026-11-28/IND_DISPONIBILIDADE_FCGERACAO_UGE_ANUAL.csv',';')
    def chave(r): return (r['ceg'].strip(),r['cod_equipamento'].strip())
    def chave_ano(r): return (*chave(r),int(r['din_ano']))
    cap={chave(r):r for r in capacidade}; ind={chave_ano(r):r for r in indicadores}
    print(f'Capacidade: {len(capacidade)} registros; indicadores: {len(indicadores)} registros; anos {min(k[2] for k in ind)}–{max(k[2] for k in ind)}')
    conferir(len(cap)==len(capacidade) and len(ind)==len(indicadores),'Chaves cadastrais e anuais unicas')
    ceg='UTE.PE.AM.035824-0.01'
    print('CEG Tefe nos dados ONS:',sum(k[0]==ceg for k in cap),'registros cadastrais;',sum(k[0]==ceg for k in ind),'registros anuais')
    print('\n--- Catalogo inicial (10–50 MW): arquivo historico, nao usado em Tefe ---')
    antigo=ler(ons/'processados/catalogo_ons_10a50.csv')
    tabela(antigo,[('codigo','Codigo',str),('potencia_mw','MW',num()),('mttf_h','MTTF h',num(2)),('mttr_h','MTTR h',num(2))])
    print('\n--- Catalogo revisado (1–10 MW): cruzamento e estimacao ---')
    catalogo=carregar_catalogo_ons(); registros=ler(ons/'processados/catalogo_ons.csv')
    hist=ler(ons/'processados/historico_catalogo_ons_1a10.csv')
    auditoria=ler(ons/'processados/auditoria_catalogo_ons_1a10.csv')
    print(f'Auditoria: {len(auditoria)} referencias examinadas no arquivo; {len(hist)} registros anuais selecionados.')
    campos=('val_potencia','val_dispf','val_indisppf','val_indispff','val_fdff','val_dmdff','val_tdff')
    for r in hist:
        original=ind[chave_ano(r)]
        for c in campos:
            if not math.isclose(float(r[c]),float(original[c]),abs_tol=1e-8,rel_tol=0):
                raise RuntimeError(f'Indicador divergente {chave_ano(r)} {c}')
        h=8784 if calendar.isleap(int(r['din_ano'])) else 8760
        n=round(h*float(r['val_fdff'])); td=h*float(r['val_dispf'])/100; tf=h*float(r['val_indispff'])/100
        if int(r['H'])!=h or int(r['N_estimado'])!=n or abs(td-float(r['Td_h']))>1e-6 or abs(tf-float(r['Tf_h']))>1e-6:
            raise RuntimeError('Exposicao divergente: '+str(chave_ano(r)))
    conferir(len({chave_ano(r) for r in hist})==len(hist),'Historico selecionado sem duplicatas; indicadores e exposicoes conferidos com CSV bruto')
    saida=[]
    for r in registros:
        g=catalogo[r['codigo']]; c=cap[chave(r)]; hs=[x for x in hist if x['codigo']==r['codigo']]
        n=sum(int(x['N_estimado']) for x in hs); td=sum(float(x['Td_h']) for x in hs); tf=sum(float(x['Tf_h']) for x in hs)
        if not all(chave(x)==chave(r) for x in hs) or not math.isclose(float(c['val_potenciaefetiva']),g.potencia_mw,abs_tol=1e-9) or not np.allclose([td/n,tf/n],[g.mttf_h,g.mttr_h],rtol=1e-9,atol=1e-8):
            raise RuntimeError('Catalogo divergente: '+r['codigo'])
        saida.append(dict(codigo=r['codigo'],usina=c['nom_usina'].strip(),unidade=r['cod_equipamento'],status='historica' if c['dat_desativacao'].strip() else 'ativa',periodo=r['periodo_referencia'],p=g.potencia_mw,n=n,td=td,tf=tf,mttf=g.mttf_h,mttr=g.mttr_h,q=g.for_equivalente))
    conferir(len(catalogo)==8,'Oito referencias; potencias e MTTF/MTTR reconstituem o catalogo')
    print('N=round(H*FDFF); Td=H*DISPF/100; Tf=H*INDISPFF/100; MTTF=sum(Td)/sum(N); MTTR=sum(Tf)/sum(N).')
    tabela(saida,[('codigo','Codigo',str),('usina','Usina',str),('unidade','UG',str),('status','Cadastro',str),('periodo','Periodo',str),('p','MW',num()),('n','Falhas',str),('td','Td h',num(2)),('tf','Tf h',num(2)),('mttf','MTTF h',num(2)),('mttr','MTTR h',num(2)),('q','FOR',pct())])
    print(f'Maior erro anual |Tf - N*DMDFF|: {max(abs(float(r["Tf_h"])-int(r["N_estimado"])*float(r["val_dmdff"])) for r in hist):.6f} h')
    print('Tempos equivalentes sem manutencao programada; nao sao tempos fisicos medidos em Tefe.')
    print('\n--- Documentacao de Tefe ---')
    for r in ler(tefe/'fontes_consultadas.csv'):
        print(f'{r["documento"]} | consulta {r["data_consulta"]} | {r["url"]}')
    print('Relatorios consultados online: referencias registradas, nao revalidados nesta execucao.')
    doc=ler(proc/'parque_tefe_documental.csv'); ativos=[r for r in doc if r['cenario_23_unidades']=='True']
    print(f'ANEEL historico: {len(doc)} unidades, {sum(float(r["potencia_mw"]) for r in doc):.3f} MW. EPE ciclo 2025: {len(ativos)} unidades equivalentes, {sum(float(r["potencia_mw"]) for r in ativos):.3f} MW.')
    print('23 unidades e distribuicao 8+8+7: hipotese; situacao individual atual nao confirmada.')
    pars=list(parametros_tefe().values()); parque=criar_parque_tefe()
    tabela(pars,[('modelo','Modelo',str),('quantidade','Qtd',str),('referencias','Analogos ONS',str),('potencia_individual_mw','MW/UG',num()),('falhas','Falhas',str),('mttf_h','MTTF h',num(2)),('mttr_h','MTTR h',num(2)),('for_equivalente','FOR',pct())])
    copt=construir_copt(parque)
    conferir(len(parque)==23 and math.isclose(sum(g.potencia_mw for g in parque),24.357) and len(copt)==24 and math.isclose(sum(copt.values()),1),'Parque heterogeneo, capacidade e massa de probabilidade COPT')
    print(f'2^23 estados binarios agregados em {len(copt)} capacidades; escala {escolher_escala(parque)} passos/MW.')
    print('\n--- Curva regional de carga e calibracao ---')
    bruto=ler(tefe/'brutos/ons/CURVA_CARGA_2023.csv',';'); norte=[r for r in bruto if r['id_subsistema'].strip()=='N']
    curva=ler(proc/'demanda_horaria_tefe_2026.csv'); mapa={r['din_instante']:float(r['val_cargaenergiahomwmed']) for r in norte}
    conferir(len(norte)==len(mapa)==len(curva)==8760 and all(math.isclose(mapa[r['din_instante_referencia']],float(r['carga_norte_original_mw']),abs_tol=1e-8,rel_tol=0) for r in curva),'8760 horas originais Norte correspondem ao CSV bruto')
    x=carregar_referencia(); conferir(len(x)==8760,'Imputacao semanal e calibracao base verificadas pelo carregador')
    tabela(ler(proc/'auditoria_curva_norte_2023.csv'),[('din_instante_referencia','Hora',str),('carga_original_mw','Original MW',num()),('carga_7_dias_antes_mw','-7 dias',num()),('carga_7_dias_depois_mw','+7 dias',num()),('carga_reconstruida_mw','Corrigida MW',num())])
    print('Perfil Norte 2023 inspirado no estudo IAEE; nao e a serie dos autores nem curva medida local. D=a*x+b; pico e energia calibrados a cada ano.')
    perfis,metas=construir_perfis_tefe(2066)
    tabela(metas,[('ano','Ano',str),('natureza','Origem',str),('pico_mw','Pico MW',num()),('carga_mwh','Energia MWh',num(2)),('demanda_min_mw','Min MW',num()),('fator_carga','FC',pct(2)),('a','a',num(9)),('b_mw','b MW',num(6))])
    conferir(all(np.isclose(d.max(),m['pico_mw'],atol=1e-9,rtol=0) and np.isclose(d.sum(),m['carga_mwh'],atol=1e-6,rtol=0) for d,m in zip(perfis,metas)), 'Pico e energia de todas as curvas anuais conferidos')
    print('2026–2030: EPE. 2031–2066: extrapolacao propria. Ano padrao 8760 h.')


def consolidar():
    p=RAIZ/'resultados/tefe'; r=json.loads((p/'resumo.json').read_text(encoding='utf-8'))
    print('--- Composicao, momentos e horizonte ---')
    tabela([dict(cenario=k,**v) for k,v in r['cenarios'].items()],[('cenario','Cenario',str),('unidades','UG',str),('capacidade_mw','MW',num()),('capacidade_esperada_mw','E[C] MW',num()),('variancia_mw2','Var MW2',num(6)),('estados_copt','Estados',str),('primeira_inadequacao','Inadequacao',str),('anos_adequados','Anos adequados',str)])
    print('\n--- Indices anuais completos de Tefe ---')
    linhas=ler(p/'indices_anuais.csv')
    for nome in r['cenarios']:
        print('\n'+nome)
        tabela([x for x in linhas if x['cenario']==nome],[('ano','Ano',str),('pico_mw','Pico MW',num()),('LOLP','LOLP',pct(6)),('LOLE_h','LOLE h',num(6)),('EDNS_mw','EDNS MW',num(8)),('EENS_mwh','EENS MWh',num(6)),('risco_energia','EENS norm.',pct(6)),('adequado','Adequado',str)])
    print('\n--- Auditoria do desempate de A: sem reselecao ---')
    tabela(ler(p/'auditoria_empates_A.csv'),[('codigos','Codigo',str),('potencia_adicional_mw','MW',num()),('escolhido','Escolhido',str),('avaliacoes_adequadas_janela','Avaliacoes adequadas',str),('primeira_inadequacao','Inadequacao',str)])
    print('\n--- Sintese dos quatro experimentos (anos adequados desde a expansao) ---')
    def duracao(arquivo, campos):
        rows=ler(RAIZ/'resultados'/arquivo); inicio=int(rows[0]['ano'])
        return [next((int(x['ano'])-inicio for x in rows if x[k]=='False'),len(rows)) for k in campos]
    pares=[('RTS-96 catalogo',*duracao('comparacao_expansoes_rts96.csv',('adequado_A','adequado_B'))),('RTS-96 controle',*duracao('comparacao_distribuicao_potencia.csv',('adequada_concentrada','adequada_distribuida'))),('Tefe catalogo',r['cenarios']['A']['anos_adequados'],r['cenarios']['B']['anos_adequados']),('Tefe controle',r['cenarios']['Controle A']['anos_adequados'],r['cenarios']['Controle B']['anos_adequados'])]
    tabela([dict(experimento=n,a=a,b=b,ganho=(b-a)/a) for n,a,b in pares],[('experimento','Experimento',str),('a','A anos',str),('b','B anos',str),('ganho','Ganho B',pct(1))])
    print('Controle: mesma potencia adicional e FOR individual; catalogo: diferencas de potencia e FOR. Desempates ONS06/ONS08 superam B; nao ha superioridade universal de LOLE.')
    print('Limites academicos: LOLE <=24 h/ano e EENS/energia <=5%; uma expansao. NH1, falhas independentes, sem manutencao programada, rede, combustivel, custos ou hibridizacao. Curva sintetica e analogia nao validam operacao real de Tefe.')


ETAPAS = [
 ('01 — Sistema didatico: estados, MC nao sequencial, indices, convergencia e estudos historicos de limite/expansao/sensibilidade', 'scripts.demonstracao_base', 'M01–M03; busca de capacidade minima foi exploratoria, nao objetivo final.'),
 ('02 — Modelo sequencial: MTTF, MTTR, equivalencia de FOR, IC95 e indices cronologicos', 'scripts.validar_sequencial', 'M04 em diante; 400 trajetorias, sistema didatico.'),
 ('03 — Validacao sequencial RTS-96 reduzido', 'scripts.validar_cenario_rts96', 'Tres unidades U12/U20/U50, 2000 trajetorias.'),
 ('04 — Verificacao do periodo de demanda e amostragem pareada', 'scripts.comparar_periodos_rts96', '8736 x 8760 h; 400/2000 trajetorias; dia adicional repetido.'),
 ('05 — IEEE RTS-96 completo: COPT e Monte Carlo sequencial', 'scripts.validar_parque_rts96', '32 unidades; 1000 trajetorias; referencia NH1, nao medicao empirica.'),
 ('06 — Projecao da adequacao sem expansao', 'scripts.projetar_adequacao', 'Crescimento ilustrativo de 2% a.a.; identifica primeiro ano inadequado.'),
 ('07 — RTS-96: expansao unica e selecao A/B', 'scripts.comparar_expansoes_rts96', 'Catalogo de nove tipos; 714 combinacoes; mesma configuracao durante acompanhamento.'),
 ('08 — RTS-96: experimento controlado de granularidade', 'scripts.comparar_distribuicao_potencia', '649 MW adicionais, FOR 5% em ambas; comparacao de 2 e 4 unidades.'),
 ('09 — Dados ONS, catalogos e modelagem documental de Tefe', '--auditar-dados', 'Confirmacao de integridade, cruzamento, estimacao, parque e curva; nao validacao empirica da confiabilidade local.'),
 ('10 — Tefe: simulacao de adequacao, expansao e controle', 'scripts.estudar_tefe', 'Janela original, acompanhamento ate 2066; sem novos cenarios.'),
 ('11 — Consolidacao de todos os resultados e auditoria dos empates', '--consolidar', 'Tabelas dos resultados existentes, com indices anuais e limites.'),
 ('12 — Regressao automatizada do projeto', '--testes', '126 testes esperados, incluindo regressao de Tefe; nao equivale a validacao empirica local.'),
]


def executar(pausar=False):
    destino=RAIZ/'resultados'/'demonstracao'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    destino.mkdir(parents=True)
    env=os.environ.copy(); env.update(MPLBACKEND='Agg',PYTHONIOENCODING='utf-8',PYTHONUNBUFFERED='1',PYTHONDONTWRITEBYTECODE='1')
    # O workspace temporario isola todas as escritas dos scripts historicos.
    with tempfile.TemporaryDirectory(prefix='confiabilidade_demo_') as tmp, (destino/'demonstracao.txt').open('w',encoding='utf-8') as log:
        work=Path(tmp)
        for nome in ('analise','modelos','simulacao','scripts','tests','dados'):
            shutil.copytree(RAIZ/nome,work/nome,ignore=shutil.ignore_patterns('__pycache__','*.pyc','.pytest_cache'))
        shutil.copy2(RAIZ/'main_teorico.py',work/'main_teorico.py')
        (work/'resultados').mkdir()
        def emitir(s):
            print(s,flush=True); log.write(s+'\n'); log.flush()
        emitir('DEMONSTRACAO CRONOLOGICA — CONFIABILIDADE | reproducao dos experimentos existentes')
        emitir('Sementes e tamanhos amostrais originais; nenhuma nova selecao de premissas.\nSaidas: '+str(destino))
        try:
            for titulo, alvo, nota in ETAPAS:
                emitir('\n'+'='*78+'\n'+titulo+'\n'+nota+'\n'+'='*78)
                if pausar: input('Pressione Enter para executar esta etapa...')
                if alvo=='--testes': args=['-m','pytest','-q','-rs']
                elif alvo.startswith('--'): args=['main_teorico.py',alvo]
                else: args=['-m',alvo]
                emitir('Comando: python '+' '.join(args))
                with subprocess.Popen([sys.executable,'-u',*args],cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf-8',errors='replace') as child:
                    for linha in child.stdout: emitir(linha.rstrip('\r\n'))
                    rc=child.wait()
                if rc: raise RuntimeError(f'Etapa falhou (codigo {rc}): {titulo}')
                emitir('[EXECUCAO CONCLUIDA] '+titulo)
            emitir('\nDEMONSTRACAO CONCLUIDA. Os resultados originais foram preservados.')
        finally:
            shutil.copytree(work/'resultados',destino/'reproduzidos',dirs_exist_ok=True)
            emitir('Log e arquivos reproduzidos: '+str(destino))
    return destino


if __name__=='__main__':
    if sys.argv[1:]==['--auditar-dados']: auditoria_dados()
    elif sys.argv[1:]==['--consolidar']: consolidar()
    else:
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--pausar',action='store_true',help='Pausa antes de cada etapa (para apresentacao).')
        grupo=parser.add_mutually_exclusive_group()
        grupo.add_argument('--somente-graficos',action='store_true',help='Le os resultados oficiais existentes sem repetir simulacoes.')
        grupo.add_argument('--sem-graficos',action='store_true',help='Executa somente a demonstracao anterior (exportacoes originais preservadas).')
        parser.add_argument('--sem-navegador',action='store_true',help='Gera a galeria sem tentar abrir o navegador.')
        args=parser.parse_args()
        if args.somente_graficos:
            if args.pausar: parser.error('--pausar nao se aplica a --somente-graficos')
            from scripts.galeria_demonstracao import gerar_galeria
            pasta=RAIZ/'resultados/demonstracao'
            anteriores=sorted(pasta.glob('*/reproduzidos'),reverse=True)
            hist=next((p for p in anteriores if (p/'teorico_figura_01.png').is_file() and (p.parent/'demonstracao.txt').is_file() and 'DEMONSTRACAO CONCLUIDA.' in (p.parent/'demonstracao.txt').read_text(encoding='utf-8')),None)
            destino=pasta/('graficos_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
            gerar_galeria(RAIZ,RAIZ/'resultados',destino,not args.sem_navegador,hist)
        else:
            destino=executar(args.pausar)
            if not args.sem_graficos:
                from scripts.galeria_demonstracao import gerar_galeria
                gerar_galeria(RAIZ,destino/'reproduzidos',destino,not args.sem_navegador)
