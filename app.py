"""Golpe ou Não? — interface (Streamlit). Três abas: analisar, treinar o olhar e socorro."""
from __future__ import annotations

import json
import os
import random
import re
from pathlib import Path
from urllib.parse import quote

import streamlit as st

from destaque import marcar
from detector import analisar_regras, combinar, desarmar, faixa
from exemplos import EXEMPLOS
from ia import analisar_com_ia
from privacidade import mascarar
from privacidade import resumo as resumo_ocultos
from socorro import SITUACOES

st.set_page_config(page_title="Golpe ou Não?", page_icon="🛡️")

LIMITE_IMAGEM_MB = 5
LIMITE_POR_SESSAO = 30
PERGUNTAS_POR_RODADA = 8

TITULOS = {
    "golpe": ("🚨 Muito provavelmente é golpe", st.error),
    "suspeito": ("⚠️ Suspeito: confirme antes de agir", st.warning),
    "sem_sinais": ("✅ Não encontramos sinais fortes de golpe", st.success),
}
FALA = {
    "golpe": "Atenção. Muito provavelmente é golpe.",
    "suspeito": "Cuidado. A mensagem é suspeita. Confirme antes de agir.",
    "sem_sinais": "Não encontramos sinais fortes de golpe.",
}
PASSOS_PADRAO = {
    "golpe": [
        "Não clique em links, não pague e não passe nenhum código.",
        "Confirme por outro canal: ligue para a pessoa no número antigo ou para o banco pelo número do cartão.",
        "Bloqueie e denuncie o contato no próprio aplicativo.",
        "Se já pagou por Pix, conteste a transação no aplicativo do seu banco para acionar o MED "
        "(Mecanismo Especial de Devolução).",
    ],
    "suspeito": [
        "Não aja com pressa: o golpe depende disso.",
        "Confira a informação no app ou site oficial, digitando o endereço você mesmo.",
        "Na dúvida, mostre a mensagem para alguém de confiança.",
    ],
    "sem_sinais": [
        "Mesmo assim, nunca passe senhas ou códigos por mensagem.",
        "Se aparecer pedido de dinheiro ou link novo, analise de novo.",
    ],
}


# ------------------------------------------------------------------ utilidades

def segredo(nome: str) -> str | None:
    try:
        valor = st.secrets.get(nome)
    except Exception:
        valor = None
    return valor or os.getenv(nome)


def texto_simples(texto: str, limite: int = 600) -> str:
    """Só letras, números e pontuação básica. Usado no que sai da tela (voz, link de compartilhar),
    para que nada vindo da mensagem ou da IA possa virar código ou formatação."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.,;:!?%$/()-]", " ", texto)).strip()[:limite]


@st.cache_data(show_spinner=False)
def base_rotulada() -> list[dict]:
    return json.loads((Path(__file__).parent / "dados" / "mensagens.json").read_text(encoding="utf-8"))


@st.cache_data(ttl=3600, max_entries=200, show_spinner=False)
def ia_com_cache(texto: str, imagem: bytes | None, mime: str | None):
    """Reaproveita respostas repetidas (ex.: os exemplos) para poupar a cota. Falhas não ficam em cache."""
    dados, info = analisar_com_ia(texto, segredo("GEMINI_API_KEY"), imagem, mime, segredo("GEMINI_MODEL"))
    if dados is None:
        raise RuntimeError(info)
    return dados, info


def botao_ouvir(texto: str) -> None:
    """Botão que lê o resultado em voz alta, usando a voz do próprio navegador (nada é enviado a servidores)."""
    fala = json.dumps(texto_simples(texto, 900))  # allowlist + JSON: o texto nunca vira código
    st.iframe(f"""<!doctype html><html lang="pt-BR"><body style="margin:0">
<button id="b" style="font:600 1rem system-ui,sans-serif;padding:.55rem 1rem;border-radius:.5rem;
border:1px solid #9aa0a6;background:#f0f2f6;color:#262730;cursor:pointer;width:100%">🔊 Ouvir o resultado</button>
<script>
const fala = {fala}, b = document.getElementById("b"), voz = window.speechSynthesis;
b.onclick = () => {{
  if (!voz) {{ b.textContent = "Este navegador não lê em voz alta"; return; }}
  if (voz.speaking) {{ voz.cancel(); b.textContent = "🔊 Ouvir o resultado"; return; }}
  const u = new SpeechSynthesisUtterance(fala);
  u.lang = "pt-BR"; u.rate = 0.95;
  u.onend = () => {{ b.textContent = "🔊 Ouvir o resultado"; }};
  b.textContent = "⏹ Parar";
  voz.speak(u);
}};
</script></body></html>""", height=48)


# -------------------------------------------------------------- aba 1: analisar

def usar_exemplo() -> None:
    st.session_state.texto = EXEMPLOS[st.session_state.exemplo]
    st.session_state.pop("resultado", None)


def analisar(texto: str, arquivo) -> str | None:
    """Roda a análise e guarda o resultado na sessão. Devolve uma mensagem de aviso, se houver."""
    st.session_state.pop("resultado", None)
    imagem = arquivo.getvalue() if arquivo else None
    mime = arquivo.type if arquivo else None
    texto = texto.strip()
    if not texto and not imagem:
        return "Cole uma mensagem ou envie um print."
    if imagem and len(imagem) > LIMITE_IMAGEM_MB * 1024 * 1024:
        return f"Imagem muito grande. Envie um print de até {LIMITE_IMAGEM_MB} MB."
    st.session_state.usos = st.session_state.get("usos", 0) + 1
    if st.session_state.usos > LIMITE_POR_SESSAO:
        return "Limite de análises desta sessão atingido. Tente de novo mais tarde."

    # privacidade: a IA recebe uma cópia com CPF, cartão, telefone e e-mail escondidos
    texto_para_ia, ocultos = mascarar(texto)
    ia, modelo = None, None
    if segredo("GEMINI_API_KEY"):
        with st.spinner("Analisando…"):
            try:
                ia, modelo = ia_com_cache(texto_para_ia, imagem, mime)
            except Exception as erro:
                print(f"[IA indisponível] {erro}")  # aparece nos logs do Streamlit Cloud

    if imagem and not texto and ia is None:
        return "Não consegui ler o print agora. Tente colar o texto da mensagem."

    # as regras locais leem o texto original (ele não sai do servidor) e o que a IA leu no print
    texto_total = "\n".join(t for t in (texto, ia.texto_extraido.strip() if ia else "") if t)
    regras = analisar_regras(texto_total)
    st.session_state.resultado = {
        "risco": combinar(regras.risco, ia.risco if ia else None), "regras": regras, "ia": ia,
        "modelo": modelo, "texto": texto_total, "ocultos": ocultos, "so_print": bool(imagem and not texto),
    }
    return None


def mostrar_resultado(r: dict) -> None:
    risco, regras, ia = r["risco"], r["regras"], r["ia"]
    nivel = faixa(risco)
    titulo, caixa = TITULOS[nivel]
    caixa(f"**{titulo}** · risco estimado {risco}/100")
    st.progress(risco / 100)

    tipo = ""
    if ia:
        if ia.tipo_golpe and "nenhum" not in ia.tipo_golpe.lower():
            tipo = texto_simples(ia.tipo_golpe, 60)
            st.markdown(f"**Tipo provável:** {desarmar(tipo)}")
        st.write(desarmar(ia.resumo))

    st.subheader("Texto lido no print" if r["so_print"] else "Onde estão os sinais")
    st.html(marcar(r["texto"], regras.sinais, ia.trechos_suspeitos if ia else None))
    if regras.sinais or (ia and ia.trechos_suspeitos):
        st.caption("Vermelho: sinal forte · Amarelo: ponto de atenção")

    motivos = [f"**{s.titulo}:** {s.explicacao}" for s in regras.sinais]
    motivos += [desarmar(s) for s in (ia.sinais if ia else [])]
    if motivos:
        st.subheader("Por quê")
        st.markdown("\n".join(f"- {m}" for m in motivos))

    st.subheader("O que fazer agora")
    passos = ia.o_que_fazer if ia and ia.o_que_fazer else PASSOS_PADRAO[nivel]
    st.markdown("\n".join(f"{i}. {desarmar(p)}" for i, p in enumerate(passos, 1)))

    if regras.links:
        st.subheader("Links na mensagem")
        for link in regras.links:
            alerta = "; ".join(link.alertas) if link.alertas else \
                "nenhum alerta automático, mas confira o endereço com calma"
            st.markdown(f"- `{desarmar(link.url)}`: {alerta}")

    # voz (acessibilidade) e alerta para repassar à família
    fala = " ".join([FALA[nivel], f"Risco estimado: {risco} de 100.", ia.resumo if ia else
                     " ".join(s.explicacao for s in regras.sinais), "O que fazer agora.", *passos])
    coluna_voz, coluna_alerta = st.columns(2)
    with coluna_voz:
        botao_ouvir(fala)
    if nivel != "sem_sinais":
        tipo = tipo or (regras.sinais[0].titulo.lower() if regras.sinais else "mensagem suspeita")
        endereco = segredo("APP_URL")
        alerta = (f"⚠️ Cuidado: recebi uma mensagem com cara de golpe ({tipo}). Se chegar para você, "
                  "não clique em links, não pague e não passe nenhum código. Na dúvida, me ligue."
                  + (f" Dá para conferir mensagens suspeitas em {endereco}" if endereco else ""))
        coluna_alerta.link_button("📣 Avisar a família no WhatsApp", f"https://wa.me/?text={quote(alerta)}",
                                  width="stretch")
        st.info("Já pagou, clicou ou passou algum dado? Veja a aba **🆘 Já caí no golpe**.")

    if r["ocultos"] and r["modelo"]:
        st.caption(f"🔒 Privacidade: antes de enviar o texto à IA, escondemos {resumo_ocultos(r['ocultos'])}.")
    if r["modelo"]:
        st.caption(f"Análise combinada: regras locais + IA ({r['modelo']}).")
    else:
        st.caption("Análise feita só com as regras locais, sem IA: nada saiu deste servidor.")


def aba_analisar() -> None:
    st.selectbox("Quer testar? Escolha um exemplo fictício:", list(EXEMPLOS), key="exemplo",
                 on_change=usar_exemplo)
    texto = st.text_area("Mensagem recebida", key="texto", height=170, max_chars=4000,
                         placeholder="Cole aqui a mensagem do WhatsApp, SMS ou e-mail…")
    arquivo = st.file_uploader("Ou envie um print da conversa (opcional)",
                               type=["png", "jpg", "jpeg", "webp"])
    st.caption("🔒 CPF, cartão, telefone e e-mail no texto são escondidos antes de irem para a IA (Google "
               "Gemini). Prints vão inteiros: não envie imagens com senhas ou documentos. Nada é armazenado.")
    if st.button("Analisar", type="primary"):
        aviso = analisar(texto, arquivo)
        if aviso:
            st.warning(aviso)
    if "resultado" in st.session_state:
        mostrar_resultado(st.session_state.resultado)


# ------------------------------------------------------- aba 2: treinar o olhar

def novo_treino() -> None:
    itens = base_rotulada()
    golpes = [m["id"] for m in itens if m["rotulo"] == "golpe"]
    legitimas = [m["id"] for m in itens if m["rotulo"] == "legitima"]
    ids = random.sample(golpes, 5) + random.sample(legitimas, PERGUNTAS_POR_RODADA - 5)
    random.shuffle(ids)
    st.session_state.treino = {"ids": ids, "i": 0, "acertos": 0, "resposta": None}


def responder(resposta: str, correta: str) -> None:
    treino = st.session_state.treino
    treino["resposta"] = resposta
    treino["acertos"] += resposta == correta


def proxima() -> None:
    st.session_state.treino["i"] += 1
    st.session_state.treino["resposta"] = None


def aba_treinar() -> None:
    st.subheader("Você reconhece um golpe?")
    treino = st.session_state.get("treino")
    if not treino:
        st.write(f"São {PERGUNTAS_POR_RODADA} mensagens fictícias, inspiradas em golpes que circulam no Brasil. "
                 "Para cada uma, diga se é golpe ou não. Depois de responder, você vê onde estavam os sinais.")
        st.button("Começar", type="primary", on_click=novo_treino)
        return

    total = len(treino["ids"])
    if treino["i"] >= total:
        acertos = treino["acertos"]
        st.metric("Seu resultado", f"{acertos} de {total}")
        st.write("Olhar treinado! Agora ajude quem ainda não tem esse olhar." if acertos >= total - 1 else
                 "Bom caminho. Os golpes mudam o tempo todo: vale treinar de novo." if acertos >= total // 2 else
                 "Os golpes são feitos para enganar mesmo. Treine mais uma rodada e repare nos sinais marcados.")
        desafio = (f"Acertei {acertos} de {total} no treino do Golpe ou Não? Você reconhece um golpe?"
                   + (f" {segredo('APP_URL')}" if segredo("APP_URL") else ""))
        coluna_a, coluna_b = st.columns(2)
        coluna_a.button("Jogar de novo", type="primary", on_click=novo_treino, width="stretch")
        coluna_b.link_button("📣 Desafiar alguém no WhatsApp", f"https://wa.me/?text={quote(desafio)}",
                             width="stretch")
        return

    item = next(m for m in base_rotulada() if m["id"] == treino["ids"][treino["i"]])
    st.progress(treino["i"] / total, text=f"Mensagem {treino['i'] + 1} de {total} · acertos: {treino['acertos']}")
    if treino["resposta"] is None:
        st.html(marcar(item["texto"]))
        coluna_a, coluna_b = st.columns(2)
        coluna_a.button("🚨 É golpe", on_click=responder, args=("golpe", item["rotulo"]), width="stretch")
        coluna_b.button("✅ Não é golpe", on_click=responder, args=("legitima", item["rotulo"]), width="stretch")
        return

    regras = analisar_regras(item["texto"])
    gabarito = "É golpe" if item["rotulo"] == "golpe" else "Não é golpe"
    if treino["resposta"] == item["rotulo"]:
        st.success(f"**Acertou!** {gabarito} ({item['tipo'].lower()}).")
    else:
        st.error(f"**Errou.** {gabarito} ({item['tipo'].lower()}).")
    st.html(marcar(item["texto"], regras.sinais))
    st.markdown(f"💡 {item['licao']}")
    if regras.sinais:
        st.caption("Sinais que o detector encontrou: " + ", ".join(s.titulo.lower() for s in regras.sinais) + ".")
    elif item["rotulo"] == "golpe":
        st.caption("As regras automáticas não pegaram este: é o tipo de golpe sutil em que a IA e a sua "
                   "atenção fazem a diferença.")
    st.button("Próxima →" if treino["i"] + 1 < total else "Ver resultado", type="primary", on_click=proxima)


# ------------------------------------------------------- aba 3: já caí no golpe

def aba_socorro() -> None:
    st.subheader("Caiu no golpe? Aja nesta ordem")
    st.write("Golpes são feitos por profissionais e enganam gente de toda idade e escolaridade. "
             "O que importa agora é agir rápido.")
    situacao = st.radio("O que aconteceu?", list(SITUACOES))
    for numero, passo in enumerate(SITUACOES[situacao], 1):
        st.checkbox(passo, key=f"socorro-{situacao}-{numero}")
    st.caption("Sobre o MED do Pix: prazo de até 80 dias e contestação pelo aplicativo do banco, conforme o "
               "Guia do MED do Banco Central do Brasil. Este guia é informativo e não substitui o "
               "atendimento do seu banco nem da polícia.")


# ----------------------------------------------------------------------- página

st.title("🛡️ Golpe ou Não?")
st.write("Recebeu uma mensagem estranha? Cole o texto ou envie um print. Em segundos você vê **onde** "
         "estão os sinais de golpe, explicados em português simples, antes de clicar ou pagar.")

aba_1, aba_2, aba_3 = st.tabs(["🔎 Analisar mensagem", "🎯 Treinar o olhar", "🆘 Já caí no golpe"])
with aba_1:
    aba_analisar()
with aba_2:
    aba_treinar()
with aba_3:
    aba_socorro()

with st.expander("Como funciona"):
    st.markdown(
        "1. **Regras automáticas** rodam aqui mesmo, sem IA: reconhecem 16 tipos de sinal (pressa, pedido "
        "de Pix ou de código, falso parente, falsa central…), analisam cada link (encurtador, domínio que "
        "imita marca, letras trocadas) e percebem texto disfarçado com caracteres invisíveis ou de outro "
        "alfabeto.\n"
        "2. **Uma IA** (Google Gemini) lê o texto ou o print e explica o contexto em linguagem simples. Antes "
        "disso, CPF, cartão, telefone e e-mail são escondidos. Instruções escondidas na mensagem são "
        "ignoradas e contam como sinal de golpe.\n"
        "3. **Os dois resultados são combinados.** Se qualquer um encontra um sinal forte, o alerta "
        "prevalece. Se a IA cair, as regras seguem funcionando sozinhas.\n\n"
        "Os links aparecem 'desarmados' (hxxp, [.]) para ninguém clicar sem querer."
    )
st.caption("Hack Brasil 2026 · trilha Cibersegurança · É uma ajuda, não uma garantia: "
           "na dúvida, confirme por outro canal.")
