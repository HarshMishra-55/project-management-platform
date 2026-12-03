COMPLETE_TASK = {
    "title": "Ship it",
    "description": "All the details",
    "priority": "high",
    "due_date": "2030-01-01",
}


def create(client, who, pid, **overrides):
    body = {"title": "Task", **overrides}
    return client.post(f"/api/v1/projects/{pid}/tasks", json=body, headers=who["headers"])


def test_only_members_create_tasks(client, owner, member, outsider, project):
    assert create(client, member, project).status_code == 201
    assert create(client, owner, project).status_code == 201
    assert create(client, outsider, project).status_code == 403


def test_assignee_must_be_member(client, owner, outsider, project):
    r = create(client, owner, project, assignee_id=outsider["id"])
    assert r.status_code == 400


def test_update_only_creator_or_assignee(client, owner, member, outsider, project):
    # created by owner, assigned to nobody -> member can't update
    tid = create(client, owner, project).json()["id"]
    url = f"/api/v1/tasks/{tid}"
    assert client.patch(url, json={"title": "x"}, headers=member["headers"]).status_code == 403
    assert client.patch(url, json={"title": "x"}, headers=owner["headers"]).status_code == 200

    # once assigned to member, the member may update
    assert client.patch(url, json={"assignee_id": member["id"]}, headers=owner["headers"]).status_code == 200
    assert client.patch(url, json={"priority": "low"}, headers=member["headers"]).status_code == 200
    assert client.patch(url, json={"title": "x"}, headers=outsider["headers"]).status_code == 403


def test_delete_requires_todo_and_owner(client, owner, member, project):
    tid = create(client, member, project).json()["id"]  # created by member
    url = f"/api/v1/tasks/{tid}"
    # member created it but is not the owner
    assert client.delete(url, headers=member["headers"]).status_code == 403
    # owner but task not Todo
    client.patch(url, json={"status": "in_progress"}, headers=member["headers"])
    assert client.delete(url, headers=owner["headers"]).status_code == 403
    # back to todo -> owner can delete
    client.patch(url, json={"status": "todo"}, headers=member["headers"])
    assert client.delete(url, headers=owner["headers"]).status_code == 204
    assert client.get(url, headers=owner["headers"]).status_code == 404


def test_completion_needs_assignee_and_full_info(client, owner, member, project):
    # missing assignee + info
    tid = create(client, owner, project).json()["id"]
    url = f"/api/v1/tasks/{tid}"
    assert client.patch(url, json={"status": "completed"}, headers=owner["headers"]).status_code == 403

    # info complete but no assignee
    client.patch(url, json=COMPLETE_TASK, headers=owner["headers"])
    assert client.patch(url, json={"status": "completed"}, headers=owner["headers"]).status_code == 403

    # assignee but missing description -> still denied, and nothing was persisted
    tid2 = create(client, owner, project, assignee_id=member["id"], due_date="2030-01-01").json()["id"]
    url2 = f"/api/v1/tasks/{tid2}"
    assert client.patch(url2, json={"status": "completed"}, headers=owner["headers"]).status_code == 403
    assert client.get(url2, headers=owner["headers"]).json()["status"] == "todo"

    # everything present -> allowed
    r = client.patch(url, json={"assignee_id": member["id"], "status": "completed"}, headers=owner["headers"])
    assert r.status_code == 200
    assert r.json()["status"] == "completed" and r.json()["completed_at"] is not None


def test_search_filter_paginate(client, owner, project):
    for i in range(7):
        create(client, owner, project, title=f"Bug {i}", priority="high" if i % 2 == 0 else "low")
    create(client, owner, project, title="Write docs", status="in_progress")
    base = f"/api/v1/projects/{project}/tasks"
    h = owner["headers"]

    page1 = client.get(base, params={"page_size": 3}, headers=h).json()
    assert page1["total"] == 8 and page1["pages"] == 3 and len(page1["items"]) == 3

    assert client.get(base, params={"search": "docs"}, headers=h).json()["total"] == 1
    assert client.get(base, params={"status": "in_progress"}, headers=h).json()["total"] == 1
    assert client.get(base, params={"priority": "high"}, headers=h).json()["total"] == 4
    assert client.get(base, params={"status": "bogus"}, headers=h).status_code == 422


def test_outsider_cannot_list_tasks(client, outsider, project):
    r = client.get(f"/api/v1/projects/{project}/tasks", headers=outsider["headers"])
    assert r.status_code == 403
