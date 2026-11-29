# Registro matemático — Projeto Confiabilidade

**Objetivo:** documentar as principais transformações matemáticas e estatísticas implementadas no projeto, para estudo posterior e preparação da defesa.  
**Escopo:** registro inicial das implementações discutidas até a análise do parque gerador de 32 unidades do IEEE RTS-96. As entradas seguintes devem ser acrescentadas quando novos métodos forem implementados.  
**Regra metodológica:** distinguir resultados exatos sob as hipóteses do modelo de estimativas produzidas por Monte Carlo. Nenhuma saída de uma semente isolada constitui constante matemática de regressão.

## Roteiro de leitura

Cada técnica é registrada com (1) problema resolvido, (2) hipótese, (3) equação, (4) aplicação no código, (5) limitações e (6) teste/validação.

---

## M01 — Estados binários, FOR e independência

**Problema.** Traduzir a disponibilidade individual dos geradores em uma distribuição probabilística da potência total disponível.

**Hipóteses.** Cada unidade tem dois estados (ligada/disponível ou indisponível); as indisponibilidades são independentes; sua potência disponível é a nominal quando operacional e zero quando indisponível.

Para a unidade i, defina `X_i ∈ {0,1}`: `X_i=1` quando disponível. Se `q_i=FOR_i`, então:

\[
P(X_i=1)=1-q_i,\qquad P(X_i=0)=q_i,\qquad G=\sum_i P_i X_i.
\]

A probabilidade de uma combinação particular de estados é o produto das probabilidades individuais:

\[
P(X_1=x_1,\ldots,X_n=x_n)
=\prod_i(1-q_i)^{x_i}q_i^{1-x_i}.
\]

**Exemplo-base:** G1=40 MW, FOR=0,10; G2=40 MW, FOR=0,10; G3=20 MW, FOR=0,20. Potência instalada 100 MW, potência média disponível `40(0,9)+40(0,9)+20(0,8)=88 MW`. A probabilidade de todas as unidades estarem indisponíveis é `0,10×0,10×0,20=0,002`.

**No código:** `modelos/geradores.py` e `simulacao/estados.py`.

**Limitação:** não representa falhas de causa comum, manutenção programada nem indisponibilidade parcial.

**Validação:** distribuição exata das potências `0,20,40,60,80,100 MW` com probabilidades `0,002; 0,008; 0,036; 0,144; 0,162; 0,648`.

---

## M02 — Esperança matemática do déficit: LOLP, LOLE, EDNS, EENS

**Problema.** Transformar estados de geração e perfil cronológico de demanda em indicadores esperados de risco.

Defina o déficit instantâneo como:

\[
\Delta_{h,j}=\max(0,D_h-G_j).
\]

Com `p_j` a probabilidade do estado de geração `G_j` e duração `Δt` em horas:

\[
LOLP=\frac{1}{H}\sum_{h=1}^{H}\sum_j p_j\mathbf 1(G_j<D_h),
\]
\[
LOLE=\Delta t\sum_{h=1}^{H}\sum_j p_j\mathbf 1(G_j<D_h),
\]
\[
EDNS=\frac{1}{H}\sum_{h=1}^{H}\sum_jp_j\max(0,D_h-G_j),
\]
\[
EENS=\Delta t\sum_{h=1}^{H}\sum_jp_j\max(0,D_h-G_j).
\]

Se `Δt=1 h`, `LOLE=H×LOLP`, `EENS=H×EDNS`, com `H=8760` para um ano de 365 dias. A energia demandada é `Σ_h D_h Δt`, e a EENS normalizada é `EENS/energia demandada`.

**No código:** `simulacao/indices.py`; versão para muitos geradores em `simulacao/copt.py`.

**Validação do caso-base (8760 h):** `LOLP=0,14425`; `LOLE=1263,63 h/ano`; `EENS=19197,54 MWh/ano`.

**Limitação:** valores exatos são exatos **dentro das hipóteses** de estados independentes, FOR estacionário e curva de demanda fornecida, não previsões operacionais sem incerteza.

---

## M03 — Amostragem de Monte Carlo não sequencial

**Problema.** Aproximar índices esperados sem avaliar cada combinação de estados em cada observação.

**Mecanismo.** Sortear horas da curva de demanda e estados independentes de disponibilidade segundo `FOR`; computar `1(G<D)` e `max(D-G,0)` em cada amostra e estimar suas médias.

\[
\widehat{LOLP}=\frac{1}{N}\sum_{k=1}^{N}I_k,\qquad
\widehat{EDNS}=\frac{1}{N}\sum_{k=1}^{N}\Delta_k.
\]

Em seguida, multiplicar pelas horas do período para estimar LOLE e EENS.

**No código:** `simulacao/monte_carlo.py`.

**Limitação:** amostras não possuem ordem temporal; não permitem inferir diretamente frequência e duração cronológica dos episódios.

**Validação:** comparação com os valores exatos de M02; intervalo de confiança é estimado, não garantia absoluta, especialmente quando o tamanho amostral é escolhido por parada adaptativa.

---

## M04 — Relação entre FOR, MTTF, MTTR e taxas de transição

**Problema.** Passar de uma probabilidade agregada de indisponibilidade a um modelo de falha/reparo ao longo do tempo.

**Hipóteses:** dois estados, tempos de funcionamento e de reparo exponenciais, taxas constantes e regime estacionário.

\[
\lambda=\frac1{MTTF},\qquad\mu=\frac1{MTTR},
\]
\[
FOR=q=\frac{\lambda}{\lambda+\mu}=\frac{MTTR}{MTTF+MTTR}.
\]

**Exemplo RTS-96 U20:** `MTTF=450 h`, `MTTR=50 h`, logo `FOR=50/(450+50)=0,10`. Para a calibração do caso-base, os MTTF e MTTR escolhidos preservam FOR=10%, 10% e 20%; não são dados operacionais medidos daquelas três unidades.

**No código:** `modelos/geradores_sequenciais.py` e `modelos/parametros_rts96.py`.

**Limitação:** a igualdade acima depende do modelo estacionário de dois estados; a taxa forçada não descreve manutenção planejada, limitação de combustível ou falhas correlacionadas.

---

## M05 — Simulação cronológica por eventos discretos em tempo contínuo

**Problema.** Preservar a persistência das falhas e contar corretamente déficits com início e término dentro da hora.

**Mecanismo.** Para cada unidade, sortear o próximo intervalo até falha (se disponível) ou até reparo (se indisponível):

\[
TTF_i\sim\operatorname{Exp}(\lambda_i),\qquad
TTR_i\sim\operatorname{Exp}(\mu_i).
\]

A simulação avança para o mais próximo de: (a) próximo evento de alguma unidade, (b) fronteira da próxima hora da demanda ou (c) fim do período. Em cada trecho de duração `δt`, acumular:

\[
\delta LOLE=\mathbf 1(D>G)\,\delta t,\qquad
\delta EENS=\max(0,D-G)\,\delta t.
\]

**No código:** `simulacao/monte_carlo_sequencial.py` (`_simular_trajetoria`, `simular_indices_sequenciais`).

**Validação:** teste de falha após 0,5 h em período de 2 h com carga 5 MW e gerador 10 MW, sem reparo: `LOLE=1,5 h`, `EENS=7,5 MWh`.

**Cuidados:** sortear estados iniciais estacionários (ou usar aquecimento); manter os eventos de reparo quando a unidade está indisponível; não tratar horas correlacionadas como amostras independentes.

---

## M06 — Frequência e duração dos eventos (LOLF e LOLD)

**Problema.** Distinguir sistemas com LOLE semelhante mas diferentes quantidades e comprimentos de episódios de insuficiência.

A frequência esperada de **inícios de episódios** é `LOLF = média do número de inícios por trajetória`. A razão utilizada para a duração média agregada é:

\[
LOLD\approx\frac{LOLE}{LOLF}.
\]

**No código:** `simulacao/monte_carlo_sequencial.py`.

**Cuidado conceitual:** a razão não é necessariamente a média das durações de episódios completos observados: episódios presentes no início do horizonte e que continuam após seu término causam efeitos de fronteira. A documentação e a interpretação devem explicitar essa convenção.

---

## M07 — Intervalos de confiança por trajetórias independentes

**Problema.** Medir a incerteza dos índices sequenciais sem assumir independência entre horas consecutivas.

Se `Y_r` é o indicador anual da trajetória independente `r`, o estimador é `Ȳ=(ΣY_r)/N`; o intervalo normal aproximado de 95% é:

\[
\bar Y\pm 1{,}96\frac{s_Y}{\sqrt N}.
\]

**No código:** `_intervalo_media` em `simulacao/monte_carlo_sequencial.py`.

**Consequência:** mantendo variância semelhante, multiplicar o número de trajetórias por 4 reduz aproximadamente pela metade a semilargura do intervalo. Aumentar N melhora a precisão esperada, mas não garante que uma estimativa particular fique mais perto da referência.

**Limitação:** eventos raros e distribuições assimétricas podem reduzir a qualidade da aproximação normal.

---

## M08 — Comparação pareada e números aleatórios comuns

**Problema.** Comparar cenários parecidos evitando confundir alterações físicas pequenas com ruído de Monte Carlo.

**Técnica:** gerar duas trajetórias com a mesma semente de subfluxo, mantendo os mesmos eventos aleatórios no trecho compartilhado; medir a diferença por par `Z_r=Y_{B,r}-Y_{A,r}`. Estimar `E[Z]` e um IC diretamente a partir da amostra das diferenças.

\[
\widehat{\Delta}=\frac1N\sum_r Z_r,\qquad
IC_{95\%}\approx\widehat{\Delta}\pm1{,}96\frac{s_Z}{\sqrt N}.
\]

**Exemplo:** completar a curva RTS-96 de 8736 h (364 dias) para 8760 h (365 dias) por repetição das primeiras 24 h. A diferença analítica reportada foi `+0,217 h` de LOLE e `+3,284 MWh` de EENS; a alteração pequena não justifica, por si só, variações de cerca de 10% nas estimativas de duas execuções não pareadas.

**No código:** `scripts/comparar_periodos_rts96.py`.

---

## M09 — Convolução da distribuição de geração: COPT

**Problema.** Calcular exatamente a distribuição da capacidade disponível de muitos geradores sem enumerar `2^N` combinações completas.

**Técnica:** programação dinâmica. A distribuição começa com `p_0(0)=1`. Ao adicionar uma unidade de potência `P_i` e FOR `q_i`, a probabilidade de capacidade `c` após a unidade é:

\[
p_i(c)=q_i p_{i-1}(c)+(1-q_i)p_{i-1}(c-P_i),
\]

onde termos para capacidades impossíveis valem zero.

**Intuição:** cada estado anterior se divide em dois ramos: unidade falha (mesma capacidade) ou disponível (capacidade acrescida de `P_i`). Capacidades iguais são agregadas imediatamente.

**No código:** `simulacao/copt.py`, função `construir_copt`.

**Exemplo:** 32 geradores gerariam `2^{32}=4.294.967.296` combinações binárias, mas a execução relatou **3180 capacidades disponíveis distintas**, permitindo calcular índices exatos com custo muito menor.

**Limitação:** implementação inicial usa potências inteiras em MW e independência dos estados; a COPT não fornece a cronologia dos episódios. Não representa restrições de rede nem manutenção não modelada.

---

## M10 — Cálculo rápido de déficit usando somas acumuladas

**Problema.** Calcular o déficit esperado para muitas horas sem multiplicar explicitamente cada hora por milhares de capacidades.

Ordenando capacidades `c_j` e probabilidades `p_j`, para uma demanda `D` defina `k` como o primeiro índice com `c_k ≥ D`. Somente `j < k` contribuem para déficit.

\[
P(G<D)=\sum_{j<k}p_j,
\]
\[
E[(D-G)^+]=D\sum_{j<k}p_j-\sum_{j<k}c_jp_j.
\]

Os dois somatórios são calculados antecipadamente como vetores cumulativos; `numpy.searchsorted` encontra `k` para cada hora.

**No código:** `simulacao/copt.py`, função `calcular_indices_exatos_copt`.

**Benefício:** o custo por observação de demanda passa a depender de uma busca em vetor ordenado, não da recomputação de todas as capacidades.

**Validação:** a COPT deve reproduzir os valores exatos do sistema de três geradores; no parque RTS-96 de uma área, a execução relatou `LOLE=9,406 h/ano` e `EENS=1177,428 MWh/ano` para a curva anual de 8760 h construída.

---

## M11 — Crescimento composto da demanda (a implementar/validar)

**Problema.** Projetar o aumento de carga e identificar o primeiro ano em que os limites de confiabilidade são ultrapassados.

\[
D_{y,h}=D_{y-1,h}(1+g_y),
\]

onde `g_y` é a taxa de crescimento do ano. Para uma taxa constante `g`, segue `D_{y,h}=D_{0,h}(1+g)^y`.

**Planejado em:** `analise/horizonte.py`.

**Cuidado:** aumentar toda a curva proporcionalmente é uma hipótese de forma de carga constante, que precisará ser distinguida de projeções horárias reais do EPE/PASI.

---

## M12 — Duas funções de avaliação da expansão (a aprofundar)

**Classificação A: menor capacidade adicional.** Minimizar `Σ_i n_i P_i`, sujeito a `LOLE ≤ limite` e `EENS_normalizada ≤ limite`, número de unidades limitado a quatro, com características dos candidatos previamente definidas.

**Classificação B: maior horizonte de adequação.** Entre alternativas admissíveis, identificar o último ano consecutivo em que os critérios são atendidos, isto é, o primeiro ano de inadequação e a permanência antes dele. Em empate, critérios complementares poderão ser explicitados (capacidade adicional, risco, custo se houver dados).

**Importante:** 'maior horizonte de adequação' não significa 'estabilidade dinâmica'. Não confundir minimização de MW com minimização de custo.

---

## Próximos registros

| Código | Técnica a documentar | Situação |
|---|---|---|
| M13 | Seleção e validação de taxas anuais reais de demanda | Pendente |
| M14 | Comparação de alternativas de expansão sob horizonte plurianual | Pendente |
| M15 | Otimização por catálogo de geradores e restrição de quatro novas unidades | Pendente |
| M16 | Estimativa de incerteza dos resultados finais de LOLF/LOLD | Pendente |

## Orientação para estudo

Para cada registro, tente responder sem consultar o código: **(a)** qual é a variável aleatória?, **(b)** quais as hipóteses de independência e estacionariedade?, **(c)** o que torna o resultado exato ou estimado?, **(d)** quais são as unidades físicas?, **(e)** que teste confirma a implementação?, **(f)** o que seria necessário mudar para tornar a hipótese mais realista?

**Nota sobre manutenção do registro:** este arquivo é um documento de estudo gerado na conversa; ele não altera automaticamente os arquivos da pasta local no VS Code. Adicione-o manualmente ao projeto, por exemplo em `docs/REGISTRO_MATEMATICO.md`, e atualize-o conforme os próximos experimentos.

---

## M13 — Malha decimal exata de capacidade (preparação Tefé)

Para capacidades publicadas com até três casas decimais em MW, escolha a menor escala s em {1,10,100,1000} para a qual todos os produtos s P_i são inteiros. A convolução opera em passos k=s P. A capacidade física volta a MW por k/s. Nenhum arredondamento de potência é feito; valores fora da precisão são rejeitados. A carga não é arredondada: o déficit é estritamente G<D. No cálculo acelerado, as horas com o mesmo limiar inteiro são agrupadas e a soma das cargas originais é usada para EENS. A potência ponderada acumulada é em MW, não em passos. A comparação com COPT e enumeração verifica LOLE e EENS em cargas iguais e próximas à capacidade.

## M14 — Busca com catálogo externo e restrições de comparabilidade

Com m modelos e até quatro unidades, permitindo repetição, existem sum_{k=1}^4 C(m+k−1,k) combinações. Para m=10, são 10+55+220+715=1000. B maximiza o número de anos consecutivos adequados na janela original e minimiza potência em empate, entre opções que admitem A. A tem floor(N_B/2) unidades, é adequada na entrada, tem maior potência média por unidade e minimiza |P_A−P_B|. Uma tolerância opcional limita 100|P_A−P_B|/P_B; se não existir par, o programa informa inviabilidade. O catálogo RTS-96 mantém a compatibilidade histórica. A seleção do limite percentual para Tefé está pendente. B pode não ser a melhor expansão irrestrita se a restrição de pareamento excluir alternativas.

## M15 — Estimação de tempos por exposição (preparação, não aplicada aos dados ONS)

Se H_up e H_down forem exposições coerentes em horas a estados de funcionamento e reparo, e n for o número de transições observadas correspondente, sob o modelo exponencial de dois estados e contagens apropriadas, lambda=n/H_up e mu=n/H_down, portanto MTTF=H_up/n e MTTR=H_down/n. FOR=MTTR/(MTTF+MTTR). Na amostra real, contagens de falhas e reparos podem diferir por censura nas fronteiras; conferir os denominadores e eventos. O auxiliar atual exige contagem positiva comum e não interpreta automaticamente TDFF, DMDFF ou TEIF. Ausência de eventos não equivale a taxa de falha zero comprovada. Nenhuma estimativa ONS foi efetuada nesta versão.

## Etapa 17 — aplicação Tefé (M16–M19)

**M16 — Agregação de exposição:** para T3, somar Td=119210,483208 h, Tf=2857,50936 h e N=35, antes de dividir; MTTF=3406,01380594 h e MTTR=81,64312457 h. T1 e T2 são referências individuais. Mesma potência local de 1,059 MW; grupos 8, 8, 7. Hipótese, não medição. COPT base tem 24 estados de capacidade, esperança 23,99938765 MW e variância 0,37228401 MW².

**M17 — Imputação e calibração:** x_hat(h)=(x(h−168)+x(h+168))/2 apenas 15/08/2023, 08–14 h. D(h)=a*x(h)+b, a=(pico−energia/8760)/(max(x)−media(x)), b=energia/8760−a*media(x). Valida não negatividade, pico e soma. A transformação é recalculada para cada ano, não se escala a curva por um único fator.

**M18 — Projeção dupla:** g_p=(P2030/P2026)^(1/4)−1 e g_E=(E2030/E2026)^(1/4)−1. Para y>2030, P_y=P2030*(1+g_p)^(y−2030), E_y=E2030*(1+g_E)^(y−2030). Série oficial até 2030, extrapolação depois, 8760 h por ano.

**M19 — Expansão única e comparabilidade:** tolerância abs(P_A−P_B)/P_B<=0,10; janela fixa da entrada a +10 anos; projeções independentes usadas na busca. A/B ficam congeladas no acompanhamento. Separar comparação de referências ONS (capacidade e FOR diferentes, empate A auditado) do controle hipotético (potência total 9,6 MW e FOR 0,01020857 iguais). No controle, Var adicional=Σ P_i²*q*(1−q), metade ao dividir 9,6 MW igualmente em duas unidades independentes. EENS envolve função convexa da capacidade; LOLE é limiar, não garantia de monotonicidade em geral. Consultar docs/ETAPA17_TEFE.md para resultados e restrições.
