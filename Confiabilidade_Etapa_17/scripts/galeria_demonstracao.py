"""Visualizacao dos resultados existentes. Nao executa simulacoes de confiabilidade."""
import csv
import html
import json
import shutil
import webbrowser
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def ler(p):
    with p.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def valores(linhas, campo):
    return np.asarray([float(r[campo]) for r in linhas])


def gerar_galeria(raiz, resultados, destino, abrir=True, historicos=None):
    """Le CSVs/JSON da execucao escolhida; grava apenas em destino."""
    raiz, resultados, destino = map(Path, (raiz, resultados, destino))
    destino.mkdir(parents=True, exist_ok=True)
    figuras = destino / 'figuras'
    figuras.mkdir(exist_ok=True)
    secoes = {s: [] for s in ('Fundamentos', 'IEEE RTS-96', 'Tefé — demanda', 'Tefé — adequação', 'Síntese')}
    r = json.loads((resultados/'tefe/resumo.json').read_text(encoding='utf-8-sig'))
    entrada = r['ano_expansao']; fim = r['fim_acompanhamento']
    lole = float(r['limite_lole_h']); eens = 100*float(r['limite_eens_fracao'])
    def plot(sec, nome, titulo, nota, xlabel, ylabel, desenhar):
        fig, ax = plt.subplots(figsize=(11, 5.6), layout='constrained')
        desenhar(ax)
        ax.set(title=titulo, xlabel=xlabel, ylabel=ylabel)
        ax.grid(True, alpha=.23)
        handles, labels = ax.get_legend_handles_labels()
        if handles: ax.legend(loc='best', fontsize=9)
        arq = nome+'.png'
        fig.savefig(figuras/arq, dpi=150, facecolor='white')
        plt.close(fig)
        secoes[sec].append((arq,titulo,nota))
    def importar(sec, arq, titulo, nota):
        candidatos = [resultados/arq]
        if historicos is not None: candidatos.append(Path(historicos)/arq)
        for p in candidatos:
            if p.is_file():
                shutil.copy2(p, figuras/arq)
                secoes[sec].append((arq,titulo,nota))
                return
    for i,titulo in enumerate(('Curva diária do sistema teórico','Limite de EENS do sistema teórico','Limite de LOLE do sistema teórico','Dimensionamento histórico por FOR','LOLE das expansões mínimas'),1):
        importar('Fundamentos',f'teorico_figura_{i:02}.png',titulo,'Experimento didático original; não é resultado de Tefé.')
    if not secoes['Fundamentos']:
        importar('Fundamentos','expansao_por_for.png','Dimensionamento histórico por FOR','Experimento didático original.')
        importar('Fundamentos','lole_das_expansoes.png','LOLE das expansões mínimas','Experimento didático original.')
    from modelos.demanda_rts96 import criar_demanda_rts96
    d=criar_demanda_rts96(completar_ano=True)
    plot('IEEE RTS-96','rts_carga','IEEE RTS-96 — demanda horária', '8.760 horas, incluindo a repetição do primeiro dia para completar o ano.', 'Hora do ano','MW',lambda ax: ax.plot(np.arange(1,len(d)+1),d,lw=.65))
    rt=ler(resultados/'projecao_adequacao_rts96.csv')
    ca=ler(resultados/'comparacao_expansoes_rts96.csv')
    co=ler(resultados/'comparacao_distribuicao_potencia.csv')
    def rts_plot(linhas, campos, limite):
        def draw(ax):
            for campo,nome,fator in campos:
                ax.plot(valores(linhas,'ano'),valores(linhas,campo)*fator,label=nome,marker='.',lw=1.6)
            ax.axhline(limite,ls='--',color='black',label=f'Limite acadêmico: {limite:g}')
            ax.set_yscale('log')
        return draw
    for nome, linhas, campos_l, campos_e in [
        ('original',rt,[('LOLE_h','Sem expansão',1)],[('risco_energia','Sem expansão',100)]),
        ('catálogo',ca,[('lole_original_h','Sem expansão',1),('lole_A_h','A',1),('lole_B_h','B',1)],[('eens_original_pct','Sem expansão',1),('eens_A_pct','A',1),('eens_B_pct','B',1)]),
        ('controle',co,[('lole_concentrada_h','Concentrada',1),('lole_distribuida_h','Distribuída',1)],[('eens_concentrada_pct','Concentrada',1),('eens_distribuida_pct','Distribuída',1)])]:
        for ind,campos,lim,y in [('LOLE',campos_l,lole,'LOLE (h/ano)'),('EENS',campos_e,eens,'EENS / energia demandada (%)')]:
            plot('IEEE RTS-96',f'rts_{nome.replace("á","a")}_{ind.lower()}',f'RTS-96 — {nome}: {ind}', 'Resultados anuais existentes. Eixo vertical logarítmico; limites de estudo, não normas regulatórias.', 'Ano relativo',y,rts_plot(linhas,campos,lim))
    curva=ler(raiz/'dados/tefe/processados/demanda_horaria_tefe_2026.csv')
    horas=valores(curva,'hora'); carga=valores(curva,'demanda_mw')
    plot('Tefé — demanda','tefe_horaria','Tefé — demanda horária sintética de 2026','Perfil regional Norte 2023 corrigido e calibrado ao pico e à energia anual EPE; não é medição local.','Hora do ano','Demanda (MW)',lambda ax: ax.plot(horas,carga,lw=.65))
    def diario(ax):
        ax.plot(np.arange(24),carga.reshape(-1,24).mean(axis=0),marker='o',label='Média de cada hora')
        ax.set_xticks(np.arange(0,24,2))
    plot('Tefé — demanda','tefe_diaria','Tefé — perfil médio diário de 2026','Horários da série regional de referência; não representam necessariamente o fuso horário local.','Hora de referência','Demanda média (MW)',diario)
    idx=valores(curva,'hora_reconstruida').astype(bool)
    def correcao(ax):
        sel=np.arange(np.flatnonzero(idx)[0]-2,np.flatnonzero(idx)[-1]+4)
        for campo,nome in [('carga_norte_original_mw','Original'),('carga_norte_corrigida_mw','Corrigida')]:
            ax.plot(sel-(sel[0]-6),valores(curva,campo)[sel],marker='o',label=nome)
        ax.axvspan(8,14,alpha=.12,label='7 horas imputadas')
    plot('Tefé — demanda','norte_correcao','Norte — correção da interrupção de 15/08/2023','Imputação semanal já registrada; não altera os dados brutos.','Hora de referência','Carga regional (MW)',correcao)
    proj=ler(resultados/'tefe/projecao_calibrada.csv'); anos=valores(proj,'ano')
    if int(anos[-1])!=fim: raise ValueError('Horizonte da projeção diverge do resumo.')
    linhas=ler(resultados/'tefe/indices_anuais.csv')
    grupos={n:sorted([z for z in linhas if z['cenario']==n],key=lambda z:int(z['ano'])) for n in r['cenarios']}
    for n,g in grupos.items():
        if not np.array_equal(valores(g,'ano'),anos): raise ValueError('Horizonte divergente: '+n)
    def marcas(ax):
        ax.axvspan(2030.5,fim,alpha=.065,color='gray',label='Extrapolação própria (2031+)')
        ax.axvline(entrada,ls=':',color='gray',label=f'Expansão: {entrada}')
        ax.set_xlim(anos[0],anos[-1])
    def potencia(ax):
        for campo,nome in [('pico_mw','Demanda máxima'),('demanda_media_mw','Demanda média'),('demanda_min_mw','Demanda mínima')]:
            ax.plot(anos,valores(proj,campo),label=nome)
        for n in ('Sem expansao','A','B'):
            ax.step(anos,valores(grupos[n],'capacidade_mw'),where='post',ls='--',label='Capacidade '+('original' if n=='Sem expansao' else n))
        marcas(ax)
    plot('Tefé — demanda','tefe_projecao_mw','Tefé — demanda projetada e capacidade instalada','2026–2030: EPE; após 2030: extrapolação própria. Potência nominal não equivale à disponibilidade probabilística.','Ano','MW',potencia)
    def energia(ax):
        ax.plot(anos,valores(proj,'carga_mwh'),label='Energia anual projetada'); marcas(ax)
    plot('Tefé — demanda','tefe_projecao_mwh','Tefé — projeção da energia demandada','Calibração anual independente do pico. Ano padronizado de 8.760 horas.','Ano','Energia (MWh/ano)',energia)
    def indices(nomes,campo,fator,limite):
        def draw(ax):
            for n in nomes:
                g=grupos[n]; x=valores(g,'ano'); y=valores(g,campo)*fator
                # Nao repetir a trajetoria comum anterior a expansao.
                mask=x>=entrada if n!='Sem expansao' else np.ones(len(x),bool)
                label='Sem expansão' if n=='Sem expansao' else n
                ax.plot(x[mask],np.where(y[mask]>0,y[mask],np.nan),label=label,lw=1.8)
                falha=r['cenarios'][n]['primeira_inadequacao']
                if falha is not None:
                    i=np.flatnonzero(x==falha)
                    if len(i) and y[i[0]]>0:
                        ax.scatter(x[i[0]],y[i[0]],s=28,zorder=5)
                        if campo=='LOLE_h':
                            ax.annotate(str(falha),(x[i[0]],y[i[0]]),xytext=(4,9),textcoords='offset points',fontsize=9)
            if limite is not None: ax.axhline(limite,color='black',ls='--',label=f'Limite acadêmico: {limite:g}')
            marcas(ax); ax.set_yscale('log')
        return draw
    for sufixo, nomes, titulo in [('catalogo',('Sem expansao','A','B'),'Catálogo'),('controle',('Sem expansao','Controle A','Controle B'),'Controle')]:
        for campo,fator,lim,y,tag in [('LOLE_h',1,lole,'LOLE (h/ano)','lole'),('risco_energia',100,eens,'EENS / energia demandada (%)','eens_pct'),('EENS_mwh',1,None,'EENS (MWh/ano)','eens_mwh')]:
            nota='Marcadores: primeira inadequação pelo critério conjunto. Escala logarítmica; zeros não são desenhados. Antes da expansão, as trajetórias são iguais ao parque original.'
            if tag=='eens_pct': nota+=' O limite de 5% é relativo à energia demandada.'
            if tag=='eens_mwh': nota+=' O limite de EENS é percentual, apresentado no gráfico normalizado.'
            plot('Tefé — adequação',f'tefe_{sufixo}_{tag}',f'Tefé — {titulo}: {y}',nota,'Ano',y,indices(nomes,campo,fator,lim))
    def dur(linhas,campos):
        ini=int(linhas[0]['ano']); return [next((int(z['ano'])-ini for z in linhas if z[k]=='False'),len(linhas)) for k in campos]
    pares=[dur(ca,['adequado_A','adequado_B']),dur(co,['adequada_concentrada','adequada_distribuida']),[r['cenarios'][n]['anos_adequados'] for n in ('A','B')],[r['cenarios'][n]['anos_adequados'] for n in ('Controle A','Controle B')]]
    def resumo(ax):
        x=np.arange(4); p=np.asarray(pares)
        for i, nome in enumerate(('Concentrada','Distribuída')):
            b=ax.bar(x+(i-.5)*.34,p[:,i],width=.34,label=nome); ax.bar_label(b)
        ax.set_xticks(x,['RTS-96\ncatálogo','RTS-96\ncontrole','Tefé\ncatálogo','Tefé\ncontrole']); ax.set_ylim(0,p.max()*1.2)
    plot('Síntese','horizontes','Anos adequados após a expansão','Comparação dos quatro experimentos existentes. O catálogo não isola a granularidade; os controles igualam potência adicional e FOR.','Experimento','Anos',resumo)
    def empates(ax):
        es=r['empates_A']; nomes=[z['codigos'] for z in es]+['B']; anos2=[z['primeira_inadequacao'] or fim+1 for z in es]+[r['cenarios']['B']['primeira_inadequacao'] or fim+1]
        b=ax.bar(nomes,np.array(anos2)-entrada); ax.bar_label(b); ax.set_ylim(0,max(anos2)-entrada+4)
    plot('Síntese','empates','Tefé — auditoria do desempate de A','Alternativas ONS06 e ONS08 superam B no acompanhamento. Nenhuma alternativa foi reselecionada.','Configuração','Anos adequados',empates)
    esc=html.escape
    partes=['<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Confiabilidade | Galeria de resultados</title><style>body{font:16px system-ui,sans-serif;color:#203040;max-width:1100px;margin:0 auto;padding:24px;background:#f3f5f7}h1{font-size:2rem}nav{position:sticky;top:0;background:#fff;padding:12px;border:1px solid #ddd;border-radius:8px;z-index:2;display:flex;gap:12px;flex-wrap:wrap}a{color:#145681}article{background:white;border:1px solid #dce2e7;padding:16px;margin:18px 0;border-radius:9px;break-inside:avoid}img{width:100%;height:auto}h2{scroll-margin-top:100px}h3{margin:0 0 8px}p{line-height:1.45}.note{color:#526271} @media print{nav{display:none}body{background:white;padding:0}article{page-break-inside:avoid}}</style><body><h1>Confiabilidade — demonstração visual</h1><p>Resultados já produzidos. Tefé é um cenário teórico, com curva sintética, parâmetros por analogia e extrapolação após 2030. Limites acadêmicos: '+f'{lole:g} h/ano de LOLE e {eens:g}% de EENS normalizada.</p>']
    partes.append('<nav>'+ ' '.join(f'<a href="#s{i}">{esc(s)}</a>' for i,s in enumerate(secoes))+'</nav>')
    for i,(s,items) in enumerate(secoes.items()):
        partes.append(f'<h2 id="s{i}">{esc(s)}</h2>')
        if not items: partes.append('<p>Figuras históricas indisponíveis nesta execução. Execute a demonstração integral.</p>')
        for arq,titulo,nota in items:
            url=esc('figuras/'+arq,quote=True)
            partes.append(f'<article><h3>{esc(titulo)}</h3><a href="{url}" target="_blank"><img src="{url}" alt="{esc(titulo,quote=True)}" loading="lazy"></a><p class="note">{esc(nota)}</p><a href="{url}" download>Salvar PNG</a></article>')
    partes.append('</body></html>')
    pagina=destino/'galeria.html'; pagina.write_text('\n'.join(partes),encoding='utf-8')
    print(f'Galeria: {pagina} | {sum(map(len,secoes.values()))} figuras')
    if abrir:
        try:
            if not webbrowser.open(pagina.resolve().as_uri()): print('Abra galeria.html manualmente no navegador.')
        except (OSError, webbrowser.Error): print('Abra galeria.html manualmente no navegador.')
    return pagina
