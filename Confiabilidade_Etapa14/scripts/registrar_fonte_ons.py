"""Registra arquivo ONS ja extraido; nao faz download."""
import argparse
import csv
import hashlib
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

RAIZ = Path(__file__).resolve().parents[1]
ONS = RAIZ / "dados/ons"
COLUNAS = ("instituicao", "base", "url_recurso", "data_extracao", "periodo_referencia",
           "ultima_atualizacao", "arquivo", "sha256", "tratamento")
BASES = {"capacidade": "Capacidade Instalada de Geracao",
         "indicadores": "Indicadores anuais por unidade geradora"}


def registrar(base, arquivo, url, data_extracao, periodo, atualizacao, pasta_ons=ONS):
    pasta_ons = Path(pasta_ons).resolve()
    arquivo = Path(arquivo).resolve()
    if not arquivo.is_file() or not any(arquivo.is_relative_to(pasta_ons / p) for p in ("brutos", "dicionarios")):
        raise ValueError("Arquivo deve existir em brutos/ ou dicionarios/ do ONS.")
    if base not in BASES or urlparse(url).scheme not in ("https", "http") or not urlparse(url).netloc:
        raise ValueError("Base ou URL invalida.")
    data = date.fromisoformat(data_extracao)
    if data > date.today() or not periodo.strip() or not atualizacao.strip():
        raise ValueError("Informe a data efetiva e a referencia do recurso.")
    with arquivo.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    linha = dict(zip(COLUNAS, ("ONS", BASES[base], url, data.isoformat(), periodo,
                              atualizacao, arquivo.relative_to(pasta_ons).as_posix(), digest,
                              "Original, sem alteracoes")))
    manifesto = pasta_ons / "fontes.csv"
    if manifesto.exists():
        with manifesto.open(encoding="utf-8-sig", newline="") as f:
            leitor = csv.DictReader(f)
            if tuple(leitor.fieldnames or ()) != COLUNAS:
                raise ValueError("Cabecalho inesperado em fontes.csv.")
            for anterior in leitor:
                if anterior == linha:
                    return digest
                if anterior["arquivo"] == linha["arquivo"] and anterior["sha256"] != digest:
                    raise ValueError("Arquivo ja registrado com outro hash; preserve cada versao com nome distinto.")
    novo = not manifesto.exists()
    with manifesto.open("a", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=COLUNAS)
        if novo:
            escritor.writeheader()
        escritor.writerow(linha)
    return digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", choices=BASES, required=True)
    p.add_argument("--arquivo", required=True)
    p.add_argument("--url", required=True)
    p.add_argument("--data-extracao", required=True)
    p.add_argument("--periodo", required=True)
    p.add_argument("--atualizacao", required=True)
    a = p.parse_args()
    print("Fonte registrada. SHA-256:", registrar(a.base, a.arquivo, a.url, a.data_extracao, a.periodo, a.atualizacao))


if __name__ == "__main__":
    main()
