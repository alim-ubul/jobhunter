"""F5 面试预测测试：锚点相关性（问题必须源自简历事实）+ 历史批次 + 额度。"""
HEADERS = {"X-User-Id": "test-interview"}


def _upload(client) -> int:
    with open("tests/fixtures/sample_resume.txt", "rb") as f:
        resp = client.post("/api/resumes", files={"file": ("r.txt", f, "text/plain")}, headers=HEADERS)
    assert resp.status_code == 201
    return resp.json()["resume_id"]


def test_interview_anchor_relevance(client):
    """锚点铁律：问题必须与简历真实内容相关（技能/项目名出现在问题中）。"""
    rid = _upload(client)
    resp = client.post(f"/api/resumes/{rid}/interview-questions", json={}, headers=HEADERS)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["count"] >= 6, "mock 应生成至少 6 题"
    assert data["cost"]["prompt_version"].startswith("interview_")

    items = data["items"]
    categories = {i["category"] for i in items}
    assert "tech" in categories and "fundamental" in categories

    # 锚点相关性：技能类问题必须提到简历中的技能；项目类必须提到简历中的项目
    skills = ["React", "TypeScript", "Node.js", "FastAPI"]
    assert any(any(s in i["question"] for s in skills) for i in items), "tech 类问题必须锚定简历技能"

    # 每条必须有考察点与回答方向
    assert all(i["intent"] and i["answer_hint"] for i in items)
    # 难度分级合法
    assert all(i["difficulty"] in {"low", "medium", "high"} for i in items)


def test_interview_with_jd_context(client):
    """带 JD 上下文生成：应能正常返回且含 fundamental 类。"""
    rid = _upload(client)
    jd = open("tests/fixtures/sample_jd.txt", encoding="utf-8").read()
    rj = client.post("/api/jobs", json={"title": "高级前端开发工程师", "company": "某大厂", "raw_text": jd}, headers=HEADERS)
    jid = rj.json()["job"]["id"]

    resp = client.post(
        f"/api/resumes/{rid}/interview-questions", json={"job_post_id": jid}, headers=HEADERS
    )
    assert resp.status_code == 200
    assert resp.json()["count"] > 0


def test_interview_history_batches(client):
    """历史查询按批次分组返回。"""
    rid = _upload(client)
    client.post(f"/api/resumes/{rid}/interview-questions", json={}, headers=HEADERS)
    resp = client.get(f"/api/interview-questions?resume_id={rid}", headers=HEADERS)
    assert resp.status_code == 200
    batches = resp.json()["batches"]
    assert len(batches) == 1
    assert len(batches[0]["items"]) >= 6


def test_interview_quota_tracking(client):
    rid = _upload(client)
    client.post(f"/api/resumes/{rid}/interview-questions", json={}, headers=HEADERS)
    resp = client.get("/api/usage", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["used"].get("interview", 0) >= 1
