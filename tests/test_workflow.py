"""The deploy workflow opens an issue when a deploy fails or is cancelled (topic-mail's notify.yml). Deploys queue
rather than cancel each other, so a cancelled run is a real problem."""
from pathlib import Path

import yaml

WF = yaml.safe_load((Path(__file__).resolve().parents[1] / ".github" / "workflows" / "deploy.yml").read_text())
NOTIFY = WF["jobs"]["notify"]


PIN = "abigailhaddad/topic-mail/.github/workflows/notify.yml@15335284bae4b61bf3212f8d4fb349de39259eed"


def test_notify_is_topic_mails_reusable_workflow_after_the_deploy():
    assert NOTIFY["uses"] == PIN
    assert NOTIFY["needs"] == "deploy" and NOTIFY["if"].strip() == "always()"   # runs after a failed or cancelled deploy
    assert NOTIFY["permissions"] == {"issues": "write"}
    assert WF["permissions"] == {"contents": "read"}          # the deploy job's permissions are unchanged
    assert NOTIFY["with"]["result"] == "${{ needs.deploy.result }}"
    assert NOTIFY["with"]["title"] == "Hub deploy failed"


def test_a_newer_deploy_waits_instead_of_cancelling_one_notify_would_report():
    assert WF["concurrency"] == {"group": "pages-deploy", "cancel-in-progress": False}


def test_only_the_worker_starts_the_daily_deploy():
    # GitHub's schedule ran hours late and only added a second, late run; the newsletter-cron Worker is the only clock.
    assert set(WF[True]) == {"workflow_dispatch", "repository_dispatch", "push"}
    assert WF[True]["push"] == {"branches": ["main"]}
