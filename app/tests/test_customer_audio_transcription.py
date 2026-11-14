"""O áudio de um cliente no WhatsApp vira texto (transcribe_customer_audio): só OGG, dentro do tamanho e da duração,
com o custo na parte "customer" da empresa. Não toca na franquia de voz do dono nem na lua, e o log não leva o texto
nem o áudio. O transcritor é sempre o falso."""

import logging

import pytest
from sqlalchemy import select

from app.core.config import settings
from app.models.ai_usage import WorkspaceSpendCounter
from app.services.business import quota, spend
from app.services.voice import transcription
from app.services.voice.fake import FakeSpeechToText
from app.services.voice.stt import TranscriptionError, UnreadableAudio
from app.tests.whatsapp_support import make_company

OGG = b"OggS\x00\x02" + b"\x00" * 2_000
SAID = "Oi, vocês abrem amanhã cedo?"


@pytest.fixture()
def voice_on(monkeypatch):
    monkeypatch.setattr(settings, "deepgram_api_key", "dg-chave-de-teste")


@pytest.fixture()
def owner(session_factory):
    with session_factory() as db:
        account = make_company(db, name="Padaria do Bairro")
        return account.workspace_id


def _counter(db, wid):
    return db.scalar(select(WorkspaceSpendCounter).where(WorkspaceSpendCounter.workspace_id == wid))


def _voice_used(db, wid) -> int:
    return next(item["used"] for item in quota.usage(db, wid, "pro") if item["metric"] == "voice_seconds")


def test_transcribes_and_charges_the_customer_part_only(session_factory, owner, voice_on, caplog) -> None:
    fake = FakeSpeechToText(SAID, duration_seconds=7.4, confidence=0.95)
    caplog.set_level(logging.INFO)
    with session_factory() as db:
        heard = transcription.transcribe_customer_audio(
            db, owner, OGG, content_type="audio/ogg; codecs=opus", provider=fake
        )
        db.commit()
        assert heard == transcription.CustomerTranscript(SAID, 7.4, True)
        assert fake.calls[0]["content_type"] == "audio/ogg"
        counter = _counter(db, owner)
        assert counter.customer_micro_usd > 0
        assert counter.counted_micro_usd == 0 and counter.voice_micro_usd == 0  # a lua não anda
        assert _voice_used(db, owner) == 0  # a franquia de voz do dono fica como estava
    logged = caplog.text
    assert SAID not in logged and "OggS" not in logged
    assert "outcome=ok" in logged


def test_low_confidence_is_marked(session_factory, owner, voice_on) -> None:
    fake = FakeSpeechToText(SAID, duration_seconds=3.0, confidence=0.2)
    with session_factory() as db:
        heard = transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
    assert heard.confident is False


@pytest.mark.parametrize(
    ("audio", "content_type"),
    [
        (b"\x1a\x45\xdf\xa3 webm", "audio/ogg"),  # os bytes não são OGG
        (OGG, "audio/mpeg"),  # o tipo declarado não é OGG
        (b"%PDF-1.7 nada de audio", "audio/ogg"),
    ],
)
def test_only_ogg_goes_to_the_provider(session_factory, owner, voice_on, audio, content_type) -> None:
    fake = FakeSpeechToText(SAID)
    with session_factory() as db, pytest.raises(UnreadableAudio):
        transcription.transcribe_customer_audio(db, owner, audio, content_type=content_type, provider=fake)
    assert fake.calls == []


def test_too_big_never_reaches_the_provider(session_factory, owner, voice_on, monkeypatch) -> None:
    monkeypatch.setattr(transcription, "CUSTOMER_AUDIO_MAX_BYTES", 1_000)
    fake = FakeSpeechToText(SAID)
    with session_factory() as db, pytest.raises(transcription.AudioTooLong):
        transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
    assert fake.calls == []


def test_too_long_is_refused_but_the_cost_is_kept(session_factory, owner, voice_on) -> None:
    fake = FakeSpeechToText(SAID, duration_seconds=transcription.CUSTOMER_AUDIO_MAX_SECONDS + 30)
    with session_factory() as db:
        with pytest.raises(transcription.AudioTooLong):
            transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
        db.commit()
        assert _counter(db, owner).customer_micro_usd > 0  # o transcritor cobrou: fica anotado


def test_no_speech(session_factory, owner, voice_on) -> None:
    fake = FakeSpeechToText("   ", duration_seconds=2.0)
    with session_factory() as db, pytest.raises(transcription.NoSpeech):
        transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)


def test_voice_disabled_is_unavailable(session_factory, owner, monkeypatch) -> None:
    monkeypatch.setattr(settings, "deepgram_api_key", "")
    fake = FakeSpeechToText(SAID)
    with session_factory() as db, pytest.raises(transcription.CustomerAudioUnavailable):
        transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
    assert fake.calls == []
    assert issubclass(transcription.CustomerAudioUnavailable, TranscriptionError)


def test_moon_stopped_is_unavailable(session_factory, owner, voice_on, monkeypatch) -> None:
    monkeypatch.setattr(spend, "mode", lambda *args, **kwargs: "stop")
    fake = FakeSpeechToText(SAID)
    with session_factory() as db, pytest.raises(transcription.CustomerAudioUnavailable):
        transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
    assert fake.calls == []


def test_provider_failure_costs_nothing(session_factory, owner, voice_on) -> None:
    fake = FakeSpeechToText(error=TranscriptionError("fora do ar"))
    with session_factory() as db:
        with pytest.raises(TranscriptionError):
            transcription.transcribe_customer_audio(db, owner, OGG, content_type="audio/ogg", provider=fake)
        db.commit()
        counter = _counter(db, owner)
        assert counter is None or counter.customer_micro_usd == 0
