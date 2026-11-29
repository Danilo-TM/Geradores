
"""Busca exaustiva de uma unica expansao de geracao.

Estrategia A:
    Metade inteira do numero de unidades de B,
    com potencia adicional mais proxima da de B
    entre as combinacoes adequadas no ano de entrada.

Estrategia B:
    Maior numero de avaliacoes anuais adequadas
    no horizonte pos-expansao.
    Desempate: menor potencia adicional.

Todas as unidades adicionais entram em operacao
no inicio do mesmo ano.
"""

from collections import Counter
from dataclasses import replace
from itertools import combinations_with_replacement

import numpy as np

from simulacao.copt import (
    construir_copt_passos, escolher_escala, potencia_em_passos, for_do_gerador
)


def catalogo_padrao_rts96():
    """Adaptador legado; o nucleo aceita qualquer catalogo fornecido."""
    from modelos.parametros_rts96 import criar_unidades_rts96
    from modelos.sistema_rts96 import QUANTIDADES_RTS96
    return {codigo: criar_unidades_rts96(codigo, 1)[0] for codigo in QUANTIDADES_RTS96}


def _validar_catalogo(catalogo):
    catalogo = dict(catalogo)
    if not 1 <= len(catalogo) <= 10:
        raise ValueError("O catalogo deve conter de 1 a 10 modelos.")
    if any(not isinstance(c, str) or not c.strip() for c in catalogo):
        raise ValueError("Codigos de modelos invalidos.")
    for unidade in catalogo.values():
        for_do_gerador(unidade)
    return catalogo


def criar_parque_expandido(geradores_base, alternativa, catalogo=None):
    """Materializa a expansao com o mesmo catalogo utilizado na selecao."""
    if catalogo is None:
        catalogo = catalogo_padrao_rts96()
    catalogo = _validar_catalogo(catalogo)
    parque = list(geradores_base)
    nomes = {gerador.nome for gerador in parque}

    for codigo, quantidade in Counter(alternativa["codigos"]).items():
        numero = 1
        if codigo not in catalogo:
            raise ValueError(f"Modelo ausente no catalogo: {codigo}")
        for _ in range(quantidade):
            unidade = catalogo[codigo]
            nome = f"{codigo}_exp_{numero}"
            while nome in nomes:
                numero += 1
                nome = f"{codigo}_exp_{numero}"
            parque.append(replace(unidade, nome=nome))
            nomes.add(nome)
            numero += 1

    return parque


def _copt_densa(geradores, escala=1):
    """Transforma a COPT em vetor indexado por passos de capacidade."""
    probabilidades, _ = construir_copt_passos(geradores, escala)

    maior_potencia = max(probabilidades)
    vetor = np.zeros(maior_potencia + 1, dtype=float)

    for potencia, probabilidade in probabilidades.items():
        vetor[int(potencia)] = probabilidade

    return vetor


def _adicionar_unidade(distribuicao, potencia_mw, taxa_for):
    """Acrescenta uma unidade usando convolucao."""

    nova = np.zeros(
        len(distribuicao) + potencia_mw,
        dtype=float
    )

    # Unidade indisponivel.
    nova[:len(distribuicao)] += (
        distribuicao * taxa_for
    )

    # Unidade disponivel.
    nova[potencia_mw:] += (
        distribuicao * (1.0 - taxa_for)
    )

    return nova


def _preparar_perfil(demanda_mw, escala=1):
    """Agrupa horas que possuem o mesmo limiar de deficit."""

    demanda = np.asarray(demanda_mw, dtype=float)

    # Como as capacidades sao inteiras em MW,
    # o deficit depende do limiar ceil(demanda).
    # Compara em MW para tratar corretamente a igualdade na malha.
    # O arredondamento binario de demanda*escala nao deve transformar
    # uma igualdade de capacidade em deficit.
    passos = demanda * escala
    if np.any(~np.isfinite(passos)) or np.any(passos >= 2**62):
        raise ValueError("Demanda fora da escala numerica suportada.")
    inferior = np.floor(passos).astype(np.int64)
    limiares = inferior + (demanda > inferior / escala)

    valores, inversos = np.unique(
        limiares,
        return_inverse=True
    )

    quantidades = np.bincount(
        inversos
    ).astype(float)

    somas_demanda = np.bincount(
        inversos,
        weights=demanda
    )

    energia_total = float(np.sum(demanda))

    return (
        valores,
        quantidades,
        somas_demanda,
        energia_total
    )


def _indices_preparados(
    prob_acumulada,
    potencia_acumulada,
    perfil
):
    """Calcula LOLE e EENS usando somas acumuladas."""

    limiares, quantidades, somas_demanda, energia = perfil

    indices = np.clip(
        limiares,
        0,
        len(prob_acumulada) - 1
    )

    probabilidades = prob_acumulada[indices]
    capacidades_ponderadas = potencia_acumulada[indices]

    lole = float(
        np.dot(quantidades, probabilidades)
    )

    eens = float(
        np.dot(somas_demanda, probabilidades)
        - np.dot(quantidades, capacidades_ponderadas)
    )

    eens = max(eens, 0.0)

    risco_energia = (
        eens / energia if energia > 0 else 0.0
    )

    return lole, eens, risco_energia


def selecionar_expansoes(
    geradores_base,
    demanda_base_mw,
    taxas_crescimento,
    ano_expansao,
    anos_pos_expansao=10,
    max_novas_unidades=4,
    limite_lole_h=24.0,
    limite_eens=0.05,
    catalogo=None,
    max_diferenca_potencia_pct=None,
    demandas_anuais_mw=None
):
    """Busca expansoes; perfis anuais opcionais substituem a projecao escalar.

    Se fornecidos, os perfis incluem o ano zero e taxas_crescimento deve ser [].
    """

    geradores_base = list(geradores_base)

    demanda = np.asarray(
        demanda_base_mw,
        dtype=float
    )

    taxas_lista = list(taxas_crescimento)

    if (
        demanda.ndim != 1
        or demanda.size != 8760
        or not np.all(np.isfinite(demanda))
        or np.any(demanda < 0)
    ):
        raise ValueError("Demanda inicial invalida.")

    if not geradores_base:
        raise ValueError("Parque gerador vazio.")

    if (
        isinstance(ano_expansao, bool)
        or not isinstance(ano_expansao, int)
        or ano_expansao < 0
    ):
        raise ValueError("Ano de expansao invalido.")

    if (
        isinstance(anos_pos_expansao, bool)
        or not isinstance(anos_pos_expansao, int)
        or anos_pos_expansao < 0
    ):
        raise ValueError("Horizonte invalido.")

    if (
        isinstance(max_novas_unidades, bool)
        or not isinstance(max_novas_unidades, int)
        or not 1 <= max_novas_unidades <= 4
    ):
        raise ValueError(
            "Utilize de 1 a 4 unidades adicionais."
        )

    if any(
        isinstance(t, (bool, np.bool_))
        for t in taxas_lista
    ):
        raise ValueError("Taxas de crescimento invalidas.")

    try:
        taxas = np.asarray(taxas_lista, dtype=float)
    except (TypeError, ValueError) as erro:
        raise ValueError(
            "Taxas de crescimento invalidas."
        ) from erro

    ano_final = ano_expansao + anos_pos_expansao

    if (
        taxas.ndim != 1
        or (demandas_anuais_mw is None and len(taxas) < ano_final)
        or not np.all(np.isfinite(taxas))
        or np.any(taxas <= -1.0)
    ):
        raise ValueError(
            "Forneca taxas validas ate o ultimo ano."
        )

    if (
        not np.isfinite(limite_lole_h)
        or not 0 <= limite_lole_h <= 8760
        or not np.isfinite(limite_eens)
        or not 0 <= limite_eens <= 1
    ):
        raise ValueError("Limites de confiabilidade invalidos.")

    # ==========================================
    # CATALOGO DE CANDIDATOS
    # ==========================================

    catalogo = _validar_catalogo(catalogo_padrao_rts96() if catalogo is None else catalogo)
    if max_diferenca_potencia_pct is not None and (
        not np.isfinite(max_diferenca_potencia_pct) or max_diferenca_potencia_pct < 0
    ):
        raise ValueError("Tolerancia de potencia invalida.")
    escala = escolher_escala(geradores_base + list(catalogo.values()))
    tipos = []

    for codigo, unidade in catalogo.items():

        tipos.append({
            "codigo": codigo,
            "potencia": potencia_em_passos(unidade.potencia_mw, escala),
            "for": for_do_gerador(unidade)
        })

    # Protecao contra alocacao excessiva de vetores densos.
    passos_max = sum(potencia_em_passos(g.potencia_mw, escala) for g in geradores_base)
    passos_max += max_novas_unidades * max(t["potencia"] for t in tipos)
    if passos_max > 2_000_000:
        raise ValueError("Malha densa excede 2 milhoes de passos; use um recorte menor ou uma malha exata mais grossa.")
    distribuicao_base = _copt_densa(geradores_base, escala)

    if demandas_anuais_mw is not None:
        from analise.horizonte import validar_perfis_anuais
        if len(taxas):
            raise ValueError("Forneca perfis anuais ou taxas, nao ambos.")
        demandas_anuais_mw = validar_perfis_anuais(demandas_anuais_mw)
        if len(demandas_anuais_mw) <= ano_final:
            raise ValueError("Perfis insuficientes ate o ultimo ano.")
        if not np.array_equal(demanda, demandas_anuais_mw[0]):
            raise ValueError("Demanda inicial difere do primeiro perfil anual.")

    # ==========================================
    # PERFIS DE DEMANDA: ANO DE ENTRADA AO FINAL
    # ==========================================

    perfis = []
    fator = 1.0

    for ano in range(ano_final + 1):

        if ano > 0 and demandas_anuais_mw is None:
            fator *= 1.0 + taxas[ano - 1]

        if ano >= ano_expansao:

            demanda_ano = (demanda * fator if demandas_anuais_mw is None
                           else demandas_anuais_mw[ano])

            if not np.all(np.isfinite(demanda_ano)):
                raise ValueError(
                    "Demanda projetada invalida."
                )

            perfis.append(
                _preparar_perfil(demanda_ano, escala)
            )

    # ==========================================
    # ENUMERACAO DAS COMBINACOES
    # ==========================================

    alternativas_validas = []
    total_avaliadas = 0

    for quantidade_novas in range(
        1,
        max_novas_unidades + 1
    ):

        combinacoes = combinations_with_replacement(
            range(len(tipos)),
            quantidade_novas
        )

        for indices_tipos in combinacoes:

            total_avaliadas += 1

            distribuicao = distribuicao_base.copy()
            potencia_adicional = 0
            codigos = []

            for indice_tipo in indices_tipos:

                tipo = tipos[indice_tipo]

                distribuicao = _adicionar_unidade(
                    distribuicao,
                    tipo["potencia"],
                    tipo["for"]
                )

                potencia_adicional += tipo["potencia"]
                codigos.append(tipo["codigo"])

            # Acumuladas calculadas uma vez
            # para toda a vida util da alternativa.
            prob_acumulada = np.concatenate((
                [0.0],
                np.cumsum(distribuicao)
            ))

            potencia_acumulada = np.concatenate((
                [0.0],
                np.cumsum(
                    (np.arange(len(distribuicao)) / escala)
                    * distribuicao
                )
            ))

            avaliacoes_adequadas = 0
            primeiro_ano_inadequado = None

            for deslocamento, perfil in enumerate(perfis):

                lole, eens, risco = _indices_preparados(
                    prob_acumulada,
                    potencia_acumulada,
                    perfil
                )

                adequado = (
                    lole <= limite_lole_h
                    and risco <= limite_eens
                )

                if not adequado:
                    primeiro_ano_inadequado = (
                        ano_expansao + deslocamento
                    )
                    break

                avaliacoes_adequadas += 1

            # A alternativa deve solucionar
            # a inadequacao no ano de entrada.
            if avaliacoes_adequadas == 0:
                continue

            alternativas_validas.append({
                "codigos": tuple(codigos),
                "numero_unidades": quantidade_novas,
                "potencia_adicional_mw": (
                    potencia_adicional / escala
                ),
                "avaliacoes_adequadas": (
                    avaliacoes_adequadas
                ),
                "primeiro_ano_inadequado": (
                    primeiro_ano_inadequado
                )
            })

    if not alternativas_validas:
        raise RuntimeError(
            "Nenhuma combinacao de ate quatro unidades "
            "atende aos criterios no ano de expansao."
        )

    # ==========================================
    # CLASSIFICACAO B - MAIOR HORIZONTE
    # ==========================================

    # B e escolhida primeiro.
    # Maximiza o numero de avaliacoes adequadas.
    # Em caso de empate, minimiza a potencia.

    classificacao_b = sorted(
        alternativas_validas,
        key=lambda a: (
            -a["avaliacoes_adequadas"],
            a["potencia_adicional_mw"],
            a["numero_unidades"],
            a["codigos"]
        )
    )

    # So considera B se existe uma A adequada com metade das unidades.
    # A tolerancia, quando definida, vale em relacao a potencia de B.
    def candidatos_para(b):
        n_a = b["numero_unidades"] // 2
        p_b = b["potencia_adicional_mw"]
        return [a for a in alternativas_validas
                if n_a >= 1 and a["numero_unidades"] == n_a
                and a["potencia_adicional_mw"] / n_a > p_b / b["numero_unidades"]
                and (max_diferenca_potencia_pct is None or
                     100 * abs(a["potencia_adicional_mw"] - p_b) / p_b <= max_diferenca_potencia_pct + 1e-10)]

    classificacao_b = [b for b in classificacao_b if candidatos_para(b)]
    if not classificacao_b:
        raise RuntimeError("Nao existe par A/B adequado com a relacao de unidades e tolerancia solicitadas.")
    alternativa_b = classificacao_b[0]

    # ==========================================
    # CLASSIFICACAO A - GERACAO CONCENTRADA
    # ==========================================

    # A deve ter metade inteira da quantidade
    # de unidades selecionadas para B.

    quantidade_a = (
        alternativa_b["numero_unidades"] // 2
    )

    if quantidade_a < 1:
        raise RuntimeError(
            "A alternativa B possui menos de duas "
            "unidades. Nao e possivel definir A "
            "com metade inteira dessa quantidade."
        )

    potencia_referencia = (
        alternativa_b["potencia_adicional_mw"]
    )

    # Considera somente combinacoes que
    # atendem aos criterios no ano da expansao.

    candidatos_a = candidatos_para(alternativa_b)

    if not candidatos_a:
        raise RuntimeError(
            "Nao existem combinacoes adequadas "
            "com a quantidade exigida para A."
        )

    # A prioridade e aproximar a capacidade de B.
    # Desempates:
    # 1. Maior horizonte de adequacao;
    # 2. Menor potencia adicional;
    # 3. Ordem dos codigos.

    classificacao_a = sorted(
        candidatos_a,
        key=lambda a: (
            abs(
                a["potencia_adicional_mw"]
                - potencia_referencia
            ),
            -a["avaliacoes_adequadas"],
            a["potencia_adicional_mw"],
            a["codigos"]
        )
    )

    alternativa_a = classificacao_a[0]

    diferenca_potencia = (
        alternativa_a["potencia_adicional_mw"]
        - alternativa_b["potencia_adicional_mw"]
    )

    return {
        "A": alternativa_a,
        "B": alternativa_b,
        "melhores_A": classificacao_a[:5],
        "empates_A": [a for a in classificacao_a if (
            abs(a["potencia_adicional_mw"] - potencia_referencia) == abs(diferenca_potencia)
            and a["avaliacoes_adequadas"] == alternativa_a["avaliacoes_adequadas"]
            and a["potencia_adicional_mw"] == alternativa_a["potencia_adicional_mw"])],
        "melhores_B": classificacao_b[:5],
        "total_avaliadas": total_avaliadas,
        "total_validas": len(alternativas_validas),
        "ano_expansao": ano_expansao,
        "ano_final": ano_final,
        "quantidade_unidades_A": quantidade_a,
        "escala_passos_por_mw": escala,
        "max_diferenca_potencia_pct": max_diferenca_potencia_pct,
        "diferenca_potencia_mw": diferenca_potencia,
        "diferenca_potencia_pct": (
            100.0 * diferenca_potencia
            / potencia_referencia
        )
    }
