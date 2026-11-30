"""Monta o HTML da mensagem com os trechos suspeitos marcados.

Todo o texto vindo de fora (mensagem do usuário, resposta da IA) passa por html.escape:
nada dele vira tag. O resultado é exibido com st.html, que ainda sanitiza o HTML no navegador.
"""
from __future__ import annotations

import html
import re

from detector import Sinal

_ESTILO = {
    "forte": "background:rgba(255,75,75,.30);border-bottom:2px solid #ff4b4b;",
    "medio": "background:rgba(255,189,69,.38);border-bottom:2px solid #e6a100;",
}
_CAIXA = ("font-size:1.08rem;line-height:1.75;padding:.9rem 1.1rem;border-radius:.6rem;"
          "border:1px solid rgba(128,128,128,.35);overflow-wrap:anywhere;")


def localizar(texto: str, trechos: list[str]) -> list[tuple[int, int]]:
    """Acha no texto os trechos citados pela IA (ignorando maiúsculas e espaços a mais)."""
    posicoes = []
    for trecho in trechos:
        palavras = trecho.split()
        if not palavras or len(trecho) > 200:
            continue
        padrao = r"\s+".join(re.escape(p) for p in palavras)
        posicoes += [m.span() for m in re.finditer(padrao, texto, re.IGNORECASE)]
    return posicoes


def marcar(texto: str, sinais: list[Sinal] | None = None, trechos_ia: list[str] | None = None) -> str:
    """Devolve HTML seguro: o texto escapado, com <mark> nos trechos dos sinais."""
    # para cada caractere, guarda o sinal mais forte que passa por ele: (peso, título)
    dono: list[tuple[int, str] | None] = [None] * len(texto)

    def pintar(inicio: int, fim: int, peso: int, titulo: str) -> None:
        for i in range(max(0, inicio), min(len(texto), fim)):
            if dono[i] is None or peso > dono[i][0]:
                dono[i] = (peso, titulo)

    for inicio, fim in localizar(texto, trechos_ia or []):
        pintar(inicio, fim, 20, "Trecho apontado pela IA")
    for sinal in sinais or []:
        for inicio, fim in sinal.trechos:
            pintar(inicio, fim, sinal.peso, sinal.titulo)

    partes, i = [], 0
    while i < len(texto):
        j = i
        while j < len(texto) and dono[j] == dono[i]:
            j += 1
        pedaco = html.escape(texto[i:j]).replace("\n", "<br>")
        if dono[i] is None:
            partes.append(pedaco)
        else:
            peso, titulo = dono[i]
            estilo = _ESTILO["forte" if peso >= 30 else "medio"]
            partes.append(f'<mark title="{html.escape(titulo, quote=True)}" '
                          f'style="{estilo}color:inherit;padding:.05em .2em;border-radius:.25em;">{pedaco}</mark>')
        i = j
    return f'<div style="{_CAIXA}">{"".join(partes)}</div>'
