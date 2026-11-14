"""A voz por dentro (F1.6): palavras da empresa, franquia de voz, transcritor da configuração e a marca "por voz".

Banco SQLite temporário e o transcritor falso: nada vai à rede.
"""

import logging
import uuid
from collections.abc import Generator

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401  (registra todas as tabelas)
from app.core.config import settings
from app.core.database import Base, build_engine
from app.models.account import Account
from app.models.ai_usage import UsageCounter
from app.models.business_brain import AgentMessage, AgentThread, BrainFact
from app.services.business import brain, quota
from app.services.business.workspace_state import AccountGone
from app.services.voice import keyterms, messages, transcription
from app.services.voice.deepgram import DeepgramSpeechToText
from app.services.voice.fake import FakeSpeechToText
from app.services.voice.keyterms import company_keyterms, terms_from_text
from app.services.voice.stt import TranscriptionError, UnreadableAudio
from app.tests.mira_phase1_support import make_company, sp

NOW = sp(2026, 11, 9, 10)
AUDIO = b"\x1aE\xdf\xa3 audio de mentira"  # começa como WebM: o serviço confere os bytes antes do transcritor


@pytest.fixture()
def factory(tmp_path) -> Generator[sessionmaker, None, None]:
    engine = build_engine(f"sqlite:///{tmp_path / 'voz.db'}")
    Base.metadata.create_all(bind=engine)
    yield sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    engine.dispose()


@pytest.fixture()
def db(factory) -> Generator[Session, None, None]:
    with factory() as session:
        yield session


@pytest.fixture()
def owner(db) -> Account:
    account = make_company(db, name="Clínica Sorriso")
    db.commit()
    return account


def teach(db: Session, workspace_id: int, layer: str, text: str, **kwargs) -> None:
    kwargs.setdefault("source_type", "owner")
    brain.learn(db, workspace_id, layer=layer, text=text, actor="owner", log=False, **kwargs)
    db.commit()


def used(db: Session, workspace_id: int) -> int:
    db.expire_all()
    return db.scalar(
        select(UsageCounter.used).where(
            UsageCounter.workspace_id == workspace_id, UsageCounter.metric == "voice_seconds"
        )
    ) or 0


def transcribe(db: Session, account: Account, provider, *, declared: float = 4.0, now=NOW):
    return transcription.transcribe_for_owner(
        db, account, AUDIO, content_type="audio/webm", declared_seconds=declared, provider=provider, now=now
    )


# ---------- palavras da empresa ----------

@pytest.mark.parametrize(
    "text, terms",
    [
        ("Nome: Padaria Pão Quente", ["Padaria Pão Quente"]),
        ("Serviços: corte masculino, barba e sobrancelha", ["corte masculino", "barba", "sobrancelha"]),
        ("Formas de pagamento: Pix, cartão ou dinheiro", ["Pix", "cartão", "dinheiro"]),
        ("Cardápio: X-Burguer R$ 25, X-Salada R$ 22", ["X-Burguer", "X-Salada"]),
        ("Endereço: Rua das Flores, 123 - Centro, São Paulo", ["Rua das Flores", "Centro", "São Paulo"]),
        ("Horário: segunda a sexta, 9h às 18h", []),
        ("Fazemos entregas pelo iFood e pelo Rappi na Zona Sul.", ["iFood", "Rappi", "Zona Sul"]),
        ("Atendemos com hora marcada. Fale com a Ana Paula.", ["Ana Paula"]),
    ],
)
def test_termos_de_cada_fato(text, terms):
    assert terms_from_text(text) == terms


@pytest.mark.parametrize(
    "text",
    [
        "Site: https://clinicasorriso.com.br",
        "Site: www.clinicasorriso.com.br",
        "Instagram: @clinicasorriso",
        "E-mail: contato@clinicasorriso.com.br",
        "WhatsApp: (11) 99999-0000",
        "Telefone: +55 11 3333-4444",
        "Consulta: R$ 300",
        "Desconto: 10%",
    ],
)
def test_links_contatos_valores_e_numeros_nunca_viram_termo(text):
    assert terms_from_text(text) == []


def test_so_o_que_vale_e_pode_ir_a_clientes_vira_palavra_da_empresa(db, owner):
    wid = owner.workspace_id
    teach(db, wid, "identity", "Serviços: clareamento, implante")
    teach(db, wid, "finance", "Formas de pagamento: Pix")
    teach(db, wid, "channels", "Atendemos pelo WhatsApp e pelo Instagram.")
    teach(db, wid, "customers", "Clientes fiéis: Joana Prado, Marcos Lima")  # nomes de clientes
    teach(db, wid, "identity", "Equipe: Doutora Renata", visibility="internal")  # interno
    teach(db, wid, "identity", "Planos: Odontoprev", source_type="inference")  # proposto, ainda não vale
    db.add(BrainFact(workspace_id=wid, layer="routines", text="Rotina: lembrar a Joana Prado", source="agent"))
    other = make_company(db, email="outra@example.com", name="Outra Empresa")
    db.commit()
    teach(db, other.workspace_id, "identity", "Serviços: tatuagem, piercing")

    terms = company_keyterms(db, wid, "Clínica Sorriso")

    assert terms == ["Clínica Sorriso", "clareamento", "implante", "Pix", "WhatsApp", "Instagram"]


def services(start: int, count: int) -> str:
    return "Serviços: " + ", ".join(f"servico{chr(97 + i // 26)}{chr(97 + i % 26)}" for i in range(start, start + count))


def test_sem_repetir_por_maiuscula_ou_acento_e_no_maximo_50(db, owner):
    wid = owner.workspace_id
    teach(db, wid, "identity", "Nome: Clinica sorriso")
    teach(db, wid, "identity", services(0, 40))
    teach(db, wid, "finance", services(40, 40))

    terms = company_keyterms(db, wid, "Clínica Sorriso")

    assert terms[:3] == ["Clínica Sorriso", "servicoaa", "servicoab"]
    assert len(terms) == keyterms.MAX_TERMS
    assert len({term.casefold() for term in terms}) == len(terms)


def test_palavras_compridas_param_no_teto_de_caracteres(db, owner, monkeypatch):
    monkeypatch.setattr(keyterms, "MAX_TOTAL_LENGTH", 60)
    teach(db, owner.workspace_id, "identity", services(0, 40))

    terms = company_keyterms(db, owner.workspace_id, "Clínica Sorriso")

    # 15 caracteres do nome + 5 de 9: cabem exatos 60.
    assert terms == ["Clínica Sorriso", "servicoaa", "servicoab", "servicoac", "servicoad", "servicoae"]
    assert sum(len(term) for term in terms) == 60


@pytest.mark.parametrize(
    "name, term",
    [
        ("Padaria e Confeitaria Pão Quente da Vila Mariana Ltda", "Padaria e Confeitaria Pão Quente da Vila"),
        ("Padaria e Confeitaria Pão Quente de Itaquaquecetuba", "Padaria e Confeitaria Pão Quente"),
        ("O Boticário", "O Boticário"),
    ],
)
def test_nome_comprido_da_empresa_fica_com_as_primeiras_palavras(db, owner, name, term):
    assert company_keyterms(db, owner.workspace_id, name)[0] == term


# ---------- franquia de voz e transcrição ----------

def test_transcreve_e_conta_os_segundos_que_o_transcritor_mediu(db, owner):
    fake = FakeSpeechToText("Me lembra de pagar o freelancer na sexta", duration_seconds=4.2, confidence=0.97)

    result = transcribe(db, owner, fake, declared=10)

    assert result == transcription.OwnerTranscript("Me lembra de pagar o freelancer na sexta", 4.2, "pt-BR", True)
    assert used(db, owner.workspace_id) == 5  # 4,2 s gastam 5: a sobra da reserva de 10 volta
    assert fake.calls == [{"size": len(AUDIO), "content_type": "audio/webm", "keyterms": ["Clínica Sorriso"]}]


def test_quando_o_transcritor_mede_mais_que_o_navegador_cobra_a_diferenca(db, owner):
    transcribe(db, owner, FakeSpeechToText(duration_seconds=7.6), declared=3)

    assert used(db, owner.workspace_id) == 8


def test_sem_duracao_do_transcritor_vale_a_do_navegador(db, owner):
    result = transcribe(db, owner, FakeSpeechToText(duration_seconds=None), declared=6.3)

    assert used(db, owner.workspace_id) == 7
    assert result.duration_seconds == 6.3


def test_falha_do_transcritor_devolve_os_segundos(db, owner):
    for error in (TranscriptionError("fora do ar"), UnreadableAudio("corrompido"), RuntimeError("defeito")):
        with pytest.raises(type(error)):
            transcribe(db, owner, FakeSpeechToText(error=error), declared=30)
        assert used(db, owner.workspace_id) == 0


def test_mes_sem_segundos_nem_chama_o_transcritor(db, owner, caplog):
    caplog.set_level(logging.INFO, logger="app.services.voice.transcription")
    quota.consume(db, owner.workspace_id, "voice_seconds", 900, plan="free", now=NOW)
    db.commit()
    fake = FakeSpeechToText()

    with pytest.raises(transcription.VoiceQuotaExhausted) as error:
        transcribe(db, owner, fake)

    assert error.value.remaining == 0
    assert fake.calls == []
    assert used(db, owner.workspace_id) == 900
    assert "outcome=quota" in caplog.text


def test_o_que_sobrou_nao_cabe_este_audio(db, owner):
    quota.consume(db, owner.workspace_id, "voice_seconds", 890, plan="free", now=NOW)
    db.commit()

    with pytest.raises(transcription.VoiceQuotaExhausted) as error:
        transcribe(db, owner, FakeSpeechToText(), declared=20)

    assert error.value.remaining == 10
    assert used(db, owner.workspace_id) == 890


def test_audio_mais_longo_que_o_declarado_no_fim_do_mes_conta_ate_o_teto(db, owner):
    quota.consume(db, owner.workspace_id, "voice_seconds", 895, plan="free", now=NOW)
    db.commit()

    transcribe(db, owner, FakeSpeechToText(duration_seconds=30), declared=1)

    assert used(db, owner.workspace_id) == 900  # já foi transcrito: conta o que cabe, e o próximo encontra o mês cheio


def test_plano_maior_tem_mais_segundos(db, owner):
    owner.plan = "pro"
    db.commit()
    quota.consume(db, owner.workspace_id, "voice_seconds", 3000, plan="pro", now=NOW)
    db.commit()

    transcribe(db, owner, FakeSpeechToText(duration_seconds=40), declared=40)

    assert used(db, owner.workspace_id) == 3040


def test_audio_mais_longo_que_o_limite_conta_os_segundos_e_nao_devolve_texto(db, owner):
    with pytest.raises(transcription.AudioTooLong):
        transcribe(db, owner, FakeSpeechToText(duration_seconds=75), declared=60)

    assert used(db, owner.workspace_id) == 75


def test_ate_dois_segundos_acima_do_limite_ainda_vale(db, owner):
    result = transcribe(db, owner, FakeSpeechToText(duration_seconds=61.4), declared=60)

    assert result.duration_seconds == 61.4


def test_sem_fala_nao_devolve_texto_mas_os_segundos_foram_usados(db, owner):
    with pytest.raises(transcription.NoSpeech):
        transcribe(db, owner, FakeSpeechToText("  \n ", duration_seconds=3.1), declared=3)

    assert used(db, owner.workspace_id) == 4


@pytest.mark.parametrize("confidence, confident", [(0.97, True), (0.6, True), (0.59, False), (0.1, False), (None, True)])
def test_texto_duvidoso_volta_para_o_dono_conferir(db, owner, confidence, confident):
    result = transcribe(db, owner, FakeSpeechToText(confidence=confidence))

    assert result.confident is confident


def test_texto_sai_em_uma_linha_sem_espacos_sobrando(db, owner):
    result = transcribe(db, owner, FakeSpeechToText("  anota que  sábado\nabre às 9h  "))

    assert result.text == "anota que sábado abre às 9h"


def test_reserva_e_acerto_no_mesmo_mes_mesmo_na_virada(db, owner):
    late = sp(2026, 11, 30, 23, 59)

    transcribe(db, owner, FakeSpeechToText(duration_seconds=2), declared=50, now=late)

    db.expire_all()
    rows = db.execute(select(UsageCounter.period, UsageCounter.used)).all()
    assert rows == [("2026-11", 2)]


def test_conta_apagada_no_meio_nao_deixa_nada_gravado(db, owner, factory, caplog):
    caplog.set_level(logging.INFO, logger="app.services.voice.transcription")
    wid, account_id = owner.workspace_id, owner.id

    def delete_from_another_tab() -> None:
        with factory() as other:
            other.execute(delete(UsageCounter).where(UsageCounter.workspace_id == wid))
            other.execute(delete(Account).where(Account.id == account_id))
            other.commit()

    with pytest.raises(AccountGone):
        transcribe(db, owner, FakeSpeechToText(during=delete_from_another_tab), declared=5)

    with factory() as fresh:
        assert fresh.scalar(select(UsageCounter.id)) is None
    assert "outcome=account_gone" in caplog.text


def test_log_conta_o_que_aconteceu_sem_o_texto(db, owner, caplog):
    caplog.set_level(logging.INFO, logger="app.services.voice.transcription")

    transcribe(db, owner, FakeSpeechToText("pagar o João dia 10", confidence=0.4))

    assert "outcome=unsure" in caplog.text and f"bytes={len(AUDIO)}" in caplog.text
    assert "João" not in caplog.text and "pagar" not in caplog.text


def test_segundos_cobrados_arredondam_para_cima_e_nunca_zero():
    assert [transcription.billable_seconds(s) for s in (0, 0.2, 1.0, 1.0000001, 4.2, 59.99)] == [1, 1, 1, 1, 5, 60]


# ---------- transcritor da configuração e o que o painel sabe ----------

def test_transcritor_da_configuracao_e_o_deepgram_com_a_chave_e_o_modelo(monkeypatch):
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave")
    monkeypatch.setattr(settings, "deepgram_model", "nova-3")

    provider = transcription.make_provider()

    assert isinstance(provider, DeepgramSpeechToText)
    assert provider.model == "nova-3"


def test_transcritor_desconhecido_nao_sobe(monkeypatch):
    monkeypatch.setattr(settings, "stt_provider", "outro")

    with pytest.raises(ValueError):
        transcription.make_provider()


def test_o_painel_sabe_se_a_voz_esta_ligada(monkeypatch):
    monkeypatch.setattr(settings, "deepgram_api_key", "")
    assert transcription.voice_status() == {"enabled": False, "maxSeconds": 60, "provider": None}

    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave")
    monkeypatch.setattr(settings, "voice_max_seconds", 45)
    assert transcription.voice_status() == {"enabled": True, "maxSeconds": 45, "provider": "Deepgram"}


# ---------- a marca "por voz" ----------

def add_message(db: Session, thread: AgentThread, role: str, text: str) -> AgentMessage:
    message = AgentMessage(id=str(uuid.uuid4()), thread_id=thread.id, role=role, text=text)
    db.add(message)
    db.commit()
    return message


def test_so_a_proxima_mensagem_do_dono_sai_por_voz(db, owner):
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=owner.workspace_id, title="Conversa")
    db.add(thread)
    db.commit()

    messages.expect_owner_message(db, "voice")
    spoken = add_message(db, thread, "user", "me lembra de pagar o freelancer")
    reply = add_message(db, thread, "assistant", "Combinado!")
    typed = add_message(db, thread, "user", "obrigado")

    assert [spoken.via, reply.via, typed.via] == ["voice", "text", "text"]


def test_a_resposta_da_mira_nao_leva_a_marca_nem_gasta_ela(db, owner):
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=owner.workspace_id, title="Conversa")
    db.add(thread)
    db.commit()

    messages.expect_owner_message(db, "voice")
    reply = add_message(db, thread, "assistant", "Oi!")
    spoken = add_message(db, thread, "user", "anota que sábado abre às 9h")

    assert (reply.via, spoken.via) == ("text", "voice")


def test_mensagem_digitada_apaga_uma_marca_esquecida(db, owner):
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=owner.workspace_id, title="Conversa")
    db.add(thread)
    db.commit()

    messages.expect_owner_message(db, "voice")
    messages.expect_owner_message(db, "text")

    assert add_message(db, thread, "user", "oi").via == "text"


def test_a_marca_e_so_desta_sessao_do_banco(db, owner, factory):
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=owner.workspace_id, title="Conversa")
    db.add(thread)
    db.commit()
    messages.expect_owner_message(db, "voice")

    with factory() as other:
        other_thread = other.get(AgentThread, thread.id)
        assert add_message(other, other_thread, "user", "de outra aba").via == "text"


def test_saida_da_conversa_ganha_via_em_cada_mensagem(db, owner):
    thread = AgentThread(id=str(uuid.uuid4()), workspace_id=owner.workspace_id, title="Conversa")
    db.add(thread)
    db.commit()
    messages.expect_owner_message(db, "voice")
    spoken = add_message(db, thread, "user", "oi")
    reply = add_message(db, thread, "assistant", "Oi!")
    out = {"id": thread.id, "messages": [{"id": spoken.id}, {"id": reply.id}, {"id": "ja-tem", "via": "voice"}]}

    assert messages.with_via(db, out)["messages"] == [
        {"id": spoken.id, "via": "voice"},
        {"id": reply.id, "via": "text"},
        {"id": "ja-tem", "via": "voice"},
    ]


def test_mensagem_do_dono_aceita_so_texto_ou_voz():
    assert messages.OwnerMessageIn(text="oi").via == "text"
    assert messages.OwnerMessageIn(text="oi", via="voice").via == "voice"
    with pytest.raises(ValueError):
        messages.OwnerMessageIn(text="oi", via="telepatia")


# ---------- a lua do mês: o custo da voz, por empresa ----------

def _moon(db: Session, workspace_id: int):
    from app.models.ai_usage import WorkspaceSpendCounter

    db.expire_all()
    return db.scalar(
        select(WorkspaceSpendCounter).where(
            WorkspaceSpendCounter.workspace_id == workspace_id, WorkspaceSpendCounter.period == "2026-11"
        )
    )


def test_the_voice_cost_goes_to_the_company_moon(db, owner):
    from app.services.voice import deepgram

    transcribe(db, owner, FakeSpeechToText(duration_seconds=7.6), declared=3)  # cobrado pelos 8 s medidos
    moon = _moon(db, owner.workspace_id)
    expected = deepgram.cost_micro_usd(8, keyterms=True)
    assert (moon.voice_micro_usd, moon.counted_micro_usd, moon.system_micro_usd) == (expected, expected, 0)
    assert FakeSpeechToText().cost_micro_usd(60, keyterms=True) == 5_600  # US$ 0,0056 por minuto
    assert DeepgramSpeechToText("dg-chave").cost_micro_usd(60, keyterms=False) == 4_300


def test_failed_transcription_costs_nothing_but_no_speech_counts(db, owner):
    with pytest.raises(TranscriptionError):
        transcribe(db, owner, FakeSpeechToText(error=TranscriptionError("fora do ar")), declared=30)
    assert _moon(db, owner.workspace_id) is None
    with pytest.raises(transcription.NoSpeech):
        transcribe(db, owner, FakeSpeechToText(text="  ", duration_seconds=5.0))  # o Deepgram cobrou
    assert _moon(db, owner.workspace_id).voice_micro_usd == 467


def test_at_the_cap_the_transcriber_is_never_called(db, owner, caplog):
    from app.services.business import spend

    caplog.set_level(logging.INFO, logger="app.services.voice.transcription")
    spend.add_cost(db, workspace_id=owner.workspace_id, period="2026-11", category="chat", micro_usd=50_000)
    db.commit()
    fake = FakeSpeechToText()
    with pytest.raises(transcription.VoicePaused) as paused:
        transcribe(db, owner, fake)
    assert str(paused.value).startswith("O uso grátis de novembro acabou.")
    assert fake.calls == [] and used(db, owner.workspace_id) == 0
    assert "outcome=usage_paused" in caplog.text
    # Com o interruptor desligado, a lua só mede: a voz segue.
    settings_before = settings.usage_meter_enforced
    try:
        settings.usage_meter_enforced = False
        transcribe(db, owner, fake)
    finally:
        settings.usage_meter_enforced = settings_before
    assert len(fake.calls) == 1
