# Confiabilidade e Planejamento da Expansão de Sistemas Elétricos

Projeto de pesquisa em Engenharia Elétrica voltado à avaliação probabilística da adequação de sistemas de geração e à influência da distribuição da capacidade instalada entre unidades geradoras de diferentes portes no planejamento da expansão.

O trabalho reúne modelagem matemática, simulação computacional, validação com o sistema de referência IEEE RTS-96 e um estudo de caso representativo do sistema isolado de **Tefé (AM)**, fundamentado em dados públicos do setor elétrico brasileiro.

## Objetivo

Investigar como a quantidade, a potência e a indisponibilidade individual das unidades geradoras influenciam os índices de confiabilidade e o horizonte de adequação do sistema diante do crescimento da demanda, comparando alternativas de expansão concentrada e distribuída.

## Metodologia

O desenvolvimento foi realizado progressivamente:

1. Modelagem de um sistema teórico de três geradores e enumeração exata dos estados de capacidade.
2. Implementação de Monte Carlo não sequencial e sequencial, com modelos de dois estados e intervalos de confiança.
3. Construção da tabela de probabilidades de indisponibilidade de capacidade (COPT), por convolução, e cálculo exato dos índices de adequação sob as hipóteses do modelo.
4. Validação com o IEEE RTS-96, composto por 32 unidades geradoras e 3.405 MW de capacidade instalada.
5. Projeção de demanda e busca combinatória de alternativas de expansão única.
6. Extração e tratamento de dados do ONS, com estimação de MTTF, MTTR e FOR equivalentes e construção de um catálogo de oito referências de expansão.
7. Modelagem do parque heterogêneo de Tefé e reconstrução de uma curva horária sintética a partir do subsistema Norte, calibrada às projeções da EPE.
8. Comparação das alternativas de expansão, experimentos controlados e auditoria dos critérios de seleção.

### Índices e parâmetros

| Sigla | Descrição | Unidade |
| --- | --- | --- |
| FOR | Probabilidade equivalente de indisponibilidade forçada | fração ou % |
| MTTF | Tempo médio até a falha (equivalente, na calibração operacional) | h |
| MTTR | Tempo médio de reparo (equivalente, na calibração operacional) | h |
| LOLP | Probabilidade de perda de carga | fração ou % |
| LOLE | Expectativa de duração da perda de carga | h/ano |
| EDNS | Potência esperada não suprida | MW |
| EENS | Energia esperada não suprida | MWh/ano |

Os índices LOLF e LOLD também foram explorados nas validações sequenciais históricas, mas não integram os critérios da aplicação final. Para fins experimentais, adotaram-se limites de LOLE de 24 h/ano e de EENS normalizada de 5% da energia anual demandada. Esses valores são critérios de estudo, não limites regulatórios atribuídos ao ONS ou à ANEEL.

## Estrutura do repositório

```text
.
├── main.py                  # Estudo final de Tefé
├── main_teorico.py          # Demonstração integral da pesquisa
├── requirements.txt         # Dependências Python
├── modelos/                 # Geradores, parâmetros e demanda
├── simulacao/               # Estados, Monte Carlo, COPT e índices
├── analise/                 # Projeção, sensibilidade e expansão
├── scripts/                 # Experimentos, validações e galeria de gráficos
├── dados/
│   ├── rts96/               # Dados do sistema de referência
│   ├── ons/                 # Dados originais, dicionários e catálogos
│   └── tefe/                # Dados e séries processadas do estudo de caso
├── tests/                   # Testes automatizados
├── docs/                    # Registro matemático e documentação
├── referencias/             # Referências de estudo
└── resultados/              # CSVs, gráficos e demonstrações
```

## Instalação

É necessário ter Python 3 instalado e os arquivos de entrada do projeto nas respectivas pastas de `dados/`. O ambiente virtual não precisa ser incluído no GitHub.

Na raiz do repositório, no PowerShell do Windows:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Os comandos acima e abaixo utilizam diretamente o interpretador do ambiente virtual, sem exigir alteração da política de execução do PowerShell. Se o ambiente estiver ativado, pode-se utilizar simplesmente `python`.

## Execução

### Estudo final de Tefé

```powershell
.\.venv\Scripts\python.exe main.py
```

### Demonstração teórica e computacional completa

```powershell
.\.venv\Scripts\python.exe main_teorico.py
```

O demonstrador reúne as etapas históricas, os resultados numéricos, a auditoria dos dados, as validações e a galeria de gráficos. A execução integral inclui simulações de Monte Carlo que podem ser demoradas.

| Opção | Finalidade |
| --- | --- |
| `python main_teorico.py --pausar` | Apresentação interativa, com pausa entre etapas |
| `python main_teorico.py --somente-graficos` | Galeria a partir dos resultados existentes |
| `python main_teorico.py --sem-graficos` | Demonstração textual sem abertura da galeria |

A galeria utiliza escalas lineares, com gráficos detalhados próximos aos limites de adequação. As demonstrações são armazenadas em `resultados/demonstracao/`, separadamente dos resultados do estudo final em `resultados/tefe/`.

### Validação automatizada

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

A versão final computacional foi validada com **126 testes automatizados aprovados**, com reprodução dos resultados principais no ambiente Windows do pesquisador.

## Estudo de caso: Tefé (AM)

O cenário de referência considera 23 unidades geradoras de 1,059 MW, distribuídas entre três modelos probabilísticos análogos (8 + 8 + 7 unidades), totalizando 24,357 MW. O ano-base é 2026, com demanda máxima projetada de 21,633 MW e energia anual de 129.770 MWh. O catálogo de expansão contém oito referências de potência entre 4,8 e 9,13 MW; foram avaliadas 494 combinações com até quatro unidades adicionais.

### Resultados principais

| Experimento | Concentrada (A) | Distribuída (B) |
| --- | ---: | ---: |
| IEEE RTS-96 — catálogo | 10 anos | 11 anos |
| IEEE RTS-96 — controle | 10 anos | 11 anos |
| Tefé — catálogo | 15 anos | 21 anos |
| Tefé — controle | 14 anos | 21 anos |

*Os valores representam anos consecutivos de adequação após a expansão, incluindo o ano de entrada.*

No cenário de Tefé, a primeira inadequação do parque original ocorreu em 2036. A alternativa concentrada selecionada adicionou 9,13 MW (uma unidade ONS05), enquanto a distribuída adicionou 9,6 MW (duas unidades ONS01). As primeiras inadequações após a expansão ocorreram em 2051 e 2057, respectivamente.

No experimento controlado, ambas as alternativas adicionaram 9,6 MW e mantiveram a mesma FOR individual. A configuração distribuída permaneceu adequada por sete anos a mais, nas condições avaliadas. A auditoria dos desempates também mostrou que referências concentradas com menor FOR podem superar a alternativa distribuída selecionada. Portanto, os resultados não estabelecem superioridade universal da geração distribuída.

## Fontes de dados

- [IEEE Reliability Test System — RTS-96](https://doi.org/10.1109/59.780914).
- [ONS — Capacidade Instalada de Geração](https://dados.ons.org.br/dataset/capacidade-geracao).
- [ONS — Indicadores de desempenho por unidade geradora, base anual](https://dados.ons.org.br/dataset/ind_disponibilidade_fgeracao_uge_anual).
- [ONS — Curva de Carga Horária](https://dados.ons.org.br/dataset/curva-carga), série de 2023.
- [EPE — Portal de Acompanhamento e Informações dos Sistemas Isolados (PASI)](https://pasi.epe.gov.br/).
- [EPE — Planejamento do Atendimento aos Sistemas Isolados, ciclo 2025](https://www.epe.gov.br/sites-pt/publicacoes-dados-abertos/publicacoes/PublicacoesArquivos/publicacao-942/Caderno_Planejamento%20SISOL_2025_FINAL.pdf).
- ANEEL — [Despacho nº 2.575/2019](https://www2.aneel.gov.br/cedoc/dsp20192575.pdf) e [Despacho nº 729/2020](https://www2.aneel.gov.br/cedoc/dsp2020729ti.pdf).
- Pereira, Isaza e Almeida — [Hybrid Power Plants in Isolated Systems in the Amazon: The Case of the City of Tefé (IAEE 2025)](https://mediatum.ub.tum.de/doc/1788886/hd507jo3iofzts56r774ykqah.Presentation_IAEE2025_vf.pdf), referência para a abordagem de reconstrução da carga horária.

Os registros de fontes, datas de extração, hashes SHA-256 e históricos de tratamento encontram-se nas pastas de dados e na documentação do projeto.

## Hipóteses e limitações

- Avaliação de adequação da geração (NH1), sem modelagem da rede de transmissão ou distribuição.
- Unidades representadas por dois estados, com falhas independentes e parâmetros estacionários.
- Manutenção programada e falhas de causa comum não incorporadas à aplicação final.
- O parque heterogêneo de Tefé é uma hipótese de composição fundamentada em documentação oficial e referências operacionais análogas, não uma identificação empírica de suas taxas de falha.
- A curva horária é sintética, não uma medição local. As projeções posteriores a 2030 são extrapolações próprias.
- O estudo não inclui otimização econômica, restrições de combustível ou projetos futuros de hibridização e interligação.

Os resultados devem ser interpretados como conclusões condicionadas às premissas do modelo, e não como previsões operacionais oficiais ou recomendações de investimento.

## Estado do projeto

A etapa computacional está concluída e os resultados principais foram reproduzidos. A documentação acadêmica, a revisão metodológica e a redação do artigo científico constituem a fase seguinte da pesquisa.
