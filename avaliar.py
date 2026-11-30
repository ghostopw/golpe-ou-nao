"""Mede o detector contra a base rotulada em dados/mensagens.json.

    python avaliar.py            # só as regras locais (sem IA, sem rede)
    python avaliar.py --ia       # regras + IA (precisa de GEMINI_API_KEY no ambiente)
    python avaliar.py --detalhes # lista os erros um a um

"Alerta" = risco >= 30 (faixas "suspeito" ou "golpe"): é quando o app manda a pessoa parar e conferir.
"""
from __future__ import annotations

import json
import os
import sys
import time
from collections import defaultdict
from pathlib import Path

from detector import analisar_regras, combinar, faixa

BASE = Path(__file__).parent / "dados" / "mensagens.json"


def carregar() -> list[dict]:
    return json.loads(BASE.read_text(encoding="utf-8"))


def avaliar(usar_ia: bool = False) -> dict:
    itens = carregar()
    chave = os.getenv("GEMINI_API_KEY") if usar_ia else None
    if usar_ia and not chave:
        sys.exit("Defina GEMINI_API_KEY no ambiente para usar --ia.")
    if usar_ia:
        from ia import analisar_com_ia
        from privacidade import mascarar

    vp = fp = vn = fn = golpes_fortes = legitimas_fortes = sem_ia = 0
    por_tipo: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    erros = []
    for item in itens:
        regras = analisar_regras(item["texto"])
        risco_ia = None
        if usar_ia:
            analise, _ = analisar_com_ia(mascarar(item["texto"])[0], chave)
            risco_ia = analise.risco if analise else None
            sem_ia += analise is None
            time.sleep(4)  # respeita o limite por minuto da camada gratuita
        risco = combinar(regras.risco, risco_ia)
        alerta, golpe = risco >= 30, item["rotulo"] == "golpe"
        if golpe:
            por_tipo[item["tipo"]][1] += 1
            por_tipo[item["tipo"]][0] += alerta
            golpes_fortes += faixa(risco) == "golpe"
        else:
            legitimas_fortes += faixa(risco) == "golpe"
        vp += golpe and alerta
        fn += golpe and not alerta
        fp += (not golpe) and alerta
        vn += (not golpe) and not alerta
        if golpe != alerta:
            erros.append((item["id"], item["rotulo"], risco, item["texto"][:90]))

    precisao = vp / (vp + fp) if vp + fp else 0.0
    recall = vp / (vp + fn) if vp + fn else 0.0
    return {
        "total": len(itens), "golpes": vp + fn, "legitimas": vn + fp,
        "vp": vp, "fn": fn, "fp": fp, "vn": vn,
        "precisao": precisao, "recall": recall,
        "f1": 2 * precisao * recall / (precisao + recall) if precisao + recall else 0.0,
        "golpes_fortes": golpes_fortes, "legitimas_fortes": legitimas_fortes,
        "por_tipo": dict(por_tipo), "erros": erros, "sem_ia": sem_ia,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # terminal do Windows
    usar_ia = "--ia" in sys.argv
    r = avaliar(usar_ia)
    print(f"Modo: {'regras + IA' if usar_ia else 'só regras locais'}")
    print(f"Base: {r['total']} mensagens fictícias ({r['golpes']} golpes, {r['legitimas']} legítimas)\n")
    print(f"Golpes que geraram alerta (recall):      {r['vp']}/{r['golpes']} = {r['recall']:.0%}")
    print(f"Alertas que eram mesmo golpe (precisão): {r['vp']}/{r['vp'] + r['fp']} = {r['precisao']:.0%}")
    print(f"F1: {r['f1']:.2f}")
    print(f"Legítimas com alerta indevido:           {r['fp']}/{r['legitimas']}")
    print(f"Legítimas marcadas como 'golpe' (>=60):  {r['legitimas_fortes']}/{r['legitimas']}")
    print(f"Golpes marcados como 'golpe' (>=60):     {r['golpes_fortes']}/{r['golpes']}")
    if usar_ia and r["sem_ia"]:
        print(f"Atenção: a IA não respondeu em {r['sem_ia']} mensagens (valeram só as regras).")
    print("\nPor tipo de golpe (alertas/total):")
    for tipo, (ok, total) in sorted(r["por_tipo"].items()):
        print(f"  {'✓' if ok == total else '✗'} {tipo}: {ok}/{total}")
    if "--detalhes" in sys.argv or r["erros"]:
        print("\nErros:")
        for id_, rotulo, risco, texto in r["erros"]:
            print(f"  #{id_} [{rotulo}] risco {risco}: {texto}…")


if __name__ == "__main__":
    main()
