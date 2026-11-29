
"""Avaliacao NH1 do parque gerador RTS-96 de uma area."""

import numpy as np

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from simulacao.copt import calcular_indices_exatos_copt

from simulacao.monte_carlo_sequencial import (
    simular_indices_sequenciais
)


def main():

    print("\n=== IEEE RTS-96 - PARQUE DE 32 UNIDADES ===")

    geradores = criar_parque_rts96()

    demanda = criar_demanda_rts96(
        pico_anual_mw=2850.0,
        completar_ano=True
    )

    potencia_instalada = sum(
        g.potencia_mw for g in geradores
    )

    potencia_esperada = sum(
        g.potencia_mw * g.disponibilidade
        for g in geradores
    )

    print("\n=== SISTEMA ===")
    print(f"Unidades: {len(geradores)}")
    print(f"Potencia instalada: {potencia_instalada:.1f} MW")
    print(f"Potencia disponivel media: {potencia_esperada:.2f} MW")

    print("\n=== DEMANDA ===")
    print(f"Horas: {len(demanda)}")
    print(f"Pico: {max(demanda):.2f} MW")
    print(f"Demanda media: {np.mean(demanda):.2f} MW")

    # ======================================
    # REFERENCIA ANALITICA - COPT
    # ======================================

    exato = calcular_indices_exatos_copt(
        demanda,
        geradores
    )

    print("\n=== RESULTADOS ANALITICOS - COPT ===")

    print(
        f"Estados distintos: "
        f"{exato['estados_copt']}"
    )

    print(
        f"LOLE: {exato['LOLE_h']:.3f} h/ano"
    )

    print(
        f"EENS: {exato['EENS_mwh']:.3f} MWh/ano"
    )

    print(
        f"EENS normalizada: "
        f"{exato['risco_energia']:.4%}"
    )

    # ======================================
    # MONTE CARLO SEQUENCIAL
    # ======================================

    print("\n=== MONTE CARLO SEQUENCIAL ===")

    resultado = simular_indices_sequenciais(
        geradores=geradores,
        demanda_mw=demanda,
        rng=np.random.default_rng(2026),
        n_anos=1000
    )

    print(
    f"\nTrajetorias simuladas: "
    f"{resultado['n_anos']}"
    )

    for chave, titulo, unidade in (
        ("LOLE_h", "LOLE", "h/ano"),
        ("EENS_mwh", "EENS", "MWh/ano")
    ):

        estimado = resultado[chave]
        referencia = exato[chave]

        inferior, superior = resultado[
            "IC95_" + chave
        ]

        print(f"\n{titulo}:")
        print(f"  Analitico: {referencia:.3f} {unidade}")
        print(f"  Sequencial: {estimado:.3f} {unidade}")
        print(
            f"  IC95: [{inferior:.3f}, {superior:.3f}]"
        )

    print("\n=== INDICES CRONOLOGICOS ===")

    print(
        f"LOLF: "
        f"{resultado['LOLF_eventos_ano']:.3f} "
        "eventos/ano"
    )

    if resultado["LOLD_h_evento"] is not None:
        print(
            f"LOLD: "
            f"{resultado['LOLD_h_evento']:.3f} "
            "h/evento"
        )

    print("\n=== FIM DA AVALIACAO ===")


if __name__ == "__main__":
    main()