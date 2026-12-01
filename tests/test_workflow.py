"""The deploy workflow opens an issue when a deploy fails (the notify job, copied from ota-watch). A cancelled run
opens none: cancel-in-progress cancels a deploy whenever a newer one starts."""
from pathlib import Path
from types import SimpleNamespace as NS

import yaml

WF = yaml.safe_load((Path(__file__).resolve().parents[1] / ".github" / "workflows" / "deploy.yml").read_text())
NOTIFY = WF["jobs"]["notify"]


def fires(event, result):
    """Evaluate the notify job's if: expression, translated to Python, for one run."""
    expr = NOTIFY["if"].strip().removeprefix("${{").removesuffix("}}")
    expr = expr.replace("&&", " and ").replace("||", " or ").replace("always()", "True")
    return eval(expr, {}, {"needs": NS(deploy=NS(result=result)), "github": NS(event_name=event)})


def test_notify_runs_after_the_deploy_with_only_issue_permission():
    assert NOTIFY["needs"] == "deploy"
    assert NOTIFY["permissions"] == {"issues": "write"}
    assert WF["permissions"] == {"contents": "read"}          # the deploy job's permissions are unchanged
    run = NOTIFY["steps"][0]["run"]
    assert 'title="Hub deploy failed"' in run
    assert "gh issue comment" in run and "gh issue create" in run   # comments on the open issue, else opens one


def test_notify_fires_for_a_failed_deploy_from_every_trigger():
    for event in ["schedule", "workflow_dispatch", "repository_dispatch", "push"]:
        assert fires(event, "failure")


def test_notify_skips_success_and_a_deploy_cancelled_by_a_newer_one():
    assert WF["concurrency"]["cancel-in-progress"] is True
    for result in ["success", "cancelled", "skipped"]:
        assert not fires("schedule", result)


def test_only_the_worker_starts_the_daily_deploy():
    # GitHub's schedule ran hours late and only added a second, late run; the newsletter-cron Worker is the only clock.
    assert set(WF[True]) == {"workflow_dispatch", "repository_dispatch", "push"}
    assert WF[True]["push"] == {"branches": ["main"]}
