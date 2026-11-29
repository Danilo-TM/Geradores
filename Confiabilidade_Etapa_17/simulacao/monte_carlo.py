
import numpy as np
from numbers import Integral


def simular_estados(geradores, rng, n_simulacoes=100_000):
    """
    Executa Monte Carlo não sequencial
    para estimar a distribuição de geração disponível.
    """

    if not geradores:
        raise ValueError("A lista de geradores está vazia.")
    if not isinstance(n_simulacoes, Integral) or isinstance(n_simulacoes, bool) or n_simulacoes < 1:
        raise ValueError("O número de simulações deve ser inteiro positivo.")

    # Vetor das potências dos geradores
    potencias = np.array([
        g.potencia_mw for g in geradores
    ])

    # Probabilidades de disponibilidade
    disponibilidades = np.array([
        g.disponibilidade for g in geradores
    ])

    # Sorteia o estado dos geradores em todas as amostras
    sorteios = rng.random(
        (n_simulacoes, len(geradores))
    )

    estados = sorteios < disponibilidades

    # Calcula a potência disponível em cada amostra
    geracao_disponivel = estados @ potencias

    # Conta a frequência de cada potência
    valores, contagens = np.unique(
        geracao_disponivel,
        return_counts=True
    )

    probabilidades = contagens / n_simulacoes

    distribuicao = dict(zip(valores, probabilidades))

    potencia_media = np.mean(geracao_disponivel)

    return distribuicao, potencia_media


def simular_indices_mc(
    geradores,
    demanda_mw,
    rng,
    n_amostras=100_000
):
    """
    Calcula os indices de confiabilidade usando
    Monte Carlo nao sequencial.

    Cada amostra combina uma hora sorteada do ano
    com um estado aleatorio de geracao.
    """

    demanda = np.asarray(demanda_mw, dtype=float)

    if demanda.ndim != 1 or demanda.size == 0:
        raise ValueError("A demanda deve ser um vetor nao vazio.")

    if not np.all(np.isfinite(demanda)) or np.any(demanda < 0):
        raise ValueError("A demanda deve ser finita e nao negativa.")

    if not geradores:
        raise ValueError("A lista de geradores esta vazia.")

    if not isinstance(n_amostras, Integral) or isinstance(n_amostras, bool) or n_amostras < 2:
        raise ValueError("Use um numero inteiro de pelo menos duas amostras.")

    # Dados das unidades geradoras
    potencias = np.array([
        g.potencia_mw for g in geradores
    ])

    disponibilidades = np.array([
        g.disponibilidade for g in geradores
    ])

    # 1. Sorteia horas da curva anual de demanda
    horas = rng.integers(
        0, len(demanda), size=n_amostras
    )

    demanda_sorteada = demanda[horas]

    # 2. Sorteia o estado dos geradores
    sorteios = rng.random(
        (n_amostras, len(geradores))
    )

    estados = sorteios < disponibilidades

    # 3. Calcula a potencia disponivel
    geracao_disponivel = estados @ potencias

    # 4. Calcula o deficit em cada amostra
    deficit_mw = np.maximum(
        demanda_sorteada - geracao_disponivel,
        0.0
    )

    # 5. Identifica as amostras com deficit
    houve_deficit = (deficit_mw > 0).astype(float)

    # 6. Calcula os indicadores medios
    lolp = np.mean(houve_deficit)
    edns = np.mean(deficit_mw)

    horas_ano = len(demanda)

    lole = lolp * horas_ano
    eens = edns * horas_ano

    energia_demandada = np.sum(demanda)

    risco_energia = (
        eens / energia_demandada
        if energia_demandada > 0 else 0.0
    )

    # 7. Incerteza estatistica dos estimadores
    # ICs normais nominais de 95%, não garantidos para eventos raros.
    # Cada amostra nao sequencial e independente; no futuro modelo
    # sequencial, estimar incerteza com trajetorias independentes.

    erro_padrao_lolp = (
        np.std(houve_deficit, ddof=1)
        / np.sqrt(n_amostras)
    )

    erro_padrao_edns = (
        np.std(deficit_mw, ddof=1)
        / np.sqrt(n_amostras)
    )

    margem_lolp = 1.96 * erro_padrao_lolp
    margem_edns = 1.96 * erro_padrao_edns

    margem_lole = margem_lolp * horas_ano
    margem_eens = margem_edns * horas_ano

    ic95_lole = (
        max(0.0, lole - margem_lole),
        lole + margem_lole
    )

    ic95_eens = (
        max(0.0, eens - margem_eens),
        eens + margem_eens
    )

    # Erros relativos das estimativas
    erro_rel_lole = (
        margem_lole / lole
        if lole > 0 else None
    )

    erro_rel_eens = (
        margem_eens / eens
        if eens > 0 else None
    )

    return {
        "LOLP": float(lolp),
        "LOLE_h": float(lole),
        "EDNS_mw": float(edns),
        "EENS_mwh": float(eens),
        "energia_demandada_mwh": float(
            energia_demandada
        ),
        "risco_energia": float(risco_energia),
        "IC95_LOLE_h": ic95_lole,
        "IC95_EENS_mwh": ic95_eens,
        "erro_relativo_LOLE": erro_rel_lole,
        "erro_relativo_EENS": erro_rel_eens,
        "n_amostras": n_amostras
    }


def simular_indices_mc_ate_convergir(
    geradores,
    demanda_mw,
    rng,
    minimo_amostras=10_000,
    tamanho_lote=5_000,
    maximo_amostras=1_000_000,
    precisao_relativa=0.05
):
    """
    Monte Carlo nao sequencial com parada automatica.

    O programa encerra quando LOLE e EENS atingem
    a precisao relativa desejada, ou quando chega
    ao numero maximo de amostras.

    A parada adaptativa por intervalos normais nominais de 95%
    nao garante cobertura frequencista exata de 95%. Para
    confirmar resultados, utilizar uma execucao independente
    com tamanho de amostra fixo, quando necessario.
    """

    demanda = np.asarray(demanda_mw, dtype=float)

    # Validacao dos dados de entrada
    if demanda.ndim != 1 or demanda.size == 0:
        raise ValueError("A demanda deve ser um vetor nao vazio.")

    if np.any(~np.isfinite(demanda)) or np.any(demanda < 0):
        raise ValueError("A demanda deve ser finita e nao negativa.")

    if not geradores:
        raise ValueError("Nenhum gerador informado.")

    contagens = (minimo_amostras, tamanho_lote, maximo_amostras)
    if any(not isinstance(n, Integral) or isinstance(n, bool) for n in contagens):
        raise ValueError("Contagens de amostras e lotes devem ser inteiras.")
    if not (2 <= minimo_amostras <= maximo_amostras):
        raise ValueError("Confira os limites de amostras.")

    if (tamanho_lote < 1 or not np.isfinite(precisao_relativa)
            or not 0 < precisao_relativa < 1):
        raise ValueError("Parametros de convergencia invalidos.")

    potencias = np.array([
        g.potencia_mw for g in geradores
    ])

    disponibilidades = np.array([
        g.disponibilidade for g in geradores
    ])

    total_horas = len(demanda)
    energia_demandada = float(np.sum(demanda))

    # Acumuladores estatisticos
    n = 0
    soma_faltas = 0
    soma_deficit = 0.0
    soma_deficit2 = 0.0

    numero_lotes = 0
    convergiu = False

    # ======================================
    # CICLO PRINCIPAL DO MONTE CARLO
    # ======================================

    while n < maximo_amostras:

        qtd = min(
            tamanho_lote,
            maximo_amostras - n
        )

        # Sorteia horas aleatorias do ano
        horas = rng.integers(
            0, total_horas, size=qtd
        )

        # Sorteia disponibilidade dos geradores
        sorteios = rng.random(
            (qtd, len(geradores))
        )

        estados = sorteios < disponibilidades

        # Calcula geracao disponivel
        geracao = estados @ potencias

        # Calcula deficits
        deficit = np.maximum(
            demanda[horas] - geracao,
            0.0
        )

        # Atualiza as estatisticas acumuladas
        soma_faltas += int(
            np.count_nonzero(deficit > 0)
        )

        soma_deficit += float(
            np.sum(deficit)
        )

        soma_deficit2 += float(
            np.sum(deficit ** 2)
        )

        n += qtd
        numero_lotes += 1

        # Aguarda a quantidade minima de amostras
        if n < minimo_amostras:
            continue

        # ======================================
        # CALCULO DA PRECISAO ESTATISTICA
        # ======================================

        lolp = soma_faltas / n
        edns = soma_deficit / n

        # Variancia amostral do evento de deficit
        var_evento = (
            n / (n - 1)
        ) * lolp * (1 - lolp)

        # Variancia amostral do deficit em MW
        var_deficit = max(
            0.0,
            (soma_deficit2 - n * edns ** 2) / (n - 1)
        )

        # Margens de erro do IC de 95%
        margem_lolp = 1.96 * np.sqrt(
            var_evento / n
        )

        margem_edns = 1.96 * np.sqrt(
            var_deficit / n
        )

        # Erros relativos
        erro_rel_lole = (
            margem_lolp / lolp
            if lolp > 0 else None
        )

        erro_rel_eens = (
            margem_edns / edns
            if edns > 0 else None
        )

        # ======================================
        # CONDICAO DE PARADA - BREAK
        # ======================================

        if (
            erro_rel_lole is not None
            and erro_rel_eens is not None
            and erro_rel_lole <= precisao_relativa
            and erro_rel_eens <= precisao_relativa
        ):
            convergiu = True
            break

    # ======================================
    # RESULTADOS FINAIS
    # ======================================

    lolp = soma_faltas / n
    edns = soma_deficit / n

    var_evento = (
        n / (n - 1)
    ) * lolp * (1 - lolp)

    var_deficit = max(
        0.0,
        (soma_deficit2 - n * edns ** 2) / (n - 1)
    )

    margem_lolp = 1.96 * np.sqrt(var_evento / n)
    margem_edns = 1.96 * np.sqrt(var_deficit / n)

    lole = lolp * total_horas
    eens = edns * total_horas

    erro_rel_lole = (
        margem_lolp / lolp if lolp > 0 else None
    )

    erro_rel_eens = (
        margem_edns / edns if edns > 0 else None
    )

    ic_lole = (
        max(0.0, (lolp - margem_lolp) * total_horas),
        min(1.0, lolp + margem_lolp) * total_horas
    )

    ic_eens = (
        max(0.0, (edns - margem_edns) * total_horas),
        (edns + margem_edns) * total_horas
    )

    return {
        "LOLP": float(lolp),
        "LOLE_h": float(lole),
        "EDNS_mw": float(edns),
        "EENS_mwh": float(eens),

        "energia_demandada_mwh": energia_demandada,

        "risco_energia": (
            float(eens / energia_demandada)
            if energia_demandada > 0 else 0.0
        ),

        "IC95_LOLE_h": ic_lole,
        "IC95_EENS_mwh": ic_eens,

        "erro_relativo_LOLE": erro_rel_lole,
        "erro_relativo_EENS": erro_rel_eens,

        "n_amostras": n,
        "n_lotes": numero_lotes,
        "convergiu": convergiu
    }
