
"""Segundo experimento de validacao sequencial."""

import numpy as np

from modelos.geradores import Gerador
from modelos.parametros_rts96 import criar_unidades_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from simulacao.estados import calcular_estados
from simulacao.indices import calcular_indices_exatos

from simulacao.monte_carlo_sequencial import (
    simular_indices_sequenciais
)


def main():

    print("\n=== CENARIO REDUZIDO IEEE RTS-96 ===")

    # Tres modelos diferentes do catalogo.
    geradores = (
        criar_unidades_rts96("U12")
        + criar_unidades_rts96("U20")
        + criar_unidades_rts96("U50")
    )

    # Curva cronologica RTS-96 reescalada.
    demanda = criar_demanda_rts96(
    pico_anual_mw=65.0,
    completar_ano=True
    )

    print("\n=== GERADORES ===")

    for g in geradores:
        print(
            f"{g.nome}: "
            f"{g.potencia_mw:.1f} MW | "
            f"MTTF={g.mttf_h:.1f} h | "
            f"MTTR={g.mttr_h:.1f} h | "
            f"FOR={g.for_equivalente:.2%}"
        )

    print("\n=== DEMANDA ===")

    print(f"Horas: {len(demanda)}")
    print(f"Pico: {np.max(demanda):.2f} MW")
    print(f"Minimo: {np.min(demanda):.2f} MW")
    print(f"Media: {np.mean(demanda):.2f} MW")

    # Converte as mesmas unidades para a
    # representacao do modelo analitico.
    geradores_analiticos = [
        Gerador(
            nome=g.nome,
            potencia_mw=g.potencia_mw,
            for_taxa=g.for_equivalente
        )
        for g in geradores
    ]

    estados = calcular_estados(
        geradores_analiticos
    )

    resultado_exato = calcular_indices_exatos(
        demanda,
        estados
    )

    # Simulacao sequencial com trajetorias independentes.
    resultado_seq = simular_indices_sequenciais(
        geradores=geradores,
        demanda_mw=demanda,
        rng=np.random.default_rng(2026),
        n_anos=2000
    )

    print("\n=== COMPARACAO DOS INDICES ===")

    for chave, titulo in (
        ("LOLE_h", "LOLE"),
        ("EENS_mwh", "EENS")
    ):

        exato = resultado_exato[chave]
        estimado = resultado_seq[chave]

        limite_inf, limite_sup = resultado_seq[
            "IC95_" + chave
        ]

        dentro = limite_inf <= exato <= limite_sup

        print(
            f"\n{titulo}: "
            f"Exato={exato:.3f} | "
            f"Sequencial={estimado:.3f}"
        )

        print(
            f"IC95=[{limite_inf:.3f}, "
            f"{limite_sup:.3f}]"
        )

        print(
            "Referencia dentro do IC: "
            + ("SIM" if dentro else "NAO")
        )

    print("\n=== INDICES CRONOLOGICOS ===")

    print(
        "LOLF: "
        f"{resultado_seq['LOLF_eventos_ano']:.3f} "
        "inicios por periodo simulado"
    )

    lold = resultado_seq["LOLD_h_evento"]

    if lold is not None:
        print(f"LOLD: {lold:.3f} h/evento")

    print("\nObservacao:")
    print(
    "Curva anual de 8760 horas, com o dia adicional "
    "obtido pela repeticao das primeiras 24 horas."
)
    print(
    "Cenario reduzido com tres unidades RTS-96; "
    "nao representa o sistema completo."
)


if __name__ == "__main__":
    main()
