"""Voz (rodada de segurança): só áudio de verdade, do formato declarado e do tamanho que cabe na duração declarada, vai
ao transcritor; o que é recusado antes não gasta nada da franquia, e o que passa nunca custa mais que o transcritor
cobrou. O transcritor é sempre o falso: nada vai à rede."""

import logging

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.config import settings
from app.models.account import Account
from app.models.ai_usage import UsageCounter
from app.services.business import quota
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.services.voice.stt import UnreadableAudio, sniff_audio
from app.tests.business_support import signup

URL = "/api/voice/transcriptions"
UNSUPPORTED = "Não consegui abrir esse áudio. Tenta gravar de novo?"
TOO_LONG = "Esse áudio ficou longo demais. Me manda em partes de até 1 minuto?"
WEBM = b"\x1a\x45\xdf\xa3"
STARTS = {
    "audio/webm": WEBM + b"\x9fB\x86\x81\x01",
    "audio/ogg": b"OggS\x00\x02\x00\x00",
    "audio/mp4": b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00",
    "audio/wav": b"RIFF\x24\x00\x00\x00WAVEfmt ",
    "audio/mpeg": b"ID3\x04\x00\x00\x00\x00\x00\x00",
}


@pytest.fixture()
def voice_on(monkeypatch) -> FakeSpeechToText:
    fake = FakeSpeechToText("Me lembra de pagar o freelancer na sexta", duration_seconds=4.2, confidence=0.97)
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")  # nunca usada: o falso entra no lugar
    monkeypatch.setattr(transcription, "make_provider", lambda: fake)
    return fake


def send(client: TestClient, audio: bytes, *, kind: str = "audio/webm;codecs=opus", seconds: str | None = "4.3"):
    params = {} if seconds is None else {"seconds": seconds}
    return client.post(URL, params=params, content=audio, headers={"Content-Type": kind})


def voice_used(session_factory) -> int:
    with session_factory() as db:
        return sum(db.scalars(select(UsageCounter.used).where(UsageCounter.metric == "voice_seconds")))


# ---------- o formato pelos bytes ----------

@pytest.mark.parametrize("kind", list(STARTS))
def test_each_container_is_recognized_by_its_first_bytes(kind: str) -> None:
    assert sniff_audio(STARTS[kind] + b"resto do arquivo") == kind


@pytest.mark.parametrize(
    "data",
    [b"", b"\x1a", b"<html><script>alert(1)</script>", b"%PDF-1.7", b"PK\x03\x04", b"\x89PNG\r\n\x1a\n",
     b"\xff\xd8\xff\xe0JFIF", b"RIFF\x24\x00\x00\x00AVI ", b"\xff\xf1\x50\x80"],  # o último: AAC solto (ADTS)
)
def test_what_is_not_audio_is_not_recognized(data: bytes) -> None:
    assert sniff_audio(data) is None


def test_an_mp3_without_tag_is_recognized_by_its_frame_sync() -> None:
    assert sniff_audio(b"\xff\xfb\x90\x64" + b"\x00" * 10) == "audio/mpeg"


@pytest.mark.parametrize(
    ("body", "kind"),
    [
        (b"<html><script>alert(1)</script></html>", "audio/webm"),
        (b"%PDF-1.7 nada de audio", "audio/ogg"),
        (STARTS["audio/wav"] + b"\x00" * 64, "audio/webm"),  # áudio, mas não o que o navegador grava
        (STARTS["audio/mpeg"] + b"\x00" * 64, "audio/mp4"),
        (STARTS["audio/ogg"] + b"\x00" * 64, "audio/webm"),  # áudio de outro formato que o declarado
    ],
)
def test_bytes_that_are_not_the_declared_audio_never_reach_the_transcriber(
    client: TestClient, session_factory, voice_on, body: bytes, kind: str
) -> None:
    signup(client)

    response = send(client, body, kind=kind)

    assert response.status_code == 415
    assert response.json() == {"detail": UNSUPPORTED}
    assert voice_on.calls == []
    assert voice_used(session_factory) == 0


# ---------- o tamanho que cabe na duração declarada ----------

def test_the_byte_ceiling_follows_the_declared_duration(monkeypatch) -> None:
    per_second, header, slack = transcription.MAX_BYTES_PER_SECOND, transcription.CONTAINER_BYTES, transcription.TOLERANCE_SECONDS
    assert transcription.max_audio_bytes(1) == (1 + slack) * per_second + header
    assert transcription.max_audio_bytes(0.5) == int((0.5 + slack) * per_second) + header
    assert transcription.max_audio_bytes(60) == (60 + slack) * per_second + header
    assert transcription.max_audio_bytes(61.9) == transcription.max_audio_bytes(60)  # o limite por áudio manda
    # O painel grava a 32 kbit/s (4 KB por segundo): o teto deixa mais de 4 vezes isso de folga.
    assert all(transcription.max_audio_bytes(s) > s * 4_000 * 4 for s in (0.5, 1, 10, 30, 60))
    monkeypatch.setattr(settings, "voice_max_bytes", 50_000)
    assert transcription.max_audio_bytes(60) == 50_000  # nunca passa de VOICE_MAX_BYTES


def test_declaring_one_second_and_sending_a_long_file_is_refused_before_the_transcriber(
    client: TestClient, session_factory, voice_on
) -> None:
    signup(client)
    voice_on.duration_seconds = 1500.0  # 25 minutos espremidos em menos de 3 MB

    response = send(client, WEBM + b"\x00" * 2_900_000, seconds="1")

    assert response.status_code == 413
    assert response.json() == {"detail": TOO_LONG}
    assert voice_on.calls == []
    assert voice_used(session_factory) == 0


def test_the_ceiling_also_holds_without_content_length(client: TestClient, session_factory, voice_on) -> None:
    signup(client)
    chunks = iter([WEBM + b"\x00" * 60_000, b"\x00" * 60_000])  # 120 KB em pedaços, declarando 1 segundo

    response = client.post(URL, params={"seconds": "1"}, content=chunks, headers={"Content-Type": "audio/webm"})

    assert response.status_code == 413
    assert voice_on.calls == []
    assert voice_used(session_factory) == 0


@pytest.mark.parametrize(("seconds", "size"), [("0.6", 2_400), ("4.3", 20_000), ("30", 130_000), ("60", 260_000)])
def test_real_recordings_at_the_panel_bitrate_still_pass(client: TestClient, voice_on, seconds: str, size: int) -> None:
    signup(client)
    voice_on.duration_seconds = float(seconds)

    assert send(client, WEBM + b"\x00" * size, seconds=seconds).status_code == 200
    assert voice_on.calls[-1]["size"] == size + len(WEBM)


# ---------- a franquia nunca paga mais que o transcritor cobrou ----------

def test_what_the_transcriber_measured_is_what_is_charged(client: TestClient, session_factory, voice_on) -> None:
    signup(client)
    voice_on.duration_seconds = 2.2  # declarou 30, falou 2,2: a sobra da reserva volta

    assert send(client, WEBM + b"\x00" * 9_000, seconds="30").status_code == 200
    assert voice_used(session_factory) == 3


def test_a_refused_long_audio_is_charged_what_the_transcriber_billed_and_never_more(
    client: TestClient, session_factory, voice_on
) -> None:
    signup(client)
    voice_on.duration_seconds = 75.0  # passou do limite por áudio: o texto não volta, mas o transcritor cobrou 75 s

    response = send(client, WEBM + b"\x00" * 30_000, seconds="60")

    assert response.status_code == 413
    assert voice_used(session_factory) == 75


def test_at_the_end_of_the_month_a_long_audio_takes_only_what_is_left(client: TestClient, session_factory, voice_on) -> None:
    signup(client)
    with session_factory() as db:
        workspace_id = db.scalar(select(Account.workspace_id))
        quota.consume(db, workspace_id, "voice_seconds", 890, plan="free")  # o trilho do Grátis: 15 minutos
        db.commit()
    voice_on.duration_seconds = 15.0  # declarou 2 s; o transcritor mediu 15, e só sobravam 10 no mês

    assert send(client, WEBM + b"\x00" * 9_000, seconds="2").status_code == 200
    assert voice_used(session_factory) == 900  # conta o que cabia: o mês fica cheio, nunca passa do teto


def test_the_service_refuses_the_wrong_bytes_before_spending_anything(client: TestClient, session_factory, caplog) -> None:
    signup(client)
    caplog.set_level(logging.INFO, logger="app.services.voice.transcription")
    fake = FakeSpeechToText()
    with session_factory() as db:
        account = db.scalar(select(Account))
        with pytest.raises(UnreadableAudio):
            transcription.transcribe_for_owner(
                db, account, b"<html>segredo do dono</html>", content_type="audio/webm", declared_seconds=3, provider=fake
            )
        with pytest.raises(transcription.AudioTooLong):
            transcription.transcribe_for_owner(
                db, account, WEBM + b"\x00" * 200_000, content_type="audio/webm", declared_seconds=1, provider=fake
            )
    assert fake.calls == []
    assert voice_used(session_factory) == 0
    assert "outcome=not_audio" in caplog.text and "outcome=too_big" in caplog.text
    assert "segredo" not in caplog.text  # nunca o conteúdo
