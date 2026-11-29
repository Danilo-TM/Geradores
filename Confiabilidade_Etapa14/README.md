# Projeto Confiabilidade — preparação para a etapa 14

Estudo de adequação da geração (NH1): modelo teórico, IEEE RTS-96 e futura aplicação em Tefé (AM). Os experimentos anteriores foram preservados. Falhas independentes, unidades de dois estados, sem transmissão e sem manutenção programada. LOLE ≤ 24 h/ano e EENS normalizada ≤ 5% são critérios provisórios acadêmicos, não requisitos regulatórios.

## Instalação e execução (PowerShell na raiz)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -q
python main.py
```

Se já houver ambiente virtual ativo, reutilize-o. `requirements-verificacao.txt` registra as versões diretas verificadas no ambiente de revisão, não um lock completo para Windows.

## Experimentos preservados

- `python main_teorico.py` — modelo original de três unidades (pode abrir gráficos).
- `python -m scripts.validar_sequencial` — validação sequencial inicial.
- `python -m scripts.validar_cenario_rts96` e `python -m scripts.comparar_periodos_rts96` — cenário reduzido e comparação pareada.
- `python -m scripts.validar_parque_rts96` — parque de 32 unidades, 1000 trajetórias.
- `python -m scripts.projetar_adequacao` — projeção sem expansão.
- `python -m scripts.comparar_expansoes_rts96` — seleção 3–13, acompanhamento até primeira inadequação de B ou ano 23; A=700 MW, B=649 MW no cenário de referência.
- `python -m scripts.comparar_distribuicao_potencia` — experimento hipotético controlado de 649 MW e FOR de 5%, estendido até ano 14.

## Mudanças desta versão

- COPT opera com escala decimal exata até 1 kW; potências mais precisas são rejeitadas, não arredondadas. Busca densa limitada a dois milhões de passos para proteger memória. A COPT pública continua retornando MW.
- `selecionar_expansoes(..., catalogo=..., max_diferenca_potencia_pct=...)` recebe um dicionário código -> gerador modelo. O padrão preserva RTS-96. `criar_parque_expandido(..., catalogo=...)` deve receber o mesmo catálogo. B só é selecionada se existir A adequada com metade inteira das unidades, maior potência média por unidade e dentro da tolerância opcional. O horizonte conta anos consecutivos adequados. Para crescimento negativo, a adequação pode retornar depois da primeira violação; isso não estende o horizonte consecutivo.
- Catálogo ONS tratado: até 10 modelos, potência individual 10–50 MW, parâmetros e proveniência obrigatórios. Até quatro unidades adicionais: no máximo 1000 combinações. Ainda não há catálogo preenchido. `modelos/parametros_ons.py` não interpreta automaticamente os indicadores brutos.
- `main.py` é um ponto de entrada informativo para a coleta, não simula Tefé. A antiga análise fica em `main_teorico.py`, protegida contra execução por importação.
- A fase final não utiliza LOLF/LOLD, mas os módulos sequenciais permanecem para fins históricos e de validação.

## Etapa 14

Consultar `dados/ons/README.md` para baixar, separar e registrar os recursos oficiais, e `dados/tefe/README.md` para dados locais. Não há datas de extração nem parâmetros fictícios. A faixa de 10–50 MW dos candidatos precisa ser discutida quanto à escala de Tefé; não restringe a potência das unidades existentes. A tolerância de diferença de potência A/B será escolhida explicitamente após conhecer o catálogo.

## Registro matemático

`docs/REGISTRO_MATEMATICO.md` preserva e amplia o histórico de técnicas e hipóteses. Resultados antigos foram mantidos, e as comparações principais foram regeneradas com os horizontes corrigidos.
