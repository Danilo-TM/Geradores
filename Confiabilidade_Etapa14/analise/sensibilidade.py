
from numbers import Integral

import numpy as np
from modelos.geradores import Gerador
from simulacao.estados import calcular_estados, agrupar_estados
from analise.limite_demanda import verificar_criterios


def analisar_sensibilidade(
    geradores_base,
    demanda_anual,
    quantidades=range(1, 5),
    taxas_for=(0.01, 0.02, 0.05, 0.10),
    potencia_maxima_mw=150,
    limite_eens=0.05,
    limite_lole=24.0,
    passo_mw=5
):
    """
    Determina a menor potencia adicional para cada
    combinacao de quantidade de geradores e FOR.

    Hipoteses:
    - Geradores independentes;
    - Unidades novas identicas dentro de cada cenario;
    - Potencias unitarias multiplas de passo_mw;
    - Indices calculados por enumeracao exata;
    - Demanda com intervalos de uma hora.
    """

    if not isinstance(passo_mw, Integral) or isinstance(passo_mw, bool) or passo_mw <= 0:
        raise ValueError("O passo deve ser inteiro e positivo.")

    if (not isinstance(potencia_maxima_mw, Integral)
            or isinstance(potencia_maxima_mw, bool) or potencia_maxima_mw < passo_mw):
        raise ValueError("Potencia maxima deve ser inteira e >= passo.")

    quantidades = tuple(quantidades)
    taxas_for = tuple(taxas_for)
    if not quantidades or any(
        not isinstance(q, Integral) or isinstance(q, bool) or q < 1
        for q in quantidades
    ):
        raise ValueError("As quantidades devem ser inteiros positivos.")
    if not taxas_for or any(
        not np.isfinite(f) or not 0 <= f <= 1 for f in taxas_for
    ):
        raise ValueError("Os FOR devem estar entre 0 e 1 e ser finitos.")

    geradores_base = list(geradores_base)

    potencia_maxima_ajustada = (
        potencia_maxima_mw // passo_mw
    ) * passo_mw

    if potencia_maxima_ajustada < passo_mw:
        raise ValueError("Potencia maxima inferior ao passo.")

    demanda = np.asarray(demanda_anual, dtype=float)

    if (
        demanda.ndim != 1
        or demanda.size == 0
        or not np.all(np.isfinite(demanda))
        or np.any(demanda < 0)
    ):
        raise ValueError("Curva de demanda invalida.")

    # Agrupa horas de mesmo valor de demanda.
    valores_demanda, frequencias = np.unique(
        demanda,
        return_counts=True
    )

    horas_totais = len(demanda)

    energia_demandada = float(
        np.dot(valores_demanda, frequencias)
    )

    if energia_demandada <= 0:
        raise ValueError("Energia demandada deve ser positiva.")

    resultados = []

    def avaliar(quantidade, potencia, taxa_for):
        # Cria as unidades adicionais
        novos = [
            Gerador(
                f"EXP_{i + 1}",
                float(potencia),
                float(taxa_for)
            )
            for i in range(quantidade)
        ]

        sistema = list(geradores_base) + novos

        # Enumeracao e agrupamento da geracao
        estados = calcular_estados(sistema)
        distribuicao = agrupar_estados(estados)

        potencias = np.array(
            list(distribuicao.keys()),
            dtype=float
        )

        probabilidades = np.array(
            list(distribuicao.values()),
            dtype=float
        )

        # Deficits para cada combinacao de
        # demanda e geracao disponivel
        deficits = np.maximum(
            valores_demanda[:, None] -
            potencias[None, :],
            0.0
        )

        prob_falta = (
            (deficits > 0) @ probabilidades
        )

        edns_hora = deficits @ probabilidades

        # Indices no periodo completo
        lole = float(
            np.dot(frequencias, prob_falta)
        )

        eens = float(
            np.dot(frequencias, edns_hora)
        )

        indices = {
            "LOLP": lole / horas_totais,
            "LOLE_h": lole,
            "EDNS_mw": eens / horas_totais,
            "EENS_mwh": eens,
            "energia_demandada_mwh": energia_demandada,
            "risco_energia": eens / energia_demandada
        }

        criterios = verificar_criterios(
            indices,
            limite_risco=limite_eens,
            limite_lole_h=limite_lole
        )

        return {
            "quantidade": quantidade,
            "for_novo": taxa_for,
            "potencia_unitaria_mw": potencia,
            "potencia_adicional_mw": quantidade * potencia,
            **indices,
            **criterios
        }

    # Analisa cada combinacao
    for taxa_for in taxas_for:

        for quantidade in quantidades:

            # Verifica a maior potencia permitida
            teste_maximo = avaliar(
                quantidade,
                potencia_maxima_ajustada,
                taxa_for
            )

            if not teste_maximo["adequado"]:
                resultados.append({
                    "quantidade": quantidade,
                    "for_novo": taxa_for,
                    "potencia_unitaria_mw": None,
                    "potencia_adicional_mw": None,
                    "LOLE_h": None,
                    "EENS_mwh": None,
                    "risco_energia": None,
                    "adequado": False
                })
                continue

            # Busca binaria sobre indices de potencias discretas.
            inferior = 0
            superior = int(potencia_maxima_ajustada // passo_mw)

            while superior - inferior > 1:

                meio = (inferior + superior) // 2

                potencia_teste = meio * passo_mw

                teste = avaliar(
                    quantidade,
                    potencia_teste,
                    taxa_for
                )

                if teste["adequado"]:
                    superior = meio
                else:
                    inferior = meio
            # Potencia final sempre multipla do passo.
            potencia_final = superior * passo_mw

            resultado = avaliar(
                quantidade,
                potencia_final,
                taxa_for
            )

            resultados.append(resultado)

    return resultados
