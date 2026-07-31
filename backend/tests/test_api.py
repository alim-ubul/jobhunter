"""端到端 API 集成测试：mock 模式下全链路（上传→解析→JD→匹配→优化→追踪）。"""
HEADERS = {"X-User-Id": "test-user-001"}


def _upload_resume(client) -> dict:
    with open("tests/fixtures/sample_resume.txt", "rb") as f:
        resp = client.post("/api/resumes", files={"file": ("resume.txt", f, "text/plain")}, headers=HEADERS)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _create_job(client) -> dict:
    jd_text = open("tests/fixtures/sample_jd.txt", encoding="utf-8").read()
    resp = client.post("/api/jobs", json={"title": "高级前端开发工程师", "company": "某大厂", "raw_text": jd_text}, headers=HEADERS)
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_upload_and_parse(client):
    data = _upload_resume(client)
    parsed = data["resume"]["parsed"]
    assert parsed["name"] == "张三"
    assert parsed["phone"] == "13812345678"
    assert "React" in parsed["skills"]
    assert "FastAPI" in parsed["skills"]
    assert data["resume"]["prompt_version"].startswith("resume_parse")


def test_parse_result_editable(client):
    """用户修正解析结果：PUT 整体覆盖，服务端再过契约校验。"""
    data = _upload_resume(client)
    rid = data["resume_id"]
    parsed = data["resume"]["parsed"]
    parsed["city"] = "成都高新区"  # 用户修正
    resp = client.put(f"/api/resumes/{rid}", json={"parsed": parsed}, headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["resume"]["parsed"]["city"] == "成都高新区"


def test_match_flow(client):
    r = _upload_resume(client)
    j = _create_job(client)
    resp = client.post("/api/match", json={"resume_id": r["resume_id"], "job_post_id": j["job"]["id"]}, headers=HEADERS)
    assert resp.status_code == 200, resp.text
    report = resp.json()["report"]
    assert 0 <= report["score"] <= 100
    assert "参考性匹配评估" in report["disclaimer"]
    assert isinstance(report["hard_matches"], list)
    # 命中技能应出现在 strengths
    assert any("React" in s for s in report["strengths"])


def test_optimize_flow_with_guardrails(client):
    """三道护栏：动词升级条目 + need_user_input 占位符条目。"""
    r = _upload_resume(client)
    j = _create_job(client)
    resp = client.post(
        f"/api/resumes/{r['resume_id']}/optimize",
        json={"job_post_id": j["job"]["id"]},
        headers=HEADERS,
    )
    assert resp.status_code == 200, resp.text
    items = resp.json()["items"]
    assert len(items) > 0

    upgraded = [i for i in items if "主导" in i["optimized_text"] and "参与" in i["original_text"]]
    assert upgraded, "应存在动词升级条目（护栏 3）"
    assert all(i["reason"] for i in items), "每条建议必须有具体理由（护栏 6）"
    assert any(i["need_user_input"] for i in items), "应存在量化占位符条目（护栏 2）"

    # 采纳/拒绝反馈
    target = items[0]
    resp2 = client.patch(f"/api/optimizations/{target['id']}", json={"accepted": True}, headers=HEADERS)
    assert resp2.status_code == 200
    assert resp2.json()["item"]["accepted"] is True


def test_application_tracker_state_machine(client):
    resp = client.post(
        "/api/applications",
        json={"company": "某大厂", "position": "高级前端开发工程师", "notes": "官网投递"},
        headers=HEADERS,
    )
    assert resp.status_code == 201
    app_id = resp.json()["application"]["id"]

    # 合法流转：applied → written_test
    resp = client.patch(f"/api/applications/{app_id}", json={"status": "written_test"}, headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["application"]["status"] == "written_test"

    # 非法流转：written_test → offer（跳步）应 422
    resp = client.patch(f"/api/applications/{app_id}", json={"status": "offer"}, headers=HEADERS)
    assert resp.status_code == 422

    # 漏斗统计
    resp = client.get("/api/applications", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["funnel"]["written_test"] == 1


def test_usage_tracking(client):
    _upload_resume(client)
    resp = client.get("/api/usage", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["used"]["parse"] >= 1
