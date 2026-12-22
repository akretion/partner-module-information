from datetime import datetime, timezone
from types import SimpleNamespace

from odoo.addons.base.tests.common import BaseCommon

from .common import FakeGithubUser, FakePullRequest


class TestPullRequest(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pr_obj = cls.env["pull.request"]
        cls.gh_user_obj = cls.env["github.user"]
        cls.repo = SimpleNamespace(organization="oca")

    def _fake_pr(self, **kwargs):
        kwargs.setdefault(
            "updated_at", datetime(2026, 12, 22, 10, 0, tzinfo=timezone.utc)
        )
        kwargs.setdefault("title", "[18.0][MIG] fake_module: Migration to 18.0")
        return FakePullRequest(**kwargs)

    def test_prepare_update_pr__creates_author_github_user(self):
        """Syncing a PR creates the github.user record of its author.

        Comment-only authors would not get a record from
        _get_reviewer_info, so the author record is created explicitly
        during the sync.
        """
        pr = self._fake_pr(user=FakeGithubUser("fake-author", 2001))
        self.pr_obj._prepare_update_pr(self.repo, pr)
        self.assertEqual(
            self.gh_user_obj.search_count([("login", "=", "fake-author")]), 1
        )
        # syncing again does not duplicate the record
        self.pr_obj._prepare_update_pr(self.repo, pr)
        self.assertEqual(
            self.gh_user_obj.search_count([("login", "=", "fake-author")]), 1
        )

    def test_prepare_update_pr__deleted_author_creates_no_record(self):
        """A deleted GitHub author (pr.user is None) creates no record."""
        pr = self._fake_pr(user=None)
        count_before = self.gh_user_obj.search_count([])
        self.pr_obj._prepare_update_pr(self.repo, pr)
        self.assertEqual(self.gh_user_obj.search_count([]), count_before)
