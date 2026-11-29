
"""Modelo de gerador reparavel com dois estados."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class GeradorSequencial:
    nome: str
    potencia_mw: float
    mttf_h: float
    mttr_h: float
    fonte: str = "Hipotese do estudo"

    def __post_init__(self):

        if not isinstance(self.nome, str) or not self.nome.strip():
            raise ValueError("Nome do gerador invalido.")

        for valor, campo in (
            (self.potencia_mw, "potencia_mw"),
            (self.mttf_h, "mttf_h"),
            (self.mttr_h, "mttr_h")
        ):
            try:
                valido = isfinite(valor) and valor > 0
            except (TypeError, ValueError):
                valido = False

            if not valido or isinstance(valor, bool):
                raise ValueError(
                    f"{campo} deve ser finito e positivo."
                )

    @property
    def taxa_falha_h(self):
        return 1.0 / self.mttf_h

    @property
    def taxa_reparo_h(self):
        return 1.0 / self.mttr_h

    @property
    def for_equivalente(self):
        return self.mttr_h / (
            self.mttf_h + self.mttr_h
        )

    @property
    def disponibilidade(self):
        return 1.0 - self.for_equivalente


def criar_sistema_base_sequencial_validacao():
    """
    Calibracao didatica para reproduzir os FOR
    dos tres geradores do modelo original.

    Estes tempos nao representam dados operacionais
    medidos dos tres geradores originais.
    """

    return [
        GeradorSequencial(
            "G1", 40.0, 450.0, 50.0,
            "Calibracao para FOR de 10%"
        ),

        GeradorSequencial(
            "G2", 40.0, 450.0, 50.0,
            "Calibracao para FOR de 10%"
        ),

        GeradorSequencial(
            "G3", 20.0, 200.0, 50.0,
            "Hipotese derivada para FOR de 20%"
        )
    ]


def criar_unidades_rts96_u20(quantidade=1):
    """Cria unidades U20 do catalogo IEEE RTS-96."""

    from modelos.parametros_rts96 import criar_unidades_rts96

    return criar_unidades_rts96(
        "U20",
        quantidade=quantidade
    )
