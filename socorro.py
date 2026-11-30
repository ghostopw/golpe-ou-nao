"""Conteúdo da aba "Já caí no golpe": o que fazer em cada situação, em ordem de urgência.

Sobre o MED (Mecanismo Especial de Devolução do Pix), segundo o Banco Central: o pedido pode ser
feito em até 80 dias da transação e, desde 1º de outubro de 2025, todo banco precisa oferecer a
contestação dentro do próprio aplicativo, na área Pix.
Fonte: https://www.bcb.gov.br/content/estabilidadefinanceira/pix/Guia_MED.pdf
"""

SITUACOES = {
    "Fiz um Pix ou transferência": [
        "**Agora:** abra o aplicativo do seu banco, entre na área Pix, ache a transação e toque em "
        "**contestar** (ou \"reportar golpe\"). Isso aciona o **MED**, o mecanismo do Banco Central para "
        "tentar devolver o dinheiro. Todo banco é obrigado a ter essa opção no aplicativo.",
        "O prazo é de **até 80 dias**, mas cada minuto conta: o dinheiro só volta se ainda estiver na "
        "conta que recebeu.",
        "Se não achar a opção, ligue para o banco pelo número que está **no verso do seu cartão**.",
        "Registre um **boletim de ocorrência** na delegacia virtual do seu estado.",
        "Guarde as provas: prints da conversa, comprovante, número e chave Pix de quem recebeu.",
        "Cuidado com o segundo golpe: ninguém cobra **taxa para recuperar** seu dinheiro.",
    ],
    "Passei senha, código ou dados do cartão": [
        "**Agora:** bloqueie o cartão pelo aplicativo do banco.",
        "Troque a senha do banco e do e-mail, começando pelo e-mail (é por ele que se recuperam as outras contas).",
        "Ligue para o banco pelo número **do verso do cartão** e conte o que aconteceu.",
        "Ative a verificação em duas etapas nas suas contas.",
        "Acompanhe o extrato nos próximos dias e conteste qualquer compra que não reconhecer.",
        "Registre um boletim de ocorrência.",
    ],
    "Cliquei num link ou instalei um aplicativo": [
        "**Agora:** se alguém está controlando seu celular, desligue o Wi-Fi e os dados móveis.",
        "Desinstale o aplicativo que pediram para instalar (AnyDesk, TeamViewer, \"módulo de segurança\"…).",
        "De **outro aparelho**, troque as senhas do banco e do e-mail.",
        "Avise o banco pelo número do verso do cartão e peça para revisarem os acessos recentes.",
        "Se digitou dados numa página, trate como se tivesse passado esses dados: veja a situação acima.",
    ],
    "Clonaram ou roubaram meu WhatsApp": [
        "**Agora:** avise família e amigos por outro canal (ligação, outra rede) para ninguém mandar dinheiro.",
        "Reinstale o WhatsApp e peça um novo código por SMS: ao entrar, quem estava na sua conta é desconectado.",
        "Ative a **confirmação em duas etapas** (Configurações → Conta → Confirmação em duas etapas).",
        "Se não conseguir entrar, escreva para support@whatsapp.com pedindo a desativação da conta, com seu "
        "número no formato internacional (+55…).",
        "Registre um boletim de ocorrência: ele ajuda quem recebeu pedidos em seu nome.",
    ],
    "Enviei foto de documento ou do cartão": [
        "Se foi o cartão: bloqueie pelo aplicativo do banco e peça um novo.",
        "Registre um boletim de ocorrência: é a sua prova se abrirem contas ou dívidas no seu nome.",
        "Consulte o **Registrato**, do Banco Central, para ver contas e empréstimos abertos no seu CPF.",
        "Desconfie de contatos \"do banco\" nos próximos dias: quem tem seus dados volta com um golpe mais convincente.",
    ],
}
