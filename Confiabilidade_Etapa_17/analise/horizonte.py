
"""Avaliacao plurianual da adequacao da geracao.

O ano 0 representa a demanda original.
Os anos seguintes aplicam taxas de crescimento
sucessivas, mantendo o parque gerador constante.

Os indices sao calculados pela COPT.
"""

import numpy as np

from simulacao.copt import calcular_indices_exatos_copt


def avaliar_horizonte(
    geradores,
    demanda_base_mw,
    taxas_crescimento,
    limite_lole_h=24.0,
    limite_eens=0.05
):
    """
    Avalia a confiabilidade do sistema ano a ano.

    Parametros
    ----------
    geradores:
        Parque gerador mantido constante no horizonte.

    demanda_base_mw:
        Serie de 8760 valores horarios em MW.

    taxas_crescimento:
        Taxas anuais decimais.
        Ex.: [0.02, 0.03] indica 2% e depois 3%.

    limite_lole_h:
        Limite anual de LOLE, em horas.

    limite_eens:
        Limite da EENS normalizada, em fracao.

    Retorna
    -------
    Dicionario contendo os resultados anuais
    e o primeiro ano de inadequacao.
    """

    # ======================================
    # 1. VALIDACAO DOS DADOS
    # ======================================

    geradores = list(geradores)

    if not geradores:
        raise ValueError(
            "O parque gerador nao pode estar vazio."
        )

    demanda_base = np.asarray(
        demanda_base_mw,
        dtype=float
    )

    if (
        demanda_base.ndim != 1
        or demanda_base.size != 8760
        or not np.all(np.isfinite(demanda_base))
        or np.any(demanda_base < 0)
    ):
        raise ValueError(
            "Demanda deve conter 8760 horas "
            "com valores finitos e nao negativos."
        )

    taxas_lista = list(taxas_crescimento)

    if any(
        isinstance(t, (bool, np.bool_))
        for t in taxas_lista
    ):
        raise ValueError(
            "Taxas de crescimento invalidas."
        )

    try:
        taxas = np.asarray(
            taxas_lista,
            dtype=float
        )
    except (TypeError, ValueError) as erro:
        raise ValueError(
            "Taxas de crescimento invalidas."
        ) from erro

    if (
        taxas.ndim != 1
        or not np.all(np.isfinite(taxas))
        or np.any(taxas <= -1.0)
    ):
        raise ValueError(
            "As taxas devem ser finitas "
            "e maiores que -100%."
        )

    if (
        not np.isfinite(limite_lole_h)
        or not 0 <= limite_lole_h <= 8760
    ):
        raise ValueError(
            "Limite de LOLE invalido."
        )

    if (
        not np.isfinite(limite_eens)
        or not 0 <= limite_eens <= 1
    ):
        raise ValueError(
            "Limite de EENS invalido."
        )

    # ======================================
    # 2. SIMULACAO DO HORIZONTE
    # ======================================

    resultados = []

    primeiro_ano_inadequado = None

    # Fator acumulado de crescimento.
    fator = 1.0

    # Inclui o ano 0 e todos os anos projetados.
    for ano in range(len(taxas) + 1):

        if ano > 0:
            fator *= 1.0 + taxas[ano - 1]

        if not np.isfinite(fator):
            raise ValueError(
                "Crescimento acumulado invalido."
            )

        # Calcula a demanda de cada hora
        # para o ano considerado.
        demanda_ano = demanda_base * fator

        if not np.all(np.isfinite(demanda_ano)):
            raise ValueError(
                "Demanda projetada invalida."
            )

        # Avalia exatamente a adequacao
        # da geracao pela COPT.
        indices = calcular_indices_exatos_copt(
            demanda_ano,
            geradores
        )

        # Os dois criterios devem ser
        # atendidos simultaneamente.
        atende_lole = (
            indices["LOLE_h"] <= limite_lole_h
        )

        atende_eens = (
            indices["risco_energia"] <= limite_eens
        )

        adequado = (
            atende_lole and atende_eens
        )

        if (
            not adequado
            and primeiro_ano_inadequado is None
        ):
            primeiro_ano_inadequado = ano

        resultados.append({
            "ano": ano,
            "fator_crescimento": fator,
            "pico_mw": float(
                np.max(demanda_ano)
            ),
            "demanda_media_mw": float(
                np.mean(demanda_ano)
            ),
            "LOLP": indices["LOLP"],
            "LOLE_h": indices["LOLE_h"],
            "EDNS_mw": indices["EDNS_mw"],
            "EENS_mwh": indices["EENS_mwh"],
            "energia_demandada_mwh": (
                indices["energia_demandada_mwh"]
            ),
            "risco_energia": (
                indices["risco_energia"]
            ),
            "atende_lole": atende_lole,
            "atende_eens": atende_eens,
            "adequado": adequado
        })

    return {
        "resultados": resultados,
        "primeiro_ano_inadequado": (
            primeiro_ano_inadequado
        ),
        "quantidade_anos_projetados": len(taxas),
        "limite_lole_h": limite_lole_h,
        "limite_eens": limite_eens
    }


def validar_perfis_anuais(perfis):
    """Matriz de anos padronizados (8760 h), incluindo o ano-base."""
    dados = np.asarray(perfis, dtype=float)
    if (dados.ndim != 2 or dados.shape[0] == 0 or dados.shape[1] != 8760
            or not np.all(np.isfinite(dados)) or np.any(dados < 0)):
        raise ValueError("Perfis anuais invalidos: esperada matriz N x 8760 nao negativa.")
    return dados


def avaliar_perfis_anuais(geradores, perfis, limite_lole_h=24.0, limite_eens=0.05):
    """Avalia curvas independentes; ano zero e o primeiro perfil fornecido."""
    dados = validar_perfis_anuais(perfis)
    geradores = list(geradores)
    if not geradores or not (0 <= limite_lole_h <= 8760 and 0 <= limite_eens <= 1):
        raise ValueError("Parque ou limites invalidos.")
    resultados = []
    primeiro = None
    for ano, demanda in enumerate(dados):
        indices = calcular_indices_exatos_copt(demanda, geradores)
        atende_lole = indices['LOLE_h'] <= limite_lole_h
        atende_eens = indices['risco_energia'] <= limite_eens
        adequado = atende_lole and atende_eens
        if primeiro is None and not adequado:
            primeiro = ano
        resultados.append(dict(ano=ano, pico_mw=float(demanda.max()),
            demanda_media_mw=float(demanda.mean()), **indices,
            atende_lole=atende_lole, atende_eens=atende_eens, adequado=adequado))
    return dict(resultados=resultados, primeiro_ano_inadequado=primeiro,
                quantidade_anos_projetados=len(dados)-1,
                limite_lole_h=limite_lole_h, limite_eens=limite_eens)
