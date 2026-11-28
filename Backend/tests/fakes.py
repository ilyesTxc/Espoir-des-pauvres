"""Test doubles."""


class FakeGateway:
    """Records the emails instead of sending them. `sent` is shared by all instances.

    `fail` makes every send raise ConnectionError.
    """

    sent: list[tuple] = []
    fail: bool = False

    def send_email(self, email, subject, message):
        if self.fail:
            raise ConnectionError("email provider down")
        self.sent.append((email, subject, message))

    @classmethod
    def reset(cls):
        cls.sent = []
        cls.fail = False
