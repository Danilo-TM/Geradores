
"""Projecao plurianual da adequacao IEEE RTS-96.

Cenario demonstrativo:
- 32 unidades geradoras;
- 8760 horas por ano;
- 10 anos de crescimento;
- Taxa anual de 2%;
- Parque gerador constante.
"""

import csv
from pathlib import Path

import matplotlib.pyplot as plt

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from analise.horizonte import avaliar_horizonte


# ==========================================
# PARAMETROS DO EXPERIMENTO
# ==========================================

ANOS_PROJECAO = 10
CRESCIMENTO_ANUAL = 0.02

LIMITE_LOLE_H = 24.0
LIMITE_EENS = 0.05

PICO_INICIAL_MW = 2850.0

PASTA_RESULTADOS = Path("resultados")


def salvar_csv(registros):

    arquivo = (
        PASTA_RESULTADOS
        / "projecao_adequacao_rts96.csv"
    )

    colunas = [
        "ano",
        "fator_crescimento",
        "pico_mw",
        "demanda_media_mw",
        "LOLP",
        "LOLE_h",
        "EDNS_mw",
        "EENS_mwh",
        "energia_demandada_mwh",
        "risco_energia",
        "atende_lole",
        "atende_eens",
        "adequado"
    ]

    with arquivo.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as destino:

        escritor = csv.DictWriter(
            destino,
            fieldnames=colunas
        )

        escritor.writeheader()
        escritor.writerows(registros)

    print(f"\nCSV salvo em: {arquivo}")


def gerar_graficos(registros, primeiro_ano):

    anos = [r["ano"] for r in registros]

    valores_lole = [
        r["LOLE_h"] for r in registros
    ]

    valores_eens = [
        100 * r["risco_energia"]
        for r in registros
    ]

    # ======================================
    # GRAFICO 1 - EVOLUCAO DA LOLE
    # ======================================

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.plot(
        anos,
        valores_lole,
        marker="o",
        linewidth=2,
        label="LOLE calculada"
    )

    ax.axhline(
        LIMITE_LOLE_H,
        color="red",
        linestyle="--",
        label="Limite: 24 h/ano"
    )

    if primeiro_ano is not None:
        ax.axvline(
            primeiro_ano,
            color="gray",
            linestyle=":",
            label="Primeiro ano inadequado"
        )

    ax.set_title(
        "Evolucao da LOLE - IEEE RTS-96"
    )

    ax.set_xlabel("Ano de planejamento")
    ax.set_ylabel("LOLE (h/ano)")
    ax.set_xticks(anos)

    ax.grid(alpha=0.3)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        PASTA_RESULTADOS
        / "projecao_lole_rts96.png",
        dpi=300
    )

    plt.close(fig)

    # ======================================
    # GRAFICO 2 - EVOLUCAO DA EENS
    # ======================================

    fig, ax = plt.subplots(
        figsize=(10, 6)
    )

    ax.plot(
        anos,
        valores_eens,
        marker="o",
        linewidth=2,
        label="EENS normalizada"
    )

    ax.axhline(
        LIMITE_EENS * 100,
        color="red",
        linestyle="--",
        label="Limite: 5%"
    )

    ax.set_title(
        "Evolucao da EENS normalizada - IEEE RTS-96"
    )

    ax.set_xlabel("Ano de planejamento")
    ax.set_ylabel("EENS / Energia demandada (%)")
    ax.set_xticks(anos)

    ax.grid(alpha=0.3)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        PASTA_RESULTADOS
        / "projecao_eens_rts96.png",
        dpi=300
    )

    plt.close(fig)

    print(
        "Graficos salvos na pasta resultados."
    )


def main():

    print("\n=== PROJECAO DE ADEQUACAO ===")

    geradores = criar_parque_rts96()

    demanda = criar_demanda_rts96(
        pico_anual_mw=PICO_INICIAL_MW,
        completar_ano=True
    )

    # Taxa fixa apenas para estudo ilustrativo.
    taxas = [
        CRESCIMENTO_ANUAL
        for _ in range(ANOS_PROJECAO)
    ]

    resultado = avaliar_horizonte(
        geradores=geradores,
        demanda_base_mw=demanda,
        taxas_crescimento=taxas,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    registros = resultado["resultados"]

    print(
        f"\nCrescimento anual: "
        f"{CRESCIMENTO_ANUAL:.1%}"
    )

    print(
        f"Horizonte: {ANOS_PROJECAO} anos"
    )

    print(
        f"Geradores: {len(geradores)}"
    )

    print(
        f"\n{'Ano':>5}"
        f"{'Pico (MW)':>14}"
        f"{'LOLE (h)':>14}"
        f"{'EENS (%)':>14}"
        f"{'Situacao':>15}"
    )

    for r in registros:

        situacao = (
            "ADEQUADO"
            if r["adequado"]
            else "INADEQUADO"
        )

        print(
            f"{r['ano']:>5}"
            f"{r['pico_mw']:>14.2f}"
            f"{r['LOLE_h']:>14.3f}"
            f"{100*r['risco_energia']:>14.4f}"
            f"{situacao:>15}"
        )

    # ======================================
    # IDENTIFICACAO DO REFORCO
    # ======================================

    primeiro = resultado[
        "primeiro_ano_inadequado"
    ]

    print("\n=== NECESSIDADE DE EXPANSAO ===")

    if primeiro is None:

        print(
            "O parque gerador permanece adequado "
            "durante todo o horizonte estudado."
        )

    elif primeiro == 0:

        print(
            "O sistema ja apresenta inadequacao "
            "no ano-base."
        )

    else:

        print(
            f"Primeiro ano inadequado: {primeiro}"
        )

        print(
            "Uma expansao devera estar operando "
            "no inicio desse ano para evitar "
            "a violacao dos criterios."
        )

    # ======================================
    # EXPORTACAO
    # ======================================

    PASTA_RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    salvar_csv(registros)

    gerar_graficos(
        registros,
        primeiro
    )

    print("\n=== ANALISE CONCLUIDA ===")


if __name__ == "__main__":
    main()
