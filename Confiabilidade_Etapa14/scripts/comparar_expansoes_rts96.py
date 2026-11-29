
"""Comparacao de uma unica expansao do IEEE RTS-96.

Etapas:
1. Detectar a primeira inadequacao do parque original.
2. Selecionar as alternativas A e B em dez anos.
3. Instalar ambas no mesmo ano.
4. Acompanhar as configuracoes por ate vinte anos.
5. Encerrar a comparacao na primeira inadequacao de B.
6. Exportar resultados e graficos.

Alternativa A:
    Geracao concentrada, com metade inteira da
    quantidade de unidades de B e capacidade
    adicional mais proxima possivel.

Alternativa B:
    Maior horizonte de adequacao na janela de
    selecao, com menor potencia como desempate.

Nenhuma nova expansao ocorre durante o acompanhamento.
"""

import csv
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt

from modelos.sistema_rts96 import criar_parque_rts96
from modelos.demanda_rts96 import criar_demanda_rts96

from analise.horizonte import avaliar_horizonte
from analise.expansao_unica import (
    selecionar_expansoes,
    criar_parque_expandido
)


# ==========================================
# PARAMETROS DO ESTUDO
# ==========================================

PICO_BASE_MW = 2850.0
CRESCIMENTO_ANUAL = 0.02

# Periodo inicial usado para detectar a inadequacao.
ANOS_BUSCA_INICIAL = 10

# Horizonte usado para SELECIONAR A e B.
ANOS_APOS_EXPANSAO = 10

# Horizonte maximo de ACOMPANHAMENTO.
ANOS_ACOMPANHAMENTO = 20

LIMITE_LOLE_H = 24.0
LIMITE_EENS = 0.05

PASTA_RESULTADOS = Path("resultados")


# ==========================================
# FUNCOES AUXILIARES
# ==========================================

def descricao_unidades(alternativa):
    """Apresenta a composicao da expansao."""

    contagens = Counter(alternativa["codigos"])

    return " + ".join(
        f"{quantidade}x{codigo}"
        for codigo, quantidade in contagens.items()
    )


def apresentar_alternativa(
    nome,
    alternativa,
    ano_final_selecao
):
    """Apresenta a alternativa no horizonte de selecao."""

    print(f"\n=== ALTERNATIVA {nome} ===")

    print(
        f"Unidades: {descricao_unidades(alternativa)}"
    )

    print(
        f"Numero de unidades adicionais: "
        f"{alternativa['numero_unidades']}"
    )

    print(
        f"Capacidade adicional: "
        f"{alternativa['potencia_adicional_mw']} MW"
    )

    primeira_falha = alternativa[
        "primeiro_ano_inadequado"
    ]

    if primeira_falha is None:

        print(
            f"Adequada ate o ano {ano_final_selecao} "
            "(fim do horizonte de selecao)."
        )

    else:

        print(
            f"Primeira inadequacao no horizonte "
            f"de selecao: ano {primeira_falha}"
        )


def salvar_resultados(linhas):
    """Exporta a comparacao anual para CSV."""

    if not linhas:
        raise ValueError(
            "Nao existem resultados para exportar."
        )

    PASTA_RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    caminho = (
        PASTA_RESULTADOS
        / "comparacao_expansoes_rts96.csv"
    )

    with caminho.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as arquivo:

        escritor = csv.DictWriter(
            arquivo,
            fieldnames=list(linhas[0].keys())
        )

        escritor.writeheader()
        escritor.writerows(linhas)

    print(f"\nCSV salvo em: {caminho}")


def gerar_graficos(linhas, ano_expansao, falha_b):
    """Gera os graficos de LOLE e EENS normalizada."""

    PASTA_RESULTADOS.mkdir(
        parents=True,
        exist_ok=True
    )

    anos = [r["ano"] for r in linhas]

    # ======================================
    # GRAFICO 1 - LOLE
    # ======================================

    fig, ax = plt.subplots(
        figsize=(11, 6)
    )

    for campo, nome in (
        ("lole_original_h", "Sem expansao"),
        ("lole_A_h", "A - Concentrada"),
        ("lole_B_h", "B - Distribuida")
    ):

        ax.plot(
            anos,
            [r[campo] for r in linhas],
            marker="o",
            linewidth=2,
            label=nome
        )

    ax.axhline(
        LIMITE_LOLE_H,
        color="red",
        linestyle="--",
        linewidth=1.5,
        label="Limite LOLE: 24 h/ano"
    )

    if falha_b is not None:

        ax.axvline(
            falha_b,
            color="gray",
            linestyle=":",
            label=f"Inadequacao B: ano {falha_b}"
        )

    ax.set_title(
        "Evolucao da LOLE - Expansao IEEE RTS-96"
    )

    ax.set_xlabel("Ano do planejamento")
    ax.set_ylabel("LOLE (h/ano)")

    ax.set_xticks(anos)
    ax.set_ylim(bottom=0)

    ax.grid(alpha=0.3)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        PASTA_RESULTADOS / "comparacao_lole.png",
        dpi=300
    )

    plt.close(fig)

    # ======================================
    # GRAFICO 2 - EENS NORMALIZADA
    # ======================================

    fig, ax = plt.subplots(
        figsize=(11, 6)
    )

    for campo, nome in (
        ("eens_original_pct", "Sem expansao"),
        ("eens_A_pct", "A - Concentrada"),
        ("eens_B_pct", "B - Distribuida")
    ):

        ax.plot(
            anos,
            [r[campo] for r in linhas],
            marker="o",
            linewidth=2,
            label=nome
        )

    if falha_b is not None:

        ax.axvline(
            falha_b,
            color="gray",
            linestyle=":",
            label=f"Inadequacao B: ano {falha_b}"
        )

    ax.set_title(
        "Evolucao da EENS normalizada "
        "- Expansao IEEE RTS-96"
    )

    ax.set_xlabel("Ano do planejamento")
    ax.set_ylabel("EENS / Energia demandada (%)")

    ax.set_xticks(anos)
    ax.set_ylim(bottom=0)

    ax.grid(alpha=0.3)
    ax.legend()

    fig.tight_layout()

    fig.savefig(
        PASTA_RESULTADOS / "comparacao_eens.png",
        dpi=300
    )

    plt.close(fig)

    print("Graficos comparativos salvos.")


# ==========================================
# EXECUCAO PRINCIPAL
# ==========================================

def main():

    print("\n=== PLANEJAMENTO DE EXPANSAO RTS-96 ===")

    # ======================================
    # 1. PREPARAR SISTEMA ORIGINAL
    # ======================================

    geradores_base = criar_parque_rts96()

    demanda_base = criar_demanda_rts96(
        pico_anual_mw=PICO_BASE_MW,
        completar_ano=True
    )

    # Taxas suficientes para o horizonte inicial
    # e todo o acompanhamento posterior.
    taxas = [CRESCIMENTO_ANUAL] * (
        ANOS_BUSCA_INICIAL + ANOS_ACOMPANHAMENTO
    )

    print(f"\nGeradores originais: {len(geradores_base)}")
    print(f"Demanda inicial de pico: {PICO_BASE_MW:.2f} MW")
    print(f"Crescimento anual: {CRESCIMENTO_ANUAL:.2%}")

    # ======================================
    # 2. DETECTAR PRIMEIRA INADEQUACAO
    # ======================================

    previsao_inicial = avaliar_horizonte(
        geradores_base,
        demanda_base,
        taxas[:ANOS_BUSCA_INICIAL],
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    ano_expansao = previsao_inicial[
        "primeiro_ano_inadequado"
    ]

    if ano_expansao is None:

        print(
            "\nNenhuma expansao necessaria "
            "no horizonte inicial."
        )

        return

    print(
        f"\nPrimeiro ano inadequado: {ano_expansao}"
    )

    print(
        "Os novos geradores entram em operacao "
        "no inicio desse ano."
    )

    # ======================================
    # 3. SELECIONAR ALTERNATIVAS A E B
    # ======================================

    # IMPORTANTE:
    # A selecao permanece limitada a dez
    # anos apos a expansao, preservando
    # o experimento original.

    selecao = selecionar_expansoes(
        geradores_base=geradores_base,
        demanda_base_mw=demanda_base,
        taxas_crescimento=taxas,
        ano_expansao=ano_expansao,
        anos_pos_expansao=ANOS_APOS_EXPANSAO,
        max_novas_unidades=4,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    alternativa_a = selecao["A"]
    alternativa_b = selecao["B"]

    ano_final_selecao = selecao["ano_final"]

    # O acompanhamento e maior que a selecao.
    ano_final = (
        ano_expansao + ANOS_ACOMPANHAMENTO
    )

    print("\n=== BUSCA COMBINATORIA ===")

    print(
        f"Combinacoes avaliadas: "
        f"{selecao['total_avaliadas']}"
    )

    print(
        f"Combinacoes adequadas na entrada: "
        f"{selecao['total_validas']}"
    )

    print("\n=== HORIZONTES DA ANALISE ===")

    print(
        f"Selecao das alternativas: "
        f"ano {ano_expansao} ao ano {ano_final_selecao}"
    )

    print(
        f"Acompanhamento maximo: "
        f"ano {ano_expansao} ao ano {ano_final}"
    )

    # ======================================
    # 4. APRESENTAR ALTERNATIVAS
    # ======================================

    apresentar_alternativa(
        "A - GERACAO CONCENTRADA",
        alternativa_a,
        ano_final_selecao
    )

    apresentar_alternativa(
        "B - MAIOR HORIZONTE / GERACAO DISTRIBUIDA",
        alternativa_b,
        ano_final_selecao
    )

    print("\n=== COMPARABILIDADE DAS EXPANSOES ===")

    potencia_a = alternativa_a[
        "potencia_adicional_mw"
    ]

    potencia_b = alternativa_b[
        "potencia_adicional_mw"
    ]

    print(f"Potencia adicional A: {potencia_a} MW")
    print(f"Potencia adicional B: {potencia_b} MW")

    print(
        f"Diferenca absoluta: "
        f"{abs(potencia_a - potencia_b)} MW"
    )

    print(
        f"Diferenca relativa (A em relacao a B): "
        f"{100 * (potencia_a - potencia_b) / potencia_b:+.2f}%"
    )

    print(
        "\nObservacao: as alternativas utilizam "
        "parametros do catalogo RTS-96. "
        "Diferencas de FOR e potencia total "
        "tambem influenciam a comparacao."
    )

    # ======================================
    # 5. CONSTRUIR PARQUES EXPANDIDOS
    # ======================================

    parque_a = criar_parque_expandido(
        geradores_base,
        alternativa_a
    )

    parque_b = criar_parque_expandido(
        geradores_base,
        alternativa_b
    )

    print("\n=== PARQUES EXPANDIDOS ===")

    print(
        f"Parque A: {len(parque_a)} geradores | "
        f"{sum(g.potencia_mw for g in parque_a):.1f} MW"
    )

    print(
        f"Parque B: {len(parque_b)} geradores | "
        f"{sum(g.potencia_mw for g in parque_b):.1f} MW"
    )

    # ======================================
    # 6. PREPARAR DEMANDA NO ANO DE ENTRADA
    # ======================================

    # A demanda nao reinicia no ano da expansao.
    # Aplicamos todo o crescimento acumulado
    # desde o ano-base.

    demanda_entrada = demanda_base.copy()

    for taxa in taxas[:ano_expansao]:
        demanda_entrada *= 1.0 + taxa

    # Taxas para os vinte anos seguintes.
    taxas_posteriores = taxas[
        ano_expansao:ano_final
    ]

    # ======================================
    # 7. CALCULAR PROJECOES APOS EXPANSAO
    # ======================================

    previsao_a = avaliar_horizonte(
        parque_a,
        demanda_entrada,
        taxas_posteriores,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    previsao_b = avaliar_horizonte(
        parque_b,
        demanda_entrada,
        taxas_posteriores,
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    # Referencia original, sem expansao,
    # avaliada para o mesmo periodo.

    previsao_original = avaliar_horizonte(
        geradores_base,
        demanda_base,
        taxas[:ano_final],
        limite_lole_h=LIMITE_LOLE_H,
        limite_eens=LIMITE_EENS
    )

    # ======================================
    # 8. LOCALIZAR PRIMEIRA INADEQUACAO DE B
    # ======================================

    primeira_falha_b_local = previsao_b[
        "primeiro_ano_inadequado"
    ]

    if primeira_falha_b_local is None:

        # B nao perdeu a adequacao no horizonte.
        ultimo_deslocamento = ANOS_ACOMPANHAMENTO

        primeira_falha_b_absoluta = None

    else:

        # Converte o indice local para o ano
        # absoluto do planejamento.
        primeira_falha_b_absoluta = (
            ano_expansao + primeira_falha_b_local
        )

        # A tabela termina incluindo o primeiro
        # ano em que B se torna inadequada.
        ultimo_deslocamento = (
            primeira_falha_b_local
        )

    # ======================================
    # 9. COMPARACAO ANUAL
    # ======================================

    print("\n=== COMPARACAO ANUAL ===")

    print(
        f"{'Ano':>4}"
        f"{'LOLE original':>16}"
        f"{'LOLE A':>12}"
        f"{'LOLE B':>12}"
        f"{'EENS A (%)':>14}"
        f"{'EENS B (%)':>14}"
        f"{'Sit. A':>12}"
        f"{'Sit. B':>12}"
    )

    linhas = []

    for deslocamento in range(
        ultimo_deslocamento + 1
    ):

        ano = ano_expansao + deslocamento

        original = previsao_original[
            "resultados"
        ][ano]

        a = previsao_a[
            "resultados"
        ][deslocamento]

        b = previsao_b[
            "resultados"
        ][deslocamento]

        situacao_a = (
            "OK" if a["adequado"] else "INADEQUADO"
        )

        situacao_b = (
            "OK" if b["adequado"] else "INADEQUADO"
        )

        print(
            f"{ano:>4}"
            f"{original['LOLE_h']:>16.3f}"
            f"{a['LOLE_h']:>12.3f}"
            f"{b['LOLE_h']:>12.3f}"
            f"{100 * a['risco_energia']:>14.4f}"
            f"{100 * b['risco_energia']:>14.4f}"
            f"{situacao_a:>12}"
            f"{situacao_b:>12}"
        )

        linhas.append({
            "ano": ano,
            "pico_mw": a["pico_mw"],
            "lole_original_h": original["LOLE_h"],
            "lole_A_h": a["LOLE_h"],
            "lole_B_h": b["LOLE_h"],
            "eens_original_pct": (
                100 * original["risco_energia"]
            ),
            "eens_A_pct": (
                100 * a["risco_energia"]
            ),
            "eens_B_pct": (
                100 * b["risco_energia"]
            ),
            "adequado_A": a["adequado"],
            "adequado_B": b["adequado"]
        })

    # ======================================
    # 10. RESULTADO FINAL DO ACOMPANHAMENTO
    # ======================================

    print("\n=== RESULTADO FINAL DA ADEQUACAO ===")

    for nome, previsao in (
        ("A - GERACAO CONCENTRADA", previsao_a),
        ("B - GERACAO DISTRIBUIDA", previsao_b)
    ):

        primeira_falha_local = previsao[
            "primeiro_ano_inadequado"
        ]

        if primeira_falha_local is None:

            print(
                f"{nome}: permanece adequada "
                f"ate o ano {ano_final}."
            )

        else:

            primeira_falha_absoluta = (
                ano_expansao + primeira_falha_local
            )

            print(
                f"{nome}: primeira inadequacao "
                f"no ano {primeira_falha_absoluta}."
            )

    if primeira_falha_b_absoluta is None:

        print(
            "\nA alternativa B nao perdeu a adequacao "
            "durante os vinte anos de acompanhamento."
        )

    else:

        print(
            "\nA comparacao foi encerrada no ano "
            f"{primeira_falha_b_absoluta}, quando "
            "B apresentou sua primeira inadequacao."
        )

    # ======================================
    # 11. EXPORTAR RESULTADOS
    # ======================================

    salvar_resultados(linhas)

    gerar_graficos(
        linhas,
        ano_expansao,
        primeira_falha_b_absoluta
    )

    print("\n=== PLANEJAMENTO CONCLUIDO ===")

    print(
        "Uma unica expansao foi realizada "
        "em cada alternativa."
    )

    print(
        "As configuracoes A e B permaneceram "
        "inalteradas durante o acompanhamento."
    )


if __name__ == "__main__":
    main()
