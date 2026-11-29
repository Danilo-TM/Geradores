
import numpy as np

from simulacao.indices import calcular_indices_exatos


def avaliar_cenario(demanda_base, estados, pico_mw):
    """
    Calcula os indices anuais para um novo pico de demanda,
    mantendo o formato original da curva de carga.
    """

    demanda_base = np.asarray(demanda_base, dtype=float)

    if demanda_base.ndim != 1 or demanda_base.size == 0:
        raise ValueError("A demanda base deve ser um vetor valido.")

    if np.any(~np.isfinite(demanda_base)):
        raise ValueError("A demanda contem valores invalidos.")

    if np.any(demanda_base < 0):
        raise ValueError("A demanda nao pode ser negativa.")

    if demanda_base.max() <= 0:
        raise ValueError("O pico da demanda base deve ser positivo.")

    if not np.isfinite(pico_mw) or pico_mw <= 0:
        raise ValueError("O novo pico deve ser positivo.")

    # Fator de crescimento em relacao ao perfil original
    fator = pico_mw / demanda_base.max()

    # Nova demanda, preservando o perfil horario
    demanda_nova = demanda_base * fator

    # Calcula os indices por enumeracao exata
    indices = calcular_indices_exatos(
        demanda_nova,
        estados
    )

    return {
        "pico_mw": float(pico_mw),
        "fator_crescimento": float(fator),
        **indices
    }


def buscar_limite_demanda(
    demanda_base,
    estados,
    pico_min_mw,
    pico_max_mw,
    limite_risco=0.05,
    tolerancia_mw=0.001
):
    """
    Encontra o maior pico de demanda admissivel
    por meio de busca binaria.

    Criterio:
    EENS / Energia demandada <= limite_risco
    """

    if not 0 < limite_risco < 1:
        raise ValueError("O limite deve estar entre 0 e 1.")

    if pico_min_mw >= pico_max_mw:
        raise ValueError("O pico minimo deve ser menor que o maximo.")

    if tolerancia_mw <= 0:
        raise ValueError("A tolerancia deve ser positiva.")

    inferior = float(pico_min_mw)
    superior = float(pico_max_mw)

    resultado_inferior = avaliar_cenario(
        demanda_base, estados, inferior
    )

    resultado_superior = avaliar_cenario(
        demanda_base, estados, superior
    )

    if resultado_inferior["risco_energia"] > limite_risco:
        raise ValueError(
            "O sistema ja ultrapassa o limite no pico minimo."
        )

    if resultado_superior["risco_energia"] <= limite_risco:
        raise ValueError(
            "O limite ainda nao foi ultrapassado. "
            "Aumente o pico maximo da busca."
        )

    # Refinamento do intervalo
    while (superior - inferior) > tolerancia_mw:

        meio = (inferior + superior) / 2

        resultado = avaliar_cenario(
            demanda_base, estados, meio
        )

        if resultado["risco_energia"] <= limite_risco:
            inferior = meio
        else:
            superior = meio

    # Retorna o maior valor admissivel encontrado
    return avaliar_cenario(
        demanda_base,
        estados,
        inferior
    )


def verificar_criterios(
    resultado,
    limite_risco=0.05,
    limite_lole_h=24.0
):
    """Verifica os dois criterios de adequacao."""

    atende_eens = resultado["risco_energia"] <= limite_risco
    atende_lole = resultado["LOLE_h"] <= limite_lole_h

    return {
        "adequado": atende_eens and atende_lole,
        "atende_eens": atende_eens,
        "atende_lole": atende_lole
    }


def buscar_limite_demanda_duplo(
    demanda_base,
    estados,
    pico_min_mw=0.01,
    pico_max_mw=110.0,
    limite_risco=0.05,
    limite_lole_h=24.0,
    tolerancia_mw=0.001
):
    """
    Busca a maior demanda que respeita simultaneamente:
    - EENS normalizada <= limite_risco
    - LOLE <= limite_lole_h

    Usa enumeracao exata e busca binaria.
    """

    if not 0 < pico_min_mw < pico_max_mw:
        raise ValueError("Intervalo de demanda invalido.")

    if not 0 < limite_risco < 1:
        raise ValueError("Limite de EENS invalido.")

    if limite_lole_h < 0 or tolerancia_mw <= 0:
        raise ValueError("Parametros de busca invalidos.")

    inferior = float(pico_min_mw)
    superior = float(pico_max_mw)

    # Verifica se o menor pico ja viola os criterios
    resultado_min = avaliar_cenario(
        demanda_base, estados, inferior
    )

    teste_min = verificar_criterios(
        resultado_min, limite_risco, limite_lole_h
    )

    if not teste_min["adequado"]:
        return {
            "status": "SEM_DEMANDA_ADMISSIVEL",
            "resultado": resultado_min
        }

    # Verifica se o maior pico ainda e adequado
    resultado_max = avaliar_cenario(
        demanda_base, estados, superior
    )

    teste_max = verificar_criterios(
        resultado_max, limite_risco, limite_lole_h
    )

    if teste_max["adequado"]:
        return {
            "status": "AMPLIAR_INTERVALO",
            "resultado": resultado_max
        }

    # Busca binaria
    while superior - inferior > tolerancia_mw:

        meio = (inferior + superior) / 2

        resultado = avaliar_cenario(
            demanda_base, estados, meio
        )

        teste = verificar_criterios(
            resultado, limite_risco, limite_lole_h
        )

        if teste["adequado"]:
            inferior = meio
        else:
            superior = meio

    resultado_final = avaliar_cenario(
        demanda_base, estados, inferior
    )

    return {
        "status": "LIMITE_ENCONTRADO",
        "resultado": resultado_final
    }
