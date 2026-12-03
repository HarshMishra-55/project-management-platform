def test_project_visibility_only_for_members(client, owner, member, outsider, project):
    assert client.get(f"/api/v1/projects/{project}", headers=member["headers"]).status_code == 200
    r = client.get(f"/api/v1/projects/{project}", headers=outsider["headers"])
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"

    # list is scoped to memberships
    assert client.get("/api/v1/projects", headers=outsider["headers"]).json()["total"] == 0
    assert client.get("/api/v1/projects", headers=member["headers"]).json()["total"] == 1


def test_only_owner_can_update_and_delete(client, owner, member, project):
    url = f"/api/v1/projects/{project}"
    assert client.patch(url, json={"name": "Hacked"}, headers=member["headers"]).status_code == 403
    r = client.patch(url, json={"name": "Apollo 2"}, headers=owner["headers"])
    assert r.status_code == 200 and r.json()["name"] == "Apollo 2"

    assert client.delete(url, headers=member["headers"]).status_code == 403
    assert client.delete(url, headers=owner["headers"]).status_code == 204
    assert client.get(url, headers=owner["headers"]).status_code == 404


def test_member_management(client, owner, member, outsider, project):
    base = f"/api/v1/projects/{project}/members"
    # only the owner manages members
    r = client.post(base, json={"email": outsider["email"]}, headers=member["headers"])
    assert r.status_code == 403
    # duplicates / unknown users
    assert client.post(base, json={"email": member["email"]}, headers=owner["headers"]).status_code == 409
    assert client.post(base, json={"email": "ghost@example.com"}, headers=owner["headers"]).status_code == 404
    # owner cannot be removed
    assert client.delete(f"{base}/{owner['id']}", headers=owner["headers"]).status_code == 400
    # remove member
    r = client.delete(f"{base}/{member['id']}", headers=owner["headers"])
    assert r.status_code == 200
    assert client.get(f"/api/v1/projects/{project}", headers=member["headers"]).status_code == 403


def test_dashboard_stats(client, owner, project):
    h = owner["headers"]
    client.post(f"/api/v1/projects/{project}/tasks", json={"title": "A"}, headers=h)
    client.post(f"/api/v1/projects/{project}/tasks", json={"title": "B", "status": "in_progress"}, headers=h)
    stats = client.get("/api/v1/dashboard/stats", headers=h).json()
    assert stats["total_projects"] == 1
    assert stats["active_projects"] == 1
    assert stats["total_tasks"] == 2
    assert stats["pending_tasks"] == 2
    assert stats["completed_tasks"] == 0
