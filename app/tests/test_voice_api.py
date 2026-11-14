"""POST /api/voice/transcriptions, a voz no GET /me e a marca "por voz" nas mensagens (F1.6).

O transcritor é sempre o falso (app/services/voice/fake.py): nenhum teste chama o Deepgram.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import UsageCounter
from app.models.business_brain import AgentMessage
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.services.voice.stt import TranscriptionError, UnreadableAudio
from app.tests.business_support import add_facts, same_browser, signup

URL = "/api/voice/transcriptions"
AUDIO = b"\x1aE\xdf\xa3 webm de mentira"
# O começo de cada formato que os navegadores gravam: o servidor confere os bytes antes de mandar ao transcritor.
AUDIO_OF = {
    "audio/webm": AUDIO,
    "audio/mp4": b"\x00\x00\x00\x1cftypM4A  mp4 de mentira",
    "audio/ogg": b"OggS\x00\x02 ogg de mentira",
}
EMAIL = "luiz@example.com"
PASSWORD = "senha-segura"  # a de business_support.signup


@pytest.fixture()
def voice_on(monkeypatch):
    """A voz ligada com o transcritor falso no lugar do Deepgram. Devolve o falso para o teste trocar o que ele diz."""
    fake = FakeSpeechToText("Me lembra de pagar o freelancer na sexta", duration_seconds=4.2, confidence=0.97)
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")
    monkeypatch.setattr(transcription, "make_provider", lambda: fake)
    return fake


def send(client: TestClient, audio: bytes = AUDIO, *, kind: str | None = "audio/webm;codecs=opus", seconds="4.3", **kwargs):
    headers = {"Content-Type": kind} if kind is not None else {}
    query = {} if seconds is None else {"seconds": seconds}
    return client.post(URL, params=query, content=audio, headers=headers, **kwargs)


def ids(session_factory, email: str = EMAIL) -> tuple[int, int]:
    with session_factory() as db:
        row = db.execute(select(Account.id, Account.workspace_id).where(Account.email == email)).one()
    return row.id, row.workspace_id


def voice_used(session_factory, workspace_id: int) -> int:
    with session_factory() as db:
        return db.scalar(
            select(UsageCounter.used).where(
                UsageCounter.workspace_id == workspace_id, UsageCounter.metric == "voice_seconds"
            )
        ) or 0


def use_voice(session_factory, workspace_id: int, seconds: int) -> None:
    from app.services.business import quota

    with session_factory() as db:
        quota.consume(db, workspace_id, "voice_seconds", seconds, plan="free")
        db.commit()


def row_counts(session_factory) -> dict[str, int]:
    from app.core.database import Base

    with session_factory() as db:
        return {
            table.name: db.scalar(select(func.count()).select_from(table)) for table in Base.metadata.sorted_tables
        }


# ---------- o que o painel sabe ----------

def test_sem_a_chave_a_voz_fica_desligada_e_o_painel_sabe(client: TestClient, monkeypatch):
    monkeypatch.setattr(settings, "deepgram_api_key", "")
    me = signup(client)

    assert me["voice"] == {"enabled": False, "maxSeconds": 60, "provider": None}
    assert client.get("/api/me").json()["voice"]["enabled"] is False


def test_com_a_chave_o_me_diz_que_a_voz_esta_ligada(client: TestClient, voice_on):
    signup(client)

    assert client.get("/api/me").json()["voice"] == {"enabled": True, "maxSeconds": 60, "provider": "Deepgram"}


# ---------- transcrever ----------

def test_transcreve_e_guarda_so_os_segundos_usados(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    before = row_counts(session_factory)

    response = send(client, seconds="4.3")

    assert response.status_code == 200
    assert response.json() == {
        "text": "Me lembra de pagar o freelancer na sexta",
        "durationSeconds": 4.2,
        "language": "pt-BR",
        "confident": True,
    }
    after = row_counts(session_factory)
    changed = {table for table in after if after[table] != before[table]}
    # Nada do áudio nem do texto fica guardado: só os segundos e o custo do mês (números, na lua da empresa).
    assert changed == {"usage_counters", "workspace_spend_counters"}
    assert voice_used(session_factory, workspace_id) == 5
    assert voice_on.calls == [{"size": len(AUDIO), "content_type": "audio/webm", "keyterms": ["Clínica Sorriso"]}]


@pytest.mark.parametrize("kind", ["audio/webm", "audio/webm;codecs=opus", "audio/mp4", "AUDIO/MP4", "audio/ogg; codecs=opus"])
def test_aceita_o_que_os_navegadores_gravam(client: TestClient, voice_on, kind):
    signup(client)
    media = kind.split(";")[0].strip().lower()

    assert send(client, AUDIO_OF[media], kind=kind).status_code == 200
    assert voice_on.calls[-1]["content_type"] == media


def test_palavras_da_empresa_vem_do_cerebro_da_sessao_sem_clientes(client: TestClient, session_factory, voice_on):
    signup(client)
    add_facts(session_factory, EMAIL, "identity", "Serviços: clareamento, implante")
    add_facts(session_factory, EMAIL, "customers", "Cliente: Joana Prado")
    other = TestClient(client.app)
    signup(other, email="outra@example.com", company="Estúdio Tinta")
    add_facts(session_factory, "outra@example.com", "identity", "Serviços: tatuagem")

    assert send(client).status_code == 200

    assert voice_on.calls[-1]["keyterms"] == ["Clínica Sorriso", "clareamento", "implante"]


def test_cada_empresa_gasta_os_proprios_segundos(client: TestClient, session_factory, voice_on):
    signup(client)
    other = TestClient(client.app)
    signup(other, email="outra@example.com", company="Estúdio Tinta")
    _, mine = ids(session_factory)
    _, theirs = ids(session_factory, "outra@example.com")

    assert send(other, seconds="2").status_code == 200

    assert (voice_used(session_factory, mine), voice_used(session_factory, theirs)) == (0, 5)


def test_texto_duvidoso_vem_marcado_para_o_dono_conferir(client: TestClient, voice_on):
    signup(client)
    voice_on.confidence = 0.31

    assert send(client).json()["confident"] is False


def test_sem_seconds_reserva_o_maximo_e_acerta_pelo_transcritor(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)

    assert send(client, seconds=None).status_code == 200
    assert voice_used(session_factory, workspace_id) == 5


# ---------- erros, sempre em pt-BR ----------

def test_sem_sessao_401(client: TestClient, voice_on):
    response = send(client)

    assert response.status_code == 401
    assert response.json()["detail"] == "Faça login para continuar."
    assert voice_on.calls == []


def test_voz_desligada_503_sem_ler_o_audio(client: TestClient, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "deepgram_api_key", "")
    monkeypatch.setattr(transcription, "make_provider", lambda: pytest.fail("não devia chamar o transcritor"))

    response = send(client)

    assert response.status_code == 503
    assert response.json()["detail"] == "A voz ainda não está ligada. Por enquanto, é só escrever pra mim."


@pytest.mark.parametrize("kind", [None, "", "text/plain", "application/json", "video/webm", "audio/wav", "audio/mpeg"])
def test_formato_que_nao_e_audio_gravado_415(client: TestClient, voice_on, kind):
    signup(client)

    response = send(client, kind=kind)

    assert response.status_code == 415
    assert response.json()["detail"] == "Não consegui abrir esse áudio. Tenta gravar de novo?"
    assert voice_on.calls == []


def test_audio_que_o_transcritor_nao_abre_415_e_os_segundos_voltam(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    voice_on.error = UnreadableAudio("corrompido")

    response = send(client)

    assert response.status_code == 415
    assert response.json()["detail"] == "Não consegui abrir esse áudio. Tenta gravar de novo?"
    assert voice_used(session_factory, workspace_id) == 0


TOO_LONG = "Esse áudio ficou longo demais. Me manda em partes de até 1 minuto?"


def test_arquivo_maior_que_o_limite_413_pelo_tamanho_declarado(client: TestClient, voice_on, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "voice_max_bytes", 10)

    response = send(client, audio=b"x" * 11)

    assert response.status_code == 413
    assert response.json()["detail"] == TOO_LONG
    assert voice_on.calls == []


def test_arquivo_maior_que_o_limite_413_mesmo_sem_tamanho_declarado(client: TestClient, voice_on, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "voice_max_bytes", 10)
    chunks = iter([b"x" * 6, b"x" * 6])  # sem Content-Length: o corpo chega em pedaços

    response = client.post(URL, params={"seconds": "3"}, content=chunks, headers={"Content-Type": "audio/webm"})

    assert response.status_code == 413
    assert response.json()["detail"] == TOO_LONG
    assert voice_on.calls == []


def test_audio_ate_o_limite_de_tamanho_passa(client: TestClient, voice_on, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "voice_max_bytes", 10)

    assert send(client, audio=AUDIO[:10]).status_code == 200


@pytest.mark.parametrize("seconds", ["62.1", "90", "3600"])
def test_duracao_declarada_acima_do_limite_413(client: TestClient, voice_on, seconds):
    signup(client)

    response = send(client, seconds=seconds)

    assert response.status_code == 413
    assert response.json()["detail"] == TOO_LONG
    assert voice_on.calls == []


def test_ate_dois_segundos_acima_do_limite_ainda_passa(client: TestClient, voice_on):
    signup(client)

    assert send(client, seconds="61.9").status_code == 200


def test_o_limite_por_audio_vem_da_configuracao(client: TestClient, voice_on, monkeypatch):
    signup(client)
    monkeypatch.setattr(settings, "voice_max_seconds", 30)

    response = send(client, seconds="40")

    assert response.status_code == 413
    assert response.json()["detail"] == "Esse áudio ficou longo demais. Me manda em partes de até 30 segundos?"


def test_transcritor_mede_mais_que_o_limite_413_e_conta_os_segundos(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    voice_on.duration_seconds = 80

    response = send(client, seconds="5")

    assert response.status_code == 413
    assert response.json()["detail"] == TOO_LONG
    assert voice_used(session_factory, workspace_id) == 80


def test_corpo_vazio_422(client: TestClient, voice_on):
    signup(client)

    response = send(client, audio=b"")

    assert response.status_code == 422
    assert response.json()["detail"] == "Não chegou nenhum áudio. Tenta gravar de novo?"
    assert voice_on.calls == []


@pytest.mark.parametrize("seconds", ["0", "-3", "abc", "nan", "inf"])
def test_duracao_invalida_422(client: TestClient, voice_on, seconds):
    signup(client)

    response = send(client, seconds=seconds)

    assert response.status_code == 422
    assert voice_on.calls == []


def test_sem_fala_422_com_a_frase_da_mira(client: TestClient, voice_on):
    signup(client)
    voice_on.text = ""

    response = send(client)

    assert response.status_code == 422
    assert response.json()["detail"] == "Não ouvi nada. Tenta de novo, mais perto do microfone?"


def test_muitos_audios_seguidos_429(client: TestClient, voice_on):
    signup(client)
    for _ in range(20):
        assert send(client).status_code == 200

    response = send(client)

    assert response.status_code == 429
    assert response.json()["detail"] == "Você mandou muitos áudios seguidos. Me dá um minutinho e tenta de novo?"
    assert len(voice_on.calls) == 20


def test_minutos_do_mes_acabaram_429(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    use_voice(session_factory, workspace_id, 900)  # os 15 minutos do trilho de uso justo do Grátis

    response = send(client)

    assert response.status_code == 429
    assert response.json()["detail"].startswith("Chegamos ao limite de uso justo deste mês. Volta ao normal no dia 1º")
    assert "X-Usage-State" not in response.headers  # é o trilho, não a lua
    assert voice_on.calls == []


def test_o_que_sobrou_do_mes_nao_cabe_o_audio_429(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    use_voice(session_factory, workspace_id, 890)

    response = send(client, seconds="20")

    assert response.status_code == 429
    assert response.json()["detail"] == (
        "Sobrou só 10 segundos de voz este mês, e esse áudio passa disso. Manda um mais curto ou escreve pra mim?"
    )
    assert voice_used(session_factory, workspace_id) == 890


def test_plano_pro_tem_mais_minutos(client: TestClient, session_factory, voice_on):
    signup(client)
    client.post("/api/account/plan", json={"plan": "pro"})
    _, workspace_id = ids(session_factory)
    use_voice(session_factory, workspace_id, 900)

    assert send(client).status_code == 200


def test_transcritor_fora_do_ar_502_e_os_segundos_voltam(client: TestClient, session_factory, voice_on):
    signup(client)
    _, workspace_id = ids(session_factory)
    voice_on.error = TranscriptionError("fora do ar")

    response = send(client)

    assert response.status_code == 502
    assert response.json()["detail"] == "Não consegui entender o áudio agora. Tenta de novo ou escreve pra mim?"
    assert voice_used(session_factory, workspace_id) == 0


def test_conta_apagada_enquanto_o_audio_virava_texto_401(client: TestClient, session_factory, voice_on):
    signup(client)
    other_tab = same_browser(client)
    answers: list[int] = []
    voice_on.during = lambda: answers.append(
        other_tab.request("DELETE", "/api/account", json={"password": PASSWORD}).status_code
    )

    response = send(client)

    assert answers == [204]
    assert response.status_code == 401
    assert response.json()["detail"] == "Essa conta foi apagada."
    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(UsageCounter)) == 0


# ---------- a marca "por voz" nas mensagens ----------

def message_vias(session_factory) -> list[tuple[str, str]]:
    with session_factory() as db:
        return [(m.role, m.via) for m in db.scalars(select(AgentMessage).order_by(AgentMessage.created_at))]


def test_conversa_nova_por_voz_marca_so_a_mensagem_do_dono(client: TestClient, session_factory):
    signup(client)

    response = client.post("/api/threads", json={"text": "me lembra de pagar o freelancer na sexta", "via": "voice"})

    assert response.status_code == 201
    assert [(m["role"], m["via"]) for m in response.json()["messages"]] == [("user", "voice"), ("assistant", "text")]
    assert message_vias(session_factory) == [("user", "voice"), ("assistant", "text")]


def test_mensagem_por_voz_numa_conversa_que_ja_existe(client: TestClient, session_factory):
    signup(client)
    thread_id = client.post("/api/threads", json={"text": "Oi, Mira"}).json()["id"]

    response = client.post(f"/api/threads/{thread_id}/messages", json={"text": "anota que sábado abre às 9h", "via": "voice"})

    assert response.status_code == 200
    assert [m["via"] for m in response.json()["messages"]] == ["text", "text", "voice", "text"]
    assert [m["via"] for m in client.get(f"/api/threads/{thread_id}").json()["messages"]] == ["text", "text", "voice", "text"]


def test_sem_via_e_texto_como_sempre(client: TestClient, session_factory):
    signup(client)

    response = client.post("/api/threads", json={"text": "Oi"})

    assert [m["via"] for m in response.json()["messages"]] == ["text", "text"]


def test_via_desconhecido_422_sem_gravar_nada(client: TestClient, session_factory):
    signup(client)

    response = client.post("/api/threads", json={"text": "Oi", "via": "telepatia"})

    assert response.status_code == 422
    assert message_vias(session_factory) == []


def test_conversa_de_outra_empresa_continua_404_por_voz(client: TestClient):
    signup(client)
    thread_id = client.post("/api/threads", json={"text": "Oi"}).json()["id"]
    other = TestClient(client.app)
    signup(other, email="outra@example.com", company="Estúdio Tinta")

    response = other.post(f"/api/threads/{thread_id}/messages", json={"text": "oi", "via": "voice"})

    assert response.status_code == 404
