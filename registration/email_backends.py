from django.core.mail.backends.console import EmailBackend


class ReadableConsoleEmailBackend(EmailBackend):
    """Display the original text of development emails instead of raw MIME."""

    def write_message(self, message):
        self.stream.write(f"Asunto: {message.subject}\n")
        self.stream.write(f"De: {message.from_email}\n")
        self.stream.write(f"Para: {', '.join(message.to)}\n\n")
        self.stream.write(message.body)
        self.stream.write("\n" + "-" * 79 + "\n")
