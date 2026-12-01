"""Check the running Compose stack over HTTP using synthetic records."""

from uuid import uuid4

import httpx


def main():
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=10) as client:
        email = f"student-{uuid4().hex}@example.com"
        data = {"name": "Student", "email": email, "age": 25}
        account = {"email": email, "password": f"test-only-{uuid4().hex}"}

        def request(method, path, expected, **kwargs):
            result = client.request(method, path, **kwargs)
            print(f"{method} {path} -> {result.status_code}")
            assert result.status_code == expected, result.text
            return result

        assert request("GET", "/health", 200).json()["status"] == "healthy"
        user_id = request("POST", "/users/", 201, json=data).json()["id"]
        path = f"/users/{user_id}"
        request("GET", path, 200)
        request("DELETE", path, 401)
        request("POST", "/signup", 201, json=account)
        token = request("POST", "/login", 200, json=account).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        request("PUT", path, 200, headers=headers, json={**data, "age": 26})
        assert request("POST", f"{path}/notify", 200, headers=headers).json() == {
            "status": "accepted",
            "user_id": user_id,
        }
        request("DELETE", path, 204, headers=headers)
        request("GET", path, 404)


if __name__ == "__main__":
    main()
