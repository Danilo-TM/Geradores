
import numpy as np


# Perfil aproximado da Figura 3 de Garcés e Romero (2012).
# Cada valor representa a demanda média de uma hora.
# Unidade: MW
CARGA_DIARIA_MW = np.array([
    32.0, 35.0, 35.0, 42.0, 50.0, 55.0,
    62.0, 65.0, 65.0, 75.0, 72.0, 68.0,
    68.0, 72.0, 72.0, 72.0, 72.0, 82.5,
    72.0, 68.0, 68.0, 62.0, 58.0, 46.0
], dtype=float)


def obter_demanda_diaria():
    """Retorna a curva de demanda de 24 horas."""
    return CARGA_DIARIA_MW.copy()


def criar_demanda_anual(perfil_diario=None):
    """
    Cria um ano de 8760 horas repetindo a curva diária.

    Hipótese provisória para validação do modelo.
    Não representa sazonalidade ou diferenças entre dias.
    """
    if perfil_diario is None:
        perfil_diario = obter_demanda_diaria()

    perfil_diario = np.asarray(perfil_diario, dtype=float)

    if perfil_diario.ndim != 1 or perfil_diario.size != 24:
        raise ValueError("O perfil diário deve ser um vetor de 24 horas.")

    if not np.all(np.isfinite(perfil_diario)) or np.any(perfil_diario < 0):
        raise ValueError("A demanda deve ser finita e não negativa.")

    return np.tile(perfil_diario, 365)
