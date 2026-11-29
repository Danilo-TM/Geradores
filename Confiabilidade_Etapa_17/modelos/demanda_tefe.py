"""Curvas anuais sinteticas de Tefe, calibradas por pico e energia."""
import csv
from pathlib import Path
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
PROCESSADOS = RAIZ / 'dados/tefe/processados'
CURVA = PROCESSADOS / 'demanda_horaria_tefe_2026.csv'
PROJECAO = PROCESSADOS / 'projecao_demanda_tefe.csv'
ANO_BASE = 2026
HORAS = 8760


def calibrar_curva(referencia, pico_mw, carga_mwh):
    x = np.asarray(referencia, dtype=float)
    if x.shape != (HORAS,) or not np.all(np.isfinite(x)) or np.any(x < 0):
        raise ValueError('Referencia horaria invalida.')
    media = carga_mwh / HORAS
    if not (np.isfinite(pico_mw) and np.isfinite(media) and 0 < media < pico_mw and x.max() > x.mean()):
        raise ValueError('Metas de calibracao invalidas.')
    a = (pico_mw-media)/(x.max()-x.mean())
    b = media-a*x.mean()
    d = a*x+b
    if np.any(d < 0) or not np.isclose(d.max(), pico_mw, atol=1e-9, rtol=0) or not np.isclose(d.sum(), carga_mwh, atol=1e-6, rtol=0):
        raise ValueError('Calibracao afim nao fisica ou inconsistente.')
    return d, float(a), float(b)


def carregar_referencia(caminho=CURVA):
    with Path(caminho).open(encoding='utf-8-sig', newline='') as f:
        linhas = list(csv.DictReader(f))
    horas = [int(r['hora']) for r in linhas]
    instantes = np.array([r['din_instante_referencia'] for r in linhas], dtype='datetime64[s]')
    esperados = np.arange(np.datetime64('2023-01-01T00:00:00'), np.datetime64('2024-01-01T00:00:00'), np.timedelta64(1,'h'))
    if horas != list(range(1,HORAS+1)) or not np.array_equal(instantes, esperados):
        raise ValueError('Horas ausentes, duplicadas ou fora de ordem.')
    x = np.array([float(r['carga_norte_corrigida_mw']) for r in linhas])
    original = np.array([float(r['carga_norte_original_mw']) for r in linhas])
    mascara = (instantes >= np.datetime64('2023-08-15T08:00:00')) & (instantes <= np.datetime64('2023-08-15T14:00:00'))
    indices = np.flatnonzero(mascara)
    if (not np.allclose(x[~mascara], original[~mascara], rtol=0, atol=1e-8)
            or not np.allclose(x[indices], (original[indices-168]+original[indices+168])/2, rtol=0, atol=1e-8)):
        raise ValueError('Correcao de carga divergente da metodologia.')
    d, _, _ = calibrar_curva(x, 21.633, 129770.)
    if not np.allclose(d, [float(r['demanda_mw']) for r in linhas], rtol=0, atol=1e-8):
        raise ValueError('Curva base diverge da calibracao registrada.')
    return x


def construir_perfis_tefe(ano_final=2056, caminho_curva=CURVA, caminho_projecao=PROJECAO):
    if not isinstance(ano_final, int) or ano_final < ANO_BASE:
        raise ValueError('Ano final invalido.')
    x = carregar_referencia(caminho_curva)
    with Path(caminho_projecao).open(encoding='utf-8-sig', newline='') as f:
        linhas = list(csv.DictReader(f))
    metas = {int(r['ano']): (float(r['pico_mw']), float(r['carga_mwh'])) for r in linhas}
    if len(linhas) != 5 or set(metas) != set(range(2026,2031)) or metas[2026] != (21.633,129770.):
        raise ValueError('Projecoes oficiais incompletas ou inconsistentes.')
    gp, ge = ((metas[2030][i]/metas[2026][i])**.25-1 for i in range(2))
    perfis, dados = [], []
    for ano in range(ANO_BASE, ano_final+1):
        pico, carga = metas[ano] if ano in metas else (metas[2030][0]*(1+gp)**(ano-2030), metas[2030][1]*(1+ge)**(ano-2030))
        d,a,b = calibrar_curva(x,pico,carga)
        perfis.append(d)
        dados.append(dict(ano=ano, natureza='EPE ciclo 2025' if ano in metas else 'Extrapolacao propria',
            pico_mw=pico, carga_mwh=carga, demanda_min_mw=float(d.min()),
            demanda_media_mw=float(d.mean()), fator_carga=carga/(HORAS*pico), a=a,b_mw=b))
    return np.asarray(perfis), dados
