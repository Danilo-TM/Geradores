
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True)
class Gerador:
    nome: str
    potencia_mw: float
    for_taxa: float

    def __post_init__(self):
        # Verifica se os dados do gerador são válidos.
        if not np.isfinite(self.potencia_mw) or self.potencia_mw <= 0:
            raise ValueError("A potência deve ser finita e positiva.")

        if not np.isfinite(self.for_taxa) or not 0 <= self.for_taxa <= 1:
            raise ValueError("O FOR deve ser finito e estar entre 0 e 1.")

    @property
    def disponibilidade(self):
        # Probabilidade de o gerador estar disponível.
        return 1 - self.for_taxa

    def sortear_estado(self, rng):
        # True = disponível; False = indisponível.
        return bool(rng.random() < self.disponibilidade)


def criar_sistema_base():
    # Dados do sistema de Garcés e Romero (2012).
    return [
        Gerador("G1", 40.0, 0.10),
        Gerador("G2", 40.0, 0.10),
        Gerador("G3", 20.0, 0.20),
    ]
