"""Identidade visual: folha de estilos e os blocos de HTML da interface.

Conceito: o marca-texto. O app grifa os trechos suspeitos da mensagem, então o título e os
resultados usam o mesmo grifo. Vermelho, âmbar e verde ficam reservados para o veredito.

Segurança: todo texto que vem de fora (mensagem, resposta da IA) passa por html.escape aqui,
e o resultado é exibido com st.html, que ainda sanitiza o HTML no navegador.
"""
from __future__ import annotations

import html

from detector import AnaliseLink, Sinal, desarmar

REPOSITORIO = "https://github.com/ghostopw/golpe-ou-nao"

SIMBOLOS = {"golpe": "!", "suspeito": "?", "sem_sinais": "✓"}  # o st.html remove SVG: usamos tipografia
VEREDITOS = {
    "golpe": "Muito provavelmente é golpe",
    "suspeito": "Suspeito: confirme antes de agir",
    "sem_sinais": "Não encontramos sinais fortes de golpe",
}

CSS = """<style>
:root{
  --gn-tinta:#16181D; --gn-marinho:#1D2B53; --gn-cinza:#5C6270; --gn-cartao:#FFFFFF; --gn-linha:#E4DFD3;
  --gn-grifo:#FFD84D;
  --gn-vermelho:#C8102E; --gn-vermelho-fundo:#FDECEF; --gn-vermelho-grifo:rgba(226,61,80,.26);
  --gn-ambar:#9A6200; --gn-ambar-fundo:#FFF3D1; --gn-ambar-grifo:rgba(255,196,37,.50);
  --gn-verde:#11734F; --gn-verde-fundo:#E3F5EC;
  --gn-titulo:"Bricolage Grotesque","Atkinson Hyperlegible",system-ui,sans-serif;
}

/* ---- página ---- */
[data-testid="stMainBlockContainer"]{max-width:46rem;padding-top:2.2rem;padding-bottom:3rem}
[data-testid="stHeader"]{background:transparent}
.stTabs [data-baseweb="tab-list"]{gap:.4rem}
.stTabs [data-baseweb="tab"]{font-weight:700;padding:.55rem .35rem}
.stTabs [data-baseweb="tab"] p{font-size:1.02rem}
.stButton button,.stLinkButton a{min-height:3rem;font-weight:700}
.stTextArea textarea{background:var(--gn-cartao);font-size:1.05rem;line-height:1.55}

/* ---- topo ---- */
.gn-topo{margin:0 0 1.4rem}
.gn-marca{display:inline-flex;align-items:center;gap:.5rem;font:800 1.05rem var(--gn-titulo);color:var(--gn-marinho);
  background:var(--gn-cartao);border:1.5px solid var(--gn-marinho);border-radius:999px;padding:.3rem .85rem .3rem .7rem}
.gn-marca i{width:.85rem;height:.85rem;border-radius:.2rem;background:var(--gn-grifo);
  box-shadow:inset 0 0 0 1.5px var(--gn-marinho);transform:rotate(-8deg)}
.gn-topo .gn-h1{font:800 clamp(1.65rem,6.2vw,3rem)/1.08 var(--gn-titulo);letter-spacing:-.02em;color:var(--gn-tinta);
  margin:1rem 0 .7rem;padding:0}
.gn-grifo{background:linear-gradient(transparent 56%,var(--gn-grifo) 56%,var(--gn-grifo) 92%,transparent 92%);
  padding:0 .12em;margin:0 -.06em;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.gn-topo .gn-sub{font-size:1.12rem;line-height:1.5;color:var(--gn-cinza);margin:0 0 .9rem;max-width:38rem}
.gn-selos{display:flex;flex-wrap:wrap;gap:.45rem}
.gn-selos span{font-size:.86rem;font-weight:700;color:var(--gn-marinho);background:rgba(29,43,83,.07);
  border-radius:999px;padding:.22rem .7rem}

/* ---- rótulos de seção ---- */
.gn-secao{font:800 1.25rem var(--gn-titulo);color:var(--gn-tinta);margin:1.5rem 0 .1rem;padding:0;letter-spacing:-.01em}
.gn-nota{font-size:.9rem;color:var(--gn-cinza);margin:.35rem 0 0}

/* ---- veredito ---- */
.gn-veredito{border-radius:1.1rem;padding:1.15rem 1.25rem 1.2rem;border:2px solid;margin:.6rem 0 0}
.gn-veredito.golpe{--v:var(--gn-vermelho);background:var(--gn-vermelho-fundo);border-color:var(--v);color:var(--v)}
.gn-veredito.suspeito{--v:var(--gn-ambar);background:var(--gn-ambar-fundo);border-color:#D99A00;color:var(--v)}
.gn-veredito.sem_sinais{--v:var(--gn-verde);background:var(--gn-verde-fundo);border-color:var(--v);color:var(--v)}
.gn-v-topo{display:flex;align-items:center;gap:.85rem}
.gn-v-icone{flex:none;width:3rem;height:3rem;border-radius:50%;background:var(--v);display:grid;place-items:center}
.gn-v-icone b{font:800 1.9rem/1 var(--gn-titulo);color:#fff}
.gn-v-texto{flex:1;min-width:0}
.gn-v-rotulo{font-size:.8rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;opacity:.85}
.gn-v-titulo{font:800 clamp(1.2rem,4.6vw,1.6rem)/1.15 var(--gn-titulo);letter-spacing:-.01em}
.gn-v-risco{flex:none;text-align:right;line-height:1}
.gn-v-risco b{font:800 2.5rem/1 var(--gn-titulo)}
.gn-v-risco span{display:block;font-size:.78rem;font-weight:700;opacity:.85;margin:.15rem 0;white-space:nowrap}
.gn-regua{position:relative;height:.7rem;border-radius:999px;margin:1.15rem .55rem .35rem;
  background:linear-gradient(90deg,#1E9E6A 0 30%,#F2A900 30% 60%,#D7263D 60% 100%)}
.gn-pino{position:absolute;top:50%;width:1.35rem;height:1.35rem;border-radius:50%;background:#fff;
  border:.3rem solid var(--gn-tinta);transform:translate(-50%,-50%);box-shadow:0 1px 4px rgba(0,0,0,.3)}
.gn-regua-legenda{display:flex;font-size:.78rem;font-weight:700;color:var(--gn-cinza);margin:0 .55rem}
.gn-regua-legenda span:nth-child(1){width:30%}
.gn-regua-legenda span:nth-child(2){width:30%}
.gn-regua-legenda span:nth-child(3){width:40%;text-align:right}
.gn-v-resumo{color:var(--gn-tinta);margin:.9rem 0 0;font-size:1.05rem;line-height:1.5}
.gn-v-tipo{display:inline-block;margin:.95rem 0 -.3rem;font-size:.9rem;font-weight:700;color:#fff;background:var(--v);
  border-radius:.6rem;padding:.2rem .7rem;line-height:1.35}

/* ---- mensagem em balão ---- */
.gn-conversa{background:#ECE7DB;border-radius:1.1rem;padding:1rem;margin:.6rem 0 0}
.gn-balao{background:var(--gn-cartao);color:var(--gn-tinta);border-radius:.3rem 1.1rem 1.1rem 1.1rem;
  padding:.85rem 1.05rem;font-size:1.08rem;line-height:1.85;box-shadow:0 1px 2px rgba(0,0,0,.12);
  overflow-wrap:anywhere;max-width:34rem}
.gn-balao mark{color:inherit;padding:.08em .22em;border-radius:.3em;-webkit-box-decoration-break:clone;box-decoration-break:clone}
.gn-balao mark.forte{background:var(--gn-vermelho-grifo);box-shadow:inset 0 -2px 0 var(--gn-vermelho)}
.gn-balao mark.medio{background:var(--gn-ambar-grifo);box-shadow:inset 0 -2px 0 #D99A00}
.gn-legenda{display:flex;flex-wrap:wrap;gap:.9rem;font-size:.85rem;color:var(--gn-cinza);margin:.55rem .2rem 0}
.gn-legenda i{display:inline-block;width:1.5rem;height:.8rem;border-radius:.2rem;margin-right:.35rem;vertical-align:-.05rem}
.gn-legenda .forte{background:var(--gn-vermelho-grifo);box-shadow:inset 0 -2px 0 var(--gn-vermelho)}
.gn-legenda .medio{background:var(--gn-ambar-grifo);box-shadow:inset 0 -2px 0 #D99A00}

/* ---- sinais, passos, links ---- */
.gn-lista{list-style:none;margin:.6rem 0 0;padding:0;display:grid;gap:.5rem}
.gn-lista li{display:flex;gap:.8rem;align-items:flex-start;background:var(--gn-cartao);border:1px solid var(--gn-linha);
  border-radius:.85rem;padding:.75rem .95rem;margin:0;line-height:1.45}
.gn-lista b{display:block;color:var(--gn-tinta)}
.gn-lista span.gn-exp{color:var(--gn-cinza);font-size:.97rem}
.gn-ponto{flex:none;width:.8rem;height:.8rem;border-radius:50%;margin-top:.38rem}
li.forte .gn-ponto{background:var(--gn-vermelho)}
li.medio .gn-ponto{background:#E0A000}
.gn-etiqueta{flex:none;font-size:.72rem;font-weight:800;letter-spacing:.05em;color:#fff;background:var(--gn-marinho);
  border-radius:.35rem;padding:.12rem .4rem;margin-top:.2rem}
.gn-numero{flex:none;width:1.9rem;height:1.9rem;border-radius:50%;background:var(--gn-marinho);color:#fff;
  font:800 1rem/1.9rem var(--gn-titulo);text-align:center}
.gn-passos li{align-items:center;font-size:1.03rem}
.gn-link{background:var(--gn-cartao);border:1px solid var(--gn-linha);border-radius:.85rem;padding:.75rem .95rem;margin:.5rem 0 0}
.gn-link code{display:block;font-size:.98rem;font-weight:700;color:var(--gn-tinta);background:none;padding:0;
  overflow-wrap:anywhere}
.gn-chips{display:flex;flex-wrap:wrap;gap:.35rem;margin-top:.5rem}
.gn-chips span{font-size:.84rem;font-weight:700;border-radius:.5rem;padding:.18rem .55rem;
  color:var(--gn-vermelho);background:var(--gn-vermelho-fundo)}
.gn-chips span.ok{color:var(--gn-cinza);background:#F1EEE6}

/* ---- treino ---- */
.st-key-resposta-golpe button{border:2px solid var(--gn-vermelho);color:var(--gn-vermelho);background:var(--gn-cartao)}
.st-key-resposta-golpe button:hover{background:var(--gn-vermelho-fundo);border-color:var(--gn-vermelho);color:var(--gn-vermelho)}
.st-key-resposta-legitima button{border:2px solid var(--gn-verde);color:var(--gn-verde);background:var(--gn-cartao)}
.st-key-resposta-legitima button:hover{background:var(--gn-verde-fundo);border-color:var(--gn-verde);color:var(--gn-verde)}
.gn-placar{display:flex;align-items:center;gap:.35rem;margin:.2rem 0 .1rem}
.gn-placar i{flex:1;height:.45rem;border-radius:999px;background:#DDD7C9}
.gn-placar i.feito{background:var(--gn-marinho)}
.gn-placar i.atual{background:var(--gn-grifo);box-shadow:inset 0 0 0 1.5px var(--gn-marinho)}
.gn-placar span{flex:none;font-size:.85rem;font-weight:700;color:var(--gn-cinza);margin-left:.4rem}
.gn-gabarito{border-radius:.85rem;padding:.75rem 1rem;font-weight:700;font-size:1.05rem;margin:.4rem 0 0;border:2px solid}
.gn-gabarito.certo{color:var(--gn-verde);background:var(--gn-verde-fundo);border-color:var(--gn-verde)}
.gn-gabarito.errado{color:var(--gn-vermelho);background:var(--gn-vermelho-fundo);border-color:var(--gn-vermelho)}
.gn-licao{background:#FFF8DC;border-left:.3rem solid var(--gn-grifo);border-radius:.4rem;padding:.7rem .95rem;
  margin:.7rem 0 0;line-height:1.5;color:var(--gn-tinta)}
.gn-final{text-align:center;background:var(--gn-cartao);border:1px solid var(--gn-linha);border-radius:1.1rem;
  padding:1.5rem 1rem;margin:.4rem 0 .9rem}
.gn-final b{display:block;font:800 3.2rem/1 var(--gn-titulo);color:var(--gn-marinho)}
.gn-final span{display:block;color:var(--gn-cinza);margin-top:.5rem;font-size:1.05rem}

/* ---- como funciona e rodapé ---- */
.gn-como{display:grid;grid-template-columns:repeat(3,1fr);gap:.7rem;margin:.6rem 0 0}
.gn-como div{background:var(--gn-cartao);border:1px solid var(--gn-linha);border-radius:.95rem;padding:.95rem 1rem}
.gn-como i{display:block;font:800 .82rem var(--gn-titulo);font-style:normal;letter-spacing:.08em;color:var(--gn-cinza)}
.gn-como b{display:block;font:800 1.08rem var(--gn-titulo);color:var(--gn-tinta);margin:.15rem 0 .35rem}
.gn-como span{font-size:.93rem;line-height:1.45;color:var(--gn-cinza)}
.gn-rodape{border-top:1px solid var(--gn-linha);margin-top:2.2rem;padding-top:1rem;font-size:.88rem;line-height:1.55;
  color:var(--gn-cinza)}
.gn-rodape a{color:var(--gn-marinho);font-weight:700}
@media (max-width:640px){
  .gn-como{grid-template-columns:1fr}
  .gn-v-risco b{font-size:2.1rem}
  .gn-v-titulo{font-size:1.15rem}
  .gn-v-topo{gap:.65rem}
  .gn-v-icone{width:2.5rem;height:2.5rem}
  [data-testid="stMainBlockContainer"]{padding-top:1.4rem}
  .stTabs [data-baseweb="tab-list"]{gap:.1rem}
  .stTabs [data-baseweb="tab"] p{font-size:.92rem}
  .gn-topo .gn-sub{font-size:1.02rem}
}
</style>"""


def _seguro(texto: str) -> str:
    """Texto externo pronto para entrar no HTML: links desarmados, negrito de markdown removido, escapado."""
    return html.escape(desarmar(texto.replace("**", "").replace("__", "")).strip())


def topo() -> str:
    return (
        '<div class="gn-topo">'
        '<div class="gn-marca"><i></i>Golpe ou Não?</div>'
        '<h1 class="gn-h1">Recebeu uma mensagem estranha? Veja <span class="gn-grifo">onde está o golpe</span> '
        'antes de clicar ou pagar.</h1>'
        '<p class="gn-sub">Cole o texto ou envie um print. Em segundos você vê os sinais de golpe marcados na '
        'própria mensagem, explicados em português simples.</p>'
        '<div class="gn-selos"><span>Sem cadastro</span><span>Gratuito</span>'
        '<span>Seus dados pessoais são escondidos da IA</span></div>'
        '</div>'
    )


def secao(titulo: str) -> str:
    return f'<h3 class="gn-secao">{html.escape(titulo)}</h3>'


def veredito(nivel: str, risco: int, tipo: str = "", resumo: str = "") -> str:
    risco = max(0, min(100, int(risco)))
    partes = [
        f'<div class="gn-veredito {nivel}" role="status">',
        '<div class="gn-v-topo">',
        f'<div class="gn-v-icone"><b>{SIMBOLOS[nivel]}</b></div>',
        f'<div class="gn-v-texto"><div class="gn-v-rotulo">Resultado</div>'
        f'<div class="gn-v-titulo">{VEREDITOS[nivel]}</div></div>',
        f'<div class="gn-v-risco"><span>risco</span><b>{risco}</b><span>de 100</span></div>',
        '</div>',
        f'<div class="gn-regua"><div class="gn-pino" style="left:{risco}%"></div></div>',
        '<div class="gn-regua-legenda"><span>sem sinais</span><span>suspeito</span><span>golpe</span></div>',
    ]
    if tipo:
        partes.append(f'<div class="gn-v-tipo">Tipo provável: {_seguro(tipo)}</div>')
    if resumo:
        partes.append(f'<p class="gn-v-resumo">{_seguro(resumo)}</p>')
    partes.append('</div>')
    return "".join(partes)


def conversa(balao_html: str, com_legenda: bool = False) -> str:
    """Envolve o balão (já em HTML seguro, vindo de destaque.marcar) no fundo de conversa."""
    legenda = ('<div class="gn-legenda"><span><i class="forte"></i>sinal forte</span>'
               '<span><i class="medio"></i>ponto de atenção</span></div>') if com_legenda else ""
    return f'<div class="gn-conversa">{balao_html}</div>{legenda}'


def sinais(locais: list[Sinal], da_ia: list[str]) -> str:
    itens = [
        f'<li class="{"forte" if s.peso >= 30 else "medio"}"><span class="gn-ponto"></span>'
        f'<div><b>{html.escape(s.titulo)}</b><span class="gn-exp">{html.escape(s.explicacao)}</span></div></li>'
        for s in sorted(locais, key=lambda s: -s.peso)
    ]
    itens += [f'<li><span class="gn-etiqueta">IA</span><div>{_seguro(s)}</div></li>' for s in da_ia if s.strip()]
    return f'<ul class="gn-lista">{"".join(itens)}</ul>'


def passos(lista: list[str]) -> str:
    itens = [f'<li><span class="gn-numero">{n}</span><div>{_seguro(p)}</div></li>'
             for n, p in enumerate((p for p in lista if p.strip()), 1)]
    return f'<ol class="gn-lista gn-passos">{"".join(itens)}</ol>'


def links(lista: list[AnaliseLink]) -> str:
    blocos = []
    for link in lista:
        chips = "".join(f"<span>{html.escape(a)}</span>" for a in link.alertas) or \
            '<span class="ok">nenhum alerta automático, mas confira o endereço com calma</span>'
        blocos.append(f'<div class="gn-link"><code>{html.escape(desarmar(link.url))}</code>'
                      f'<div class="gn-chips">{chips}</div></div>')
    return "".join(blocos)


def placar(atual: int, total: int, acertos: int) -> str:
    barras = "".join(f'<i class="{"feito" if n < atual else "atual" if n == atual else ""}"></i>'
                     for n in range(total))
    return f'<div class="gn-placar">{barras}<span>{atual + 1} de {total} · {acertos} certas</span></div>'


def gabarito(acertou: bool, texto: str) -> str:
    return (f'<div class="gn-gabarito {"certo" if acertou else "errado"}">'
            f'{"Acertou!" if acertou else "Errou."} {html.escape(texto)}</div>')


def licao(texto: str, detalhe: str = "") -> str:
    extra = f'<div class="gn-nota">{html.escape(detalhe)}</div>' if detalhe else ""
    return f'<div class="gn-licao">{html.escape(texto)}{extra}</div>'


def resultado_final(acertos: int, total: int, mensagem: str) -> str:
    return f'<div class="gn-final"><b>{acertos} de {total}</b><span>{html.escape(mensagem)}</span></div>'


def como_funciona() -> str:
    return (
        '<div class="gn-como">'
        '<div><i>CAMADA 1</i><b>Regras locais</b><span>16 tipos de sinal de golpes brasileiros, análise de cada '
        'link e detecção de texto disfarçado. Rodam aqui mesmo, sem IA.</span></div>'
        '<div><i>CAMADA 2</i><b>Inteligência artificial</b><span>Lê o texto ou o print e explica o contexto. CPF, '
        'cartão, telefone e e-mail são escondidos antes do envio.</span></div>'
        '<div><i>RESULTADO</i><b>Alerta que não depende de um só</b><span>Se qualquer camada vê um sinal forte, o '
        'alerta prevalece. Se a IA cair, as regras seguem sozinhas.</span></div>'
        '</div>'
    )


def rodape() -> str:
    return (
        '<div class="gn-rodape">É uma ajuda, não uma garantia: na dúvida, confirme por outro canal. '
        'Os links aparecem desarmados (hxxp, [.]) para ninguém clicar sem querer.<br>'
        f'Hack Brasil 2026 · trilha Cibersegurança · <a href="{REPOSITORIO}">Código aberto no GitHub</a></div>'
    )
