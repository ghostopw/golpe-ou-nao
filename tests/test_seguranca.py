"""Testes das proteções do próprio app: privacidade, saída segura e a base de avaliação."""
from avaliar import avaliar, carregar
from destaque import localizar, marcar
from detector import analisar_regras
from privacidade import mascarar, resumo


def test_dados_pessoais_sao_escondidos_antes_da_ia():
    texto, contagem = mascarar("CPF 123.456.789-09, cartão 4111 1111 1111 1111, fone (61) 99999-8888")
    assert "123.456" not in texto and "4111" not in texto and "99999" not in texto
    assert contagem == {"CPF": 1, "cartão": 1, "telefone": 1}
    assert resumo(contagem)


def test_mascara_preserva_valores_datas_e_dominio_do_email():
    texto, contagem = mascarar("Compra de R$ 2.399,00 em 30/11 às 10:45, cartão final 4821")
    assert texto == "Compra de R$ 2.399,00 em 30/11 às 10:45, cartão final 4821" and not contagem
    assert mascarar("suporte@banco-falso.xyz")[0] == "***@banco-falso.xyz"


def test_html_da_mensagem_e_escapado():
    saida = marcar('<script>alert(1)</script> faça um pix <img src=x onerror="x">',
                   analisar_regras("faça um pix").sinais)
    assert "<script" not in saida and "<img" not in saida
    assert "&lt;script&gt;" in saida


def test_destaque_marca_o_trecho_certo():
    texto = "Oi! Faça um Pix agora."
    saida = marcar(texto, analisar_regras(texto).sinais)
    assert ">Pix</mark>" in saida


def test_trechos_da_ia_sao_achados_sem_depender_de_maiusculas():
    assert localizar("Pague a TAXA  de liberação hoje", ["taxa de liberação"]) == [(8, 26)]
    assert localizar("texto qualquer", ["não existe aqui", ""]) == []


def test_base_rotulada_e_valida():
    itens = carregar()
    assert len({m["id"] for m in itens}) == len(itens)
    assert all(m["rotulo"] in ("golpe", "legitima") and m["texto"] and m["licao"] for m in itens)


def test_detector_nao_regride_na_base():
    """Trava de qualidade: se uma mudança nas regras piorar a detecção, o CI acusa."""
    r = avaliar()
    assert r["recall"] >= 0.90
    assert r["precisao"] >= 0.90
    assert r["legitimas_fortes"] == 0  # nenhuma mensagem legítima pode sair como "golpe"
