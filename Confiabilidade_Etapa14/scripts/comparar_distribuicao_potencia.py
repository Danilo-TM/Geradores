
"""Comparacao controlada da distribuicao de potencia.

Objetivo:
    Comparar duas e quatro unidades adicionais
    com a mesma potencia total e a mesma FOR.

As unidades adicionais sao hipoteticas.
O parque original permanece o IEEE RTS-96.
"""

import csv
from pathlib import Path

from modelos.geradores_sequenciais import (
    GeradorSequencial
)

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from analise.horizonte import avaliar_horizonte


# ==========================================
# PARAMETROS
# ==========================================

ANO_EXPANSAO = 3
ANOS_APOS_EXPANSAO = 11

CRESCIMENTO_ANUAL = 0.02

MTTF_H = 950.0
MTTR_H = 50.0

POTENCIAS_A = [324, 325]
POTENCIAS_B = [162, 162, 162, 163]

LIMITE_LOLE_H = 24.0
LIMITE_EENS = 0.05

PASTA_RESULTADOS = Path("resultados")


def criar_unidades_hipoteticas(potencias, prefixo):

    unidades = []

    for numero, potencia in enumerate(
        potencias,
        start=1
    ):

        unidades.append(
            GeradorSequencial(
                nome=f"{prefixo}_{numero}",
                potencia_mw=potencia,
                mttf_h=MTTF_H,
                mttr_h=MTTR_H,
                fonte="Experimento controlado hipotetico"
            )
        )

    return unidades


def variancia_capacidade(unidades):
    """
    Variancia da capacidade disponivel
    das unidades adicionais independentes.
    """

    return sum(
        g.potencia_mw ** 2
        * g.for_equivalente
        * (1.0 - g.for_equivalente)
        for g in unidades
    )


def main():

    print(
        "\n=== COMPARACAO CONTROLADA "
        "DA DISTRIBUICAO DE POTENCIA ==="
    )

    parque_base = criar_parque_rts96()

    demanda_base = criar_demanda_rts96(
        pico_anual_mw=2850.0,
        completar_ano=True
    )

    unidades_a = criar_unidades_hipoteticas(
        POTENCIAS_A,
        "CONCENTRADA"
    )

    unidades_b = criar_unidades_hipoteticas(
        POTENCIAS_B,
        "DISTRIBUIDA"
    )

    potencia_a = sum(
        g.potencia_mw for g in unidades_a
    )

    potencia_b = sum(
        g.potencia_mw for g in unidades_b
    )

    assert potencia_a == potencia_b == 649

    assert all(
        abs(g.for_equivalente - 0.05) < 1e-12
        for g in unidades_a + unidades_b
    )

    parque_a = parque_base + unidades_a
    parque_b = parque_base + unidades_b

    # Demanda ja projetada para o ano 3.
    demanda_entrada = (
        demanda_base
        * (1.0 + CRESCIMENTO_ANUAL) ** ANO_EXPANSAO
    )

    taxas = [
        CRESCIMENTO_ANUAL
    ] * ANOS_APOS_EXPANSAO

    resultado_a = avaliar_horizonte(
        parque_a,
        demanda_entrada,
        taxas_crescimento=taxas,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    resultado_b = avaliar_horizonte(
        parque_b,
        demanda_entrada,
        taxas_crescimento=taxas,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    variancia_a = variancia_capacidade(unidades_a)
    variancia_b = variancia_capacidade(unidades_b)

    print("\n=== CONFIGURACOES ===")

    print(
        f"A: {len(unidades_a)} unidades, "
        f"{potencia_a} MW adicionais"
    )

    print(
        f"B: {len(unidades_b)} unidades, "
        f"{potencia_b} MW adicionais"
    )

    print("FOR por unidade: 5%")

    print("\n=== VARIANCIA DA CAPACIDADE ADICIONAL ===")

    print(f"A: {variancia_a:.3f} MW²")
    print(f"B: {variancia_b:.3f} MW²")

    print("\n=== EVOLUCAO DOS INDICES ===")

    print(
        f"{'Ano':>5}"
        f"{'LOLE A':>12}"
        f"{'LOLE B':>12}"
        f"{'EENS A':>14}"
        f"{'EENS B':>14}"
        f"{'Sit. A':>12}"
        f"{'Sit. B':>12}"
    )

    linhas = []

    for indice in range(
        ANOS_APOS_EXPANSAO + 1
    ):

        ano = ANO_EXPANSAO + indice

        a = resultado_a["resultados"][indice]
        b = resultado_b["resultados"][indice]

        situacao_a = (
            "OK" if a["adequado"] else "INADEQUADO"
        )

        situacao_b = (
            "OK" if b["adequado"] else "INADEQUADO"
        )

        print(
            f"{ano:>5}"
            f"{a['LOLE_h']:>12.3f}"
            f"{b['LOLE_h']:>12.3f}"
            f"{a['EENS_mwh']:>14.3f}"
            f"{b['EENS_mwh']:>14.3f}"
            f"{situacao_a:>12}"
            f"{situacao_b:>12}"
        )

        linhas.append({
            "ano": ano,
            "pico_mw": a["pico_mw"],
            "lole_concentrada_h": a["LOLE_h"],
            "lole_distribuida_h": b["LOLE_h"],
            "eens_concentrada_mwh": a["EENS_mwh"],
            "eens_distribuida_mwh": b["EENS_mwh"],
            "eens_concentrada_pct": (
                100 * a["risco_energia"]
            ),
            "eens_distribuida_pct": (
                100 * b["risco_energia"]
            ),
            "adequada_concentrada": a["adequado"],
            "adequada_distribuida": b["adequado"]
        })

    PASTA_RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    caminho = (
        PASTA_RESULTADOS
        / "comparacao_distribuicao_potencia.csv"
    )

    with caminho.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as arquivo:

        escritor = csv.DictWriter(
            arquivo,
            fieldnames=list(linhas[0])
        )

        escritor.writeheader()
        escritor.writerows(linhas)

    print("\n=== HORIZONTE DE ADEQUACAO ===")

    for nome, resultado in (
        ("Concentrada", resultado_a),
        ("Distribuida", resultado_b)
    ):

        ano_local = resultado[
            "primeiro_ano_inadequado"
        ]

        if ano_local is None:
            print(
                f"{nome}: adequada ate o ano "
                f"{ANO_EXPANSAO + ANOS_APOS_EXPANSAO}"
            )

        else:
            print(
                f"{nome}: primeira inadequacao "
                f"no ano {ANO_EXPANSAO + ano_local}"
            )

    print(f"\nCSV salvo em: {caminho}")


if __name__ == "__main__":
    main()
