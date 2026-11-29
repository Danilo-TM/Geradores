"""Contrato do catalogo ONS tratado. Nenhum dado bruto e inferido aqui.

A etapa 14 registra os arquivos originais. A etapa 15 valida tecnologia,
identificadores, unidades e definicoes dos indicadores antes da conversao.
"""
import csv
from pathlib import Path
from math import isfinite

from modelos.geradores_sequenciais import GeradorSequencial
from simulacao.copt import escolher_escala

RAIZ = Path(__file__).resolve().parents[1]
CATALOGO_ONS = RAIZ / "dados/ons/processados/catalogo_ons.csv"
MAX_MODELOS = 10
POTENCIA_MIN_MW = 1.0
POTENCIA_MAX_MW = 10.0
COLUNAS = ("codigo", "tecnologia", "potencia_mw", "mttf_h", "mttr_h",
           "ceg", "cod_equipamento", "periodo_referencia", "fonte", "metodo_estimativa")


def estimar_tempos_por_eventos(horas_funcionamento, horas_reparo, numero_falhas):
    """Estimadores por exposicao/eventos de um modelo binario reparavel.

    Usar somente exposicoes e eventos coerentes, em horas, na mesma amostra.
    Nao converte automaticamente indicadores ONS. Sem eventos, nao estima
    tempos finitos; a observacao deve ser tratada em etapa posterior.
    """
    if any(isinstance(x, bool) or not isfinite(x) or x <= 0
           for x in (horas_funcionamento, horas_reparo, numero_falhas)):
        raise ValueError("Exposicoes e numero de falhas devem ser positivos e finitos.")
    if int(numero_falhas) != numero_falhas:
        raise ValueError("Numero de falhas deve ser inteiro.")
    return horas_funcionamento / numero_falhas, horas_reparo / numero_falhas


def carregar_catalogo_ons(caminho=CATALOGO_ONS):
    """Carrega exclusivamente modelos revisados, com rastreabilidade.

    CSV separado por virgulas, ponto decimal e tempos em horas.
    Limite de 10 modelos distintos, potencia nominal entre 1 e 10 MW.
    A origem e o metodo sao obrigatorios; nao substitui auditoria dos dados.
    """
    caminho = Path(caminho)
    with caminho.open(encoding="utf-8-sig", newline="") as arquivo:
        leitor = csv.DictReader(arquivo)
        if not set(COLUNAS).issubset(leitor.fieldnames or []):
            raise ValueError("Colunas obrigatorias ausentes no catalogo ONS.")
        catalogo = {}
        for linha in leitor:
            if any(not (linha[c] or "").strip() for c in COLUNAS):
                raise ValueError(f"Campo obrigatorio vazio na linha {leitor.line_num}.")
            codigo = linha["codigo"].strip()
            if codigo in catalogo:
                raise ValueError(f"Codigo duplicado: {codigo}")
            potencia = float(linha["potencia_mw"])
            if not POTENCIA_MIN_MW <= potencia <= POTENCIA_MAX_MW:
                raise ValueError(f"Modelo {codigo}: potencia fora da faixa de 1 a 10 MW.")
            fonte = (f"{linha['fonte']} | CEG={linha['ceg']} | unidade={linha['cod_equipamento']}"
                     f" | periodo={linha['periodo_referencia']} | tecnologia={linha['tecnologia']}"
                     f" | metodo={linha['metodo_estimativa']}")
            catalogo[codigo] = GeradorSequencial(codigo, potencia, float(linha["mttf_h"]),
                                                 float(linha["mttr_h"]), fonte)
            if len(catalogo) > MAX_MODELOS:
                raise ValueError("Catalogo ONS deve conter no maximo 10 modelos.")
    if not catalogo:
        raise ValueError("Catalogo ONS ainda nao possui modelos validados.")
    escolher_escala(catalogo.values())
    return catalogo
