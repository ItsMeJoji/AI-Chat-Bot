import os
import tempfile
import shutil
from datetime import datetime
import time
import requests
import soundfile as sf
import sounddevice as sd
import keyboard

from elevenlabs.client import ElevenLabs


class SpeechToTextManager:
    """Adapter that provides the same basic API as the existing
    `azure_speech_to_text.SpeechToTextManager` but uses ElevenLabs
    speech-to-text via HTTP.

    Notes:
    - You MUST set the environment variable ELEVENLABS_API_KEY to your
      ElevenLabs API key.
    - Confirm the exact ElevenLabs STT endpoint and response JSON fields
      in ElevenLabs docs and update the URL / parsing below accordingly.
    - This implementation records audio from the default microphone using
      `sounddevice` and writes a temporary WAV file which is sent to the
      API for transcription.
    """

    def __init__(self):
        self.api_key = os.getenv("ELEVENLABS_API_KEY")
        if not self.api_key:
            raise RuntimeError("ELEVENLABS_API_KEY environment variable is not set")

        # Base URL for ElevenLabs STT — verify in ElevenLabs docs and update if needed
        self.base_url = os.getenv("ELEVENLABS_STT_URL", "https://api.elevenlabs.io/v1/speech-to-text")

    def _transcribe_file(self, filename: str) -> str:
        # """Send a recorded audio file to ElevenLabs and return the transcribed text.

        # NOTE: The exact request format and response keys depend on ElevenLabs' API.
        # Update the `files`, `data` and result parsing to match the official docs.
        # """
        # headers = {
        #     "xi-api-key": self.api_key,
        #     "content-type": "multipart/form-data"
        # }

        # # Open file in binary mode and send as multipart/form-data
        # with open(filename, "rb") as f:
        #     files = {"file": (os.path.basename(filename), f, "audio/wav")}
        #     data = {"model_id": "scribe_v1"}
        #     resp = requests.post(self.base_url, headers=headers, files=files, data=data)

        # resp.raise_for_status()
        # result = resp.json()

        print("Sending audio file to ElevenLabs for transcription...")

        elevenlabs = ElevenLabs(
            api_key=os.getenv("ELEVENLABS_API_KEY"),
        )
        with open(filename, "rb") as f:
            transcription = elevenlabs.speech_to_text.convert(
                file=f,
                model_id="scribe_v1"
            )

        # Print raw transcription object for debugging
        print("Raw transcription:", transcription)

        # Normalize the transcription into a simple text string.
        # Many ElevenLabs models return a model object (pydantic) with a `.text`
        # attribute or a dict containing a `text`/`transcription` key. Try
        # several common shapes and fall back to the string representation.
        # 1) dict-like
        if isinstance(transcription, dict):
            for key in ("text", "transcription", "transcribed_text", "result", "transcript"):
                if key in transcription and transcription[key]:
                    return transcription[key]

            # lists of chunks/segments
            for list_key in ("chunks", "segments", "results", "transcriptions"):
                if list_key in transcription and isinstance(transcription[list_key], (list, tuple)):
                    texts = []
                    for item in transcription[list_key]:
                        if isinstance(item, dict) and item.get("text"):
                            texts.append(item.get("text"))
                        elif hasattr(item, "text"):
                            texts.append(getattr(item, "text"))
                    if texts:
                        return " ".join(texts)

        # 2) object with .text attribute
        if hasattr(transcription, "text"):
            text_val = getattr(transcription, "text")
            if isinstance(text_val, str) and text_val:
                return text_val

        # 3) object with chunks/segments attributes (iterable of items containing .text)
        for attr in ("chunks", "segments", "results", "transcriptions"):
            if hasattr(transcription, attr):
                seq = getattr(transcription, attr)
                try:
                    texts = []
                    for item in seq:
                        if isinstance(item, dict) and item.get("text"):
                            texts.append(item.get("text"))
                        elif hasattr(item, "text"):
                            texts.append(getattr(item, "text"))
                    if texts:
                        return " ".join(texts)
                except Exception:
                    pass

        # Fallback: return the printed representation
        return str(transcription)

    def _copy_to_project_temp(self, source_path: str) -> str:
        """Copy the given file into a `temp` folder at the project root and
        return the destination path. Also prints source and dest paths.
        """
        project_root = os.path.abspath(os.curdir)
        temp_dir = os.path.join(project_root, "temp")
        try:
            os.makedirs(temp_dir, exist_ok=True)
        except Exception:
            # Best-effort; if we can't create the dir just skip copying
            print(f"Warning: could not create temp directory at {temp_dir}")
            return ""

        base = os.path.basename(source_path)
        timestamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
        dest_name = f"{timestamp}_{base}"
        dest_path = os.path.join(temp_dir, dest_name)

        try:
            shutil.copy2(source_path, dest_path)
            print(f"Recorded audio saved at: {source_path}")
            print(f"Copied audio into project temp folder: {dest_path}")
            return dest_path
        except Exception as e:
            print(f"Warning: failed to copy audio to temp folder: {e}")
            return ""

    def speechtotext_from_file(self, filename: str) -> str:
        """Transcribe an audio file and return text."""
        print(f"Using audio file: {filename}")
        # Make a copy into the project's temp folder for debugging/inspection
        try:
            self._copy_to_project_temp(filename)
        except Exception:
            pass
        return self._transcribe_file(filename)

    def speechtotext_from_mic(self, duration_seconds: float = 5.0) -> str:
        """Record from default microphone for duration_seconds and transcribe.

        Returns the transcription string.
        """
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp_filename = tmp.name

        samplerate = 16000
        print(f"Recording {duration_seconds} seconds from microphone...")
        recording = sd.rec(int(duration_seconds * samplerate), samplerate=samplerate, channels=1, dtype='int16')
        sd.wait()
        sf.write(tmp_filename, recording, samplerate)

        # Print and copy the temporary recording into project temp folder for inspection
        try:
            self._copy_to_project_temp(tmp_filename)
        except Exception:
            pass

        try:
            text = self._transcribe_file(tmp_filename)
        finally:
            try:
                os.remove(tmp_filename)
            except Exception:
                pass

        return text

    def speechtotext_from_mic_continuous(self, stop_key: str = 'p') -> str:
        """Record audio from the mic until user presses `stop_key`, then transcribe.

        This mirrors the behavior of the Azure continuous helper in the repo: it
        records to a temporary file and then sends the file for transcription.
        """
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
            tmp_filename = tmp.name

        samplerate = 16000
        channels = 1
        frames = []

        print(f"Start speaking. Press '{stop_key}' to stop recording.")

        # We'll record in small chunks and append them; this avoids very long single recordings
        try:
            while True:
                # Record a 1-second chunk
                chunk = sd.rec(int(1 * samplerate), samplerate=samplerate, channels=channels, dtype='int16')
                sd.wait()
                frames.append(chunk)

                if keyboard.is_pressed(stop_key):
                    print("Stop key pressed — finishing recording")
                    break
        except KeyboardInterrupt:
            print("Interrupted by user")

        # Concatenate and write to disk
        import numpy as np
        audio = np.concatenate(frames, axis=0)
        sf.write(tmp_filename, audio, samplerate)

        # Print and copy the temporary recording into project temp folder for inspection
        try:
            self._copy_to_project_temp(tmp_filename)
        except Exception:
            pass

        try:
            text = self._transcribe_file(tmp_filename)
        finally:
            try:
                os.remove(tmp_filename)
            except Exception:
                pass

        return text


if __name__ == '__main__':
    try:
        # Quick smoke test (will fail if ELEVENLABS_API_KEY is missing or endpoint is wrong)
        mgr = SpeechToTextManager()
        print(mgr.speechtotext_from_mic(3.0))
    except Exception:
        import traceback
        traceback.print_exc()
        try:
            input("An error occurred. Press Enter to exit...")
        except Exception:
            pass
