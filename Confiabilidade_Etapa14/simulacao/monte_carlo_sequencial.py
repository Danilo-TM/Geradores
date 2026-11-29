
"""Monte Carlo sequencial por eventos de falha e reparo.

Os eventos dos geradores ocorrem em tempo continuo.
A demanda e constante dentro de cada intervalo horario.

LOLE e EENS consideram a duracao exata dos deficits,
inclusive quando uma falha acontece no meio da hora.
"""

from math import sqrt
from numbers import Integral

import numpy as np


def _simular_trajetoria(geradores, demanda, rng):
    """
    Simula uma trajetoria cronologica completa.

    Retorna:
    - Horas totais de deficit
    - Energia nao suprida
    - Numero de inicios de episodios de deficit
    """

    potencias = np.array(
        [g.potencia_mw for g in geradores],
        dtype=float
    )

    mttf = np.array(
        [g.mttf_h for g in geradores],
        dtype=float
    )

    mttr = np.array(
        [g.mttr_h for g in geradores],
        dtype=float
    )

    probabilidades_disponiveis = np.array(
        [g.disponibilidade for g in geradores],
        dtype=float
    )

    n = len(geradores)
    horizonte = int(demanda.size)

    # Sorteia os estados iniciais em regime estacionario.
    disponivel = (
        rng.random(n) < probabilidades_disponiveis
    )

    potencia_disponivel = float(
        np.dot(disponivel, potencias)
    )

    # Sorteia o tempo ate o proximo evento
    # de cada gerador.
    medias = np.where(
        disponivel,
        mttf,
        mttr
    )

    proximos_eventos = rng.exponential(medias)

    tempo = 0.0
    horas_deficit = 0.0
    energia_nao_suprida = 0.0
    inicios_deficit = 0

    em_deficit = bool(
        demanda[0] > potencia_disponivel
    )

    while tempo < horizonte:

        # Identifica qual gerador mudara de estado primeiro.
        indice_evento = int(
            np.argmin(proximos_eventos)
        )

        proximo_evento = float(
            proximos_eventos[indice_evento]
        )

        # Identifica a proxima fronteira horaria.
        proxima_hora = float(int(tempo) + 1)

        # O proximo passo termina no primeiro
        # evento, mudanca de hora ou fim do periodo.
        termino = min(
            proximo_evento,
            proxima_hora,
            float(horizonte)
        )

        if termino < tempo:
            raise RuntimeError(
                "Relogio sequencial regrediu."
            )

        intervalo = termino - tempo

        if intervalo > 0:

            carga = float(
                demanda[int(tempo)]
            )

            deficit = max(
                carga - potencia_disponivel,
                0.0
            )

            deficit_atual = deficit > 0.0

            # Conta um novo episodio quando o
            # sistema entra em deficit.
            if deficit_atual and not em_deficit:
                inicios_deficit += 1

            if deficit_atual:

                horas_deficit += intervalo

                energia_nao_suprida += (
                    deficit * intervalo
                )

            em_deficit = deficit_atual

        tempo = termino

        # Se um evento de gerador ocorreu,
        # alteramos seu estado.
        if (
            proximo_evento <= tempo
            and tempo < horizonte
        ):

            if disponivel[indice_evento]:

                # O gerador falhou.
                disponivel[indice_evento] = False

                potencia_disponivel -= float(
                    potencias[indice_evento]
                )

                nova_media = mttr[indice_evento]

            else:

                # O gerador foi reparado.
                disponivel[indice_evento] = True

                potencia_disponivel += float(
                    potencias[indice_evento]
                )

                nova_media = mttf[indice_evento]

            # Agenda o proximo evento desse gerador.
            proximos_eventos[indice_evento] = (
                tempo + float(
                    rng.exponential(nova_media)
                )
            )

    return (
        horas_deficit,
        energia_nao_suprida,
        inicios_deficit
    )


def _intervalo_media(amostras, z=1.96):
    """Intervalo normal aproximado para uma media."""

    media = float(np.mean(amostras))

    erro = (
        z
        * float(np.std(amostras, ddof=1))
        / sqrt(len(amostras))
    )

    return (
        max(0.0, media - erro),
        media + erro
    )


def simular_indices_sequenciais(
    geradores,
    demanda_mw,
    rng,
    n_anos=300
):
    """
    Estima os indices de confiabilidade utilizando
    trajetorias cronologicas independentes.
    """

    demanda = np.asarray(
        demanda_mw,
        dtype=float
    )

    geradores = list(geradores)

    if not geradores:
        raise ValueError(
            "A lista de geradores esta vazia."
        )

    if (
        demanda.ndim != 1
        or demanda.size == 0
        or not np.all(np.isfinite(demanda))
        or np.any(demanda < 0)
    ):
        raise ValueError(
            "Vetor de demanda invalido."
        )

    if (
        not isinstance(n_anos, Integral)
        or isinstance(n_anos, bool)
        or n_anos < 2
    ):
        raise ValueError(
            "n_anos deve ser inteiro >= 2."
        )

    if any(
        not hasattr(g, "mttf_h")
        or not hasattr(g, "mttr_h")
        for g in geradores
    ):
        raise ValueError(
            "Utilize geradores com MTTF e MTTR."
        )

    if (
        not hasattr(rng, "exponential")
        or not hasattr(rng, "random")
    ):
        raise ValueError(
            "rng deve ser um gerador do NumPy."
        )

    # Vetores para armazenar cada trajetoria.
    amostras_lole = np.empty(n_anos)
    amostras_eens = np.empty(n_anos)
    amostras_lolf = np.empty(n_anos)

    for i in range(n_anos):

        lole, eens, lolf = _simular_trajetoria(
            geradores,
            demanda,
            rng
        )

        amostras_lole[i] = lole
        amostras_eens[i] = eens
        amostras_lolf[i] = lolf

    horas_ano = float(demanda.size)

    energia_demandada = float(
        np.sum(demanda)
    )

    lole = float(np.mean(amostras_lole))
    eens = float(np.mean(amostras_eens))
    lolf = float(np.mean(amostras_lolf))

    # Duracao media pela razao dos indices.
    lold = (
        lole / lolf
        if lolf > 0
        else None
    )

    ic_lold = None

    if lolf > 0:

        # Aproximacao delta para uma razao de medias.
        residuos = (
            amostras_lole
            - lold * amostras_lolf
        )

        semilargura = (
            1.96
            * float(np.std(residuos, ddof=1))
            / (sqrt(n_anos) * lolf)
        )

        ic_lold = (
            max(0.0, lold - semilargura),
            lold + semilargura
        )

    return {
        "LOLP": lole / horas_ano,
        "LOLE_h": lole,
        "EDNS_mw": eens / horas_ano,
        "EENS_mwh": eens,

        "energia_demandada_mwh": energia_demandada,

        "risco_energia": (
            eens / energia_demandada
            if energia_demandada > 0
            else 0.0
        ),

        "LOLF_eventos_ano": lolf,
        "LOLD_h_evento": lold,

        "IC95_LOLE_h": _intervalo_media(
            amostras_lole
        ),

        "IC95_EENS_mwh": _intervalo_media(
            amostras_eens
        ),

        "IC95_LOLF_eventos_ano": _intervalo_media(
            amostras_lolf
        ),

        "IC95_LOLD_h_evento": ic_lold,

        "n_anos": int(n_anos),

        "metodo": (
            "Monte Carlo sequencial "
            "por eventos (tempos exponenciais)"
        )
    }
