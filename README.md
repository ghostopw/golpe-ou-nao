# 🛡️ Golpe ou Não?

**Cole a mensagem suspeita. Veja onde está o golpe. Saiba o que fazer.**

**Demo:** https://golpe-ou-nao-7.streamlit.app · **Vídeo:** https://youtu.be/pOJApXVh724 · Hack Brasil 2026 · Trilha Cibersegurança

![testes](https://github.com/ghostopw/golpe-ou-nao/actions/workflows/testes.yml/badge.svg)

## O problema

Golpe por mensagem virou rotina no Brasil. Segundo o DataSenado, **24% dos brasileiros com mais de 16 anos
já foram vítimas de algum golpe digital** ([Agência Senado, 2025](https://www12.senado.leg.br/noticias/infomaterias/2025/04/golpes-virtuais-aumentam-e-nao-fazem-distincao-de-idade)).
O Anuário Brasileiro de Segurança Pública registrou **346.753 casos de estelionato por meio eletrônico em 2025,
alta de 20,6%** ([Diario de Pernambuco, 2026](https://www.diariodepernambuco.com.br/vida-urbana/2026/07/11719497-pernambuco-tem-alta-de-4-384-em-estelionato-virtual-aponta-anuario-de-seguranca.html)).

A decisão de clicar, pagar ou passar um código acontece em segundos, sozinha, no celular. Quem recebe a
mensagem não tem para quem perguntar "isso é golpe?" naquela hora.

## A solução

Um site que qualquer pessoa usa sem cadastro e sem instalar nada. Três partes:

| Aba | O que faz |
|---|---|
| **Analisar** | Cole o texto ou envie um print. Sai um veredito (golpe / suspeito / sem sinais fortes), a mensagem com **os trechos suspeitos marcados**, o porquê de cada sinal, o que fazer e a análise de cada link. Dá para **ouvir o resultado** e **avisar a família no WhatsApp** com um toque. |
| **Treinar** | Um jogo rápido: 8 mensagens fictícias, você diz se é golpe ou não e vê onde estavam os sinais. Prevenção antes de o golpe chegar. |
| **Já caí no golpe** | Passo a passo por situação (fiz um Pix, passei um código, instalei um aplicativo, clonaram meu WhatsApp, enviei documento), em ordem de urgência, incluindo como acionar o MED do Pix. |

## Design e acessibilidade

A identidade visual parte do que o produto faz: **grifar**. O mesmo marca-texto do título aparece nos trechos
suspeitos da mensagem, e vermelho, âmbar e verde ficam reservados para o veredito.

- Texto em [Atkinson Hyperlegible](https://www.brailleinstitute.org/freefont/), fonte criada para leitores com baixa visão, em corpo grande.
- Resultado que pode ser **ouvido**, usando a voz do próprio navegador.
- Mensagem exibida como balão de conversa, do jeito que a pessoa a recebeu.
- Feito para o celular: botões grandes, uma coluna, sem cadastro e sem instalar nada.

## Como funciona

```
                     ┌─► regras locais (detector.py) ─────────────┐
mensagem ou print ───┤     16 tipos de sinal · links · disfarces  ├─► combinação ─► veredito +
                     └─► máscara de dados ─► IA Gemini (ia.py) ───┘                 trechos marcados
                         (privacidade.py)    texto e imagem
```

1. **Regras locais** ([detector.py](detector.py)), sem IA e sem rede:
   - 16 tipos de sinal de golpes brasileiros (falso parente, falsa central, taxa falsa, tarefa paga, investimento milagroso, pedido de código…), cada um com a posição exata no texto;
   - análise de links: encurtadores, terminações descartáveis, IP no lugar de site, truque do `@`, punycode e **imitação de marca** por nome (`correios-taxa.site`) ou por letras trocadas (`nubanck.com`, `bradesc0.com`), usando distância de edição;
   - **anti-evasão**: caracteres invisíveis e letras de outro alfabeto (um "а" cirílico no lugar do "a") são normalizados antes das regras e viram, eles mesmos, um sinal.
2. **IA** ([ia.py](ia.py)): o Gemini lê texto e prints, identifica o tipo de golpe e responde em JSON com esquema validado (Pydantic). Há uma lista de modelos reserva.
3. **Combinação**: 60% IA + 40% regras. Se qualquer lado vê sinal forte, o alerta prevalece. **Se a IA cair ou a cota acabar, o app continua funcionando só com as regras.**

## Resultados medidos

Base própria com **78 mensagens fictícias rotuladas** ([dados/mensagens.json](dados/mensagens.json)): 46 golpes de
24 tipos e 32 mensagens legítimas, incluindo casos difíceis (código de verificação verdadeiro, amigo
pedindo Pix, aviso real do banco).

| Métrica | Só regras locais | Regras + IA |
|---|---|---|
| Golpes que geraram alerta (recall) | 43 de 46 (93%) | **46 de 46 (100%)** |
| Alertas que eram mesmo golpe (precisão) | 43 de 45 (96%) | 46 de 49 (94%) |
| Golpes classificados como "golpe" (risco ≥ 60) | 24 de 46 | **46 de 46** |
| Mensagens legítimas classificadas como "golpe" | **0 de 32** | **0 de 32** |
| Mensagens legítimas com alerta de "suspeito" | 2 de 32 | 3 de 32 |

Reproduza com `python avaliar.py` (só regras) e `python avaliar.py --ia` (sistema completo, com a chave
configurada). A coluna com IA é de uma execução em 30/11/2026 com o `gemini-3.5-flash-lite`.

**Leitura honesta desses números:**
- A base foi escrita pelo próprio time e usada para ajustar as regras e a instrução da IA. Ela mede
  regressão; não é um benchmark independente, e em mensagens reais o resultado tende a ser pior.
- Os 3 golpes que escapam das regras (falso chefe pedindo cartão-presente, pedido de foto de documento,
  falso comprador) não têm palavra-chave típica. Com a IA, os 3 foram classificados como "golpe": é para
  isso que a segunda camada existe.
- Os alertas indevidos com IA são três mensagens de família e amigos ("meu celular quebrou", "troquei de
  número", "me empresta 100 até sexta"). Saem como "suspeito: confirme antes de agir", com risco entre 30 e
  36, no limite da faixa. São frases que um golpe do falso parente também usaria.
- A resposta da IA varia um pouco entre execuções: a coluna "Regras + IA" é uma medição, não uma garantia.
- Um teste automático ([tests/test_seguranca.py](tests/test_seguranca.py)) impede que mudanças nas regras
  piorem a coluna "Só regras locais".

## Teste com usuários

Em 30/11/2026, 37 pessoas entre 20 e 50 anos, amigos e familiares do autor, testaram a demo pelo link público.
O retorno foi colhido em conversa, sem formulário. Os pontos abaixo são um **resumo feito pelo time**, não
citações literais:

- **Uso sem ajuda:** as pessoas conseguiram colar a mensagem e chegar ao resultado sem orientação, inclusive as de mais de 40 anos.
- **O que mais agradou:** o app explicar *por que* a mensagem é suspeita, em vez de só dar o veredito.
- **Onde viram utilidade:** mensagens recebidas pelo WhatsApp, e para quem não sabe reconhecer um golpe sozinho.
- **Rapidez e clareza:** a análise foi percebida como rápida e o resultado como fácil de entender, sem exigir conhecimento técnico.

**Limites deste teste:** é uma amostra de conveniência (conhecidos tendem a ser gentis), não houve registro
estruturado de críticas nem de erros de classificação, e ninguém acima de 50 anos participou, justamente a
faixa mais visada por golpes. O próximo passo é repetir o teste com formulário anônimo e com pessoas idosas.

## Segurança e privacidade do próprio app

| Risco | Proteção |
|---|---|
| Prompt injection na mensagem analisada | A mensagem vai delimitada como dado, a instrução do sistema manda ignorar ordens, e as regras locais detectam a tentativa sem depender da IA. O veredito nunca depende só do modelo. |
| Vazamento de dados pessoais para a IA | CPF, CNPJ, cartão, telefone e e-mail são mascarados **antes** do envio ([privacidade.py](privacidade.py)). As regras rodam sobre o original, que não sai do servidor. |
| Clique acidental em link malicioso | Links são exibidos desarmados (`hxxp`, `[.]`) e nunca como link clicável. |
| XSS com texto do usuário ou da IA | Tudo passa por `html.escape` antes de virar HTML ([destaque.py](destaque.py)); o texto lido em voz alta e o do link de compartilhar passam por uma lista de caracteres permitidos. |
| Abuso da cota da API | Cache de respostas, limite de análises por sessão e limite de tamanho de imagem. |
| Dados reais na demo | Todos os exemplos e a base de avaliação são fictícios. Nada é armazenado. |

Limite conhecido: prints são enviados inteiros à IA (não dá para mascarar texto dentro da imagem), e a
camada gratuita do Gemini pode usar o conteúdo para melhorar os produtos do Google. O app avisa disso na tela.

## Como executar

```bash
git clone https://github.com/ghostopw/golpe-ou-nao && cd golpe-ou-nao
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Sem chave, o app já funciona com as regras locais. Para ligar a IA, crie `.streamlit/secrets.toml` com
`GEMINI_API_KEY = "sua-chave"` (gratuita no Google AI Studio). Opcional: `APP_URL = "https://..."` para o
link aparecer nas mensagens de compartilhar.

Testes e avaliação: `pip install pytest && pytest && python avaliar.py`

## Estrutura

| Arquivo | Papel |
|---|---|
| [app.py](app.py) | Interface (Streamlit): as três abas |
| [detector.py](detector.py) | Regras locais, análise de links, anti-evasão, combinação dos riscos |
| [ia.py](ia.py) | Chamada ao Gemini com saída estruturada e modelos reserva |
| [privacidade.py](privacidade.py) | Máscara de dados pessoais antes da IA |
| [destaque.py](destaque.py) | HTML seguro com os trechos marcados |
| [visual.py](visual.py) | Identidade visual: folha de estilos e blocos da interface |
| [socorro.py](socorro.py) | Conteúdo da aba "Já caí no golpe" |
| [avaliar.py](avaliar.py) + [dados/](dados/) | Base rotulada e medição |
| [tests/](tests/) | 34 testes automáticos, rodados no GitHub Actions a cada push |

## Limitações e próximos passos

- É uma ajuda, não uma garantia: o app nunca diz que algo é 100% seguro e sempre recomenda confirmar por outro canal.
- Não consulta reputação de domínios nem idade de registro: a análise de links é feita só pelo formato do endereço.
- Próximos passos: bot de WhatsApp (encaminhar a mensagem em vez de copiar e colar), checagem de domínios recém-registrados, base colaborativa de golpes novos e avaliação com mensagens reais anonimizadas.

## Sobre o desenvolvimento

Projeto criado durante o Hack Brasil 2026, com apoio de ferramentas de IA para programar (permitidas pelo
regulamento, item 6.4). A orientação sobre o MED do Pix segue o
[Guia do MED do Banco Central](https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Guia_MED.pdf).

## Créditos do vídeo

Narração com voz sintética. Música: "Inspired", Kevin MacLeod (incompetech.com), licença [Creative Commons Atribuição 4.0](http://creativecommons.org/licenses/by/4.0/).

## Licença

MIT
