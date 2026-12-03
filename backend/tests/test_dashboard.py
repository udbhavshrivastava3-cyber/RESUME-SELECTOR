"""Dashboard stats tests (shape mirrors frontend platformAnalytics)."""


def test_dashboard_stats_shape(client, auth_headers):
    resp = client.get("/api/dashboard/stats", headers=auth_headers)
    assert resp.status_code == 200
    d = resp.json()["data"]

    for key in (
        "totalCandidates", "resumesScreened", "totalJobs", "shortlistedCount",
        "interviewsRecommendedCount", "averageMatchScore", "screeningTrends",
        "matchScoreDistribution", "topSkillsDistribution", "commonSkillGaps",
        "statusBreakdown", "recentActivity",
    ):
        assert key in d, f"missing dashboard key {key}"

    assert isinstance(d["totalCandidates"], int)
    assert isinstance(d["totalJobs"], int)
    assert 0 <= d["averageMatchScore"] <= 100

    # 5 score buckets with the exact frontend ranges
    ranges = [b["range"] for b in d["matchScoreDistribution"]]
    assert ranges == ["< 50%", "50-69%", "70-79%", "80-89%", "90-100%"]

    for row in d["statusBreakdown"]:
        assert {"name", "value", "color"} == set(row.keys())

    for trend in d["screeningTrends"]:
        assert {"date", "screened", "shortlisted", "avgScore"} == set(trend.keys())


def test_dashboard_requires_auth(client):
    assert client.get("/api/dashboard/stats").status_code == 401
