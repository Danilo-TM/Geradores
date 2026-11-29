# Validação da versão de preparação para a etapa 14

Ambiente de verificação: Linux, Python 3.13.5. As versões diretas das bibliotecas constam em `requirements-verificacao.txt`.

- Antes das alterações: 99 testes aprovados.
- Depois das alterações: 113 testes aprovados (14 casos adicionais).
- Compilação dos arquivos Python: concluída.
- Importação de `main_teorico` sem execução da análise: verificada.
- `python main.py`: execução confirmada, sem simular Tefé.

## Comparação de referência RTS-96

714 combinações, 712 adequadas no ano 3. Seleção nos anos 3–13, acompanhamento até 23 ou primeira inadequação de B. A=2×U350, 700 MW; B=U100+U155+2×U197, 649 MW. Primeira inadequação: A ano 13, B ano 14. No ano 13, LOLE A=27,735 h, B=23,080 h. Os CSV e gráficos da comparação foram regenerados.

## Comparação controlada

649 MW em cada alternativa, FOR=5% por unidade. A com duas unidades e B com quatro. Ano 14: LOLE A=39,430 h, B=34,644 h; EENS A=6.367,897 MWh, B=5.294,715 MWh. Primeira inadequação de A no ano 13 e de B no ano 14. CSV regenerado.

## Limites da verificação

Os 99 testes históricos incluem testes do simulador sequencial; não foi repetida a execução longa de 1000 trajetórias do parque completo nesta revisão. O estudo teórico foi preservado, mas não reexecutado integralmente. Não foi testado especificamente no Windows/Python 3.15. As entradas novas de teste são sintéticas, não dados do ONS. A preparação não inclui download das bases, tratamento de indicadores reais, identificação das unidades de Tefé nem simulação dessa localidade.
