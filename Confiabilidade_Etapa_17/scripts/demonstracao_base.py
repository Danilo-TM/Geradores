import numpy as np
import matplotlib.pyplot as plt
from modelos.geradores import Gerador, criar_sistema_base
from simulacao.estados import calcular_estados, agrupar_estados
from simulacao.monte_carlo import (
    simular_estados,
    simular_indices_mc,
    simular_indices_mc_ate_convergir
)
from modelos.demanda import obter_demanda_diaria, criar_demanda_anual
from simulacao.indices import calcular_indices_exatos
from analise.limite_demanda import (
    avaliar_cenario,
    buscar_limite_demanda,
    verificar_criterios,
    buscar_limite_demanda_duplo
)
from analise.expansao import (
    avaliar_expansao,
    buscar_expansao_unidades_iguais,
    selecionar_menor_capacidade
)
from analise.sensibilidade import analisar_sensibilidade

def main():
    # Inicialização do sistema
    geradores = criar_sistema_base()

    # ==========================================
    # CONTROLE DE ALEATORIEDADE
    # ==========================================

    SEMENTE_MESTRA = 42

    # Parametros unificados das buscas de expansao teorica.
    MAX_UNIDADES_EXPANSAO = 4
    PASSO_EXPANSAO_MW = 5
    FOR_REFERENCIA_EXPANSAO = 0.05
    TAXAS_FOR_SENSIBILIDADE = (0.01, 0.02, 0.05, 0.10)

    # Cria quatro sequencias pseudoaleatorias
    # independentes e reproduziveis
    sequencias = np.random.SeedSequence(
        SEMENTE_MESTRA
    ).spawn(4)

    rng_sorteio = np.random.default_rng(sequencias[0])

    rng_estados = np.random.default_rng(sequencias[1])

    rng_mc_fixo = np.random.default_rng(sequencias[2])

    rng_mc_adaptativo = np.random.default_rng(sequencias[3])

    print("=== SISTEMA DE GERAÇÃO ===")

    for gerador in geradores:
        print(f"\nGerador: {gerador.nome}")
        print(f"Potência: {gerador.potencia_mw:.1f} MW")
        print(f"FOR: {gerador.for_taxa:.1%}")
        print(f"Disponibilidade: {gerador.disponibilidade:.1%}")


    # Potência total instalada
    potencia_instalada = sum(g.potencia_mw for g in geradores)

    # Potência disponível esperada
    potencia_esperada = sum(
        g.potencia_mw * g.disponibilidade
        for g in geradores
    )

    print("\n=== RESULTADOS ===")
    print(f"Potência instalada: {potencia_instalada:.1f} MW")
    print(f"Potência disponível esperada: {potencia_esperada:.1f} MW")


    # Um sorteio de disponibilidade para cada gerador
    print("\n=== PRIMEIRO SORTEIO ===")

    potencia_disponivel = 0.0

    for gerador in geradores:
        disponivel = gerador.sortear_estado(rng_sorteio)
        print(
            f"{gerador.nome}: "
            f"{'Disponível' if disponivel else 'Indisponível'}"
        )

        if disponivel:
            potencia_disponivel += gerador.potencia_mw

    print(f"\nPotência disponível sorteada: {potencia_disponivel:.1f} MW")

    # ===========================================
    # ETAPA 2 - ESTADOS PROBABILÍSTICOS
    # ===========================================

    print("\n=== DISTRIBUIÇÃO TEÓRICA ===")

    estados_teoricos = calcular_estados(geradores)
    distribuicao_teorica = agrupar_estados(estados_teoricos)

    for potencia, probabilidade in distribuicao_teorica.items():
        print(
            f"{potencia:5.1f} MW | "
            f"Probabilidade: {probabilidade:.2%}"
        )


    # ===========================================
    # SIMULAÇÃO DE MONTE CARLO
    # ===========================================

    print("\n=== MONTE CARLO ===")

    n_simulacoes = 100_000

    distribuicao_mc, potencia_media_mc = simular_estados(
        geradores,
        rng_estados,
        n_simulacoes
    )

    print(f"Número de simulações: {n_simulacoes:,}")

    print("\nComparação dos resultados:\n")

    print(
        f"{'Potência':<12}"
        f"{'Teórico':<12}"
        f"{'Monte Carlo':<15}"
        f"{'Erro (p.p.)':<12}"
    )

    for potencia, prob_teorica in distribuicao_teorica.items():

        prob_mc = distribuicao_mc.get(potencia, 0.0)

        erro = abs(prob_mc - prob_teorica) * 100

        print(
            f"{potencia:<12.1f}"
            f"{prob_teorica:<12.2%}"
            f"{prob_mc:<15.2%}"
            f"{erro:<12.3f}"
        )

    print("\n=== VALIDAÇÃO ===")

    print(
        f"Potência média teórica: "
        f"{potencia_esperada:.2f} MW"
    )

    print(
        f"Potência média Monte Carlo: "
        f"{potencia_media_mc:.2f} MW"
    )


    # ==========================================
    # ETAPA 3 - CURVA DE DEMANDA
    # ==========================================

    demanda_diaria = obter_demanda_diaria()
    demanda_anual = criar_demanda_anual(demanda_diaria)

    print("\n=== CURVA DE DEMANDA ===")
    print(f"Demanda máxima: {demanda_diaria.max():.2f} MW")
    print(f"Demanda mínima: {demanda_diaria.min():.2f} MW")
    print(f"Horas do ano: {len(demanda_anual)}")


    # ==========================================
    # CÁLCULO EXATO DOS ÍNDICES
    # ==========================================

    # Reutiliza os estados teóricos da Etapa 2.
    indices_dia = calcular_indices_exatos(
        demanda_diaria,
        estados_teoricos
    )

    indices_ano = calcular_indices_exatos(
        demanda_anual,
        estados_teoricos
    )

    print("\n=== VALIDAÇÃO DIÁRIA ===")
    print(f"LOLP: {indices_dia['LOLP']:.3%}")
    print(f"LOLE: {indices_dia['LOLE_h']:.3f} h/dia")
    print(f"EENS: {indices_dia['EENS_mwh']:.3f} MWh/dia")
    print(f"EDNS: {indices_dia['EDNS_mw']:.4f} MW")


    print("\n=== ÍNDICES ANUAIS ===")
    print(f"LOLP: {indices_ano['LOLP']:.3%}")
    print(f"LOLE: {indices_ano['LOLE_h']:.2f} h/ano")
    print(f"EENS: {indices_ano['EENS_mwh']:.2f} MWh/ano")
    print(f"EDNS: {indices_ano['EDNS_mw']:.4f} MW")

    print(
        f"EENS normalizada: "
        f"{indices_ano['risco_energia']:.2%}"
    )


    # ==========================================
    # ETAPA 4 - MONTE CARLO COM DEMANDA
    # ==========================================

    print("\n=== MONTE CARLO - CONFIABILIDADE ===")

    # Monte Carlo com convergencia automatica

    indices_mc = simular_indices_mc_ate_convergir(
        geradores=geradores,
        demanda_mw=demanda_anual,
        rng=rng_mc_adaptativo,
        minimo_amostras=10_000,
        tamanho_lote=5_000,
        maximo_amostras=1_000_000,
        precisao_relativa=0.05
    )

    n_amostras = indices_mc["n_amostras"]

    print(f"Amostras realizadas: {n_amostras:,}")
    print(f"Lotes executados: {indices_mc['n_lotes']}")

    if indices_mc["convergiu"]:
        print("Status: CONVERGENCIA ATINGIDA")
    else:
        print("Status: LIMITE MAXIMO ATINGIDO")
        print("A precisao desejada nao foi alcancada.")

    # ==========================================
    # COMPARACAO DOS INDICES
    # ==========================================

    print("\n=== COMPARACAO DOS INDICES ===")

    print(
        f"{'Indicador':<22}"
        f"{'Exato':>14}"
        f"{'Monte Carlo':>16}"
        f"{'Diferenca':>15}"
    )

    indicadores = [
        ("LOLP", "LOLP", 100),
        ("LOLE_h", "LOLE (h/ano)", 1),
        ("EENS_mwh", "EENS (MWh/ano)", 1),
        ("EDNS_mw", "EDNS (MW)", 1),
        ("risco_energia", "EENS normalizada", 100)
    ]

    for chave, nome, fator in indicadores:
        valor_exato = indices_ano[chave] * fator
        valor_mc = indices_mc[chave] * fator
        diferenca = abs(valor_mc - valor_exato)

        print(
            f"{nome:<22}"
            f"{valor_exato:>14.3f}"
            f"{valor_mc:>16.3f}"
            f"{diferenca:>15.3f}"
        )


    # ==========================================
    # CONVERGENCIA ESTATISTICA
    # ==========================================

    print("\n=== PRECISAO ESTATISTICA ===")

    for nome, chave_indice, chave_ic, chave_erro in [
        (
            "LOLE",
            "LOLE_h",
            "IC95_LOLE_h",
            "erro_relativo_LOLE"
        ),
        (
            "EENS",
            "EENS_mwh",
            "IC95_EENS_mwh",
            "erro_relativo_EENS"
        )
    ]:
        valor = indices_mc[chave_indice]
        inferior, superior = indices_mc[chave_ic]
        erro = indices_mc[chave_erro]

        print(f"\nIndicador: {nome}")
        print(f"Valor estimado: {valor:.3f}")
        print(f"IC 95%: [{inferior:.3f}, {superior:.3f}]")

        if erro is None:
            print("Erro relativo indefinido.")
        else:
            print(f"Erro relativo: {erro:.2%}")

            if erro <= 0.05:
                print("Meta de precisao de 5%: ATENDIDA")
            else:
                print("Meta de precisao de 5%: NAO ATENDIDA")


    # ==========================================
    # AVALIACAO GLOBAL DE CONFIABILIDADE
    # ==========================================

    limite_eens = 0.05
    limite_lole = 24.0

    atende_eens = indices_mc["risco_energia"] <= limite_eens
    atende_lole = indices_mc["LOLE_h"] <= limite_lole

    print("\n=== AVALIACAO GLOBAL DE CONFIABILIDADE ===")

    print(f"EENS normalizada: {indices_mc['risco_energia']:.2%}")
    print(f"LOLE: {indices_mc['LOLE_h']:.2f} h/ano")

    if atende_eens and atende_lole:
        print("Resultado: SISTEMA ADEQUADO")
    else:
        print("Resultado: SISTEMA INADEQUADO")

    # ==========================================
    # ETAPA 5 - CRITERIO DUPLO DE CONFIABILIDADE
    # ==========================================

    limite_eens = 0.05
    limite_lole = 24.0

    print("\n=== NOVOS CRITERIOS DE CONFIABILIDADE ===")

    print(f"Limite EENS: {limite_eens:.2%}")
    print(f"Limite LOLE: {limite_lole:.2f} h/ano")

    # Avaliacao do sistema na demanda original
    resultado_atual = avaliar_cenario(
        demanda_anual,
        estados_teoricos,
        pico_mw=82.5
    )

    teste_atual = verificar_criterios(
        resultado_atual,
        limite_eens,
        limite_lole
    )

    print("\n=== SISTEMA ORIGINAL ===")
    print(f"EENS normalizada: {resultado_atual['risco_energia']:.3%}")
    print(f"LOLE: {resultado_atual['LOLE_h']:.2f} h/ano")

    if teste_atual["adequado"]:
        print("Status: ADEQUADO")
    else:
        print("Status: INADEQUADO")
        print("O sistema precisa de reforco para manter a demanda atual.")

    # ==========================================
    # BUSCA DA DEMANDA MAXIMA ADMISSIVEL
    # ==========================================

    busca = buscar_limite_demanda_duplo(
        demanda_base=demanda_anual,
        estados=estados_teoricos,
        pico_min_mw=0.01,
        pico_max_mw=110.0,
        limite_risco=limite_eens,
        limite_lole_h=limite_lole,
        tolerancia_mw=0.001
    )

    print("\n=== RESULTADO DA BUSCA ===")

    if busca["status"] == "LIMITE_ENCONTRADO":

        resultado_limite = busca["resultado"]
        pico_limite = resultado_limite["pico_mw"]

        print(f"Demanda limite: {pico_limite:.3f} MW")

        print(
            "EENS normalizada: "
            f"{resultado_limite['risco_energia']:.3%}"
        )

        print(
            f"LOLE: {resultado_limite['LOLE_h']:.2f} h/ano"
        )

    elif busca["status"] == "SEM_DEMANDA_ADMISSIVEL":

        pico_limite = None

        print("Nenhuma demanda admissivel foi encontrada.")
        print("A confiabilidade da geracao deve ser melhorada.")

    else:

        pico_limite = None

        print("A demanda maxima de busca ainda e adequada.")
        print("Aumente o intervalo superior.")

    # ==========================================
    # CÁLCULO DOS INDICADORES PARA OS GRÁFICOS
    # ==========================================

    picos = np.linspace(1.0, 110.0, 160)

    resultados = [
        avaliar_cenario(demanda_anual, estados_teoricos, p)
        for p in picos
    ]

    riscos = [
        r["risco_energia"] * 100 for r in resultados
    ]

    loles = [
        r["LOLE_h"] for r in resultados
    ]

    # ==========================================
    # ETAPA 6 - EXPANSAO DA GERACAO
    # ==========================================

    print("\n=== ANALISE DE EXPANSAO ===")

    print("Demanda maxima: 82.50 MW")
    print("Limite LOLE: 24 h/ano")
    print("Limite EENS: 5%")
    print("Objetivo: menor capacidade adicional (MW), com ate 4 unidades identicas.")
    print("Empate em MW: priorizar menor LOLE e depois menor EENS.")
    print("FOR e hipotese de cenario; nao representa escolha livre de equipamento.")

    # Alternativas iniciais para comparacao
    alternativas = [
        ("1 x 40 MW", 1, 40),
        ("1 x 100 MW", 1, 100),
        ("2 x 30 MW", 2, 30),
        ("2 x 35 MW", 2, 35),
        ("3 x 25 MW", 3, 25),
        ("4 x 15 MW", 4, 15),
    ]

    print(
        f"\n{'Alternativa':<17}"
        f"{'LOLE':>13}"
        f"{'EENS (%)':>13}"
        f"{'Adequado':>13}"
    )

    for nome, quantidade, potencia in alternativas:

        novos = [
            Gerador(f"EXP_{i + 1}", potencia, FOR_REFERENCIA_EXPANSAO)
            for i in range(quantidade)
        ]

        resultado = avaliar_expansao(
            geradores,
            demanda_anual,
            novos
        )

        print(
            f"{nome:<17}"
            f"{resultado['LOLE_h']:>13.2f}"
            f"{resultado['risco_energia'] * 100:>13.4f}"
            f"{str(resultado['adequado']):>13}"
        )


    # ==========================================
    # BUSCA AUTOMATICA DE EXPANSAO
    # ==========================================

    print("\n=== DIMENSIONAMENTO AUTOMATICO ===")

    solucoes = []

    for quantidade in range(1, MAX_UNIDADES_EXPANSAO + 1):

        resultado = buscar_expansao_unidades_iguais(
            geradores_base=geradores,
            demanda_anual=demanda_anual,
            quantidade=quantidade,
            for_novo=FOR_REFERENCIA_EXPANSAO,
            potencia_maxima_mw=150,
            passo_mw=PASSO_EXPANSAO_MW
        )

        if resultado is None:
            print(
                f"{quantidade} unidade(s): "
                "nenhuma solucao encontrada."
            )
            continue

        solucoes.append(resultado)

        print(
            f"{quantidade} unidade(s): "
            f"{resultado['potencia_unitaria_mw']} MW cada | "
            f"Total adicional: "
            f"{resultado['potencia_adicional_mw']:.1f} MW | "
            f"LOLE: {resultado['LOLE_h']:.2f} h/ano"
        )


    # Menor capacidade instalada entre as solucoes
    if solucoes:

        melhor = selecionar_menor_capacidade(solucoes)

        print(f"\n=== MENOR CAPACIDADE ADICIONAL (FOR {FOR_REFERENCIA_EXPANSAO:.0%}) ===")
        print("Busca restrita: ate 4 unidades iguais; potencias multiplas de 5 MW.")

        print(
            f"Quantidade: {melhor['quantidade_nova']}"
        )

        print(
            f"Potencia por unidade: "
            f"{melhor['potencia_unitaria_mw']} MW"
        )

        print(
            f"Capacidade adicional: "
            f"{melhor['potencia_adicional_mw']:.1f} MW"
        )

        print(
            f"LOLE final: {melhor['LOLE_h']:.2f} h/ano"
        )

        print(
            "EENS normalizada final: "
            f"{melhor['risco_energia']:.4%}"
        )

    # ==========================================
    # ETAPA 7 - ANALISE DE SENSIBILIDADE
    # ==========================================

    import csv
    from pathlib import Path

    print("\n=== ANALISE DE SENSIBILIDADE ===")

    resultados_sensibilidade = analisar_sensibilidade(
        geradores_base=geradores,
        demanda_anual=demanda_anual,
        quantidades=range(1, MAX_UNIDADES_EXPANSAO + 1),
        taxas_for=TAXAS_FOR_SENSIBILIDADE,
        potencia_maxima_mw=150,
        passo_mw=PASSO_EXPANSAO_MW,
        limite_eens=0.05,
        limite_lole=24.0
    )

    print(
        f"{'FOR':>8}"
        f"{'Unidades':>12}"
        f"{'MW adicionais':>17}"
        f"{'LOLE (h/ano)':>17}"
        f"{'EENS (%)':>14}"
    )

    for r in resultados_sensibilidade:

        if not r["adequado"]:
            print(
                f"{r['for_novo']:>8.1%}"
                f"{r['quantidade']:>12}"
                f"{'Sem solucao':>17}"
            )
            continue

        print(
            f"{r['for_novo']:>8.1%}"
            f"{r['quantidade']:>12}"
            f"{r['potencia_adicional_mw']:>17.1f}"
            f"{r['LOLE_h']:>17.2f}"
            f"{r['risco_energia'] * 100:>14.4f}"
        )


    # ==========================================
    # EXPORTACAO DOS RESULTADOS
    # ==========================================

    pasta_resultados = Path("resultados")
    pasta_resultados.mkdir(exist_ok=True)

    arquivo_csv = pasta_resultados / "sensibilidade_expansao.csv"

    colunas = [
        "for_novo",
        "quantidade",
        "potencia_unitaria_mw",
        "potencia_adicional_mw",
        "LOLE_h",
        "EENS_mwh",
        "risco_energia",
        "adequado"
    ]

    with arquivo_csv.open(
        "w",
        newline="",
        encoding="utf-8-sig"
    ) as arquivo:

        escritor = csv.DictWriter(
            arquivo,
            fieldnames=colunas,
            extrasaction="ignore"
        )

        escritor.writeheader()
        escritor.writerows(resultados_sensibilidade)

    print(f"\nResultados salvos em: {arquivo_csv}")


    # ==========================================
    # MENOR CAPACIDADE ADICIONAL
    # ==========================================

    viaveis = [
        r for r in resultados_sensibilidade
        if r["adequado"]
    ]

    if viaveis:

        melhor = selecionar_menor_capacidade(
            viaveis, campo_quantidade="quantidade"
        )

        print("\n=== MENOR CAPACIDADE ADICIONAL NO ESTUDO PARAMETRICO ===")
        print("Comparacao de cenarios de FOR, nao selecao de FOR comercial.")

        print(f"FOR: {melhor['for_novo']:.1%}")
        print(f"Quantidade: {melhor['quantidade']}")
        print(
            f"Potencia unitaria: "
            f"{melhor['potencia_unitaria_mw']} MW"
        )
        print(
            f"Capacidade adicional: "
            f"{melhor['potencia_adicional_mw']} MW"
        )
        print(f"LOLE: {melhor['LOLE_h']:.2f} h/ano")
        print(
            f"EENS normalizada: "
            f"{melhor['risco_energia']:.4%}"
        )

    # ==========================================
    # PLOTAGEM DOS GRÁFICOS
    # ==========================================

    # Curva de demanda
    horas = np.arange(25)

    valores_grafico = np.append(
        demanda_diaria,
        demanda_diaria[-1]
    )

    plt.figure(figsize=(10, 5))

    plt.step(
        horas,
        valores_grafico,
        where="post",
        linewidth=2,
        label="Demanda reconstruída"
    )

    plt.xlabel("Hora do dia")
    plt.ylabel("Demanda (MW)")
    plt.title("Curva diária de demanda - Sistema de referência")
    plt.xticks(np.arange(0, 25, 2))
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()

    # Grafico da EENS normalizada
    plt.figure(figsize=(10, 5))

    plt.plot(picos, riscos, label="EENS normalizada")
    plt.axhline(
        limite_eens * 100,
        linestyle="--",
        label="Limite EENS"
    )

    if pico_limite is not None:
        plt.axvline(
            pico_limite,
            linestyle=":",
            label=f"Demanda limite: {pico_limite:.2f} MW"
        )

    plt.xlabel("Demanda maxima (MW)")
    plt.ylabel("EENS normalizada (%)")
    plt.title("Adequacao da geracao - EENS")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()

    # Grafico do LOLE
    plt.figure(figsize=(10, 5))
    plt.xlim(0, 40)
    plt.ylim(0, 100)
    plt.plot(picos, loles, label="LOLE")

    plt.axhline(
        limite_lole,
        linestyle="--",
        label="Limite LOLE"
    )

    if pico_limite is not None:
        plt.axvline(
            pico_limite,
            linestyle=":",
            label=f"Demanda limite: {pico_limite:.2f} MW"
        )

    plt.xlabel("Demanda maxima (MW)")
    plt.ylabel("LOLE (h/ano)")
    plt.title("Adequacao da geracao - LOLE")
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()

    # ==========================================
    # GRAFICO 1 - CAPACIDADE ADICIONAL
    # ==========================================

    plt.figure(figsize=(10, 6))

    for taxa in TAXAS_FOR_SENSIBILIDADE:

        dados = [
            r for r in resultados_sensibilidade
            if r["for_novo"] == taxa
        ]

        x = [r["quantidade"] for r in dados]

        y = [
            r["potencia_adicional_mw"]
            if r["adequado"] else np.nan
            for r in dados
        ]

        plt.plot(
            x,
            y,
            marker="o",
            linewidth=2,
            label=f"FOR = {taxa:.0%}"
        )

    plt.xlabel("Quantidade de novas unidades geradoras")
    plt.ylabel("Capacidade adicional minima (MW)")
    plt.title("Dimensionamento da expansao por FOR")
    plt.xticks(range(1, MAX_UNIDADES_EXPANSAO + 1))
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        pasta_resultados / "expansao_por_for.png",
        dpi=300
    )


    # ==========================================
    # GRAFICO 2 - LOLE DAS SOLUCOES
    # ==========================================

    plt.figure(figsize=(10, 6))

    for taxa in TAXAS_FOR_SENSIBILIDADE:

        dados = [
            r for r in resultados_sensibilidade
            if r["for_novo"] == taxa
        ]

        x = [r["quantidade"] for r in dados]

        y = [
            r["LOLE_h"] if r["adequado"] else np.nan
            for r in dados
        ]

        plt.plot(
            x,
            y,
            marker="o",
            linewidth=2,
            label=f"FOR = {taxa:.0%}"
        )

    plt.axhline(
        24,
        linestyle="--",
        color="red",
        label="LOLE maximo = 24 h/ano"
    )

    plt.xlabel("Quantidade de novas unidades geradoras")
    plt.ylabel("LOLE (h/ano)")
    plt.title("LOLE das expansoes minimas com potencias discretas")
    plt.xticks(range(1, MAX_UNIDADES_EXPANSAO + 1))
    plt.grid(True, alpha=0.3)
    plt.legend()
    plt.tight_layout()

    plt.savefig(
        pasta_resultados / "lole_das_expansoes.png",
        dpi=300
    )

    # Apenas exportacao das figuras ja construidas, sem alterar o experimento.
    for i, numero in enumerate(plt.get_fignums(), 1):
        plt.figure(numero).savefig(pasta_resultados / f"teorico_figura_{i:02}.png", dpi=160)
    plt.close("all")


if __name__ == "__main__":
    main()
