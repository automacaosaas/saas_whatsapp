class MediaService:
    def transcribe_audio(self, media_id: str) -> str:
        raise NotImplementedError("Audio transcription will be implemented in a future step.")

    def extract_text_from_image(self, media_id: str) -> str:
        raise NotImplementedError("Image OCR will be implemented in a future step.")


media_service = MediaService()
