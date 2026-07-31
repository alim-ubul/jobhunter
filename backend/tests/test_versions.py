"""F6 多版本管理测试：快照/切换/diff/优化建议一键应用（含跳过逻辑）。"""
HEADERS = {"X-User-Id": "test-versions"}


def _upload(client) -> int:
    with open("tests/fixtures/sample_resume.txt", "rb") as f:
        resp = client.post("/api/resumes", files={"file": ("r.txt", f, "text/plain")}, headers=HEADERS)
    assert resp.status_code == 201
    return resp.json()["resume_id"]


def test_snapshot_and_list(client):
    rid = _upload(client)
    resp = client.post(f"/api/resumes/{rid}/versions", json={"label": "基线版", "note": "上传后立刻保存"}, headers=HEADERS)
    assert resp.status_code == 201
    v = resp.json()["version"]
    assert v["version_no"] == 1 and v["source"] == "manual"

    resp2 = client.post(f"/api/resumes/{rid}/versions", json={"label": "修正版"}, headers=HEADERS)
    assert resp2.json()["version"]["version_no"] == 2  # 版本号递增

    resp3 = client.get(f"/api/resumes/{rid}/versions", headers=HEADERS)
    versions = resp3.json()["versions"]
    assert len(versions) == 2
    assert versions[0]["version_no"] == 2  # 倒序


def test_apply_version_restores_snapshot(client):
    rid = _upload(client)
    v1 = client.post(f"/api/resumes/{rid}/versions", json={"label": "原始版"}, headers=HEADERS).json()["version"]
    # 修改简历内容
    r = client.get(f"/api/resumes/{rid}", headers=HEADERS).json()["resume"]
    parsed = r["parsed"]
    parsed["city"] = "北京"
    client.put(f"/api/resumes/{rid}", json={"parsed": parsed}, headers=HEADERS)

    # 切换到版本 1（城市应回到 成都）
    resp = client.post(f"/api/resumes/{rid}/versions/{v1['id']}/apply", headers=HEADERS)
    assert resp.status_code == 200
    assert resp.json()["resume"]["parsed"]["city"] == "成都"


def test_version_diff(client):
    rid = _upload(client)  # 解析后 city=成都
    v1 = client.post(f"/api/resumes/{rid}/versions", json={"label": "原始版"}, headers=HEADERS).json()["version"]
    # 修改简历内容：成都 → 上海，技能加 Vue3
    r = client.get(f"/api/resumes/{rid}", headers=HEADERS).json()["resume"]
    parsed = r["parsed"]
    parsed["city"] = "上海"
    parsed["skills"] = parsed["skills"] + ["Vue3"]
    client.put(f"/api/resumes/{rid}", json={"parsed": parsed}, headers=HEADERS)

    # diff = 当前(上海版) vs 版本1(原始成都版)
    resp = client.get(f"/api/resumes/{rid}/versions/{v1['id']}/diff", headers=HEADERS)
    changes = resp.json()["changes"]
    fields = {c["field"]: c for c in changes}
    assert fields["city"]["old"] == "上海" and fields["city"]["new"] == "成都"
    assert any(c["type"] == "remove" and c["value"] == "Vue3" for c in changes)


def test_apply_optimizations_and_skip(client):
    rid = _upload(client)
    jd = open("tests/fixtures/sample_jd.txt", encoding="utf-8").read()
    jid = client.post("/api/jobs", json={"title": "高级前端", "company": "某厂", "raw_text": jd}, headers=HEADERS).json()["job"]["id"]

    items = client.post(f"/api/resumes/{rid}/optimize", json={"job_post_id": jid}, headers=HEADERS).json()["items"]
    assert len(items) > 0

    # 应用全部建议（mock 建议的 item_ref 均可匹配）
    resp = client.post(
        f"/api/resumes/{rid}/apply-optimizations",
        json={"optimization_ids": [i["id"] for i in items], "label": "优化版-大厂"},
        headers=HEADERS,
    )
    assert resp.status_code == 201, resp.text
    data = resp.json()
    assert data["version"]["source"] == "optimize"
    assert data["version"]["version_no"] == 1
    assert len(data["applied"]) >= 1
    # 应用后简历版本列表中应有"优化版"
    versions = client.get(f"/api/resumes/{rid}/versions", headers=HEADERS).json()["versions"]
    assert versions[0]["label"] == "优化版-大厂"


def test_apply_optimizations_skips_unmatched(client):
    rid = _upload(client)
    r = client.get(f"/api/resumes/{rid}", headers=HEADERS).json()["resume"]
    parsed = r["parsed"]
    # 构造一条无法匹配的优化建议（item_ref 指向不存在的经历）
    from app.db import SessionLocal
    from app.models import Optimization

    with SessionLocal() as db:
        opt = Optimization(
            user_id="test-versions", resume_id=rid, job_post_id=0,
            item_type="bullet", item_ref="不存在的经历:0",
            original_text="某条原文", optimized_text="某条改后", reason="测试",
        )
        db.add(opt)
        db.commit()
        oid = opt.id

    resp = client.post(
        f"/api/resumes/{rid}/apply-optimizations",
        json={"optimization_ids": [oid]},
        headers=HEADERS,
    )
    assert resp.status_code == 404  # 全部跳过 → 不创建版本
    assert "没有可应用" in resp.json()["message"]
