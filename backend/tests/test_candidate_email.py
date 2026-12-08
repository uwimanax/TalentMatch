from app.services import email


def test_candidate_outreach_email_contains_apply_link(monkeypatch):
    sent_messages = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def ehlo(self):
            pass

        def starttls(self):
            pass

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setattr(email.settings, "smtp_host", "smtp.example.test")
    monkeypatch.setattr(email.settings, "smtp_from_email", "jobs@example.test")
    monkeypatch.setattr(email.settings, "smtp_from_name", "TalentMatch")
    monkeypatch.setattr(email.settings, "smtp_use_ssl", False)
    monkeypatch.setattr(email.settings, "smtp_use_tls", True)
    monkeypatch.setattr(email.settings, "smtp_user", "")
    monkeypatch.setattr(email.smtplib, "SMTP", FakeSMTP)

    email.send_candidate_outreach_email(
        "candidate@example.test",
        "Candidate",
        "Engineer <Backend>",
        "https://talentmatch.example/jobs?a=1&b=2",
    )

    assert len(sent_messages) == 1
    message = sent_messages[0]
    plain = message.get_body(preferencelist=("plain",)).get_content()
    assert "https://talentmatch.example/jobs?a=1&b=2" in plain
    html = message.get_body(preferencelist=("html",)).get_content()
    assert "Engineer &lt;Backend&gt;" in html
    assert 'href="https://talentmatch.example/jobs?a=1&amp;b=2"' in html
