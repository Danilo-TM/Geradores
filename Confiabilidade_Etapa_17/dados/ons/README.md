# Dados ONS — etapa 14 (pendente de coleta)

Bases oficiais escolhidas:
- Capacidade Instalada de Geração: https://dados.ons.org.br/dataset/capacidade-geracao
- Indicadores anuais por unidade geradora: https://dados.ons.org.br/dataset/ind_disponibilidade_fgeracao_uge_anual

Guardar arquivos originais em `brutos/` e dicionários em `dicionarios/` sem alterações. Registrar a URL direta de cada recurso, data **real** de extração, período de referência, atualização publicada (se informada), caminho e SHA-256 em `fontes.csv`. Não usar a data de criação desta versão como data de download. Arquivos sem dados ainda não foram extraídos.

Após a coleta, conferir os identificadores compartilhados (CEG e código da unidade, quando disponíveis), definições, escalas, exposição temporal, duplicatas, tecnologias e qualidade dos registros. Não combinar indisponibilidade programada e forçada indiscriminadamente. Para Tefé, valores de usinas externas serão referências por analogia, não medições locais.

Na etapa 15, selecionar no máximo 10 modelos, cada um de 10 a 50 MW, com tecnologia e condições de aplicação justificadas. O limite é para o catálogo de candidatos à expansão, não para as unidades do parque existente. Repetições são permitidas como hipótese de disponibilidade de equipamentos. Copiar `processados/catalogo_ons.MODELO.csv` para `catalogo_ons.csv` e preencher somente após validação. O carregador rejeita campos vazios, códigos duplicados, potências fora da faixa e tempos inválidos. Não há parâmetros inventados no modelo vazio.

Para registrar um arquivo realmente baixado, executar da raiz:

```powershell
python -m scripts.registrar_fonte_ons --base capacidade --arquivo dados/ons/brutos/NOME.csv --url "URL_DIRETA" --data-extracao AAAA-MM-DD --periodo "REFERENCIA" --atualizacao "NAO INFORMADA"
```

Usar `--base indicadores` para a segunda base. Também é possível registrar dicionários localizados em `dados/ons/dicionarios/`. A data é fornecida pelo pesquisador, não inferida do relógio. O script calcula o SHA-256 sem modificar o original.
