import time


class Speech:
    def __init__(self, settings):
        self.settings = settings
        self.output = None
        self.last_text = ""
        self.last_time = 0.0
        self.load()

    @property
    def available(self):
        return self.output is not None

    def load(self):
        try:
            from accessible_output2.outputs import auto

            self.output = auto.Auto()
        except Exception:
            self.output = None

    def speak(self, text, interrupt=False, force=False):
        if not text or self.output is None:
            return False
        if not force and not self.settings.get("speech.enabled", True):
            return False
        now = time.monotonic()
        if text == self.last_text and now - self.last_time < 1.5:
            return False
        self.last_text = text
        self.last_time = now
        try:
            self.output.speak(text, interrupt=interrupt)
        except Exception:
            return False
        return True
