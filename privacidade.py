"""Proteção de dados pessoais: mascara CPF, cartão, telefone e e-mail ANTES de o texto sair para a IA.

As regras locais continuam vendo o texto original (ele não sai do servidor). Só a cópia
enviada ao modelo de IA é mascarada, seguindo o princípio de minimização de dados da LGPD.
"""
from __future__ import annotations

import re
from collections import Counter

# a ordem importa: telefone com DDI antes do cartão (os dois são sequências longas de dígitos)
_PADROES = [
    ("telefone", re.compile(r"(?<![\d.])(?:\+?55[ -]?)?\(?\d{2}\)?[ -]?9[ -]?\d{4}[ -]?\d{4}(?![\d.])"),
     "[telefone oculto]"),
    ("cartão", re.compile(r"(?<![\d.])(?:\d[ -]?){12,18}\d(?![\d.])"), "[cartão oculto]"),
    ("CNPJ", re.compile(r"(?<!\d)\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}(?!\d)"), "[CNPJ oculto]"),
    ("CPF", re.compile(r"(?<!\d)\d{3}\.\d{3}\.\d{3}-\d{2}(?!\d)"), "[CPF oculto]"),
    ("CPF", re.compile(r"(?<![\d.])\d{11}(?![\d.])"), "[CPF oculto]"),
]
# no e-mail, o domínio fica: "suporte@banco-falso.xyz" é pista importante para a análise
_EMAIL = re.compile(r"[\w.+-]+(@[\w-]+(?:\.[\w-]+)+)")


def mascarar(texto: str) -> tuple[str, Counter]:
    """Devolve (texto_mascarado, contagem por tipo de dado escondido)."""
    contagem: Counter = Counter()
    for tipo, padrao, substituto in _PADROES:
        texto, n = padrao.subn(substituto, texto)
        if n:
            contagem[tipo] += n
    texto, n = _EMAIL.subn(r"***\1", texto)
    if n:
        contagem["e-mail"] += n
    return texto, contagem


def resumo(contagem: Counter) -> str:
    """Ex.: '1 CPF e 2 telefones'."""
    plural = {"cartão": "cartões", "CPF": "CPFs", "CNPJ": "CNPJs", "telefone": "telefones", "e-mail": "e-mails"}
    partes = [f"{n} {tipo if n == 1 else plural[tipo]}" for tipo, n in contagem.items()]
    return " e ".join([", ".join(partes[:-1]), partes[-1]] if len(partes) > 1 else partes)
