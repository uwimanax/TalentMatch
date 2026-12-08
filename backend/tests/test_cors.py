from fastapi.testclient import TestClient


def test_netlify_origin_is_allowed_for_preflight(client: TestClient):
    response = client.options(
        "/auth/login",
        headers={
            "Origin": "https://talentmatch-76e8.netlify.app",
            "Access-Control-Request-Method": "POST",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == (
        "https://talentmatch-76e8.netlify.app"
    )
