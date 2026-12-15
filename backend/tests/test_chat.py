import json

from app.config import settings
from app.routers.chat import ai_service


def _chat_text(response) -> str:
    tokens: list[str] = []
    for block in response.text.split("\n\n"):
        event = None
        data = None
        for line in block.splitlines():
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                data = line[5:].strip()
        if event == "token" and data:
            tokens.append(json.loads(data)["text"])
    return "".join(tokens)


def test_chat_requires_login(client):
    response = client.post("/api/chat", json={"message": "What is my best match?"})
    assert response.status_code == 401


def test_chat_validates_message(client, register_user, auth_headers):
    account = register_user()
    response = client.post(
        "/api/chat",
        json={"message": "   "},
        headers=auth_headers(account),
    )
    assert response.status_code == 422


def test_chat_requires_active_cv(client, register_user, auth_headers):
    account = register_user()
    response = client.post(
        "/api/chat",
        json={"message": "What jobs fit me best?"},
        headers=auth_headers(account),
    )
    assert response.status_code == 200
    assert "upload" in _chat_text(response).lower()


def test_chat_uses_seeker_match_data(
    client, register_user, auth_headers, make_docx
):
    employer = register_user(role="employer", full_name="Chat Employer")
    job = client.post(
        "/employer/jobs",
        json={
            "title": "Python API Engineer",
            "description": "Build Python and FastAPI services for our recruiting platform.",
            "required_skills": ["Python", "FastAPI"],
        },
        headers=auth_headers(employer),
    )
    assert job.status_code == 201, job.text

    seeker = register_user(full_name="Jane Candidate")
    cv_text = (
        "Jane Candidate\n"
        "Senior Python Engineer\n\n"
        "Summary: Engineer with five years of experience building APIs.\n\n"
        "Experience:\n"
        "2019 - Present Backend Engineer at DataWorks\n\n"
        "Skills: Python, FastAPI, PostgreSQL, SQL, Git\n\n"
        "Education:\n"
        "Bachelor of Science in Computer Science, State University, 2019\n"
    )
    upload = client.post(
        "/seeker/cv",
        files={
            "file": (
                "jane.docx",
                make_docx(cv_text),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        headers=auth_headers(seeker),
    )
    assert upload.status_code == 201, upload.text

    response = client.post(
        "/api/chat",
        json={"message": "Which jobs fit me best?"},
        headers=auth_headers(seeker),
    )
    assert response.status_code == 200
    answer = _chat_text(response)
    assert "Python API Engineer" in answer
    assert "% match" in answer
    assert "event: done" in response.text


def test_chat_employer_sees_only_own_jobs(client, register_user, auth_headers):
    employer = register_user(role="employer", full_name="Own Jobs Co")
    other = register_user(role="employer", full_name="Other Co")
    client.post(
        "/employer/jobs",
        json={
            "title": "Employer Visible Role",
            "description": "A role that belongs to the current employer only.",
            "required_skills": ["SQL"],
        },
        headers=auth_headers(employer),
    )
    client.post(
        "/employer/jobs",
        json={
            "title": "Hidden Other Role",
            "description": "This job belongs to a different employer account.",
            "required_skills": ["Java"],
        },
        headers=auth_headers(other),
    )

    response = client.post(
        "/api/chat",
        json={"message": "What jobs have I posted?"},
        headers=auth_headers(employer),
    )
    assert response.status_code == 200
    answer = _chat_text(response)
    assert "Employer Visible Role" in answer
    assert "Hidden Other Role" not in answer


def test_chat_employer_job_title_fills_role_specific_draft(
    client, register_user, auth_headers, monkeypatch
):
    monkeypatch.setattr(ai_service, "_client", None)
    employer = register_user(role="employer", full_name="Draft Employer")

    response = client.post(
        "/api/chat",
        json={"message": "Networking Technician"},
        headers=auth_headers(employer),
    )

    assert response.status_code == 200
    draft = json.loads(_chat_text(response))
    assert draft["action"] == "fill_job_draft"
    assert draft["title"] == "Networking Technician"
    assert "network equipment" in draft["description"]
    assert {"Networking", "IT Support", "Troubleshooting"}.issubset(
        set(draft["required_skills"])
    )


def test_chat_employer_asks_for_title_before_drafting(
    client, register_user, auth_headers, monkeypatch
):
    monkeypatch.setattr(ai_service, "_client", None)
    employer = register_user(role="employer", full_name="Draft Employer")

    response = client.post(
        "/api/chat",
        json={"message": "Help me create a job"},
        headers=auth_headers(employer),
    )

    answer = _chat_text(response)
    assert response.status_code == 200
    assert "job title" in answer.lower()
    assert "fill_job_draft" not in answer


def test_chat_rate_limit(client, register_user, auth_headers, monkeypatch):
    monkeypatch.setattr(settings, "chat_rate_limit_requests", 1)
    account = register_user()
    headers = auth_headers(account)
    first = client.post("/api/chat", json={"message": "Hello"}, headers=headers)
    assert first.status_code == 200
    second = client.post("/api/chat", json={"message": "Hello again"}, headers=headers)
    assert second.status_code == 429
    assert "Retry-After" in second.headers
