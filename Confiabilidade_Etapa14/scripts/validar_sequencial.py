
"""Validacao do Monte Carlo sequencial."""

import numpy as np

from modelos.demanda import criar_demanda_anual
from modelos.geradores import criar_sistema_base

from modelos.geradores_sequenciais import (
    criar_sistema_base_sequencial_validacao,
    criar_unidades_rts96_u20
)

from simulacao.estados import calcular_estados

from simulacao.indices import calcular_indices_exatos

from simulacao.monte_carlo_sequencial import (
    simular_indices_sequenciais
)


def main():

    demanda = criar_demanda_anual()

    geradores_antigos = criar_sistema_base()

    geradores_sequenciais = (
        criar_sistema_base_sequencial_validacao()
    )

    print("\n=== GERADORES SEQUENCIAIS ===")

    for antigo, novo in zip(
        geradores_antigos,
        geradores_sequenciais
    ):

        print(
            f"{novo.nome}: "
            f"{novo.potencia_mw:.1f} MW | "
            f"MTTF={novo.mttf_h:.1f} h | "
            f"MTTR={novo.mttr_h:.1f} h | "
            f"FOR={novo.for_equivalente:.1%}"
        )

        # Verifica se preservamos o FOR antigo.
        assert abs(
            antigo.for_taxa - novo.for_equivalente
        ) < 1e-12

    # Calcula os indices analiticos originais.
    estados = calcular_estados(
        geradores_antigos
    )

    resultado_exato = calcular_indices_exatos(
        demanda,
        estados
    )

    # Executa o modelo sequencial.
    rng = np.random.default_rng(42)

    resultado_seq = simular_indices_sequenciais(
        geradores=geradores_sequenciais,
        demanda_mw=demanda,
        rng=rng,
        n_anos=400
    )

    print("\n=== VALIDACAO DOS INDICES ===")

    for chave, unidade in (
        ("LOLE_h", "h/ano"),
        ("EENS_mwh", "MWh/ano")
    ):

        exato = resultado_exato[chave]
        sequencial = resultado_seq[chave]

        ic = resultado_seq[
            "IC95_" + chave
        ]

        print(
            f"{chave}: "
            f"Exato={exato:.3f} {unidade} | "
            f"Sequencial={sequencial:.3f} | "
            f"IC95=[{ic[0]:.3f}, {ic[1]:.3f}]"
        )

    print("\n=== NOVOS INDICES ===")

    print(
        f"LOLF: "
        f"{resultado_seq['LOLF_eventos_ano']:.3f} "
        f"eventos/ano"
    )

    print(
        f"LOLD: "
        f"{resultado_seq['LOLD_h_evento']:.3f} "
        f"h/evento"
    )

    print("\n=== IEEE RTS-96 - UNIDADE U20 ===")

    u20 = criar_unidades_rts96_u20()[0]

    print(
        f"{u20.nome}: "
        f"{u20.potencia_mw:g} MW | "
        f"MTTF={u20.mttf_h:g} h | "
        f"MTTR={u20.mttr_h:g} h | "
        f"FOR={u20.for_equivalente:.1%}"
    )

    print(
        "\nObservacao: o caso-base continua sendo "
        "o sistema didatico original, nao o RTS-96 completo."
    )


if __name__ == "__main__":
    main()
