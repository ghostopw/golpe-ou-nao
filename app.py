"""Golpe ou Não? — interface (Streamlit). Três abas: analisar, treinar o olhar e socorro."""
from __future__ import annotations

import json
import os
import random
import re
from pathlib import Path
from urllib.parse import quote

import streamlit as st

import visual
from destaque import marcar
from detector import analisar_regras, combinar, faixa
from exemplos import EXEMPLOS
from ia import analisar_com_ia
from privacidade import mascarar
from privacidade import resumo as resumo_ocultos
from socorro import SITUACOES

st.set_page_config(page_title="Golpe ou Não? Veja onde está o golpe", page_icon="🛡️")

LIMITE_IMAGEM_MB = 5
LIMITE_POR_SESSAO = 30
PERGUNTAS_POR_RODADA = 8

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
<button id="b" style="font:700 1rem 'Atkinson Hyperlegible',system-ui,sans-serif;height:3rem;border-radius:.75rem;
border:1px solid #D8D2C4;background:#fff;color:#16181D;cursor:pointer;width:100%">🔊 Ouvir o resultado</button>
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
</script></body></html>""", height=54)


# -------------------------------------------------------------- aba 1: analisar

def usar_exemplo() -> None:
    escolhido = st.session_state.get("exemplo")
    if escolhido:
        st.session_state.texto = EXEMPLOS[escolhido]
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
        with st.spinner("Lendo a mensagem…"):
            try:
                ia, modelo = ia_com_cache(texto_para_ia, imagem, mime)
            except Exception as erro:
                print(f"[IA indisponível] {erro}")  # aparece nos logs do Streamlit Cloud

    if imagem and not texto and ia is None:
        return "Não consegui ler o print agora. Tente colar o texto da mensagem."

    # as regras locais leem o texto original (ele não sai do servidor) e o que a IA leu no print.
    # Sem print, a transcrição da IA é ignorada: às vezes ela repete o próprio texto e duplicaria a mensagem.
    lido_no_print = ia.texto_extraido.strip() if ia and imagem else ""
    texto_total = "\n".join(t for t in (texto, lido_no_print) if t)
    regras = analisar_regras(texto_total)
    st.session_state.resultado = {
        "risco": combinar(regras.risco, ia.risco if ia else None), "regras": regras, "ia": ia,
        "modelo": modelo, "texto": texto_total, "ocultos": ocultos, "so_print": bool(imagem and not texto),
    }
    return None


def mostrar_resultado(r: dict) -> None:
    risco, regras, ia = r["risco"], r["regras"], r["ia"]
    nivel = faixa(risco)
    tipo = ""
    if ia and ia.tipo_golpe and "nenhum" not in ia.tipo_golpe.lower():
        tipo = texto_simples(ia.tipo_golpe, 60)
    st.html(visual.veredito(nivel, risco, tipo, ia.resumo if ia else ""))

    tem_marcas = bool(regras.sinais or (ia and ia.trechos_suspeitos))
    st.html(visual.secao("Texto lido no print" if r["so_print"] else "Onde estão os sinais")
            + visual.conversa(marcar(r["texto"], regras.sinais, ia.trechos_suspeitos if ia else None), tem_marcas))

    sinais_ia = ia.sinais if ia else []
    if regras.sinais or sinais_ia:
        st.html(visual.secao("Por quê") + visual.sinais(regras.sinais, sinais_ia))

    passos = ia.o_que_fazer if ia and ia.o_que_fazer else PASSOS_PADRAO[nivel]
    st.html(visual.secao("O que fazer agora") + visual.passos(passos))

    if regras.links:
        st.html(visual.secao("Links na mensagem") + visual.links(regras.links))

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
        coluna_alerta.link_button("Avisar a família no WhatsApp", f"https://wa.me/?text={quote(alerta)}",
                                  icon=":material/campaign:", width="stretch")
        st.info("Já pagou, clicou ou passou algum dado? Abra a aba **Já caí no golpe**, aqui em cima.",
                icon=":material/sos:")

    notas = []
    if r["ocultos"] and r["modelo"]:
        notas.append(f"Privacidade: antes de enviar o texto à IA, escondemos {resumo_ocultos(r['ocultos'])}.")
    notas.append(f"Análise combinada: regras locais + IA ({r['modelo']})." if r["modelo"] else
                 "Análise feita só com as regras locais, sem IA: nada saiu deste servidor.")
    st.caption(" ".join(notas))


def aba_analisar() -> None:
    st.pills("Não tem uma mensagem agora? Teste com um exemplo fictício:", list(EXEMPLOS), key="exemplo",
             on_change=usar_exemplo)
    texto = st.text_area("Mensagem que você recebeu", key="texto", height=170, max_chars=4000,
                         placeholder="Cole aqui a mensagem do WhatsApp, SMS ou e-mail…")
    with st.expander("Prefere enviar um print da conversa?", icon=":material/photo_camera:"):
        arquivo = st.file_uploader("Print da conversa", type=["png", "jpg", "jpeg", "webp"],
                                   label_visibility="collapsed")
        st.caption("Prints vão inteiros para a IA: não envie imagens com senhas ou documentos.")
    if st.button("Analisar mensagem", type="primary", icon=":material/search:", width="stretch"):
        aviso = analisar(texto, arquivo)
        if aviso:
            st.warning(aviso)
    st.caption("CPF, cartão, telefone e e-mail no texto são escondidos antes de irem para a IA (Google Gemini). "
               "Nada é armazenado.")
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
    treino = st.session_state.get("treino")
    if not treino:
        st.html(visual.secao("Você reconhece um golpe?"))
        st.write(f"São {PERGUNTAS_POR_RODADA} mensagens fictícias, inspiradas em golpes que circulam no Brasil. "
                 "Para cada uma, diga se é golpe ou não. Depois de responder, você vê onde estavam os sinais.")
        st.button("Começar o treino", type="primary", icon=":material/play_arrow:", on_click=novo_treino)
        return

    total = len(treino["ids"])
    if treino["i"] >= total:
        acertos = treino["acertos"]
        mensagem = ("Olhar treinado! Agora ajude quem ainda não tem esse olhar." if acertos >= total - 1 else
                    "Bom caminho. Os golpes mudam o tempo todo: vale treinar de novo." if acertos >= total // 2 else
                    "Os golpes são feitos para enganar mesmo. Treine mais uma rodada e repare nos sinais marcados.")
        st.html(visual.resultado_final(acertos, total, mensagem))
        desafio = (f"Acertei {acertos} de {total} no treino do Golpe ou Não? Você reconhece um golpe?"
                   + (f" {segredo('APP_URL')}" if segredo("APP_URL") else ""))
        coluna_a, coluna_b = st.columns(2)
        coluna_a.button("Jogar de novo", type="primary", icon=":material/replay:", on_click=novo_treino,
                        width="stretch")
        coluna_b.link_button("Desafiar alguém no WhatsApp", f"https://wa.me/?text={quote(desafio)}",
                             icon=":material/campaign:", width="stretch")
        return

    item = next(m for m in base_rotulada() if m["id"] == treino["ids"][treino["i"]])
    st.html(visual.placar(treino["i"], total, treino["acertos"]))
    if treino["resposta"] is None:
        st.html(visual.secao("Esta mensagem é golpe?") + visual.conversa(marcar(item["texto"])))
        coluna_a, coluna_b = st.columns(2)
        coluna_a.button("É golpe", key="resposta-golpe", icon=":material/warning:", on_click=responder,
                        args=("golpe", item["rotulo"]), width="stretch")
        coluna_b.button("Não é golpe", key="resposta-legitima", icon=":material/check_circle:", on_click=responder,
                        args=("legitima", item["rotulo"]), width="stretch")
        return

    regras = analisar_regras(item["texto"])
    resposta_certa = f"{'É golpe' if item['rotulo'] == 'golpe' else 'Não é golpe'}: {item['tipo'].lower()}."
    if regras.sinais:
        detalhe = "Sinais que o detector encontrou: " + ", ".join(s.titulo.lower() for s in regras.sinais) + "."
    elif item["rotulo"] == "golpe":
        detalhe = ("As regras automáticas não pegaram este: é o tipo de golpe sutil em que a IA e a sua "
                   "atenção fazem a diferença.")
    else:
        detalhe = ""
    st.html(visual.gabarito(treino["resposta"] == item["rotulo"], resposta_certa)
            + visual.conversa(marcar(item["texto"], regras.sinais), bool(regras.sinais))
            + visual.licao(item["licao"], detalhe))
    st.button("Próxima mensagem" if treino["i"] + 1 < total else "Ver meu resultado", type="primary",
              icon=":material/arrow_forward:", on_click=proxima)


# ------------------------------------------------------- aba 3: já caí no golpe

def aba_socorro() -> None:
    st.html(visual.secao("Caiu no golpe? Aja nesta ordem"))
    st.write("Golpes são feitos por profissionais e enganam gente de toda idade e escolaridade. "
             "O que importa agora é agir rápido.")
    situacao = st.radio("O que aconteceu?", list(SITUACOES))
    st.html(visual.secao("Marque cada passo que você já fez"))
    for numero, passo in enumerate(SITUACOES[situacao], 1):
        st.checkbox(passo, key=f"socorro-{situacao}-{numero}")
    st.caption("Sobre o MED do Pix: prazo de até 80 dias e contestação pelo aplicativo do banco, conforme o "
               "Guia do MED do Banco Central do Brasil. Este guia é informativo e não substitui o "
               "atendimento do seu banco nem da polícia.")


# ----------------------------------------------------------------------- página

st.html(visual.CSS)
st.html(visual.topo())

aba_1, aba_2, aba_3 = st.tabs([":material/search: Analisar",":material/school: Treinar",
                               ":material/sos: Já caí no golpe"])
with aba_1:
    aba_analisar()
with aba_2:
    aba_treinar()
with aba_3:
    aba_socorro()

st.html(visual.secao("Como funciona por dentro") + visual.como_funciona() + visual.rodape())
