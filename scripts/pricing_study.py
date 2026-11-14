"""Estudo de preços da Luvela: quanto custa atender um cliente, quanto sobra e quantos clientes pagam as contas.

Só biblioteca padrão. Não lê banco, .env nem a internet: todo número de entrada está nas constantes abaixo, cada uma
com a origem (MEDIDO no projeto, PUBLICADO por alguém com a data em que lemos, DERIVADO por conta, ou PREMISSA nossa).
Não muda nenhum plano nem preço do app: é um estudo. O texto para o Luiz está em docs/PRECOS_ESTUDO.md, que repete
exatamente as tabelas que este script imprime. A opção G (seção 11) é a recomendação final de 13/11/2026: uma escada
só por clientes atendidos no mês, com a entrada "Luvela MEI" e as mensagens para clientes repassadas pelo custo. As
opções A a F (seções 8 a 10) ficam como histórico e continuam imprimindo os mesmos números de antes.

    .venv/Scripts/python.exe -X utf8 scripts/pricing_study.py
    .venv/Scripts/python.exe -X utf8 scripts/pricing_study.py > saida.txt   (a saída sai em UTF-8 também redirecionada)

Para testar outra hipótese, troque a constante e rode de novo (por exemplo FX_PTAX, PERDAS_MENSAL ou FIXOS).
"""

from __future__ import annotations

import math
import sys

# No Windows, a saída redirecionada para arquivo usa a página de código do sistema e quebra nos acentos e no "→".
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# =====================================================================================================================
# 1. Câmbio
# =====================================================================================================================
FX_PTAX = 5.6143  # PUBLICADO: Banco Central, PTAX venda de 12/11/2026 (olinda.bcb.gov.br, CotacaoDolarPeriodo), lido 13/11/2026
IOF_CARTAO_EXTERIOR = 0.035  # PUBLICADO: IOF de 3,5% em compra internacional no cartão (Decreto 12.466/2025, gov.br), lido 13/11/2026
FX = FX_PTAX * (1 + IOF_CARTAO_EXTERIOR)  # DERIVADO: o real que sai por cada dólar pago à Anthropic e ao Deepgram (5,81)
FX_PROJETO = 5.49  # MEDIDO no código: app/services/business/pricing.py BRL_PER_USD (R$ 5,30 + IOF), mais baixo que o de hoje
FX_CENARIOS = [FX_PROJETO, FX, 6.50, 7.00]  # PREMISSA: dólar do código, de hoje, e dois dólares mais caros

# =====================================================================================================================
# 2. Custo de IA por cliente por mês, em US$ (DERIVADO do modelo do projeto, calibrado nas 59 linhas de ai_usage de
#    09 a 13/11/2026 de 3 contas de teste; os perfis de uso "típico" são PREMISSA, não há cliente pagante ainda)
# =====================================================================================================================
OVERHEAD_NAO_MEDIDO = 0.03  # PREMISSA do modelo do projeto: 3% de chamadas que não entram no medidor
RESERVA_SEGUNDO_PLANO_USD = 0.64  # DERIVADO: vigia + sono + revisão semanal (fase 2) x 1,2, onboarding/12 e parte do aquecimento
CORTESIA = 0.05  # MEDIDO no código: spend.COURTESY_PERCENT, falhas ficam por conta da Luvela até 5% do incluído
FAIXA_ECONOMICA = 0.15  # MEDIDO no código: plans.ECONOMY_BAND_PERCENT, Pro e Studio seguem no Haiku até 115%

# Quanto da "lua" (o uso de IA incluído no plano) cada plano dá por mês, em US$ (MEDIDO: plans.PLAN_ALLOWANCE_MICRO_USD).
# "essencial" não existe no app: é a PREMISSA da opção C (metade do Pro).
LUA_USD = {"gratis": 0.05, "essencial": 1.50, "pro": 3.00, "studio": 5.25}

# Gasto típico da lua (US$), DERIVADO do perfil típico do modelo: Pro 150 mensagens, 30 min de voz, 40 notas,
# 2 pensamentos longos e 1 releitura do site (54% da lua); Studio o dobro de quase tudo (59%). O Essencial usa a mesma
# fração do Pro (PREMISSA).
FRACAO_TIPICA_PRO = 1.63 / 3.00
LUA_TIPICA_USD = {"gratis": 0.028, "essencial": LUA_USD["essencial"] * FRACAO_TIPICA_PRO, "pro": 1.63, "studio": 3.09}
GRATIS_SEGUNDO_PLANO_USD = 0.026  # DERIVADO: vigia + sono semanal do Grátis, com 20% de folga
GRATIS_ONBOARDING_USD = 0.19  # DERIVADO: leitura do site + estudo inicial, uma vez por conta grátis

# Carrosséis do Studio, fora da lua (DERIVADO): típico 9 Opus + 3 Fable; cheio 15 Opus + 5 Fable (quota.PLAN_LIMITS)
CARROSSEIS_USD = {"tipico": 1.42, "cheio": 2.37}


def ia_usd(plano: str, uso: str) -> float:
    """Custo de IA de um cliente num mês (US$): lua + carrosséis + segundo plano."""
    if plano == "gratis":
        if uso == "tipico":
            return LUA_TIPICA_USD["gratis"] + GRATIS_SEGUNDO_PLANO_USD
        return LUA_USD["gratis"] * (1 + CORTESIA) + GRATIS_SEGUNDO_PLANO_USD  # o Grátis para em 100%
    carrossel = CARROSSEIS_USD[uso] if plano == "studio" else 0.0
    if uso == "tipico":
        return (LUA_TIPICA_USD[plano] + carrossel) * (1 + OVERHEAD_NAO_MEDIDO) + RESERVA_SEGUNDO_PLANO_USD
    lua = LUA_USD[plano]
    return lua * (1 + FAIXA_ECONOMICA) + lua * CORTESIA + carrossel + RESERVA_SEGUNDO_PLANO_USD


# =====================================================================================================================
# 3. WhatsApp (ainda não ligado: tudo aqui é projeção)
# =====================================================================================================================
IA_POR_ATENDIMENTO_USD = 0.0081  # DERIVADO do modelo do projeto: 6 respostas, Haiku com 10% subindo ao Sonnet, 25% com áudio
META_POR_MENSAGEM = 0.035  # PUBLICADO: Meta, tabela em BRL de 1/10/2026 (serviço e utilidade R$ 0,035), lida no PDF em 08/11/2026; reaberta em 13/11/2026 sem sucesso (nao confirmado hoje; US$ 0,0068 conferido)
META_SERVICO_GRATIS = 1000  # PUBLICADO: Meta, 1.000 mensagens de serviço grátis por número por mês desde 1/10/2026

# PREMISSA (nossa): volume de um pequeno negócio. atendimentos/mês, mensagens do robô por atendimento, avisos e cobranças
NIVEIS_WHATSAPP = {
    "nenhum": (0, 0, 0),
    "leve": (300, 4, 80),  # 10 conversas por dia
    "moderado": (750, 5, 400),  # 25 por dia
    "intenso": (1500, 6, 800),  # 50 por dia
}


def meta_brl(nivel: str) -> float:
    """Conta da Meta de um número num mês, em R$."""
    atend, msgs, utilidade = NIVEIS_WHATSAPP[nivel]
    servico = atend * msgs
    return (max(0, servico - META_SERVICO_GRATIS) + utilidade) * META_POR_MENSAGEM


def atendimentos(nivel: str) -> int:
    return NIVEIS_WHATSAPP[nivel][0]


# =====================================================================================================================
# 4. Cobrança, nota e perdas
# =====================================================================================================================
ASAAS_PIX = 1.59  # PUBLICADO: asaas.com/precos-e-taxas, Pix ou boleto R$ 1,59 (lido 13/11/2026)
ASAAS_CARTAO_FIXO = 0.49  # PUBLICADO: idem, cartão em assinatura R$ 0,49 + 2,99%
ASAAS_CARTAO_PCT = 0.0299
FATIA_PIX = 0.70  # PREMISSA do projeto (pesquisa 08): 70% pagam por Pix ou boleto, 30% no cartão
NFSE = 0.49  # PUBLICADO: Asaas, R$ 0,49 por nota (o emissor nacional do governo é grátis, mas pede integração)
PERDAS_MENSAL = 0.02  # PREMISSA: 2% da receita perdida em calote, estorno e reembolso no plano mensal
PERDAS_ANUAL = 0.01  # PREMISSA: 1% no anual pago adiantado


def taxa_pagamento(valor: float) -> float:
    return FATIA_PIX * ASAAS_PIX + (1 - FATIA_PIX) * (ASAAS_CARTAO_FIXO + ASAAS_CARTAO_PCT * valor)


# =====================================================================================================================
# 5. Impostos (quem decide o regime é o contador)
# =====================================================================================================================
# PUBLICADO: LC 123/2006 art. 18 (planalto.gov.br); tabelas de valorfinal.com.br/tabela-simples-nacional-2026
# (atualizada 30/10/2026), lidas 13/11/2026. (teto da faixa em R$ por 12 meses, alíquota nominal, parcela a deduzir)
ANEXO_III = [(180_000, 0.06, 0), (360_000, 0.112, 9_360), (720_000, 0.135, 17_640),
             (1_800_000, 0.16, 35_640), (3_600_000, 0.21, 125_640), (4_800_000, 0.33, 648_000)]
ANEXO_V = [(180_000, 0.155, 0), (360_000, 0.18, 4_500), (720_000, 0.195, 9_900),
           (1_800_000, 0.205, 17_100), (3_600_000, 0.23, 62_100), (4_800_000, 0.305, 540_000)]
FATOR_R = 0.28  # PUBLICADO: LC 123 art. 18 §5-J, folha (com pró-labore) de 28% da receita ou mais leva ao Anexo III
INSS_PRO_LABORE = 0.11  # PUBLICADO (conhecido): 11% do sócio sobre o pró-labore; o teto do INSS não foi verificado
CUSTO_FATOR_R = FATOR_R * INSS_PRO_LABORE  # DERIVADO: 3,08% da receita para manter o pró-labore mínimo do Fator R


def aliquota_efetiva(rbt12: float, anexo: list) -> float:
    """Alíquota efetiva do Simples para a receita dos últimos 12 meses."""
    if rbt12 <= 0:
        return anexo[0][1]
    for teto, nominal, deduzir in anexo:
        if rbt12 <= teto:
            return max(anexo[0][1], (rbt12 * nominal - deduzir) / rbt12)
    teto, nominal, deduzir = anexo[-1]
    return (rbt12 * nominal - deduzir) / rbt12


# =====================================================================================================================
# 6. Infra que cresce com o número de contas, e as contas grátis
# =====================================================================================================================
INFRA_POR_PAGANTE = 2.00  # PREMISSA: disco, e-mail, backup e ~R$ 0,70 de avisos ao dono pelo WhatsApp da Luvela
GRATIS_POR_PAGANTE = 3  # PREMISSA: 3 contas grátis abertas para cada conta paga
INFRA_POR_GRATIS = 0.50  # PREMISSA
VIDA_GRATIS_MESES = 3  # PREMISSA: uma conta grátis dura 3 meses, então o onboarding dela divide por 3

# =====================================================================================================================
# 7. Custos fixos do mês (três níveis). Itens "EXEMPLO" não foram pesquisados: o Luiz troca pelo valor dele.
# =====================================================================================================================
IA_FIXA_USD = 26.50 + 4.91  # DERIVADO: aquecimento do cache no piloto (US$ 26,50) + 1 rodada paga de avaliação por mês (US$ 4,91)
HOSPEDAGEM_MINIMA = 42.99 + 49.00 + 40 / 12  # PUBLICADO: Hostinger KVM 2 R$ 42,99 (24 meses) + 1 Google Workspace R$ 49 + domínio R$ 40/ano
HOSPEDAGEM_CONFORTAVEL = 77.99 + 98.00 + 40 / 12 + (25 + 29 + 10 + 20) * FX  # PUBLICADO: KVM 2 na renovação, 2 caixas, domínio, Supabase, Sentry, UptimeRobot, Resend
CONTADOR_ENXUTO = 400.0  # EXEMPLO (não pesquisado)
CONTADOR = 600.0  # EXEMPLO (não pesquisado)
FERRAMENTAS = 300.0  # EXEMPLO: ferramentas de design, pesquisa e IA que o Luiz já paga (não pesquisado)
JURIDICO = 250.0  # EXEMPLO: termos, privacidade e LGPD divididos em 12 meses (não pesquisado)
AJUDA_SUPORTE = 3000.0  # EXEMPLO: alguém de meio período no suporte e no marketing (não pesquisado)

FIXOS = {
    "1 Enxuto": HOSPEDAGEM_MINIMA + IA_FIXA_USD * FX + CONTADOR_ENXUTO,
    "2 Empresa rodando": HOSPEDAGEM_CONFORTAVEL + IA_FIXA_USD * FX + CONTADOR + FERRAMENTAS + JURIDICO,
}
FIXOS["3 Com ajuda"] = FIXOS["2 Empresa rodando"] + AJUDA_SUPORTE
NIVEL_FIXO_BASE = "2 Empresa rodando"

# =====================================================================================================================
# 8. As opções de preço. Cada plano: (nome, preço mensal R$, chave de IA, nível de WhatsApp incluído)
#    WhatsApp incluído = o atendimento por IA vai até aquele número de atendimentos no mês. A conta da Meta é paga
#    pelo próprio negócio (número no nome dele), exceto na tabela "e se a Luvela pagar a Meta".
# =====================================================================================================================
MESES_ANUAL = 10  # MEDIDO no código: plans.ANNUAL_MONTHS_FREE = 2, o anual custa 10 mensalidades
OPCOES = {
    "A": ("A. Manter R$ 97 / R$ 197, sem WhatsApp", [
        ("Pro", 97.0, "pro", "nenhum"), ("Studio", 197.0, "studio", "nenhum")]),
    "B": ("B. R$ 127 / R$ 247 com WhatsApp", [
        ("Pro", 127.0, "pro", "leve"), ("Studio", 247.0, "studio", "moderado")]),
    "C": ("C. Entrada R$ 59 + R$ 127 / R$ 247", [
        ("Essencial", 59.0, "essencial", "nenhum"), ("Pro", 127.0, "pro", "leve"),
        ("Studio", 247.0, "studio", "moderado")]),
    "D": ("D. Fundador: R$ 97 / R$ 197 com o WhatsApp de B", [
        ("Pro", 97.0, "pro", "leve"), ("Studio", 197.0, "studio", "moderado")]),
}
# PREMISSA: como os pagantes se dividem entre os planos (na ordem dos planos da opção)
MIXES = {
    "A": {"Mix 1": [0.7, 0.3], "Mix 2": [0.9, 0.1]},
    "B": {"Mix 1": [0.7, 0.3], "Mix 2": [0.9, 0.1]},
    "C": {"Mix 1": [0.3, 0.5, 0.2], "Mix 2": [0.6, 0.3, 0.1]},
    "D": {"Mix 1": [0.7, 0.3], "Mix 2": [0.9, 0.1]},
}
USO_WHATSAPP_TIPICO = 0.5  # PREMISSA: no mês típico o cliente usa metade dos atendimentos incluídos
CLIENTES = [20, 50, 100, 300]

# =====================================================================================================================
# 9. Opção E: tudo incluso, pelo número de clientes atendidos no mês (a régua de arrastar). Estudo de 13/11/2026.
#    A unidade da régua é "clientes atendidos no mês": pessoas diferentes que falaram com a empresa pelo WhatsApp no
#    mês (contamos pelo número de telefone de quem mandou mensagem). Cada degrau inclui o assistente do dono com a lua
#    do Pro. Marketing (modelos de propaganda, R$ 0,32 cada) nunca está incluso.
# =====================================================================================================================
CONVERSAS_POR_CLIENTE = 1.2  # PREMISSA: parte dos clientes volta a falar no mesmo mês (1 em cada 5)
RESPOSTAS_POR_CONVERSA = 5  # PREMISSA: 5 balões da Luvela por conversa (pesquisa 10, seção 4.2); o cliente manda outros 5
LEMBRETES_POR_CLIENTE = 1.0  # PREMISSA: 1 modelo de utilidade por cliente (lembrete ou confirmação de horário)
COBRANCAS_POR_CLIENTE = 0.3  # PREMISSA: 3 em cada 10 clientes recebem um aviso de pagamento (modelo de utilidade)
FATIA_JANELA_GRATIS = 0.10  # PREMISSA: 10% das conversas vêm de anúncio de clique para o WhatsApp (janela grátis de 7 dias)
NUMEROS_POR_EMPRESA = 1  # PREMISSA: um número de WhatsApp por empresa (as 1.000 grátis são por número)
IA_POR_RESPOSTA_USD = IA_POR_ATENDIMENTO_USD / 6  # DERIVADO: a projeção de US$ 0,0081 é para 6 respostas
META_USD_POR_MENSAGEM = 0.0068  # PUBLICADO: Meta, serviço e utilidade no Brasil (tabela da Bird, bird.com/pricing/whatsapp/br), lido 13/11/2026
BIRD_USD_POR_ENVIADA = 0.005  # PUBLICADO: Bird, taxa por mensagem enviada em toda categoria, inclusive as grátis da Meta, lido 13/11/2026
INFRA_WA_POR_MIL = 0.50  # PREMISSA: R$ por mil mensagens (entrada e saída) guardadas, processadas e com webhook
MARGEM_ALVO = 0.60  # PREMISSA (decisão de 09/11): quem usa o degrau inteiro e a lua inteira ainda deixa 60%
DEGRAUS = [100, 200, 300, 500, 750, 1000, 1500, 2000]  # PREMISSA: os pontos onde a régua para
CURVA = [50, 100, 200, 300, 500, 750, 1000, 1500, 2000, 3000]
# PREMISSA: como os pagantes se espalham pelos degraus (para o ponto de equilíbrio da opção E)
MIX_DEGRAUS = {100: 0.30, 200: 0.25, 300: 0.20, 500: 0.12, 750: 0.07, 1000: 0.04, 1500: 0.01, 2000: 0.01}
CONVERSA_CENARIOS = [  # (rótulo, conversas por cliente, respostas por conversa), PREMISSA
    ("base (1,2 conversa, 5 respostas)", 1.2, 5),
    ("mais conversa (1,5 conversa, 6 respostas)", 1.5, 6),
    ("tagarela (2 conversas, 8 respostas)", 2.0, 8),
]

# =====================================================================================================================
# 10. Opção F (decidida pelo Luiz em 13/11/2026): uma conta só, da Luvela. A Meta fica inclusa e aparece para o dono como
#     "Mensagens para clientes". Cada degrau tem três linhas: o plano (os custos da própria Luvela com a margem alvo,
#     igual à E1), as mensagens para clientes (o que a Meta e o parceiro custam no topo do degrau, sem margem, só com
#     imposto, cartão, perdas e uma folga de risco) e o total. Parceiros e preços: docs/research/14-meta-inclusa-parceiros.md
# =====================================================================================================================
GUPSHUP_USD_POR_MENSAGEM = 0.001  # PUBLICADO: Gupshup, por modelo enviado e por mensagem de sessão enviada E recebida (gupshup.ai/channels/self-serve/whatsapp/pricing), lido 13/11/2026
GUPSHUP_FIXO_USD = 0.0  # nao confirmado: mensalidade de parceiro não publicada (partner-docs.gupshup.io/docs/pricing.md); a carteira desconta "depending on your plan" (commissions.md, relido 13/11/2026); 0 até a cotação
BIRD_DEPOSITO_MINIMO_USD = 100.0  # PUBLICADO: Bird Growth, US$ 100 por mês para a organização inteira, vira saldo (bird.com/pricing/whatsapp/br), lido 13/11/2026
META_USD_MARKETING = 0.0625  # PUBLICADO: Meta, marketing no Brasil (bird.com/pricing/whatsapp/br), lido 13/11/2026; nunca incluso
IMPOSTO_CONTA_EXTERIOR = 0.0  # nao confirmado: IRRF, PIS/COFINS-Importação, CIDE e ISS sobre o serviço pago fora; pergunta ao contador
FOLGA_RISCO = 0.10  # PREMISSA: folga de risco da linha de mensagens (dólar, cliente mais conversador, franquia que não chega)
PARCEIRO_LANCAMENTO = "gupshup"  # DECISÃO da pesquisa 14: Gupshup no lançamento, Bird de reserva
PARCEIROS = {"gupshup": "Gupshup", "bird": "Bird"}
FATIA_INSTAGRAM = 0.0  # PREMISSA: o preço é feito como se todos viessem pelo WhatsApp (o pior caso); Instagram só baixa o custo
INSTAGRAM_CENARIOS = [0.0, 0.30, 0.60]  # PREMISSA: parte dos clientes atendidos pelo Instagram, para a tabela
DESCONTO_FUNDADOR = 40.0  # PREMISSA: alternativa ao R$ 97 / R$ 197 fixos, R$ 40 a menos no plano (o degrau até 100 fica em R$ 97)
PACOTE_EXTRA_MENSAGENS = 1000  # PREMISSA: o pacote extra tem 1.000 mensagens enviadas pela Luvela (cada uma com uma do cliente)

# =====================================================================================================================
# 11. Opção G (recomendada, 13/11/2026): uma escada só, com a entrada MEI. Decisões do diretor de design, em cima da
#     decisão do Luiz (mensagens incluídas numa conta só, régua por clientes atendidos, preço o mais baixo possível para
#     o MEI). Pesquisas: 14 (parceiros), 15 (como o mercado cobra), 16 (checkout e lei) e 17 (o público MEI).
#     Os degraus são os mesmos da opção E (DEGRAUS). Cada degrau: "Seu plano" (os custos da própria Luvela com a margem
#     alvo do degrau), "Mensagens para clientes" (a mesma linha da opção F: custo da Meta e do parceiro no topo do
#     degrau, com folga e impostos, sem lucro) e "Total por mês". Todo preço termina em 9.
# =====================================================================================================================
ASAAS_PIX_G = 1.99  # PUBLICADO: Asaas, R$ 1,99 por Pix recebido depois dos 3 primeiros meses (blog.asaas.com/taxas-asaas, atualizado em 23/04/2026; pesquisa 16), lido 13/11/2026. As opções A a F seguem com o ASAAS_PIX de R$ 1,59 (histórico)
ASAAS_PIX_PROMO = 0.99  # PUBLICADO: idem, R$ 0,99 por Pix nos 3 primeiros meses da conta; o modelo usa R$ 1,99, o pior caso
FATIA_PIX_G = 0.70  # PREMISSA (pesquisa 17, seção 1.8): 70% dos MEIs recebem principalmente por Pix; no checkout o Pix vem primeiro, o cartão em segundo
LUA_PRO_USD = LUA_USD["pro"]  # MEDIDO no código: a lua do Pro, que vale para todos os degraus a partir de 200
LUA_MEI_USD = 2.00  # PREMISSA (decisão 2): a lua menor do Luvela MEI, dois terços da do Pro; a maior que cumpre os pisos sai na tabela do MEI
TOTAL_MEI_ALVO = 79.0  # DECISÃO do diretor (pesquisa 17, seção 6): o total do degrau até 100, abaixo do DAS e R$ 20 acima do Meta One
PISO_MEI_TIPICO = 0.50  # DECISÃO do diretor: no mês típico o MEI deixa pelo menos 50% do que paga
PISO_MEI_CHEIO = 0.30  # DECISÃO do diretor: usando tudo (100 clientes e a lua cheia) deixa pelo menos 30%
# DECISÃO do diretor (decisão 3): margem alvo do plano no uso cheio, por degrau. Sobe do piso de entrada até 60% no
# degrau de 500, para não haver salto; de 500 para cima vale a lógica da opção F (60%). No degrau de 100 o plano é o
# total alvo menos a linha de mensagens, e quem manda são os pisos acima (o 30% aqui é só o registro do piso).
MARGENS_ALVO_G = {100: PISO_MEI_CHEIO, 200: 0.40, 300: 0.50, 500: 0.60, 750: 0.60, 1000: 0.60, 1500: 0.60, 2000: 0.60}
SALTO_MAXIMO = 2.0  # DECISÃO do diretor: o degrau depois do MEI não passa de uns 2 vezes o total do MEI
NOMES_G = {100: "Luvela MEI"}  # os outros degraus se chamam "Até N clientes"
DEGRAU_PAGAR_DIRETO = 1500  # DECISÃO do diretor (decisão 4): a partir de "até 1.500" aparece o segundo jeito de pagar
CASOS_G = {"gupshup": "Gupshup confirma", "bird": "Bird (reserva)", "direto": "Todos pagam direto (nenhum confirmado)"}
CONTEUDO_CARROSSEIS = 20  # DECISÃO do diretor (decisão 5): os 20 carrosséis do antigo Studio viram o adicional "Conteúdo"
MARGEM_CONTEUDO = 0.60  # DECISÃO do diretor: o "Conteúdo" deixa 60% no uso cheio
KIT_MEI_BRL = 0.05  # PREMISSA: o Kit MEI do Grátis (DAS, teto, declaração) é regra fixa, sem IA; avisos por notificação e e-mail
CORTESIA_MENSAGENS = 0.10  # DECISÃO do diretor (decisão 8): 10% acima das mensagens do degrau por conta da Luvela
PACOTE_PEQUENO_MENSAGENS = 250  # PREMISSA (decisão 8): o pacote do MEI, uns 30 clientes a mais (7,3 mensagens por cliente)
PACOTE_GRANDE_MENSAGENS = PACOTE_EXTRA_MENSAGENS  # o pacote de 1.000 da opção F, para os degraus maiores
VAGAS_LANCAMENTO = 30  # DECISÃO do diretor (decisão 7): as 30 primeiras empresas travam o preço de lançamento
MESES_TRAVA = 12  # idem: por 12 meses; é trava, não desconto. Fundador R$ 97 / R$ 197 e o anual saem da primeira versão
# PREMISSA (pesquisa 17, seção 2): o público é quase todo MEI; 3 dos 5 negócios típicos cabem em "até 100" e 2 em
# "até 200", e um MEI quase nunca passa de 200 clientes por causa do teto de R$ 81 mil. O resto são as microempresas.
MIX_G = {100: 0.60, 200: 0.20, 300: 0.08, 500: 0.05, 750: 0.03, 1000: 0.02, 1500: 0.01, 2000: 0.01}
PAGANTES_G = [30, 100, 300, 1000]
# Para traduzir a lua em uso do dia a dia (DERIVADO do perfil típico do Pro, que custa US$ 1,63 no modelo do projeto):
PERFIL_TIPICO_PRO = {"conversas com o dono": 150, "minutos de áudio": 30, "notas lidas": 40, "pensamentos longos": 2,
                     "releituras do site": 1}
CUSTO_MENSAGEM_DONO_USD = 0.010  # MEDIDO: conversa com o dono no Sonnet com cache, ~US$ 0,010 por pedido (docs/MIRA_IA_EVOLUCAO.md)
CUSTO_NOTA_USD = 0.017  # MEDIDO: leitura de uma nota, US$ 0,017 (docs/MIRA_IA_EVOLUCAO.md); só para conferir o perfil misturado
TAXA_PARCEIRO_CENARIOS = [GUPSHUP_USD_POR_MENSAGEM, 0.002, 0.003]  # PREMISSA: a taxa da Gupshup publicada, o dobro e o triplo


# =====================================================================================================================
# Cálculo
# =====================================================================================================================
def custo_cliente(preco: float, ia: str, wa: str, uso: str, *, anual: bool = False, fx: float = FX,
                  aliquota: float | None = None, fator_r: bool = True, wa_real: str | None = None,
                  luvela_paga_meta: bool = False) -> dict:
    """Receita e custos de um cliente pagante num mês. wa_real troca o volume de WhatsApp usado (para o estresse)."""
    receita = preco * MESES_ANUAL / 12 if anual else preco
    cobrancas_mes = 1 / 12 if anual else 1
    valor_cobranca = preco * MESES_ANUAL if anual else preco
    if wa_real is not None:
        n_atend = atendimentos(wa_real)
    else:
        n_atend = atendimentos(wa) * (USO_WHATSAPP_TIPICO if uso == "tipico" else 1.0)
    aliq = aliquota if aliquota is not None else aliquota_efetiva(0, ANEXO_III)
    gratis = "tipico" if uso == "tipico" else "cheio"
    c = {
        "receita": receita,
        "ia": ia_usd(ia, uso) * fx,
        "ia_whatsapp": n_atend * IA_POR_ATENDIMENTO_USD * fx,
        "meta": meta_brl(wa_real or wa) if luvela_paga_meta else 0.0,
        "pagamento": taxa_pagamento(valor_cobranca) * cobrancas_mes,
        "nota": NFSE * cobrancas_mes,
        "imposto": receita * aliq,
        "inss_fator_r": receita * CUSTO_FATOR_R if fator_r else 0.0,
        "perdas": receita * (PERDAS_ANUAL if anual else PERDAS_MENSAL),
        "infra": INFRA_POR_PAGANTE,
        "gratis": GRATIS_POR_PAGANTE * (
            (ia_usd("gratis", gratis) + GRATIS_ONBOARDING_USD / VIDA_GRATIS_MESES) * fx + INFRA_POR_GRATIS),
    }
    c["custos"] = sum(v for k, v in c.items() if k != "receita")
    c["sobra"] = receita - c["custos"]
    c["margem"] = c["sobra"] / receita
    return c


def contribuicao_media(op: str, mix: str, uso: str, **kw) -> tuple[float, float]:
    """(sobra média por pagante, receita média por pagante) no mix."""
    planos = OPCOES[op][1]
    pesos = MIXES[op][mix]
    sobra = receita = 0.0
    for (nome, preco, ia, wa), p in zip(planos, pesos):
        c = custo_cliente(preco, ia, wa, uso, **kw)
        sobra += p * c["sobra"]
        receita += p * c["receita"]
    return sobra, receita


def equilibrio(fixo: float, sobra_media: float) -> str:
    return str(math.ceil(fixo / sobra_media)) if sobra_media > 0 else "nunca"


# ---------------------------------------------------------------------------------------------------------------------
# Opção E: a régua
# ---------------------------------------------------------------------------------------------------------------------
def mensagens_mes(clientes: float, conv: float = CONVERSAS_POR_CLIENTE, resp: float = RESPOSTAS_POR_CONVERSA) -> dict:
    """Mensagens de um mês de uma empresa com `clientes` atendidos, por categoria da Meta (regras de 1/10/2026)."""
    conversas = clientes * conv
    servico = conversas * resp  # respostas da Luvela dentro da janela de 24 h
    utilidade = clientes * (LEMBRETES_POR_CLIENTE + COBRANCAS_POR_CLIENTE)
    servico_anuncio = servico * FATIA_JANELA_GRATIS  # grátis: janela de entrada por anúncio
    utilidade_anuncio = utilidade * FATIA_JANELA_GRATIS
    servico_fora = servico - servico_anuncio
    franquia = min(servico_fora, META_SERVICO_GRATIS * NUMEROS_POR_EMPRESA)  # PREMISSA: o anúncio não gasta a franquia
    return {
        "conversas": conversas,
        "servico": servico,
        "servico_anuncio": servico_anuncio,
        "servico_franquia": franquia,
        "servico_cobrado": servico_fora - franquia,
        "utilidade": utilidade,
        "utilidade_cobrada": utilidade - utilidade_anuncio,
        "enviadas": servico + utilidade,
        "recebidas": servico,  # PREMISSA: o cliente manda tantas quanto recebe
    }


def meta_cliente_brl(m: dict) -> float:
    """Conta da Meta paga pela própria empresa, em reais (tabela BRL, faturada pelo Facebook Brasil, sem IOF)."""
    return (m["servico_cobrado"] + m["utilidade_cobrada"]) * META_POR_MENSAGEM


def meta_luvela_brl(m: dict, fx: float) -> float:
    """O que a Luvela pagaria para mandar as mensagens pela Bird (Multi-Partner Solution): Meta + Bird em dólar."""
    return ((m["servico_cobrado"] + m["utilidade_cobrada"]) * META_USD_POR_MENSAGEM
            + m["enviadas"] * BIRD_USD_POR_ENVIADA) * fx


def custo_regua(clientes: float, preco: float, *, luvela_paga_meta: bool, uso_dono: str = "cheio", fx: float = FX,
                conv: float = CONVERSAS_POR_CLIENTE, resp: float = RESPOSTAS_POR_CONVERSA) -> dict:
    """Receita e custos de uma empresa pagante na opção E num mês, com `clientes` atendidos."""
    m = mensagens_mes(clientes, conv, resp)
    c = {
        "receita": preco,
        "ia": ia_usd("pro", uso_dono) * fx,
        "ia_whatsapp": m["conversas"] * resp * IA_POR_RESPOSTA_USD * fx,
        "meta": meta_luvela_brl(m, fx) if luvela_paga_meta else 0.0,
        "pagamento": taxa_pagamento(preco),
        "nota": NFSE,
        "imposto": preco * aliquota_efetiva(0, ANEXO_III),
        "inss_fator_r": preco * CUSTO_FATOR_R,
        "perdas": preco * PERDAS_MENSAL,
        "infra": INFRA_POR_PAGANTE + (m["enviadas"] + m["recebidas"]) / 1000 * INFRA_WA_POR_MIL,
        "gratis": GRATIS_POR_PAGANTE * (
            (ia_usd("gratis", uso_dono) + GRATIS_ONBOARDING_USD / VIDA_GRATIS_MESES) * fx + INFRA_POR_GRATIS),
    }
    c["custos"] = sum(v for k, v in c.items() if k != "receita")
    c["sobra"] = preco - c["custos"]
    c["margem"] = c["sobra"] / preco if preco else 0.0
    c["meta_cliente"] = meta_cliente_brl(m)  # informativo: a conta que a empresa paga direto quando a Luvela não paga
    return c


# Parte dos custos que cresce junto com o preço: Simples, INSS do Fator R, perdas e o percentual do cartão.
PARTE_PROPORCIONAL = aliquota_efetiva(0, ANEXO_III) + CUSTO_FATOR_R + PERDAS_MENSAL + (1 - FATIA_PIX) * ASAAS_CARTAO_PCT


def preco_exato(clientes: float, *, luvela_paga_meta: bool, margem: float = MARGEM_ALVO, **kw) -> float:
    """Preço que deixa exatamente `margem` no uso cheio: P = custos fixos do cliente / (1 - margem - parte proporcional)."""
    fixos_do_cliente = custo_regua(clientes, 0.0, luvela_paga_meta=luvela_paga_meta, **kw)["custos"]
    return fixos_do_cliente / (1 - margem - PARTE_PROPORCIONAL)


def arredondar_preco(p: float) -> float:
    """Para cima, num preço que uma pessoa cobraria: 117, 127... até 497; 547, 597... até 997; 1.097, 1.197..."""
    if p <= 497:
        return max(97.0, math.ceil((p - 7) / 10) * 10 + 7)
    if p <= 997:
        return math.ceil((p + 3) / 50) * 50 - 3
    return math.ceil((p + 3) / 100) * 100 - 3


def preco_degrau(clientes: float, *, luvela_paga_meta: bool, **kw) -> float:
    return arredondar_preco(preco_exato(clientes, luvela_paga_meta=luvela_paga_meta, **kw))


def preco_repasse_sem_margem(clientes: float) -> float:
    """Luvela paga a Meta e a Bird mas repassa esse custo sem margem (só cobre imposto, perdas e cartão sobre ele);
    a margem alvo fica só na parte da Luvela."""
    parte_luvela = preco_exato(clientes, luvela_paga_meta=False)
    repasse = custo_regua(clientes, 0.0, luvela_paga_meta=True)["meta"]
    return arredondar_preco(parte_luvela + repasse / (1 - PARTE_PROPORCIONAL))


def clientes_ate_franquia(conv: float = CONVERSAS_POR_CLIENTE, resp: float = RESPOSTAS_POR_CONVERSA) -> float:
    """Até quantos clientes atendidos as 1.000 respostas grátis do número cobrem todo o serviço."""
    return META_SERVICO_GRATIS * NUMEROS_POR_EMPRESA / (conv * resp * (1 - FATIA_JANELA_GRATIS))


def preco_por_cem_extras(*, luvela_paga_meta: bool) -> float:
    """Preço de cada 100 clientes acima do último degrau, com a mesma margem alvo, arredondado para cima em R$ 1."""
    topo = DEGRAUS[-1]
    a = custo_regua(topo, 0.0, luvela_paga_meta=luvela_paga_meta)["custos"]
    b = custo_regua(topo + 100, 0.0, luvela_paga_meta=luvela_paga_meta)["custos"]
    return math.ceil((b - a) / (1 - MARGEM_ALVO - PARTE_PROPORCIONAL))


def tipico_do_degrau(i: int) -> float:
    """No mês típico a empresa está no meio do degrau que escolheu (PREMISSA)."""
    anterior = DEGRAUS[i - 1] if i else 0
    return (anterior + DEGRAUS[i]) / 2


def sobra_media_regua(*, luvela_paga_meta: bool, uso: str) -> tuple[float, float]:
    """(sobra média por pagante, receita média por pagante) da opção E no MIX_DEGRAUS."""
    sobra = receita = 0.0
    for i, degrau in enumerate(DEGRAUS):
        preco = preco_degrau(degrau, luvela_paga_meta=luvela_paga_meta)
        n = tipico_do_degrau(i) if uso == "tipico" else degrau
        c = custo_regua(n, preco, luvela_paga_meta=luvela_paga_meta, uso_dono=uso)
        sobra += MIX_DEGRAUS[degrau] * c["sobra"]
        receita += MIX_DEGRAUS[degrau] * preco
    return sobra, receita


# ---------------------------------------------------------------------------------------------------------------------
# Opção F: plano + mensagens para clientes (a Luvela paga a Meta por um parceiro)
# ---------------------------------------------------------------------------------------------------------------------
def parceiro_usd(m: dict, parceiro: str, *, franquia: bool = True) -> float:
    """O que a Meta e o parceiro cobram da Luvela num mês, em US$. franquia=False: as 1.000 grátis não chegam a nós."""
    cobradas = m["servico_cobrado"] + m["utilidade_cobrada"] + (0 if franquia else m["servico_franquia"])
    meta = cobradas * META_USD_POR_MENSAGEM
    if parceiro == "gupshup":
        return meta + (m["enviadas"] + m["recebidas"]) * GUPSHUP_USD_POR_MENSAGEM + GUPSHUP_FIXO_USD
    if parceiro == "bird":
        return meta + m["enviadas"] * BIRD_USD_POR_ENVIADA
    raise ValueError(parceiro)


def custo_mensagens_brl(clientes: float, parceiro: str = PARCEIRO_LANCAMENTO, *, fx: float = FX,
                        conv: float = CONVERSAS_POR_CLIENTE, resp: float = RESPOSTAS_POR_CONVERSA,
                        fatia_ig: float = FATIA_INSTAGRAM, franquia: bool = True) -> float:
    """Conta da Meta + parceiro de uma empresa num mês, em R$. Quem fala pelo Instagram não paga Meta nem parceiro."""
    m = mensagens_mes(clientes * (1 - fatia_ig), conv, resp)
    return parceiro_usd(m, parceiro, franquia=franquia) * fx * (1 + IMPOSTO_CONTA_EXTERIOR)


def mensagens_exato(clientes: float, parceiro: str = PARCEIRO_LANCAMENTO, *, folga: float = FOLGA_RISCO) -> float:
    """Linha "Mensagens para clientes" sem arredondar: custo no topo do degrau x (1 + folga), por cima de imposto,
    INSS do Fator R, perdas e cartão (a parte proporcional). Sem margem: a margem fica no plano."""
    return custo_mensagens_brl(clientes, parceiro) * (1 + folga) / (1 - PARTE_PROPORCIONAL)


def arredondar_mensagens(x: float) -> float:
    """Para cima, de 10 em 10 reais (mínimo R$ 10). Como o plano termina em 7, o total também termina em 7."""
    return max(10.0, math.ceil(x / 10 - 1e-9) * 10)


def mensagens_degrau(clientes: float, parceiro: str = PARCEIRO_LANCAMENTO, **kw) -> float:
    return arredondar_mensagens(mensagens_exato(clientes, parceiro, **kw))


def plano_degrau(clientes: float) -> float:
    """O plano da opção F é o preço da E1: só os custos da própria Luvela, com a margem alvo no uso cheio."""
    return preco_degrau(clientes, luvela_paga_meta=False)


def custo_f(clientes: float, plano: float, mensagens: float, parceiro: str = PARCEIRO_LANCAMENTO, *,
            uso_dono: str = "cheio", fx: float = FX, conv: float = CONVERSAS_POR_CLIENTE,
            resp: float = RESPOSTAS_POR_CONVERSA, fatia_ig: float = FATIA_INSTAGRAM, franquia: bool = True) -> dict:
    """Receita e custos de uma empresa na opção F num mês. "mensagens" é o que a Luvela paga à Meta e ao parceiro."""
    c = custo_regua(clientes, plano + mensagens, luvela_paga_meta=False, uso_dono=uso_dono, fx=fx, conv=conv,
                    resp=resp)
    c["meta"] = custo_mensagens_brl(clientes, parceiro, fx=fx, conv=conv, resp=resp, fatia_ig=fatia_ig,
                                    franquia=franquia)
    linhas = ("ia", "ia_whatsapp", "meta", "pagamento", "nota", "imposto", "inss_fator_r", "perdas", "infra", "gratis")
    c["custos"] = sum(c[k] for k in linhas)
    c["sobra"] = c["receita"] - c["custos"]
    c["margem"] = c["sobra"] / c["receita"]
    # Só a linha de mensagens: o que ela recebe, menos a parte proporcional sobre ela e a conta da Meta e do parceiro.
    c["sobra_mensagens"] = mensagens * (1 - PARTE_PROPORCIONAL) - c["meta"]
    return c


def precos_f(d: float, parceiro: str = PARCEIRO_LANCAMENTO) -> tuple[float, float, float]:
    plano, msg = plano_degrau(d), mensagens_degrau(d, parceiro)
    return plano, msg, plano + msg


def sobra_media_f(parceiro: str, *, uso: str) -> tuple[float, float]:
    """(sobra média por pagante, receita média por pagante) da opção F no MIX_DEGRAUS."""
    sobra = receita = 0.0
    for i, d in enumerate(DEGRAUS):
        plano, msg, total = precos_f(d, parceiro)
        n = tipico_do_degrau(i) if uso == "tipico" else d
        sobra += MIX_DEGRAUS[d] * custo_f(n, plano, msg, parceiro, uso_dono=uso)["sobra"]
        receita += MIX_DEGRAUS[d] * total
    return sobra, receita


def extras_por_cem_f(parceiro: str = PARCEIRO_LANCAMENTO) -> tuple[float, float]:
    """(plano, mensagens) de cada 100 clientes acima do último degrau. O plano usa a regra da E1; as mensagens, a mesma
    regra da linha (custo x folga, por cima da parte proporcional), arredondada para cima de 10 em 10."""
    topo = DEGRAUS[-1]
    a, b = custo_mensagens_brl(topo, parceiro), custo_mensagens_brl(topo + 100, parceiro)
    return (preco_por_cem_extras(luvela_paga_meta=False),
            arredondar_mensagens((b - a) * (1 + FOLGA_RISCO) / (1 - PARTE_PROPORCIONAL)))


def mensagens_incluidas(d: float) -> int:
    """Quantas mensagens a Luvela manda no mês no topo do degrau (respostas, lembretes e avisos): a franquia interna."""
    return round(mensagens_mes(d)["enviadas"])


def preco_pacote_extra(parceiro: str = PARCEIRO_LANCAMENTO) -> float:
    """Pacote de PACOTE_EXTRA_MENSAGENS mensagens a mais, no pior caso: todas cobradas pela Meta, cada uma com uma resposta
    do cliente, mais a IA e a infra dessas respostas. Sem margem, com a folga, por cima da parte proporcional."""
    n = PACOTE_EXTRA_MENSAGENS
    taxa = 2 * n * GUPSHUP_USD_POR_MENSAGEM if parceiro == "gupshup" else n * BIRD_USD_POR_ENVIADA
    custo = (n * META_USD_POR_MENSAGEM + taxa) * FX * (1 + IMPOSTO_CONTA_EXTERIOR)
    custo += n * IA_POR_RESPOSTA_USD * FX + 2 * n / 1000 * INFRA_WA_POR_MIL
    return arredondar_mensagens(custo * (1 + FOLGA_RISCO) / (1 - PARTE_PROPORCIONAL))


def respostas_de_empate(d: float, chave: str, parceiro: str = PARCEIRO_LANCAMENTO, *, preco_parceiro: str | None = None,
                        fx: float = FX) -> float:
    """Respostas da Luvela por conversa (com 1,2 conversa por cliente) em que a sobra `chave` do degrau chega a zero,
    com os preços do degrau parados. Devolve infinito se não chega a zero até 200 respostas por conversa."""
    plano, msg, _ = precos_f(d, preco_parceiro or parceiro)

    def sobra(r: float) -> float:
        return custo_f(d, plano, msg, parceiro, resp=r, fx=fx)[chave]

    lo, hi = RESPOSTAS_POR_CONVERSA, 200.0
    if sobra(lo) <= 0:
        return lo
    if sobra(hi) > 0:
        return math.inf
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if sobra(mid) > 0 else (lo, mid)
    return lo


# ---------------------------------------------------------------------------------------------------------------------
# Opção G: uma escada só, com a entrada MEI
# ---------------------------------------------------------------------------------------------------------------------
PARTE_PROPORCIONAL_G = (aliquota_efetiva(0, ANEXO_III) + CUSTO_FATOR_R + PERDAS_MENSAL
                        + (1 - FATIA_PIX_G) * ASAAS_CARTAO_PCT)


def arredondar_9(p: float) -> float:
    """Para cima, num preço terminado em 9: 59, 69... 499; 549, 599... 999; 1.099, 1.199..."""
    if p <= 499:
        return max(9.0, math.ceil((p - 9) / 10 - 1e-9) * 10 + 9)
    if p <= 999:
        return math.ceil((p + 1) / 50 - 1e-9) * 50 - 1
    return math.ceil((p + 1) / 100 - 1e-9) * 100 - 1


def taxa_pagamento_g(valor: float, pix: float = ASAAS_PIX_G) -> float:
    return FATIA_PIX_G * pix + (1 - FATIA_PIX_G) * (ASAAS_CARTAO_FIXO + ASAAS_CARTAO_PCT * valor)


def ia_dono_usd(lua: float, uso: str) -> float:
    """IA do assistente do dono num mês (US$) para uma lua qualquer, com as mesmas regras do Pro (ia_usd)."""
    if uso == "tipico":
        return lua * FRACAO_TIPICA_PRO * (1 + OVERHEAD_NAO_MEDIDO) + RESERVA_SEGUNDO_PLANO_USD
    return lua * (1 + FAIXA_ECONOMICA + CORTESIA) + RESERVA_SEGUNDO_PLANO_USD


def custo_conta_gratis(uso: str, fx: float = FX) -> float:
    """Uma conta grátis num mês (R$): a lua pequena, o segundo plano, um terço da leitura inicial, a infra e o Kit MEI."""
    return (ia_usd("gratis", uso) + GRATIS_ONBOARDING_USD / VIDA_GRATIS_MESES) * fx + INFRA_POR_GRATIS + KIT_MEI_BRL


def lua_g(d: float) -> float:
    return LUA_MEI_USD if d == DEGRAUS[0] else LUA_PRO_USD


def custo_parceiro_g(m: dict, caso: str, fx: float, taxa: float = GUPSHUP_USD_POR_MENSAGEM) -> float:
    """O que a Meta e o parceiro cobram da Luvela num mês (R$). No caso "direto" a empresa paga a Meta: zero aqui."""
    if caso == "direto":
        return 0.0
    if caso == "gupshup":
        usd = ((m["servico_cobrado"] + m["utilidade_cobrada"]) * META_USD_POR_MENSAGEM
               + (m["enviadas"] + m["recebidas"]) * taxa + GUPSHUP_FIXO_USD)
    else:
        usd = parceiro_usd(m, caso)
    return usd * fx * (1 + IMPOSTO_CONTA_EXTERIOR)


def custo_g(clientes: float, plano: float, mensagens: float, caso: str = "gupshup", *, lua: float = LUA_PRO_USD,
            uso_dono: str = "cheio", fx: float = FX, conv: float = CONVERSAS_POR_CLIENTE,
            resp: float = RESPOSTAS_POR_CONVERSA, taxa: float = GUPSHUP_USD_POR_MENSAGEM, receita_extra: float = 0.0,
            cobrancas_extra: int = 0, pix: float = ASAAS_PIX_G, aliquota: float | None = None,
            gratis_por_pagante: float = GRATIS_POR_PAGANTE, mensagens_cortesia: float = 0.0) -> dict:
    """Receita e custos de uma empresa pagante na opção G num mês. No caso "direto", `mensagens` é 0 e a empresa paga a
    Meta. receita_extra e cobrancas_extra: pacotes comprados no mês (cada um é uma cobrança e uma nota a mais).
    mensagens_cortesia: mensagens a mais pagas pela Luvela (pior caso: todas cobradas pela Meta, com a resposta do
    cliente, a IA e a infra)."""
    m = mensagens_mes(clientes, conv, resp)
    receita = plano + mensagens + receita_extra
    aliq = aliquota if aliquota is not None else aliquota_efetiva(0, ANEXO_III)
    cortesia = mensagens_cortesia * custo_mensagem_extra(caso, fx) if caso != "direto" else 0.0
    c = {
        "receita": receita,
        "ia": ia_dono_usd(lua, uso_dono) * fx,
        "ia_whatsapp": m["conversas"] * resp * IA_POR_RESPOSTA_USD * fx,
        "meta": custo_parceiro_g(m, caso, fx, taxa) + cortesia,
        "pagamento": taxa_pagamento_g(receita, pix) + cobrancas_extra * taxa_pagamento_g(0.0, pix),
        "nota": NFSE * (1 + cobrancas_extra),
        "imposto": receita * aliq,
        "inss_fator_r": receita * CUSTO_FATOR_R,
        "perdas": receita * PERDAS_MENSAL,
        "infra": INFRA_POR_PAGANTE + (m["enviadas"] + m["recebidas"]) / 1000 * INFRA_WA_POR_MIL,
        "gratis": gratis_por_pagante * custo_conta_gratis(uso_dono, fx),
    }
    c["custos"] = sum(v for k, v in c.items() if k != "receita")
    c["sobra"] = receita - c["custos"]
    c["margem"] = c["sobra"] / receita if receita else 0.0
    c["meta_cliente"] = meta_cliente_brl(m)
    return c


def custo_mensagem_extra(caso: str = "gupshup", fx: float = FX) -> float:
    """Uma mensagem a mais da Luvela no pior caso (R$): cobrada pela Meta, com uma resposta do cliente, a IA e a infra."""
    taxa = 2 * GUPSHUP_USD_POR_MENSAGEM if caso == "gupshup" else BIRD_USD_POR_ENVIADA
    return ((META_USD_POR_MENSAGEM + taxa) * fx * (1 + IMPOSTO_CONTA_EXTERIOR) + IA_POR_RESPOSTA_USD * fx
            + 2 / 1000 * INFRA_WA_POR_MIL)


def preco_pacote_g(n: int, caso: str = "gupshup") -> float:
    """Pacote de n mensagens a mais, pelo custo do pior caso, com a folga e por cima da parte proporcional; termina em 9."""
    return arredondar_9(n * custo_mensagem_extra(caso) * (1 + FOLGA_RISCO) / (1 - PARTE_PROPORCIONAL_G))


def pacote_do_degrau(d: float) -> int:
    return PACOTE_PEQUENO_MENSAGENS if d == DEGRAUS[0] else PACOTE_GRANDE_MENSAGENS


def plano_exato_g(d: float, margem: float, **kw) -> float:
    """Preço do plano que deixa `margem` dos custos da própria Luvela no uso cheio (a regra da opção F)."""
    fixos = custo_g(d, 0.0, 0.0, "direto", lua=lua_g(d), **kw)["custos"]
    return fixos / (1 - margem - PARTE_PROPORCIONAL_G)


def mensagens_g(d: float, caso: str = "gupshup") -> float:
    """A linha "Mensagens para clientes": a mesma da opção F (custo no topo do degrau, folga, impostos, sem lucro)."""
    return 0.0 if caso == "direto" else mensagens_degrau(d, caso)


def margens_mei(total: float, lua: float, caso: str = "gupshup", **kw) -> tuple[dict, dict]:
    """(mês típico, uso cheio) do degrau MEI com o total dado e a linha de mensagens do caso."""
    msg = mensagens_g(DEGRAUS[0], caso)
    plano = total - mensagens_g(DEGRAUS[0], "gupshup")
    tip = custo_g(tipico_do_degrau(0), plano, msg, caso, lua=lua, uso_dono="tipico", **kw)
    cheio = custo_g(DEGRAUS[0], plano, msg, caso, lua=lua, **kw)
    return tip, cheio


def cumpre_pisos(total: float, lua: float, caso: str = "gupshup", **kw) -> bool:
    tip, cheio = margens_mei(total, lua, caso, **kw)
    return tip["margem"] >= PISO_MEI_TIPICO - 1e-9 and cheio["margem"] >= PISO_MEI_CHEIO - 1e-9


def menor_total_mei(lua: float, caso: str = "gupshup") -> float:
    """O menor total terminado em 9 que cumpre os dois pisos com essa lua."""
    total = mensagens_g(DEGRAUS[0], "gupshup") + 9
    while not cumpre_pisos(total, lua, caso):
        total += 10
    return total


def lua_maxima_mei(total: float = TOTAL_MEI_ALVO) -> float:
    """A maior lua (US$, de 5 em 5 centavos) com que o total do MEI ainda cumpre os dois pisos."""
    lua = 0.0
    while cumpre_pisos(total, lua + 0.05):
        lua += 0.05
    return lua


def total_mei_g() -> float:
    return TOTAL_MEI_ALVO if cumpre_pisos(TOTAL_MEI_ALVO, LUA_MEI_USD) else menor_total_mei(LUA_MEI_USD)


def plano_g(d: float) -> float:
    if d == DEGRAUS[0]:
        return total_mei_g() - mensagens_g(d, "gupshup")
    return arredondar_9(plano_exato_g(d, MARGENS_ALVO_G[d]))


def precos_g(d: float, caso: str = "gupshup") -> tuple[float, float, float]:
    plano, msg = plano_g(d), mensagens_g(d, caso)
    return plano, msg, plano + msg


def custo_g_degrau(i: int, caso: str = "gupshup", uso: str = "cheio", **kw) -> dict:
    d = DEGRAUS[i]
    plano, msg, _ = precos_g(d, caso)
    n = tipico_do_degrau(i) if uso == "tipico" else d
    return custo_g(n, plano, msg, caso, lua=lua_g(d), uso_dono=uso, **kw)


def meta_direta_faixa(i: int) -> tuple[float, float]:
    """Conta da Meta paga direto pela empresa (tabela em reais), do meio ao topo do degrau, em centavos (meio para
    cima), para que plano + estimativa = total também nos centavos impressos."""
    def centavos(x: float) -> float:
        return math.floor(x * 100 + 0.5 + 1e-6) / 100

    return (centavos(meta_cliente_brl(mensagens_mes(tipico_do_degrau(i)))),
            centavos(meta_cliente_brl(mensagens_mes(DEGRAUS[i]))))


def sobra_media_g(caso: str, uso: str, **kw) -> tuple[float, float]:
    """(sobra média por pagante, receita média por pagante) no MIX_G."""
    sobra = receita = 0.0
    for i, d in enumerate(DEGRAUS):
        c = custo_g_degrau(i, caso, uso, **kw)
        sobra += MIX_G[d] * c["sobra"]
        receita += MIX_G[d] * c["receita"]
    return sobra, receita


def lua_em_uso(lua: float) -> dict:
    """A lua em uso do dia a dia: o perfil típico do Pro (US$ 1,63 no modelo) na proporção da lua."""
    fator = lua / LUA_TIPICA_USD["pro"]
    return {k: v * fator for k, v in PERFIL_TIPICO_PRO.items()}


def pacotes_para(d: float, enviadas: float) -> int:
    """Quantos pacotes do degrau cobrem o que passou das mensagens do degrau mais a cortesia de 10%."""
    franquia = mensagens_incluidas(d)
    passou = max(0.0, enviadas - franquia * (1 + CORTESIA_MENSAGENS))
    return math.ceil(passou / pacote_do_degrau(d) - 1e-9)


def extras_por_cem_g() -> tuple[float, float]:
    """(plano, mensagens) de cada 100 clientes acima do último degrau, com a margem de 60% e a linha pelo custo."""
    topo = DEGRAUS[-1]
    a = custo_g(topo, 0.0, 0.0, "direto")["custos"]
    b = custo_g(topo + 100, 0.0, 0.0, "direto")["custos"]
    ma = custo_mensagens_brl(topo, "gupshup")
    mb = custo_mensagens_brl(topo + 100, "gupshup")
    return (math.ceil((b - a) / (1 - MARGENS_ALVO_G[topo] - PARTE_PROPORCIONAL_G)),
            arredondar_mensagens((mb - ma) * (1 + FOLGA_RISCO) / (1 - PARTE_PROPORCIONAL_G)))


# =====================================================================================================================
# Formato brasileiro
# =====================================================================================================================
def brl(x: float, casas: int = 2) -> str:
    s = f"{abs(x):,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-R$ {s}" if x < 0 else f"R$ {s}"


def pct(x: float) -> str:
    return f"{x * 100:.1f}%".replace(".", ",")


def num(x: float, casas: int = 2) -> str:
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def tabela(cab: list[str], linhas: list[list[str]]) -> None:
    print("| " + " | ".join(cab) + " |")
    print("|" + "|".join("---" for _ in cab) + "|")
    for linha in linhas:
        print("| " + " | ".join(linha) + " |")
    print()


# =====================================================================================================================
# Tabelas
# =====================================================================================================================
def t_entradas() -> None:
    print("## Entradas principais\n")
    tabela(["Entrada", "Valor"], [
        ["Dólar usado (PTAX 12/11/2026 + IOF 3,5%)", f"R$ {num(FX, 4)}"],
        ["Dólar no código hoje", f"R$ {num(FX_PROJETO, 2)}"],
        ["Conta da Meta: leve / moderado / intenso", " / ".join(brl(meta_brl(n)) for n in ("leve", "moderado", "intenso"))],
        ["IA por atendimento no WhatsApp", f"US$ {num(IA_POR_ATENDIMENTO_USD, 4)} = {brl(IA_POR_ATENDIMENTO_USD * FX, 3)}"],
        ["Taxa de cobrança em R$ 97 / R$ 197 (mix Pix e cartão)", f"{brl(taxa_pagamento(97))} / {brl(taxa_pagamento(197))}"],
        ["Simples 1a faixa: Anexo III / Anexo V", f"{pct(ANEXO_III[0][1])} / {pct(ANEXO_V[0][1])}"],
        ["INSS do pró-labore mínimo do Fator R", f"{num(CUSTO_FATOR_R * 100)}% da receita"],
        ["Custo das contas grátis por pagante (típico / cheio)",
         f"{brl(custo_cliente(97, 'pro', 'nenhum', 'tipico')['gratis'])} / {brl(custo_cliente(97, 'pro', 'nenhum', 'cheio')['gratis'])}"],
    ])
    print("Custo de IA por cliente por mês (US$ e R$):\n")
    linhas = []
    for p in ("gratis", "essencial", "pro", "studio"):
        t, f = ia_usd(p, "tipico"), ia_usd(p, "cheio")
        linhas.append([p, f"US$ {num(t)} = {brl(t * FX)}", f"US$ {num(f)} = {brl(f * FX)}"])
    tabela(["Plano", "Uso típico", "Uso cheio (115% + cortesia)"], linhas)
    print("Custos fixos do mês por nível:\n")
    tabela(["Nível", "Total por mês"], [[k, brl(v)] for k, v in FIXOS.items()])


def t_custo_por_plano(op: str) -> None:
    titulo, planos = OPCOES[op]
    print(f"## {titulo}: custo e sobra por cliente (cobrança mensal)\n")
    cab = ["Linha"]
    cols = []
    for nome, preco, ia, wa in planos:
        for uso, rot in (("tipico", "típico"), ("cheio", "cheio")):
            cab.append(f"{nome} {brl(preco, 0)} {rot}")
            cols.append(custo_cliente(preco, ia, wa, uso))
    rot = [("receita", "Preço"), ("ia", "IA do dono (lua e segundo plano)"), ("ia_whatsapp", "IA do WhatsApp"),
           ("meta", "Conta da Meta"), ("pagamento", "Taxa de cobrança"), ("nota", "Nota fiscal"),
           ("imposto", "Simples (6%)"), ("inss_fator_r", "INSS do Fator R"), ("perdas", "Perdas (2%)"),
           ("infra", "Infra por conta"), ("gratis", "Contas grátis (3 por pagante)"), ("custos", "Custo total"),
           ("sobra", "Sobra por cliente")]
    linhas = [[r] + [brl(c[k]) for c in cols] for k, r in rot]
    linhas.append(["Margem"] + [pct(c["margem"]) for c in cols])
    tabela(cab, linhas)
    print("Margem no anual (10 mensalidades por ano):\n")
    linhas = []
    for nome, preco, ia, wa in planos:
        t = custo_cliente(preco, ia, wa, "tipico", anual=True)
        f = custo_cliente(preco, ia, wa, "cheio", anual=True)
        linhas.append([f"{nome} {brl(preco * MESES_ANUAL, 0)}/ano", brl(t["receita"]), brl(t["sobra"]), pct(t["margem"]),
                       brl(f["sobra"]), pct(f["margem"])])
    tabela(["Plano", "Receita por mês", "Sobra típico", "Margem típico", "Sobra cheio", "Margem cheio"], linhas)


def t_equilibrio() -> None:
    print("## Ponto de equilíbrio: quantos pagantes cobrem os custos fixos (uso típico / uso cheio, cobrança mensal)\n")
    cab = ["Opção", "Mix"] + [f"{k} ({brl(v, 0)})" for k, v in FIXOS.items()]
    linhas = []
    for op in OPCOES:
        for mix in MIXES[op]:
            st, _ = contribuicao_media(op, mix, "tipico")
            sf, _ = contribuicao_media(op, mix, "cheio")
            linhas.append([op, f"{mix} ({' / '.join(str(round(p * 100)) for p in MIXES[op][mix])})"]
                          + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    tabela(cab, linhas)


def t_quanto_sobra() -> None:
    print("## Quanto sobra no mês para você (Mix 1, uso típico, cobrança mensal, Simples pela faixa da receita)\n")
    for op in OPCOES:
        titulo = OPCOES[op][0]
        cab = ["Linha"] + [f"{n} pagantes" for n in CLIENTES]
        receitas, variaveis, impostos, aliqs = [], [], [], []
        for n in CLIENTES:
            _, rec = contribuicao_media(op, "Mix 1", "tipico")
            aliq = aliquota_efetiva(rec * n * 12, ANEXO_III)
            sobra, rec = contribuicao_media(op, "Mix 1", "tipico", aliquota=aliq)
            receitas.append(rec * n)
            impostos.append(rec * n * aliq)
            variaveis.append(rec * n - sobra * n - rec * n * aliq)
            aliqs.append(aliq)
        linhas = [["Receita"] + [brl(x) for x in receitas],
                  ["Custos que crescem com clientes (sem imposto)"] + [brl(x) for x in variaveis],
                  ["Simples (alíquota efetiva)"] + [f"{brl(i)} ({pct(a)})" for i, a in zip(impostos, aliqs)]]
        for k, v in FIXOS.items():
            linhas.append([f"Sobra com fixos {k}"]
                          + [brl(r - var - i - v) for r, var, i in zip(receitas, variaveis, impostos)])
        print(f"### {titulo}\n")
        tabela(cab, linhas)


def t_dolar() -> None:
    print("## Efeito do dólar: margem por cliente no uso cheio (mensal / anual)\n")
    cab = ["Opção e plano"] + [f"US$ 1 = R$ {num(fx)}" for fx in FX_CENARIOS]
    linhas = []
    for op in ("A", "B"):
        for nome, preco, ia, wa in OPCOES[op][1]:
            linhas.append([f"{op} {nome} {brl(preco, 0)}"] + [
                f"{pct(custo_cliente(preco, ia, wa, 'cheio', fx=fx)['margem'])} / "
                f"{pct(custo_cliente(preco, ia, wa, 'cheio', fx=fx, anual=True)['margem'])}" for fx in FX_CENARIOS])
    tabela(cab, linhas)


def t_whatsapp() -> None:
    print("## Efeito de mais WhatsApp: sobra por cliente Pro no mês (uso cheio da IA do dono)\n")
    cab = ["Volume de WhatsApp"] + [f"{brl(p, 0)}, Meta paga pelo cliente" for p in (97, 127)] + [
        f"{brl(p, 0)}, Meta paga pela Luvela" for p in (97, 127)]
    linhas = []
    for nivel in NIVEIS_WHATSAPP:
        rot = f"{nivel} ({atendimentos(nivel)} atend., Meta {brl(meta_brl(nivel))})"
        cel = []
        for paga in (False, True):
            for preco in (97.0, 127.0):
                c = custo_cliente(preco, "pro", nivel, "cheio", wa_real=nivel, luvela_paga_meta=paga)
                cel.append(f"{brl(c['sobra'])} ({pct(c['margem'])})")
        linhas.append([rot] + cel)
    tabela(cab, linhas)
    print("Studio no mesmo teste (uso cheio, incluindo 20 carrosséis):\n")
    cab = ["Volume de WhatsApp"] + [f"{brl(p, 0)}, Meta paga pelo cliente" for p in (197, 247)] + [
        f"{brl(p, 0)}, Meta paga pela Luvela" for p in (197, 247)]
    linhas = []
    for nivel in NIVEIS_WHATSAPP:
        cel = []
        for paga in (False, True):
            for preco in (197.0, 247.0):
                c = custo_cliente(preco, "studio", nivel, "cheio", wa_real=nivel, luvela_paga_meta=paga)
                cel.append(f"{brl(c['sobra'])} ({pct(c['margem'])})")
        linhas.append([f"{nivel} ({atendimentos(nivel)} atend.)"] + cel)
    tabela(cab, linhas)


def t_regime() -> None:
    print("## Efeito do regime de imposto: margem no uso cheio, mensal (1a faixa do Simples)\n")
    cab = ["Opção e plano", "Anexo III (6% + INSS do Fator R 3,08%)", "Anexo V (15,5%, sem pró-labore)"]
    linhas = []
    for op in OPCOES:
        for nome, preco, ia, wa in OPCOES[op][1]:
            iii = custo_cliente(preco, ia, wa, "cheio")
            v = custo_cliente(preco, ia, wa, "cheio", aliquota=ANEXO_V[0][1], fator_r=False)
            linhas.append([f"{op} {nome} {brl(preco, 0)}", f"{brl(iii['sobra'])} ({pct(iii['margem'])})",
                           f"{brl(v['sobra'])} ({pct(v['margem'])})"])
    tabela(cab, linhas)


def t_resumo() -> None:
    print("## Resumo das opções (cobrança mensal, Mix 1)\n")
    cab = ["Opção", "Planos", "Sobra média por pagante (típico / cheio)", "Margem média (típico / cheio)",
           f"Pagantes para cobrir {NIVEL_FIXO_BASE} ({brl(FIXOS[NIVEL_FIXO_BASE], 0)})"]
    linhas = []
    for op, (titulo, planos) in OPCOES.items():
        st, rt = contribuicao_media(op, "Mix 1", "tipico")
        sf, rf = contribuicao_media(op, "Mix 1", "cheio")
        nomes = " / ".join(f"{n} {brl(p, 0)}" for n, p, _, _ in planos)
        linhas.append([titulo.split(".")[0], nomes, f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}",
                       f"{equilibrio(FIXOS[NIVEL_FIXO_BASE], st)} / {equilibrio(FIXOS[NIVEL_FIXO_BASE], sf)}"])
    tabela(cab, linhas)


CASOS = ((False, "a empresa paga a Meta"), (True, "a Luvela paga a Meta (pela Bird)"))


def t_regua_curva() -> None:
    print("## Opção E: a curva por clientes atendidos no mês (uso cheio: degrau inteiro e lua do Pro inteira)\n")
    print(f"Premissas: {num(CONVERSAS_POR_CLIENTE, 1)} conversa por cliente, {RESPOSTAS_POR_CONVERSA} respostas por "
          f"conversa, {num(LEMBRETES_POR_CLIENTE + COBRANCAS_POR_CLIENTE, 1)} modelo de utilidade por cliente, "
          f"{pct(FATIA_JANELA_GRATIS)} das conversas vindas de anúncio, margem alvo {pct(MARGEM_ALVO)}, "
          f"dólar R$ {num(FX, 4)}.\n")
    print("Mensagens do mês por categoria:\n")
    linhas = []
    for n in CURVA:
        m = mensagens_mes(n)
        linhas.append([num(n, 0), num(m["servico"], 0), num(m["servico_anuncio"], 0), num(m["servico_franquia"], 0),
                       num(m["servico_cobrado"], 0), num(m["utilidade"], 0), num(m["utilidade_cobrada"], 0),
                       num(m["enviadas"], 0)])
    tabela(["Clientes", "Respostas (serviço)", "Grátis por anúncio", "Grátis na franquia de 1.000", "Serviço cobrado",
            "Utilidade", "Utilidade cobrada", "Enviadas no total"], linhas)
    print("Custos e preço:\n")
    linhas = []
    for n in CURVA:
        a = custo_regua(n, 0.0, luvela_paga_meta=False)
        b = custo_regua(n, 0.0, luvela_paga_meta=True)
        pa, pb = preco_exato(n, luvela_paga_meta=False), preco_exato(n, luvela_paga_meta=True)
        linhas.append([num(n, 0), brl(a["ia_whatsapp"]), brl(a["meta_cliente"]), brl(b["meta"]),
                       f"{brl(pa)} → {brl(arredondar_preco(pa), 0)}", f"{brl(pb)} → {brl(arredondar_preco(pb), 0)}",
                       brl(arredondar_preco(pa) + a["meta_cliente"])])
    tabela(["Clientes", "IA do WhatsApp", "Conta da Meta (empresa paga, R$)", "Meta + Bird (Luvela paga)",
            "Preço, empresa paga a Meta (exato → cobrado)", "Preço, Luvela paga a Meta (exato → cobrado)",
            "O dono gasta no total, empresa paga a Meta"], linhas)
    print(f"Até {num(clientes_ate_franquia(), 0)} clientes atendidos no mês as 1.000 respostas grátis do número cobrem "
          f"todo o serviço; a conta da Meta é só a dos lembretes e avisos.\n")


def t_regua_degraus() -> None:
    print("## Opção E: os degraus da régua (preço cobrado; margem no uso cheio e no típico)\n")
    for paga, rotulo in CASOS:
        print(f"### Quando {rotulo}\n")
        linhas = []
        for i, d in enumerate(DEGRAUS):
            preco = preco_degrau(d, luvela_paga_meta=paga)
            cheio = custo_regua(d, preco, luvela_paga_meta=paga)
            tip = custo_regua(tipico_do_degrau(i), preco, luvela_paga_meta=paga, uso_dono="tipico")
            linha = [f"até {num(d, 0)}", brl(preco, 0), f"{brl(cheio['sobra'])} ({pct(cheio['margem'])})",
                     f"{brl(tip['sobra'])} ({pct(tip['margem'])})"]
            if not paga:
                linha.append(f"{brl(custo_regua(tipico_do_degrau(i), preco, luvela_paga_meta=False)['meta_cliente'])}"
                             f" a {brl(cheio['meta_cliente'])}")
            else:
                rep = preco_repasse_sem_margem(d)
                linha.append(f"{brl(rep, 0)} ({pct(custo_regua(d, rep, luvela_paga_meta=True)['margem'])})")
            linhas.append(linha)
        cab = ["Degrau (clientes no mês)", "Preço por mês", "Sobra cheio", "Sobra típico (meio do degrau, lua típica)"]
        cab.append("Conta da Meta estimada (meio a topo do degrau)" if not paga
                   else "Preço se Meta e Bird forem repassadas sem margem (margem cheio)")
        tabela(cab, linhas)
        print(f"Acima de {num(DEGRAUS[-1], 0)} clientes: \"fale com a gente\", ou "
              f"{brl(preco_por_cem_extras(luvela_paga_meta=paga), 0)} por 100 clientes a mais.\n")
    print("### O mesmo degrau com outra margem alvo (a empresa paga a Meta)\n")
    alvos = (0.50, 0.55, MARGEM_ALVO)
    tabela(["Degrau"] + [f"Margem alvo {pct(a)}" for a in alvos],
           [[f"até {num(d, 0)}"] + [brl(arredondar_preco(preco_exato(d, luvela_paga_meta=False, margem=a)), 0)
                                    for a in alvos] for d in DEGRAUS])
    print("### Os preços de fundador de hoje dentro da régua (a empresa paga a Meta, margem no uso cheio / típico)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS[:4]):
        cel = []
        for preco in (97.0, 197.0):
            f = custo_regua(d, preco, luvela_paga_meta=False)
            t = custo_regua(tipico_do_degrau(i), preco, luvela_paga_meta=False, uso_dono="tipico")
            cel.append(f"{pct(f['margem'])} / {pct(t['margem'])}")
        linhas.append([f"até {num(d, 0)}"] + cel)
    tabela(["Degrau", "R$ 97", "R$ 197"], linhas)


def t_regua_equilibrio() -> None:
    print("## Opção E: ponto de equilíbrio e comparação (cobrança mensal)\n")
    mix = " / ".join(f"{num(d, 0)}: {round(p * 100)}%" for d, p in MIX_DEGRAUS.items())
    print(f"Mix dos degraus (PREMISSA): {mix}.\n")
    linhas = []
    for paga, rotulo in CASOS:
        st, rt = sobra_media_regua(luvela_paga_meta=paga, uso="tipico")
        sf, rf = sobra_media_regua(luvela_paga_meta=paga, uso="cheio")
        linhas.append([f"E, {rotulo}", brl(rt), f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}"]
                      + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    for op in ("A", "B", "D"):
        st, rt = contribuicao_media(op, "Mix 1", "tipico")
        sf, rf = contribuicao_media(op, "Mix 1", "cheio")
        linhas.append([f"{op} (Mix 1)", brl(rt), f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}"]
                      + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    tabela(["Opção", "Receita média por pagante", "Sobra média (típico / cheio)", "Margem média (típico / cheio)"]
           + [f"Pagantes para {k} ({brl(v, 0)})" for k, v in FIXOS.items()], linhas)


def t_regua_sensibilidade() -> None:
    print("## Opção E: sensibilidade (margem no uso cheio com o preço do degrau fixo)\n")
    for paga, rotulo in CASOS:
        print(f"### Dólar, quando {rotulo}\n")
        linhas = []
        for d in DEGRAUS:
            preco = preco_degrau(d, luvela_paga_meta=paga)
            linhas.append([f"até {num(d, 0)} ({brl(preco, 0)})"] + [
                pct(custo_regua(d, preco, luvela_paga_meta=paga, fx=fx)["margem"]) for fx in FX_CENARIOS])
        tabela(["Degrau"] + [f"US$ 1 = R$ {num(fx)}" for fx in FX_CENARIOS], linhas)
    for paga, rotulo in CASOS:
        print(f"### Clientes mais conversadores, quando {rotulo}\n")
        linhas = []
        for d in DEGRAUS:
            preco = preco_degrau(d, luvela_paga_meta=paga)
            cel = []
            for _, conv, resp in CONVERSA_CENARIOS:
                c = custo_regua(d, preco, luvela_paga_meta=paga, conv=conv, resp=resp)
                novo = preco_degrau(d, luvela_paga_meta=paga, conv=conv, resp=resp)
                cel.append(f"{pct(c['margem'])} (precisaria {brl(novo, 0)})")
            linhas.append([f"até {num(d, 0)} ({brl(preco, 0)})"] + cel)
        tabela(["Degrau"] + [r for r, _, _ in CONVERSA_CENARIOS], linhas)
    print("Até onde as 1.000 respostas grátis cobrem o serviço: "
          + "; ".join(f"{r}: {num(clientes_ate_franquia(c, s), 0)} clientes" for r, c, s in CONVERSA_CENARIOS) + ".\n")


def sobra_pct(c: dict) -> str:
    return f"{brl(c['sobra'])} ({pct(c['margem'])})"


def t_f_degraus() -> None:
    nome = PARCEIROS[PARCEIRO_LANCAMENTO]
    print("## Opção F (decidida): plano + mensagens para clientes\n")
    print(f"Parceiro que paga a Meta: {nome} (US$ {num(GUPSHUP_USD_POR_MENSAGEM, 3)} por mensagem enviada ou recebida, "
          f"mais a Meta, US$ {num(META_USD_POR_MENSAGEM, 4)} por mensagem cobrada); dólar R$ {num(FX, 4)} com IOF; "
          f"imposto sobre a conta de fora {pct(IMPOSTO_CONTA_EXTERIOR)} (nao confirmado); folga de risco "
          f"{pct(FOLGA_RISCO)}; parte proporcional sobre o preço {pct(PARTE_PROPORCIONAL)}; margem alvo do plano "
          f"{pct(MARGEM_ALVO)}; todos os clientes pelo WhatsApp (Instagram {pct(FATIA_INSTAGRAM)}).\n")
    print("### As três linhas de cada degrau, e o que fica com a Luvela\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        plano, msg, total = precos_f(d)
        cheio = custo_f(d, plano, msg)
        tip = custo_f(tipico_do_degrau(i), plano, msg, uso_dono="tipico")
        linhas.append([f"até {num(d, 0)}", brl(plano, 0), brl(msg, 0), brl(total, 0),
                       f"{brl(cheio['meta'])} → {brl(mensagens_exato(d))}", sobra_pct(cheio), sobra_pct(tip),
                       brl(cheio["sobra_mensagens"])])
    tabela(["Degrau (clientes no mês)", "Plano", "Mensagens para clientes", "Total por mês",
            f"Meta + {nome} no topo → com folga e imposto (exato)", "Fica com a Luvela, uso cheio",
            "Fica com a Luvela, uso típico (meio do degrau)", "Sobra só da linha de mensagens, uso cheio"], linhas)

    print("### Quantas mensagens cabem em cada degrau (no topo, com as premissas de base)\n")
    linhas = []
    for d in DEGRAUS:
        m = mensagens_mes(d)
        linhas.append([f"até {num(d, 0)}", num(m["conversas"], 0), num(m["servico"], 0), num(m["utilidade"], 0),
                       num(mensagens_incluidas(d), 0), num(m["recebidas"], 0),
                       num(m["servico_cobrado"] + m["utilidade_cobrada"], 0)])
    tabela(["Degrau", "Conversas", "Respostas da Luvela", "Lembretes e avisos de pagamento",
            "Mensagens que a Luvela manda (franquia do degrau)", "Mensagens que os clientes mandam",
            "Dessas, cobradas pela Meta"], linhas)

    extra_plano, extra_msg = extras_por_cem_f()
    print(f"Acima de {num(DEGRAUS[-1], 0)} clientes: \"Fale com a gente\"; até a conversa, cada 100 clientes a mais "
          f"custam {brl(extra_plano, 0)} de plano + {brl(extra_msg, 0)} de mensagens = {brl(extra_plano + extra_msg, 0)}.\n")
    print(f"Pacote extra de {num(PACOTE_EXTRA_MENSAGENS, 0)} mensagens (pior caso: todas cobradas pela Meta, com a IA "
          f"das respostas): {brl(preco_pacote_extra(), 0)} pela {nome}, {brl(preco_pacote_extra('bird'), 0)} pela Bird.\n")


def t_f_comparacao() -> None:
    print("## Opção F: incluso contra \"a empresa paga a Meta\" (o que o dono paga por mês, topo do degrau)\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        _, msg_b, total_b = precos_f(d, "bird")
        e1_meta = custo_regua(d, 0.0, luvela_paga_meta=False)["meta_cliente"]
        e1_total = plano + e1_meta
        dif = total - e1_total
        linhas.append([f"até {num(d, 0)}", f"{brl(plano, 0)} + {brl(msg, 0)} = {brl(total, 0)}",
                       f"{brl(plano, 0)} + {brl(msg_b, 0)} = {brl(total_b, 0)}",
                       f"{brl(plano, 0)} + {brl(e1_meta)} = {brl(e1_total)}", f"{brl(dif)} ({pct(dif / e1_total)})"])
    tabela(["Degrau", f"Incluso pela {PARCEIROS[PARCEIRO_LANCAMENTO]} (plano + mensagens = total)",
            "Incluso pela Bird (plano + mensagens = total)", "A empresa paga a Meta (E1: plano + Meta em reais)",
            f"Diferença, incluso pela {PARCEIROS[PARCEIRO_LANCAMENTO]} contra E1"], linhas)

    print("### Os preços de fundador na régua da opção F (plano de fundador + mensagens; margem no uso cheio / típico)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS[:4]):
        msg = mensagens_degrau(d)
        cel = []
        for plano in (97.0, 197.0, plano_degrau(d) - DESCONTO_FUNDADOR):
            f = custo_f(d, plano, msg)
            t = custo_f(tipico_do_degrau(i), plano, msg, uso_dono="tipico")
            cel.append(f"{brl(plano + msg, 0)}: {pct(f['margem'])} / {pct(t['margem'])}")
        linhas.append([f"até {num(d, 0)} (plano de lista {brl(plano_degrau(d), 0)})", brl(msg, 0)] + cel)
    tabela(["Degrau", "Mensagens para clientes", "Plano R$ 97 + mensagens (total: margem)",
            "Plano R$ 197 + mensagens (total: margem)",
            f"Plano de lista menos {brl(DESCONTO_FUNDADOR, 0)} + mensagens (total: margem)"], linhas)

    print("### Ponto de equilíbrio (cobrança mensal, mix dos degraus da opção E)\n")
    linhas = []
    for parceiro in (PARCEIRO_LANCAMENTO, "bird"):
        st, rt = sobra_media_f(parceiro, uso="tipico")
        sf, rf = sobra_media_f(parceiro, uso="cheio")
        linhas.append([f"F, incluso pela {PARCEIROS[parceiro]}", brl(rt), f"{brl(st)} / {brl(sf)}",
                       f"{pct(st / rt)} / {pct(sf / rf)}"]
                      + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    st, rt = sobra_media_regua(luvela_paga_meta=False, uso="tipico")
    sf, rf = sobra_media_regua(luvela_paga_meta=False, uso="cheio")
    linhas.append(["E1, a empresa paga a Meta", brl(rt), f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}"]
                  + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    for op in ("A", "B"):
        st, rt = contribuicao_media(op, "Mix 1", "tipico")
        sf, rf = contribuicao_media(op, "Mix 1", "cheio")
        linhas.append([f"{op} (Mix 1)", brl(rt), f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}"]
                      + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    tabela(["Opção", "Receita média por pagante", "Sobra média (típico / cheio)", "Margem média (típico / cheio)"]
           + [f"Pagantes para {k} ({brl(v, 0)})" for k, v in FIXOS.items()], linhas)
    print(f"Fora do cálculo por empresa: a Bird pede o plano Growth (US$ {num(BIRD_DEPOSITO_MINIMO_USD, 0)} por mês, "
          f"{brl(BIRD_DEPOSITO_MINIMO_USD * FX)}), que vira saldo de mensagens; a Gupshup, mensalidade de parceiro "
          f"nao confirmada (o modelo usa US$ {num(GUPSHUP_FIXO_USD, 0)}).\n")


def t_f_sensibilidade() -> None:
    print("## Opção F: sensibilidade (preços do degrau parados, uso cheio)\n")
    print("Em cada célula: a margem do total e, depois do ponto e vírgula, a sobra só da linha de mensagens.\n")
    print("### Dólar\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        cel = []
        for fx in FX_CENARIOS:
            c = custo_f(d, plano, msg, fx=fx)
            cel.append(f"{pct(c['margem'])}; {brl(c['sobra_mensagens'])}")
        custo_por_real = custo_f(d, plano, msg)["meta"] / FX  # a conta da Meta e do parceiro cresce junto com o dólar
        cel.append(f"R$ {num(msg * (1 - PARTE_PROPORCIONAL) / custo_por_real)}")
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"] + cel)
    tabela(["Degrau (total)"] + [f"US$ 1 = R$ {num(fx)}" for fx in FX_CENARIOS]
           + ["A linha de mensagens empata com o dólar a"], linhas)

    print("### Clientes mais conversadores\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        cel = []
        for _, conv, resp in CONVERSA_CENARIOS:
            c = custo_f(d, plano, msg, conv=conv, resp=resp)
            cel.append(f"{pct(c['margem'])}; {brl(c['sobra_mensagens'])}")
        r_msg = respostas_de_empate(d, "sobra_mensagens")
        r_tot = respostas_de_empate(d, "sobra")
        cel.append(num(CONVERSAS_POR_CLIENTE * r_msg, 1))
        cel.append("nunca" if math.isinf(r_tot) else num(CONVERSAS_POR_CLIENTE * r_tot, 1))
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"] + cel)
    base = CONVERSAS_POR_CLIENTE * RESPOSTAS_POR_CONVERSA
    tabela(["Degrau (total)"] + [r for r, _, _ in CONVERSA_CENARIOS]
           + [f"A linha de mensagens empata com (respostas por cliente no mês; base {num(base, 0)})",
              "O total dá prejuízo com (respostas por cliente no mês)"], linhas)

    pacote = preco_pacote_extra()
    print(f"### O que protege: a franquia de mensagens do degrau, o aviso e o pacote extra de "
          f"{num(PACOTE_EXTRA_MENSAGENS, 0)} mensagens ({brl(pacote, 0)})\n")
    print("Com os mesmos clientes, mas mais conversa: quantas mensagens passam da franquia do degrau, quantos pacotes "
          "isso dá e a margem do total com os pacotes pagos.\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        cel = []
        for _, conv, resp in CONVERSA_CENARIOS[1:]:
            passou = max(0.0, mensagens_mes(d, conv, resp)["enviadas"] - mensagens_incluidas(d))
            pacotes = math.ceil(passou / PACOTE_EXTRA_MENSAGENS - 1e-9)
            c = custo_f(d, plano + pacotes * pacote, msg, conv=conv, resp=resp)
            cel.append(f"{num(passou, 0)} a mais, {pacotes} {'pacote' if pacotes == 1 else 'pacotes'}: {sobra_pct(c)}")
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})", num(mensagens_incluidas(d), 0)] + cel)
    tabela(["Degrau (total)", "Franquia de mensagens do degrau"] + [r for r, _, _ in CONVERSA_CENARIOS[1:]], linhas)

    print(f"### Se as 1.000 respostas grátis da Meta não chegarem a nós pela {PARCEIROS[PARCEIRO_LANCAMENTO]}\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        c = custo_f(d, plano, msg, franquia=False)
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})", brl(msg, 0), brl(c["meta"]), brl(c["sobra_mensagens"]),
                       pct(c["margem"])])
    tabela(["Degrau (total)", "Mensagens para clientes cobradas", "Meta + parceiro sem a franquia",
            "Sobra da linha de mensagens", "Margem do total"], linhas)

    print("### Clientes atendidos pelo Instagram (contam na régua; a Meta não cobra a mensagem)\n")
    linhas = []
    for d in DEGRAUS:
        plano, msg, total = precos_f(d)
        cel = []
        for ig in INSTAGRAM_CENARIOS:
            c = custo_f(d, plano, msg, fatia_ig=ig)
            cel.append(f"{brl(c['meta'])}; {pct(c['margem'])}")
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"] + cel)
    tabela(["Degrau (total)"] + [f"{pct(ig)} pelo Instagram (custo das mensagens; margem do total)"
                                 for ig in INSTAGRAM_CENARIOS], linhas)


def nome_g(d: float) -> str:
    return NOMES_G.get(d, f"Até {num(d, 0)} clientes")


def kept(c: dict) -> str:
    return f"{brl(c['sobra'])} ({pct(c['margem'])})"


def t_g_entradas() -> None:
    print("## Opção G (recomendada): uma escada só, com a entrada MEI\n")
    print("Premissas e decisões desta opção (constantes da seção 11 do script):\n")
    alvos = " / ".join(f"{num(d, 0)}: {pct(MARGENS_ALVO_G[d])}" for d in DEGRAUS[1:4])
    mix = " / ".join(f"{num(d, 0)}: {round(p * 100)}%" for d, p in MIX_G.items())
    linhas = [
        ["Degraus (clientes atendidos no mês)", " / ".join(num(d, 0) for d in DEGRAUS) + " / Mais de 2.000",
         "decisão do diretor (os da opção E)"],
        ["Total alvo do Luvela MEI (até 100)", f"{brl(TOTAL_MEI_ALVO, 0)}; pisos: {pct(PISO_MEI_TIPICO)} no mês típico "
                                               f"e {pct(PISO_MEI_CHEIO)} no uso cheio (sobre o total)",
         "decisão do diretor"],
        ["Lua do assistente", f"Luvela MEI US$ {num(LUA_MEI_USD)}; de 200 para cima a do Pro, US$ {num(LUA_PRO_USD)}",
         "MEI: premissa (decisão 2); Pro: medido no código"],
        ["Margem alvo do plano no uso cheio", f"{alvos}; de 500 para cima {pct(MARGENS_ALVO_G[DEGRAUS[-1]])} (opção F)",
         "decisão do diretor"],
        ["Mensagens por cliente atendido", f"{num(CONVERSAS_POR_CLIENTE, 1)} conversa, {RESPOSTAS_POR_CONVERSA} respostas "
                                           f"por conversa, {num(LEMBRETES_POR_CLIENTE + COBRANCAS_POR_CLIENTE, 1)} "
                                           f"lembrete ou aviso de pagamento",
         "premissa (o piloto mede)"],
        ["Mensagens para clientes", f"custo da Meta e do parceiro no topo do degrau x {num(1 + FOLGA_RISCO)} de folga, "
                                    f"por cima de {pct(PARTE_PROPORCIONAL_G)} (Simples, INSS do Fator R, perdas e "
                                    f"cartão), em múltiplos de R$ 10, sem lucro",
         "regra da opção F; a folga de 10% é premissa"],
        ["Taxa do parceiro", f"Gupshup US$ {num(GUPSHUP_USD_POR_MENSAGEM, 3)} por mensagem enviada ou recebida; Bird "
                             f"US$ {num(BIRD_USD_POR_ENVIADA, 3)} por enviada; mais a Meta, US$ "
                             f"{num(META_USD_POR_MENSAGEM, 4)} por mensagem cobrada",
         "publicado; da Gupshup, a mensalidade de parceiro, Pix ou boleto, a coexistência e as 1.000 grátis: "
         "nao confirmado"],
        ["Imposto sobre a conta paga fora do Brasil", pct(IMPOSTO_CONTA_EXTERIOR), "nao confirmado (contador)"],
        ["Conta paga direto (estimativa)", f"tabela da Meta em reais, R$ {num(META_POR_MENSAGEM, 3)} por mensagem cobrada",
         "lida em 08/11/2026; nao confirmado hoje"],
        ["Instagram", "conta como cliente atendido; o preço supõe todos pelo WhatsApp",
         "premissa; a Meta não cobrar a mensagem do Instagram: nao confirmado"],
        ["Pix do Asaas no modelo", f"{brl(ASAAS_PIX_G)} por Pix ({brl(ASAAS_PIX_PROMO)} nos 3 primeiros meses); "
                                   f"cartão {brl(ASAAS_CARTAO_FIXO)} + {num(ASAAS_CARTAO_PCT * 100)}%; "
                                   f"{round(FATIA_PIX_G * 100)}% pagam por Pix",
         "publicado (pesquisa 16; a página já mostrou R$ 1,59 e R$ 2,15); os 70% são premissa"],
        ["Dólar", f"R$ {num(FX, 4)} (PTAX 12/11/2026 + IOF 3,5%)", "publicado"],
        ["Contas grátis por pagante", f"{GRATIS_POR_PAGANTE}, cada uma com o Kit MEI ({brl(KIT_MEI_BRL)} por mês)",
         "premissa"],
        ["Mix de pagantes", mix, "premissa (pesquisa 17)"],
        ["Preço de lançamento", f"{VAGAS_LANCAMENTO} primeiras empresas travam o total por {MESES_TRAVA} meses "
                                f"(trava, não desconto)", "decisão do diretor"],
    ]
    tabela(["Entrada", "Valor", "Origem"], linhas)


def t_g_escada() -> None:
    print("### A escada final (Gupshup pagando a Meta por nós)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        plano, msg, total = precos_g(d)
        tip = custo_g_degrau(i, uso="tipico")
        cheio = custo_g_degrau(i)
        linhas.append([f"até {num(d, 0)}", nome_g(d), brl(plano, 0), brl(msg, 0), brl(total, 0),
                       num(mensagens_incluidas(d), 0), kept(tip), kept(cheio),
                       f"{pct(MARGENS_ALVO_G[d])}" + (" (piso)" if d == DEGRAUS[0] else "")])
    tabela(["Degrau (clientes no mês)", "Nome", "Seu plano", "Mensagens para clientes", "Total por mês",
            "Mensagens que cabem (a Luvela manda)", "Fica com a Luvela, mês típico (meio do degrau)",
            "Fica com a Luvela, uso cheio", "Margem alvo do plano"], linhas)
    totais = [precos_g(d)[2] for d in DEGRAUS]
    saltos = " / ".join(f"{num(b / a, 2)}x" for a, b in zip(totais, totais[1:]))
    plano_x, msg_x = extras_por_cem_g()
    print(f"Quantas vezes o total de cada degrau é o do anterior: {saltos}. O degrau depois do MEI custa "
          f"{num(totais[1] / totais[0], 2)} vezes o MEI (limite da decisão: {num(SALTO_MAXIMO, 0)} vezes).\n")
    print(f"Acima de {num(DEGRAUS[-1], 0)} clientes: \"Fale com a gente\"; até a conversa, cada 100 clientes a mais "
          f"custam {brl(plano_x, 0)} de plano + {brl(msg_x, 0)} de mensagens = {brl(plano_x + msg_x, 0)}.\n")


def t_g_dono() -> None:
    print("### A escada como o dono vê\n")
    linhas = [[f"até {num(d, 0)} clientes" + (" (Luvela MEI)" if d == DEGRAUS[0] else ""), brl(p, 0), brl(m, 0),
               brl(t, 0)] for d in DEGRAUS for p, m, t in [precos_g(d)]]
    linhas.append(["Mais de 2.000 clientes", "Fale com a gente", "", ""])
    tabela(["Quantos clientes você atende por mês?", "Seu plano", "Mensagens para clientes", "Total por mês"], linhas)


def t_g_casos() -> None:
    print("### A mesma escada nos três casos do parceiro (decisão 9)\n")
    print("Seu plano não muda; muda só a linha de mensagens. No caso \"todos pagam direto\" a Luvela cobra só o plano e "
          "a empresa paga a Meta no cartão dela (estimativa do meio ao topo do degrau, pela tabela da Meta em reais, "
          f"R$ {num(META_POR_MENSAGEM, 3)} por mensagem cobrada: nao confirmado hoje). As colunas da Gupshup e da Bird "
          "usam as taxas publicadas; os termos da Gupshup são nao confirmado.\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        cel = [f"até {num(d, 0)}"]
        for caso in ("gupshup", "bird"):
            plano, msg, total = precos_g(d, caso)
            cel.append(f"{brl(plano, 0)} + {brl(msg, 0)} = {brl(total, 0)}; {pct(custo_g_degrau(i, caso)['margem'])}")
        plano = plano_g(d)
        lo, hi = meta_direta_faixa(i)
        cel.append(f"{brl(plano, 0)} + {brl(lo)} a {brl(hi)} = {brl(plano + lo)} a {brl(plano + hi)}; "
                   f"{pct(custo_g_degrau(i, 'direto')['margem'])}")
        linhas.append(cel)
    tabela(["Degrau", f"{CASOS_G['gupshup']} (total; fica no uso cheio)", f"{CASOS_G['bird']} (total; fica no uso cheio)",
            f"{CASOS_G['direto']} (plano + conta da Meta; fica no uso cheio)"], linhas)
    tip_b, cheio_b = margens_mei(TOTAL_MEI_ALVO, LUA_MEI_USD, "bird")
    msg_b = mensagens_g(DEGRAUS[0], "bird")
    preso = custo_g(DEGRAUS[0], TOTAL_MEI_ALVO - msg_b, msg_b, "bird", lua=LUA_MEI_USD)
    print(f"Com a Bird, o Luvela MEI passa a {brl(precos_g(DEGRAUS[0], 'bird')[2], 0)} (a linha de mensagens sobe para "
          f"{brl(msg_b, 0)}) e deixa {pct(tip_b['margem'])} no mês típico e {pct(cheio_b['margem'])} no uso cheio. "
          f"Mantido em {brl(TOTAL_MEI_ALVO, 0)} com a Bird, o uso cheio deixaria {pct(preso['margem'])}.\n")


def t_g_duas_formas() -> None:
    print(f"### Os dois jeitos de pagar, a partir de \"até {num(DEGRAUS_DIRETO()[0], 0)}\" (decisão 4)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        if d < DEGRAU_PAGAR_DIRETO:
            continue
        plano, msg, total = precos_g(d)
        lo, hi = meta_direta_faixa(i)
        junto = custo_g_degrau(i)
        direto = custo_g_degrau(i, "direto")
        linhas.append([f"até {num(d, 0)}", f"{brl(plano, 0)} + {brl(msg, 0)} = {brl(total, 0)}",
                       f"{brl(plano, 0)} + {brl(lo)} a {brl(hi)} = {brl(plano + lo)} a {brl(plano + hi)}",
                       f"{brl(total - plano - hi)} a {brl(total - plano - lo)}",
                       f"{kept(junto)} / {kept(direto)}"])
    tabela(["Degrau", "Junto com a Luvela (Seu plano + Mensagens para clientes = Total)",
            "Direto ao WhatsApp (Seu plano para a Luvela + conta da Meta estimada = total)",
            "O dono economiza por mês, pagando direto", "Fica com a Luvela no uso cheio (junto / direto)"], linhas)


def DEGRAUS_DIRETO() -> list[float]:
    return [d for d in DEGRAUS if d >= DEGRAU_PAGAR_DIRETO]


def t_g_mei() -> None:
    d = DEGRAUS[0]
    plano, msg, total = precos_g(d)
    print("### O Luvela MEI em detalhe (até 100 clientes)\n")
    print(f"{nome_g(d)}: Seu plano {brl(plano, 0)} + Mensagens para clientes {brl(msg, 0)} = {brl(total, 0)} por mês. "
          f"Os pisos valem sobre o total: {pct(PISO_MEI_TIPICO)} no mês típico (50 clientes, lua típica) e "
          f"{pct(PISO_MEI_CHEIO)} no uso cheio (100 clientes, lua cheia com a faixa econômica e a cortesia).\n")
    linhas = []

    def linha(rotulo: str, total_: float, lua: float, caso: str = "gupshup", **kw) -> None:
        tip, cheio = margens_mei(total_, lua, caso, **kw)
        ok = tip["margem"] >= PISO_MEI_TIPICO - 1e-9 and cheio["margem"] >= PISO_MEI_CHEIO - 1e-9
        linhas.append([rotulo, brl(tip["receita"], 0), f"US$ {num(lua)}", kept(tip), kept(cheio),
                       "sim" if ok else "não"])

    linha(f"Total alvo com a lua do MEI", TOTAL_MEI_ALVO, LUA_MEI_USD)
    linha("Total alvo com a lua do Pro", TOTAL_MEI_ALVO, LUA_PRO_USD)
    menor_pro = menor_total_mei(LUA_PRO_USD)
    linha("Menor total terminado em 9 com a lua do Pro", menor_pro, LUA_PRO_USD)
    lua_max = lua_maxima_mei()
    linha("Total alvo com a maior lua que cabe", TOTAL_MEI_ALVO, lua_max)
    linha("Total alvo nos 3 primeiros meses do Asaas (Pix a R$ 0,99)", TOTAL_MEI_ALVO, LUA_MEI_USD, pix=ASAAS_PIX_PROMO)
    linha("Total alvo num mês de cortesia (10% de mensagens a mais, pagas pela Luvela)", TOTAL_MEI_ALVO, LUA_MEI_USD,
          mensagens_cortesia=CORTESIA_MENSAGENS * mensagens_incluidas(d))
    linha("Total alvo com 5 contas grátis por pagante, em vez de 3", TOTAL_MEI_ALVO, LUA_MEI_USD, gratis_por_pagante=5)
    tabela(["Caso", "O dono paga", "Lua", "Fica com a Luvela, mês típico", "Fica com a Luvela, uso cheio",
            "Cumpre os pisos?"], linhas)
    print("Outros totais para o MEI: a maior lua que ainda cumpre os dois pisos (de 5 em 5 centavos de dólar):\n")
    linhas = []
    for t in (TOTAL_MEI_ALVO - 30, TOTAL_MEI_ALVO - 20, TOTAL_MEI_ALVO - 10, TOTAL_MEI_ALVO, TOTAL_MEI_ALVO + 10):
        if cumpre_pisos(t, 0.05):
            lua = lua_maxima_mei(t)
            linhas.append([brl(t, 0), f"US$ {num(lua)}", pct(lua / LUA_PRO_USD) + " da lua do Pro",
                           num(lua / CUSTO_MENSAGEM_DONO_USD, 0)])
        else:
            linhas.append([brl(t, 0), "nenhuma", "não fecha nem sem assistente", ""])
    tabela(["Total do MEI", "Maior lua", "Comparada com a do Pro",
            f"Conversas com o dono por mês, se só conversar (US$ {num(CUSTO_MENSAGEM_DONO_USD, 3)} cada, medido)"],
           linhas)
    plano_d = plano_g(d)
    lo, hi = meta_direta_faixa(0)
    direto = custo_g_degrau(0, "direto")
    print(f"Se todos pagarem direto (nenhum parceiro confirmado), o MEI paga {brl(plano_d, 0)} à Luvela e de "
          f"{brl(lo)} a {brl(hi)} à Meta; a Luvela fica com {kept(direto)} no uso cheio.\n")

    print("O que a lua menor quer dizer no dia a dia (lua inteira, sem a faixa econômica; o perfil típico do Pro, "
          f"que custa US$ {num(LUA_TIPICA_USD['pro'])} no modelo, na proporção da lua):\n")
    mei, pro = lua_em_uso(LUA_MEI_USD), lua_em_uso(LUA_PRO_USD)
    linhas = [["Lua do mês", f"US$ {num(LUA_MEI_USD)} = {brl(LUA_MEI_USD * FX)}", f"US$ {num(LUA_PRO_USD)} = "
               f"{brl(LUA_PRO_USD * FX)}", pct(1 - LUA_MEI_USD / LUA_PRO_USD) + " a menos"]]
    for k in PERFIL_TIPICO_PRO:
        casas = 0 if PERFIL_TIPICO_PRO[k] >= 10 else 1
        linhas.append([f"Num mês com tudo misturado: {k}", num(mei[k], casas), num(pro[k], casas),
                       num(pro[k] - mei[k], casas) + " a menos"])
    linhas.append(["Num mês típico (54% da lua): conversas com o dono",
                   num(mei["conversas com o dono"] * FRACAO_TIPICA_PRO, 0),
                   num(pro["conversas com o dono"] * FRACAO_TIPICA_PRO, 0), ""])
    linhas.append([f"Só conversa, na conta conservadora (US$ {num(CUSTO_MENSAGEM_DONO_USD, 3)} por mensagem, medido)",
                   num(LUA_MEI_USD / CUSTO_MENSAGEM_DONO_USD, 0), num(LUA_PRO_USD / CUSTO_MENSAGEM_DONO_USD, 0),
                   num((LUA_PRO_USD - LUA_MEI_USD) / CUSTO_MENSAGEM_DONO_USD, 0) + " a menos"])
    tabela(["", nome_g(d), "Degraus de 200 para cima", "Diferença"], linhas)
    medido = (mei["conversas com o dono"] * CUSTO_MENSAGEM_DONO_USD + mei["notas lidas"] * CUSTO_NOTA_USD)
    print(f"Cuidado com as linhas \"tudo misturado\": pelos custos medidos (US$ {num(CUSTO_MENSAGEM_DONO_USD, 3)} por "
          f"conversa e US$ {num(CUSTO_NOTA_USD, 3)} por nota), só as {num(mei['conversas com o dono'], 0)} conversas e as "
          f"{num(mei['notas lidas'], 0)} notas do MEI já custariam US$ {num(medido)}, mais que a lua de "
          f"US$ {num(LUA_MEI_USD)} (US$ {num(LUA_MEI_USD * (1 + FAIXA_ECONOMICA))} com a faixa econômica). O perfil do "
          f"modelo pode exagerar o que cabe. Para o dono, só se promete a conta conservadora: umas "
          f"{num(LUA_MEI_USD / CUSTO_MENSAGEM_DONO_USD, 0)} conversas por mês se ele só conversar (umas "
          f"{num(LUA_PRO_USD / CUSTO_MENSAGEM_DONO_USD, 0)} nos degraus de 200 para cima), e menos se mandar áudios e "
          f"notas.\n")
    print(f"A lua cheia ainda segue na faixa econômica até {pct(FAIXA_ECONOMICA)} acima, como no Pro. O atendimento "
          f"aos clientes no WhatsApp não sai da lua: ele está no degrau.\n")


def t_g_conteudo() -> None:
    print(f"### O adicional \"Conteúdo\" ({CONTEUDO_CARROSSEIS} carrosséis por mês)\n")
    cheio_usd, tip_usd = CARROSSEIS_USD["cheio"], CARROSSEIS_USD["tipico"]
    preco = arredondar_9(cheio_usd * FX / (1 - MARGEM_CONTEUDO - PARTE_PROPORCIONAL_G))
    linhas = []
    for uso, usd in (("típico (9 normais e 3 no capricho)", tip_usd), ("cheio (15 normais e 5 no capricho)", cheio_usd)):
        custo = usd * FX + preco * PARTE_PROPORCIONAL_G
        linhas.append([uso, brl(usd * FX), brl(preco * PARTE_PROPORCIONAL_G), brl(preco - custo),
                       pct((preco - custo) / preco)])
    abaixo = preco - 10
    m_abaixo = (abaixo - cheio_usd * FX - abaixo * PARTE_PROPORCIONAL_G) / abaixo
    print(f"Preço: {brl(preco, 0)} por mês, na mesma conta (sem Pix nem nota a mais). Custo dos carrosséis do modelo "
          f"(quota.PLAN_LIMITS do Studio); o preço exato para {pct(MARGEM_CONTEUDO)} seria "
          f"{brl(cheio_usd * FX / (1 - MARGEM_CONTEUDO - PARTE_PROPORCIONAL_G))}, e {brl(abaixo, 0)} deixaria "
          f"{pct(m_abaixo)} no uso cheio.\n")
    tabela(["Uso do mês", "IA dos carrosséis", "Simples, INSS, perdas e cartão", "Fica com a Luvela", "Margem"], linhas)


def t_g_gratis() -> None:
    print("### O Grátis, para sempre: quanto custa e quantas contas grátis um pagante carrega\n")
    tip, cheio = custo_conta_gratis("tipico"), custo_conta_gratis("cheio")
    print(f"Uma conta grátis (assistente com lua de US$ {num(LUA_USD['gratis'])}, Kit MEI e respostas sugeridas para "
          f"copiar no WhatsApp, que saem da mesma lua): {brl(tip)} no mês típico e {brl(cheio)} usando a lua inteira "
          f"(IA {brl(ia_usd('gratis', 'cheio') * FX)}, leitura inicial dividida em {VIDA_GRATIS_MESES} meses "
          f"{brl(GRATIS_ONBOARDING_USD / VIDA_GRATIS_MESES * FX)}, infra {brl(INFRA_POR_GRATIS)}, Kit MEI "
          f"{brl(KIT_MEI_BRL)}). A lua do Grátis dá umas {num(LUA_USD['gratis'] / CUSTO_MENSAGEM_DONO_USD, 0)} conversas "
          f"na conta conservadora.\n")
    linhas = []
    for rotulo, caso_i in ((f"{nome_g(DEGRAUS[0])} (uso cheio)", 0), (f"até {num(DEGRAUS[1], 0)} (uso cheio)", 1)):
        c = custo_g_degrau(caso_i)
        carrega = (c["sobra"] + c["gratis"]) / cheio
        ate_piso = (c["sobra"] - PISO_MEI_CHEIO * c["receita"] + c["gratis"]) / cheio
        linhas.append([rotulo, brl(c["sobra"]), num(carrega, 0), num(math.floor(ate_piso), 0)])
    st, rt = sobra_media_g("gupshup", "cheio")
    media_gratis = sum(MIX_G[d] * custo_g_degrau(i)["gratis"] for i, d in enumerate(DEGRAUS))
    linhas.append(["Pagante médio do mix (uso cheio)", brl(st), num((st + media_gratis) / cheio, 0),
                   num(math.floor((st - PISO_MEI_CHEIO * rt + media_gratis) / cheio), 0)])
    tabela(["Pagante", f"Sobra já pagando {GRATIS_POR_PAGANTE} contas grátis",
            "Contas grátis que a sobra inteira paga (lua grátis cheia)",
            f"Contas grátis até o pagante cair a {pct(PISO_MEI_CHEIO)}"], linhas)


def t_g_pacotes() -> None:
    print("### Passar do número: a cortesia e os pacotes (decisão 8)\n")
    custo = custo_mensagem_extra()
    print(f"Cada mensagem a mais custa à Luvela, no pior caso (cobrada pela Meta, com a resposta do cliente, a IA e a "
          f"infra), {brl(custo, 3)} pela Gupshup e {brl(custo_mensagem_extra('bird'), 3)} pela Bird. A cortesia é de "
          f"{pct(CORTESIA_MENSAGENS)} acima das mensagens do degrau.\n")
    linhas = []
    for n in (PACOTE_PEQUENO_MENSAGENS, PACOTE_GRANDE_MENSAGENS):
        clientes = n / (mensagens_incluidas(DEGRAUS[0]) / DEGRAUS[0])
        linhas.append([f"{num(n, 0)} mensagens", f"cerca de {num(math.floor(clientes / 5) * 5, 0)} clientes a mais",
                       brl(n * custo), brl(preco_pacote_g(n), 0), brl(preco_pacote_g(n, "bird"), 0),
                       "Luvela MEI" if n == PACOTE_PEQUENO_MENSAGENS else "de até 200 para cima"])
    tabela(["Pacote", "Quanto dá", "Custo no pior caso (Gupshup)", "Preço (Gupshup)", "Preço (Bird)", "Oferecido a"],
           linhas)
    fixo = taxa_pagamento_g(0.0) + NFSE
    liq = [preco_pacote_g(n) * (1 - PARTE_PROPORCIONAL_G) - n * custo - fixo
           for n in (PACOTE_PEQUENO_MENSAGENS, PACOTE_GRANDE_MENSAGENS)]
    print(f"Cada pacote é uma cobrança e uma nota a mais ({brl(fixo)} no Pix), que o preço do pacote não cobre: no pior "
          f"caso o de {num(PACOTE_PEQUENO_MENSAGENS, 0)} deixa {brl(liq[0])} e o de {num(PACOTE_GRANDE_MENSAGENS, 0)} "
          f"deixa {brl(liq[1])}. É o empate, como pede a regra \"sem lucro\"; no Luvela MEI as respostas a mais "
          f"costumam caber nas 1.000 grátis do número, e aí o custo real é bem menor.\n")
    print("A cortesia de 10% em cada degrau (o mês em que a empresa passa do número e ainda não escolheu):\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        cortesia = CORTESIA_MENSAGENS * mensagens_incluidas(d)
        c = custo_g_degrau(i, mensagens_cortesia=cortesia)
        linhas.append([f"até {num(d, 0)}", num(cortesia, 0), brl(cortesia * custo), pct(custo_g_degrau(i)["margem"]),
                       pct(c["margem"])])
    tabela(["Degrau", "Mensagens de cortesia", "Custo da cortesia", "Fica no uso cheio", "Fica no mês da cortesia"],
           linhas)
    print("Para onde vai o que sobra na linha \"Mensagens para clientes\" (a folga de 10% e o arredondamento para R$ 10, "
          "no uso cheio, Gupshup):\n")
    linhas, acima = [], []
    for d in DEGRAUS:
        msg = mensagens_g(d)
        custo_msg = custo_mensagens_brl(d, "gupshup")
        sobra_linha = msg * (1 - PARTE_PROPORCIONAL_G) - custo_msg
        cortesia = CORTESIA_MENSAGENS * mensagens_incluidas(d) * custo
        if sobra_linha > cortesia:
            acima.append(f"até {num(d, 0)} ({brl(sobra_linha - cortesia)} a mais)")
        linhas.append([f"até {num(d, 0)}", brl(msg, 0), brl(custo_msg), brl(custo_msg * FOLGA_RISCO),
                       brl(sobra_linha - custo_msg * FOLGA_RISCO), brl(sobra_linha), brl(cortesia)])
    tabela(["Degrau", "Mensagens para clientes", "Custo das mensagens (Meta e parceiro)", "Folga de 10%",
            "Arredondamento", "Sobra da linha", "Custo da cortesia de 10%"], linhas)
    print("A sobra da linha é reserva, não lucro: ela paga a cortesia e o risco (dólar, cliente mais conversador). Fica "
          "abaixo do custo de um mês de cortesia em todo degrau"
          + (f", menos em {', '.join(acima)}.\n" if acima else ".\n"))


def t_g_equilibrio() -> None:
    print("### Ponto de equilíbrio (mix quase todo MEI, cobrança mensal)\n")
    mix = " / ".join(f"{num(d, 0)}: {round(p * 100)}%" for d, p in MIX_G.items())
    print(f"Mix dos pagantes (PREMISSA da pesquisa 17): {mix}. Ninguém compra o \"Conteúdo\" nesta conta.\n")
    linhas = []
    for caso, rotulo in CASOS_G.items():
        st, rt = sobra_media_g(caso, "tipico")
        sf, rf = sobra_media_g(caso, "cheio")
        linhas.append([f"G, {rotulo}", brl(rt), f"{brl(st)} / {brl(sf)}", f"{pct(st / rt)} / {pct(sf / rf)}"]
                      + [f"{equilibrio(v, st)} / {equilibrio(v, sf)}" for v in FIXOS.values()])
    tabela(["Caso", "Receita média por pagante (Luvela)", "Sobra média (típico / cheio)",
            "Margem média (típico / cheio)"] + [f"Pagantes para {k} ({brl(v, 0)})" for k, v in FIXOS.items()], linhas)


def t_g_quanto_sobra() -> None:
    print("### Quanto sobra no mês para você (Gupshup, mês típico, Simples pela faixa da receita)\n")
    receitas, variaveis, impostos, aliqs = [], [], [], []
    for n in PAGANTES_G:
        _, rec = sobra_media_g("gupshup", "tipico")
        aliq = aliquota_efetiva(rec * n * 12, ANEXO_III)
        sobra, rec = sobra_media_g("gupshup", "tipico", aliquota=aliq)
        receitas.append(rec * n)
        impostos.append(rec * n * aliq)
        variaveis.append(rec * n - sobra * n - rec * n * aliq)
        aliqs.append(aliq)
    linhas = [["Receita"] + [brl(x) for x in receitas],
              ["Custos que crescem com clientes (sem o Simples; inclui as mensagens pagas ao parceiro)"]
              + [brl(x) for x in variaveis],
              ["Simples (alíquota efetiva)"] + [f"{brl(i)} ({pct(a)})" for i, a in zip(impostos, aliqs)]]
    for k, v in FIXOS.items():
        linhas.append([f"Sobra com fixos {k} ({brl(v, 0)})"]
                      + [brl(r - var - i - v) for r, var, i in zip(receitas, variaveis, impostos)])
    tabela(["Linha"] + [f"{num(n, 0)} pagantes" for n in PAGANTES_G], linhas)


def t_g_sensibilidade() -> None:
    print("### Sensibilidade (preços da escada parados, uso cheio, Gupshup)\n")
    print("#### Dólar\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        total = precos_g(d)[2]
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"]
                      + [pct(custo_g_degrau(i, fx=fx)["margem"]) for fx in FX_CENARIOS])
    tabela(["Degrau (total)"] + [f"US$ 1 = R$ {num(fx)}" for fx in FX_CENARIOS], linhas)

    print("#### Clientes mais conversadores (sem pacote / com os pacotes que cobrem o que passou da cortesia)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        plano, msg, total = precos_g(d)
        cel = []
        for _, conv, resp in CONVERSA_CENARIOS:
            sem = custo_g(d, plano, msg, lua=lua_g(d), conv=conv, resp=resp)
            enviadas = mensagens_mes(d, conv, resp)["enviadas"]
            n = pacotes_para(d, enviadas)
            preco = preco_pacote_g(pacote_do_degrau(d))
            com = custo_g(d, plano, msg, lua=lua_g(d), conv=conv, resp=resp, receita_extra=n * preco,
                          cobrancas_extra=n)
            cel.append(f"{pct(sem['margem'])} / {n} x {brl(preco, 0)}: {pct(com['margem'])}")
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"] + cel)
    tabela(["Degrau (total)"] + [r for r, _, _ in CONVERSA_CENARIOS], linhas)

    print("#### Taxa do parceiro maior que a publicada (US$ por mensagem enviada ou recebida)\n")
    linhas = []
    for i, d in enumerate(DEGRAUS):
        total = precos_g(d)[2]
        cel = []
        for t in TAXA_PARCEIRO_CENARIOS:
            c = custo_g_degrau(i, taxa=t)
            cel.append(f"{pct(c['margem'])}; {brl(c['sobra'])}")
        linhas.append([f"até {num(d, 0)} ({brl(total, 0)})"] + cel)
    tabela(["Degrau (total)"] + [f"US$ {num(t, 3)}" for t in TAXA_PARCEIRO_CENARIOS], linhas)
    print(f"Uma mensalidade de parceiro, se existir, não entra por empresa: soma-se aos custos fixos (cada US$ 100 por "
          f"mês = {brl(100 * FX)}).\n")


def main() -> None:
    print("# Estudo de preços da Luvela (saída de scripts/pricing_study.py)\n")
    t_entradas()
    t_resumo()
    for op in OPCOES:
        t_custo_por_plano(op)
    t_equilibrio()
    t_quanto_sobra()
    t_dolar()
    t_whatsapp()
    t_regime()
    t_regua_curva()
    t_regua_degraus()
    t_regua_equilibrio()
    t_regua_sensibilidade()
    t_f_degraus()
    t_f_comparacao()
    t_f_sensibilidade()
    t_g_entradas()
    t_g_dono()
    t_g_escada()
    t_g_casos()
    t_g_duas_formas()
    t_g_mei()
    t_g_conteudo()
    t_g_gratis()
    t_g_pacotes()
    t_g_equilibrio()
    t_g_quanto_sobra()
    t_g_sensibilidade()


if __name__ == "__main__":
    main()
