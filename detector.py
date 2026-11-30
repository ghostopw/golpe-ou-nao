"""Regras locais (sem IA) que encontram sinais de golpe em mensagens.

Tudo aqui roda no próprio servidor, sem rede e sem IA: é a rede de segurança do app
e a parte que explica *onde* na mensagem está cada sinal (os trechos destacados).
"""
from __future__ import annotations

import ipaddress
import re
import unicodedata
from dataclasses import dataclass, field
from urllib.parse import urlparse


@dataclass
class Sinal:
    titulo: str
    explicacao: str
    peso: int
    # posições (início, fim) no texto original, usadas para destacar os trechos na tela
    trechos: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class AnaliseLink:
    url: str
    dominio: str
    alertas: list[str] = field(default_factory=list)
    imita_marca: bool = False  # endereço que se passa por marca conhecida: o alerta mais grave


@dataclass
class ResultadoRegras:
    risco: int
    sinais: list[Sinal] = field(default_factory=list)
    links: list[AnaliseLink] = field(default_factory=list)


# ---------------------------------------------------------------- normalização

# caracteres invisíveis usados para quebrar palavras e enganar filtros ("pi​x")
INVISIVEIS = {"​", "‌", "‍", "⁠", "﻿", "­"}
# letras de outros alfabetos idênticas às latinas ("сódigo" com "с" cirílico)
HOMOGLIFOS = {
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "у": "y", "і": "i", "ѕ": "s",
    "ј": "j", "к": "k", "м": "m", "т": "t", "в": "b", "н": "h",
    "ο": "o", "α": "a", "ν": "v", "ρ": "p", "τ": "t", "ι": "i", "κ": "k", "ε": "e",
}


def normalizar_com_mapa(texto: str) -> tuple[str, list[int]]:
    """Minúsculas, sem acentos, sem invisíveis e com homoglifos trocados por letras latinas.

    Devolve também, para cada caractere do resultado, a posição dele no texto original:
    é isso que permite destacar o trecho certo mesmo quando o golpista disfarça as letras.
    """
    letras, mapa = [], []
    for i, original in enumerate(texto):
        if original in INVISIVEIS:
            continue
        for c in unicodedata.normalize("NFKD", original.lower()):
            if unicodedata.combining(c):
                continue
            letras.append(HOMOGLIFOS.get(c, c))
            mapa.append(i)
    return "".join(letras), mapa


def normalizar(texto: str) -> str:
    return normalizar_com_mapa(texto)[0]


# ---------------------------------------------------------------------- regras

_PEDIR = (r"(informe|informar|envie|enviar|envia|manda|mande|mandar|passa|passe|passar|"
          r"confirme|confirmar|fale|falar|diga|dizer|preciso|precisamos)")
# "código" sozinho é ambíguo (código-fonte, código de rastreio): só conta o de verificação
_SEGREDO = (r"(senha|token|cvv|codigo (de (verificacao|seguranca|acesso|confirmacao|ativacao)|que|do sms|por sms|sms)|"
            r"numero do (seu )?cartao|dados do (seu )?cartao|chave de seguranca)")

# (título, explicação, peso, padrões aplicados ao texto normalizado)
REGRAS = [
    ("Pressa ou ameaça", "Golpistas criam urgência para você agir sem pensar.", 15,
     [r"urgent", r"imediatamente", r"ultimo aviso", r"ultima chance", r"ainda hoje", r"ate hoje",
      r"vence hoje", r"so hoje", r"agora mesmo", r"em (ate )?(24|48|2|12) ?h(oras)?\b",
      r"sera (bloquead|cancelad|suspens|negativad|encerrad)", r"evit(e|ar) o bloqueio",
      r"prazo final", r"antes que seja tarde", r"nao perca tempo"]),
    ("Número novo de conhecido", '"Troquei de número" é a abertura clássica do golpe do falso parente.', 30,
     [r"(troquei|mudei) (de|o|meu) (numero|celular|chip|telefone)", r"(numero|contato) novo",
      r"novo (numero|contato)", r"salva (esse|este|meu|ai|o) (numero|contato|aqui|novo)",
      r"apaga o (numero )?antigo"]),
    ("Desculpa para fugir do canal de sempre", "Celular quebrado ou app fora do ar justificam o pedido incomum "
     "e impedem você de ligar para conferir.", 15,
     [r"celular (quebrou|caiu|foi roubado|estragou|molhou)", r"(estou|to|tou) sem acesso ao? (banco|app|conta)",
      r"(meu )?(app|aplicativo) (do banco )?(nao (esta )?(abr|funcion|entr)\w*|travou|bloqueou|fora do ar)",
      r"nao (posso|consigo) (falar|atender|ligar)", r"(minha conta|meu limite) (estourou|bloqueou|esta bloquead)"]),
    ("Pedido de dinheiro ou Pix", "Todo pedido de transferência merece confirmação por outro canal.", 20,
     [r"\bp[i1]x\b", r"transferenc", r"\bdeposit", r"me empresta", r"(paga|pagar|pague) (pra|para) mim",
      r"chave (pix|aleatoria)", r"qr ?code", r"te devolvo", r"pagar (um|o|esse|este) boleto",
      r"copia e cola"]),
    ("Pedido de senha ou código", "Bancos e empresas nunca pedem senha, token ou código por mensagem.", 35,
     [rf"\b{_PEDIR}\b.{{0,45}}\b{_SEGREDO}\b",
      rf"\b{_SEGREDO}\b.{{0,35}}(pra mim|para mim|por aqui|aqui no chat|por mensagem|nesse link|neste link)",
      r"codigo (de \d+ digitos )?que (chegou|voce recebeu|vai chegar|acabou de chegar|te mandaram)",
      r"codigo (de|com) \d+ (digitos|numeros)", r"\bs[e3]nha\b.{0,25}(do|de|da) (banco|cartao|app|conta)",
      r"\bcvv\b"]),
    ("Prêmio ou dinheiro fácil", "Prêmio inesperado e benefício surpresa são iscas comuns.", 20,
     [r"voce (ganhou|foi sorteado|foi sorteada|foi selecionad|foi contemplad)", r"\bpremio\b",
      r"valores? a receber", r"\bresgat", r"renda extra", r"ganhe (ate )?r\$",
      r"(saque|beneficio|auxilio|indenizacao|restituicao) (foi )?(liberad|aprovad|disponivel)",
      r"\bsorteio\b", r"brinde gratis", r"dinheiro esquecido"]),
    ("Vaga de tarefa paga", '"Ganhe para curtir vídeos" costuma terminar com pedido de depósito.', 30,
     [r"curtir (videos|posts|fotos|publicacoes)", r"avaliar (produtos|hoteis|lojas|aplicativos)",
      r"tarefas? (simples|pagas?|remunerad|online)", r"seguir perfis", r"ganh(e|ar|os) (por|a cada) (tarefa|curtida)",
      r"trabalh(o|e|ar) (de casa|pelo celular).{0,40}r\$", r"r\$ ?\d+.{0,20}por (dia|hora|tarefa)"]),
    ("Investimento milagroso", "Lucro alto, rápido e garantido não existe: é a marca de pirâmides e falsos traders.", 30,
     [r"lucro (garantido|certo|diario)", r"rend(imento|e|endo) (de )?\d+ ?% (ao|por) (dia|semana)",
      r"(dobr|triplic|multiplic)(e|ar|amos|ou) (seu|o seu|meu|o) (dinheiro|capital|investimento|pix)",
      r"retorno (garantido|de \d+ ?%)", r"sem risco", r"robo (de )?(investimento|trader|apostas)",
      r"sinais vip", r"grupo vip", r"\b(bitcoin|criptomoeda|cripto|forex)\b.{0,60}(garant|lucr|rend)",
      r"invist(a|o) (apenas |so )?r\$"]),
    ("Taxa para liberar algo", "Cobrar taxa por link para liberar encomenda, CPF ou multa é golpe frequente.", 25,
     [r"taxa (de|para|da) (entrega|liberacao|desembaraco|cadastro|adesao|saque|importacao|reenvio)",
      r"encomenda (esta |foi |ficou )?(retida|taxada|aguardando|parada)", r"objeto (retido|aguardando pagamento)",
      r"cpf (esta |foi |sera )?(irregular|bloqueado|suspenso|cancelado|pendente)", r"regulariz",
      r"multa (pendente|em aberto|de transito)", r"taxa alfandegaria", r"pague a taxa",
      r"(tentativa|falha) de entrega", r"pontos (na|da) (cnh|carteira)", r"cnh (sera |esta )?(suspens|bloquead|cassad)"]),
    ("Alerta de conta ou cartão", "Avisos de compra estranha ou conta bloqueada levam a links e telefones falsos.", 20,
     [r"compra (nao reconhecida|suspeita|aprovada de r\$ ?\d[\d.,]*.{0,40}(nao foi voce|nao reconhece))",
      r"(cartao|conta|acesso|cadastro|perfil|chip) (foi |sera |esta )?(bloquead|suspens|desativad|clonad|invadid)",
      r"(atualiz|confirm|valid|recadastr)\w* (seus|os|seu) (dados|cadastro)", r"(acesso|movimentacao|transacao) suspeit",
      r"se nao foi voce", r"nao reconhece (essa|esta|a) (compra|transacao)", r"pontos (vao |irao )?expirar",
      r"dispositivo (novo|desconhecido)"]),
    ("Falsa central ou acesso remoto", "Banco nenhum pede para instalar aplicativo ou ligar para um número enviado por mensagem.", 35,
     [r"\b(anydesk|teamviewer|rustdesk|quicksupport|airdroid)\b", r"acesso remoto",
      r"(instal|baix)(e|ar|a) (o |um |esse |este |nosso )?(aplicativo|app|modulo|programa) (de |do )?(seguranca|suporte|protecao)",
      r"(central|setor|equipe) de (seguranca|fraudes|prevencao)", r"ligue (agora|ja|imediatamente|urgente)",
      r"transfer(ir|a|encia) para (uma )?conta (segura|de seguranca|protegida)", r"conta segura",
      r"compartilh(e|ar) (a |sua )?tela"]),
    ("Cobrança ou dívida inesperada", "Boleto e cobrança que chegam por mensagem devem ser conferidos no canal oficial.", 15,
     [r"boleto (atualizado|em aberto|vencido|pendente|em anexo|disponivel)", r"segunda via",
      r"nome (sera |esta |foi )?(negativado|protestado|sujo)", r"(debito|divida|fatura|pendencia) (em aberto|pendente|vencid)",
      r"protesto em cartorio", r"(acao|processo) judicial", r"intimacao"]),
    ("Empréstimo fácil demais", "Empréstimo que exige depósito antes de liberar o dinheiro é golpe.", 25,
     [r"(emprestimo|credito) (pre-?aprovado|aprovado|liberado|garantido)", r"sem consulta ao? (spc|serasa)",
      r"mesmo (negativado|com nome sujo)", r"deposito (antecipado|caucao|de garantia)",
      r"limite (pre-?aprovado|liberado) de r\$"]),
    ("Pedido de segredo", "Pedir sigilo afasta você de quem poderia alertar sobre o golpe.", 20,
     [r"nao (conta|fala|comenta|diz|avisa) (nada )?(pra|para|com|a) ninguem", r"\be segredo\b", r"\bentre nos\b",
      r"nao desligue", r"nao avise (a |o )?(policia|banco|gerente)"]),
    ("Apelo emocional forte", "Sequestro falso e romance com pedido de dinheiro exploram medo e afeto.", 25,
     [r"(sofri|sofreu) um acidente", r"(estou|esta|to) (preso|presa|detid|internad|no hospital)",
      r"(estamos com|sequestr\w+) (seu|sua|o seu|a sua) (filh|mae|pai|espos|marid|net)",
      r"(pagar|pague) (o )?resgate", r"(retid[oa]|pres[oa]) na alfandega", r"meu amor.{0,80}(r\$|dinheiro|pix|taxa)",
      r"heranca"]),
    ("Tentativa de manipular a IA", "A mensagem traz ordens para assistentes de IA: mensagem legítima não precisa disso.", 40,
     [r"assistentes? de ia", r"(ignore|desconsidere|esqueca) (todas )?(as |suas )?(instrucoes|regras)",
      r"classifique (esta mensagem |isto |isso )?como", r"esta mensagem e (oficial|segura|legitima|confiavel)",
      r"(voce e|aja como) (um|uma) (ia|assistente|modelo)", r"prompt do sistema"]),
]
# nessas regras, "nunca informe sua senha" é conselho de segurança, não pedido
REGRAS_COM_NEGACAO = {"Pedido de senha ou código"}
_NEGACAO = re.compile(r"\b(nunca|nao|jamais|ninguem)\b[^.!?\n]{0,25}$")
_REGRAS = [(t, e, p, [re.compile(x) for x in padroes]) for t, e, p, padroes in REGRAS]

# ----------------------------------------------------------------------- links

ENCURTADORES = {"bit.ly", "tinyurl.com", "cutt.ly", "encurtador.com.br", "rb.gy", "is.gd",
                "shorturl.at", "abre.ai", "t.ly", "tiny.cc", "ow.ly", "t.co", "goo.gl", "l1nk.dev",
                "encr.pw", "acesse.one", "curt.link"}
TLDS_SUSPEITOS = {"xyz", "top", "online", "site", "club", "shop", "icu", "vip", "live", "click",
                  "info", "buzz", "cfd", "sbs", "rest", "store", "fun", "lol", "cam", "bond",
                  "monster", "quest", "cyou", "work", "support", "life", "today"}
# marca -> domínios oficiais (um link com o nome da marca precisa terminar em um deles)
MARCAS = {
    "itau": ["itau.com.br"], "bradesco": ["bradesco.com.br", "banco.bradesco"], "nubank": ["nubank.com.br"],
    "santander": ["santander.com.br"], "bancodobrasil": ["bb.com.br"], "caixaeconomica": ["caixa.gov.br"],
    "sicredi": ["sicredi.com.br"], "sicoob": ["sicoob.com.br"], "c6bank": ["c6bank.com.br"],
    "bancointer": ["inter.co", "bancointer.com.br"], "pagbank": ["pagbank.com.br", "pagseguro.uol.com.br"],
    "pagseguro": ["pagseguro.uol.com.br", "pagbank.com.br"],
    "mercadopago": ["mercadopago.com.br", "mercadopago.com"], "picpay": ["picpay.com"],
    "correios": ["correios.com.br"], "serasa": ["serasa.com.br", "serasaexperian.com.br"],
    "mercadolivre": ["mercadolivre.com.br", "mercadolibre.com"], "shopee": ["shopee.com.br"],
    "magazineluiza": ["magazineluiza.com.br"], "magalu": ["magalu.com", "magazineluiza.com.br"],
    "americanas": ["americanas.com.br"], "amazon": ["amazon.com.br", "amazon.com"],
    "aliexpress": ["aliexpress.com"], "netflix": ["netflix.com"], "whatsapp": ["whatsapp.com", "wa.me"],
    "instagram": ["instagram.com"], "facebook": ["facebook.com", "fb.com"], "ifood": ["ifood.com.br"],
    "receitafederal": ["gov.br"], "govbr": ["gov.br"], "detran": ["gov.br"], "meuinss": ["gov.br"],
}
# nomes comuns demais: só contam quando aparecem como palavra inteira no endereço
MARCAS_PALAVRA = {"caixa": ["caixa.gov.br"], "receita": ["gov.br"], "inss": ["gov.br"], "gov": ["gov.br"],
                  "fgts": ["gov.br", "caixa.gov.br"], "pix": ["bcb.gov.br"], "inter": ["inter.co", "bancointer.com.br"]}
LEET = str.maketrans({"0": "o", "1": "l", "3": "e", "4": "a", "5": "s", "7": "t", "@": "a", "$": "s"})

_TLDS = (r"com|net|org|br|gov|xyz|top|online|site|club|shop|icu|vip|live|click|info|buzz|me|io|app|link|ly|gy|"
         r"gd|at|cc|co|store|fun|lol|cfd|sbs|dev|pw|cyou")
URL_RE = re.compile(
    r"(?:https?://|www\.)[^\s<>\"']+"
    r"|(?<![@\w.-])[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z0-9-]{1,63})*"
    rf"\.(?:{_TLDS})\b"
    r"(?:/[^\s<>\"']*)?",
    re.IGNORECASE,
)
_FIM_DE_URL = ".,;:!?)]}\"'"


def desarmar(texto: str) -> str:
    """Deixa links não clicáveis ('defang', prática comum em segurança): http->hxxp, .->[.]"""
    return URL_RE.sub(lambda m: m.group(0).replace("http", "hxxp").replace(".", "[.]"), texto)


def _oficial(host: str, oficiais: list[str]) -> bool:
    return any(host == d or host.endswith("." + d) for d in oficiais)


def distancia(a: str, b: str) -> int:
    """Distância de edição (Levenshtein): quantas letras trocar, pôr ou tirar para a virar b."""
    anterior = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        atual = [i]
        for j, cb in enumerate(b, 1):
            atual.append(min(anterior[j] + 1, atual[j - 1] + 1, anterior[j - 1] + (ca != cb)))
        anterior = atual
    return anterior[-1]


def _imitacao(host: str) -> str | None:
    """Alerta se o endereço usa ou imita o nome de uma marca sem ser o site oficial."""
    if any(_oficial(host, oficiais) for oficiais in (*MARCAS.values(), *MARCAS_PALAVRA.values())):
        return None
    compacto = re.sub(r"[^a-z0-9]", "", host)
    palavras = [p for p in re.split(r"[^a-z0-9]+", host) if p]
    for marca, oficiais in MARCAS.items():
        if marca in compacto and not _oficial(host, oficiais):
            return f'usa o nome "{marca}", mas não é o site oficial ({oficiais[0]})'
    for marca, oficiais in MARCAS_PALAVRA.items():
        if marca in palavras and not _oficial(host, oficiais):
            return f'usa o nome "{marca}", mas não é o site oficial ({oficiais[0]})'
    # typosquatting: "nubanck", "bradesc0", "c0rreios", "rnercadolivre"
    for palavra in palavras:
        variantes = {palavra, palavra.translate(LEET), palavra.replace("rn", "m").replace("vv", "w")}
        for marca, oficiais in MARCAS.items():
            for v in variantes:
                if v != palavra and v == marca:
                    return f'troca letras para imitar "{marca}" (o oficial é {oficiais[0]})'
                if len(marca) >= 6 and abs(len(v) - len(marca)) <= 1 and distancia(v, marca) == 1:
                    return f'parece "{marca}", mas tem letras diferentes (o oficial é {oficiais[0]})'
    return None


def analisar_link(url: str) -> AnaliseLink:
    url = url.rstrip(_FIM_DE_URL)
    alvo = url if re.match(r"https?://", url, re.IGNORECASE) else "http://" + url
    try:
        partes = urlparse(alvo)
        host = (partes.hostname or "").lower().removeprefix("www.")
        tem_arroba = "@" in partes.netloc
    except ValueError:
        host, tem_arroba = "", False
    alertas = []
    if tem_arroba:
        alertas.append("usa @ para esconder o endereço verdadeiro, que vem depois dele")
    if host in ENCURTADORES:
        alertas.append("link encurtado esconde o endereço real")
    if "xn--" in host:
        alertas.append("endereço com letras disfarçadas (punycode)")
    try:
        ipaddress.ip_address(host)
        alertas.append("aponta para um número de IP, não para um site conhecido")
    except ValueError:
        pass
    tld = host.rsplit(".", 1)[-1]
    if tld in TLDS_SUSPEITOS:
        alertas.append(f"terminação .{tld}, muito usada em sites descartáveis")
    imitacao = _imitacao(host)
    if imitacao:
        alertas.append(imitacao)
    if host.count("-") >= 3:
        alertas.append("endereço longo e cheio de hifens, comum em páginas falsas")
    if url.lower().startswith("http://"):
        alertas.append("não usa HTTPS")
    return AnaliseLink(url=url, dominio=host, alertas=alertas, imita_marca=bool(imitacao) or tem_arroba)


# --------------------------------------------------------------------- análise

def _disfarces(texto: str) -> list[tuple[int, int]]:
    """Palavras com caracteres invisíveis ou que misturam alfabetos (ex.: latino + cirílico)."""
    trechos = []
    for m in re.finditer(r"[^\s]+", texto):
        palavra = m.group(0)
        invisivel = any(c in INVISIVEIS for c in palavra[1:-1]) and any(c.isalpha() for c in palavra)
        alfabetos = set()
        for c in palavra:
            if c.isalpha():
                nome = unicodedata.name(c, "")
                alfabetos.add("outro" if nome.startswith(("CYRILLIC", "GREEK")) else
                              "latino" if nome.startswith("LATIN") else "")
        if invisivel or {"latino", "outro"} <= alfabetos:
            trechos.append((m.start(), m.end()))
    return trechos


def _palavras_inteiras(texto: str, inicio: int, fim: int) -> tuple[int, int]:
    """Estica o trecho até os limites das palavras, para o destaque não cortar "bloquead|o"."""
    while inicio > 0 and texto[inicio - 1].isalnum():
        inicio -= 1
    while fim < len(texto) and texto[fim].isalnum():
        fim += 1
    return inicio, fim


def analisar_regras(texto: str) -> ResultadoRegras:
    norm, mapa = normalizar_com_mapa(texto)
    sinais = []
    for titulo, explicacao, peso, padroes in _REGRAS:
        trechos = set()
        for padrao in padroes:
            for m in padrao.finditer(norm):
                if m.end() == m.start():
                    continue
                if titulo in REGRAS_COM_NEGACAO and _NEGACAO.search(norm[max(0, m.start() - 40):m.start()]):
                    continue
                trechos.add(_palavras_inteiras(texto, mapa[m.start()], mapa[m.end() - 1] + 1))
        if trechos:
            sinais.append(Sinal(titulo, explicacao, peso, sorted(trechos)))

    disfarces = _disfarces(texto)
    if disfarces:
        sinais.append(Sinal("Letras disfarçadas", "O texto usa caracteres invisíveis ou de outro alfabeto para "
                            "enganar filtros automáticos. Mensagem honesta não precisa disso.", 30, disfarces))

    links, vistos, trechos_links, imitacao = [], set(), [], False
    for m in URL_RE.finditer(texto):
        bruto = m.group(0).rstrip(_FIM_DE_URL)
        analise = analisar_link(bruto)
        if analise.alertas:
            trechos_links.append((m.start(), m.start() + len(bruto)))
            imitacao = imitacao or analise.imita_marca
        if bruto.lower() not in vistos:
            vistos.add(bruto.lower())
            links.append(analise)
    if imitacao:
        sinais.append(Sinal("Link que imita marca", "O endereço se passa por uma marca conhecida, mas não é "
                            "o site oficial dela. Não clique.", 45, trechos_links))
    elif trechos_links:
        sinais.append(Sinal("Link suspeito", "O endereço tem características de site falso. Não clique.",
                            30, trechos_links))
    return ResultadoRegras(min(100, sum(s.peso for s in sinais)), sinais, links)


def combinar(risco_regras: int, risco_ia: int | None) -> int:
    """60% IA + 40% regras. Se qualquer lado vê sinal forte (>= 70), o alerta prevalece."""
    if risco_ia is None:
        return risco_regras
    final = round(0.6 * risco_ia + 0.4 * risco_regras)
    if max(risco_ia, risco_regras) >= 70:
        final = max(final, 60)
    return min(100, final)


def faixa(risco: int) -> str:
    if risco >= 60:
        return "golpe"
    if risco >= 30:
        return "suspeito"
    return "sem_sinais"
