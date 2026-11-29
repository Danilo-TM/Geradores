
"""
Comparacao controlada de 8736 e 8760 horas.

Objetivos:
1. Isolar o efeito das 24 horas adicionais.
2. Comparar 400 e 2000 trajetorias.
3. Verificar a concordancia com o modelo analitico.

As trajetorias sao pareadas: cada par utiliza
a mesma sequencia pseudoaleatoria.
"""

import numpy as np

from modelos.demanda_rts96 import criar_demanda_rts96
from modelos.parametros_rts96 import criar_unidades_rts96
from modelos.geradores import Gerador

from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos

from simulacao.monte_carlo_sequencial import (
    _simular_trajetoria
)


# ==========================================
# CONFIGURACAO DO EXPERIMENTO
# ==========================================

SEMENTE = 2026
N_TOTAL = 2000
AMOSTRAS_COMPARADAS = (400, 2000)
PICO_MW = 65.0


def intervalo_95(amostras):
    """IC normal aproximado da media."""

    amostras = np.asarray(amostras, dtype=float)

    media = float(np.mean(amostras))

    desvio = float(
        np.std(amostras, ddof=1)
    )

    erro = 1.96 * desvio / np.sqrt(
        len(amostras)
    )

    return media, media - erro, media + erro


def main():

    print("\n=== COMPARACAO CONTROLADA RTS-96 ===")

    # ======================================
    # 1. GERADORES
    # ======================================

    geradores = (
        criar_unidades_rts96("U12")
        + criar_unidades_rts96("U20")
        + criar_unidades_rts96("U50")
    )

    # ======================================
    # 2. DEMANDAS
    # ======================================

    demanda_364 = criar_demanda_rts96(
        PICO_MW,
        completar_ano=False
    )

    demanda_365 = criar_demanda_rts96(
        PICO_MW,
        completar_ano=True
    )

    assert len(demanda_364) == 8736
    assert len(demanda_365) == 8760

    # Verifica que apenas o ultimo dia mudou.
    np.testing.assert_array_equal(
        demanda_365[:8736],
        demanda_364
    )

    print("\nPeriodos comparados:")
    print("Caso A: 8736 horas")
    print("Caso B: 8760 horas")

    # ======================================
    # 3. RESULTADOS ANALITICOS
    # ======================================

    geradores_analiticos = [
        Gerador(
            g.nome,
            g.potencia_mw,
            g.for_equivalente
        )
        for g in geradores
    ]

    estados = calcular_estados(
        geradores_analiticos
    )

    exato_364 = calcular_indices_exatos(
        demanda_364,
        estados
    )

    exato_365 = calcular_indices_exatos(
        demanda_365,
        estados
    )

    # ======================================
    # 4. MONTE CARLO PAREADO
    # ======================================

    # Cada trajetória recebe uma semente
    # independente das demais.
    sementes = np.random.SeedSequence(
        SEMENTE
    ).spawn(N_TOTAL)

    # Colunas:
    # 0 = LOLE
    # 1 = EENS
    # 2 = LOLF

    resultados_364 = np.empty(
        (N_TOTAL, 3)
    )

    resultados_365 = np.empty(
        (N_TOTAL, 3)
    )

    print(
        f"\nSimulando {N_TOTAL} pares "
        "de trajetorias..."
    )

    for i, semente in enumerate(sementes):

        # Cada caso recebe uma nova instancia
        # de RNG criada com a MESMA semente.
        #
        # Isso reproduz os mesmos eventos
        # durante as primeiras 8736 horas.

        rng_364 = np.random.default_rng(
            semente
        )

        rng_365 = np.random.default_rng(
            semente
        )

        resultados_364[i] = (
            _simular_trajetoria(
                geradores,
                demanda_364,
                rng_364
            )
        )

        resultados_365[i] = (
            _simular_trajetoria(
                geradores,
                demanda_365,
                rng_365
            )
        )

    # ======================================
    # 5. COMPARACAO POR AMOSTRAGEM
    # ======================================

    indicadores = (
        ("LOLE", "LOLE_h", "h"),
        ("EENS", "EENS_mwh", "MWh")
    )

    for n in AMOSTRAS_COMPARADAS:

        print(
            f"\n=== {n} TRAJETORIAS PAREADAS ==="
        )

        for j, (nome, chave, unidade) in enumerate(
            indicadores
        ):

            amostras_a = resultados_364[:n, j]
            amostras_b = resultados_365[:n, j]

            media_a = float(np.mean(amostras_a))
            media_b = float(np.mean(amostras_b))

            exato_a = exato_364[chave]
            exato_b = exato_365[chave]

            # Diferenca dentro de cada par.
            diferencas = (
                amostras_b - amostras_a
            )

            delta, ic_inf, ic_sup = (
                intervalo_95(diferencas)
            )

            delta_exato = exato_b - exato_a

            print(f"\n{nome}:")

            print(
                f"  8736 h: Exato={exato_a:.3f} | "
                f"MC={media_a:.3f}"
            )

            print(
                f"  8760 h: Exato={exato_b:.3f} | "
                f"MC={media_b:.3f}"
            )

            print(
                f"  Diferenca analitica: "
                f"{delta_exato:+.3f} {unidade}"
            )

            print(
                f"  Diferenca MC pareada: "
                f"{delta:+.3f} {unidade}"
            )

            print(
                f"  IC95 da diferenca: "
                f"[{ic_inf:.3f}, {ic_sup:.3f}]"
            )

    # ======================================
    # 6. EFEITO DO NUMERO DE TRAJETORIAS
    # ======================================

    print("\n=== EFEITO DA AMOSTRAGEM ===")

    for j, (nome, _, unidade) in enumerate(
        indicadores
    ):

        for periodo, matriz in (
            (8736, resultados_364),
            (8760, resultados_365)
        ):

            media_400 = float(
                np.mean(matriz[:400, j])
            )

            media_2000 = float(
                np.mean(matriz[:, j])
            )

            print(
                f"{nome}, {periodo} h: "
                f"400 traj. = {media_400:.3f} | "
                f"2000 traj. = {media_2000:.3f} "
                f"{unidade}"
            )

    # ======================================
    # 7. INDICES CRONOLOGICOS
    # ======================================

    print("\n=== FREQUENCIA E DURACAO ===")

    for periodo, matriz in (
        (8736, resultados_364),
        (8760, resultados_365)
    ):

        lole = float(np.mean(matriz[:, 0]))
        lolf = float(np.mean(matriz[:, 2]))

        lold = (
            lole / lolf
            if lolf > 0
            else 0.0
        )

        print(
            f"{periodo} h: "
            f"LOLF={lolf:.3f} eventos/periodo | "
            f"LOLD={lold:.3f} h/evento"
        )

    print("\n=== EXPERIMENTO CONCLUIDO ===")


if __name__ == "__main__":
    main()
