from odoo.addons.base.tests.common import BaseCommon


class FakeGithubUser:
    """Mimics a PyGithub NamedUser.

    PyGithub implements value-based __eq__/__hash__ (keyed on the user URL),
    so distinct instances of the same user are interchangeable: each review
    carries its own NamedUser instance.
    """

    def __init__(self, login, ext_id):
        self.id = ext_id
        self.login = login
        self.name = login
        self.company = None

    def __eq__(self, other):
        if not isinstance(other, FakeGithubUser):
            return NotImplemented
        return (self.id, self.login) == (other.id, other.login)

    def __hash__(self):
        return hash((self.id, self.login))


class FakeReview:
    def __init__(self, user, state):
        self.user = user
        self.state = state


class FakePullRequest:
    def __init__(self, reviews, requested_reviewers=()):
        self.requested_reviewers = list(requested_reviewers)
        self._reviews = list(reviews)

    def get_reviews(self):
        return list(self._reviews)


class TestReviewerInfo(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pr_obj = cls.env["pull.request"]
        cls.gh_user_obj = cls.env["github.user"]

    def _review(self, login, state, ext_id=1001):
        """Build a review with a fresh user instance, like PyGithub does."""
        return FakeReview(FakeGithubUser(login, ext_id), state)

    def _github_user_id(self, login):
        return self.gh_user_obj.search([("login", "=", login)]).id

    def test_get_reviewer_info__commented_review_does_not_mask_approval(self):
        """A COMMENTED (or PENDING) review must not hide a previous APPROVED.

        Scenario of OCA/server-backend#502: CHANGES_REQUESTED, then APPROVED,
        then COMMENTED by the same reviewer.
        """
        pr = FakePullRequest(
            reviews=[
                self._review("fake-reviewer", "CHANGES_REQUESTED"),
                self._review("fake-reviewer", "APPROVED"),
                self._review("fake-reviewer", "COMMENTED"),
                self._review("fake-reviewer", "PENDING"),
            ]
        )
        approved_by, refused_by, waiting_for = self.pr_obj._get_reviewer_info(pr)
        self.assertEqual(approved_by, [self._github_user_id("fake-reviewer")])
        self.assertEqual(refused_by, [])
        self.assertEqual(waiting_for, [])

    def test_get_reviewer_info__commented_review_does_not_mask_refusal(self):
        pr = FakePullRequest(
            reviews=[
                self._review("fake-reviewer", "CHANGES_REQUESTED"),
                self._review("fake-reviewer", "COMMENTED"),
            ]
        )
        approved_by, refused_by, waiting_for = self.pr_obj._get_reviewer_info(pr)
        self.assertEqual(approved_by, [])
        self.assertEqual(refused_by, [self._github_user_id("fake-reviewer")])
        self.assertEqual(waiting_for, [])

    def test_get_reviewer_info__dismissed_review_voids_approval(self):
        pr = FakePullRequest(
            reviews=[
                self._review("fake-reviewer", "APPROVED"),
                self._review("fake-reviewer", "DISMISSED"),
            ]
        )
        approved_by, refused_by, waiting_for = self.pr_obj._get_reviewer_info(pr)
        self.assertEqual(approved_by, [])
        self.assertEqual(refused_by, [])
        self.assertEqual(waiting_for, [])

    def test_get_reviewer_info__requested_reviewer_takes_precedence(self):
        """A pending review request ignores the reviewer's previous review."""
        pr = FakePullRequest(
            reviews=[self._review("fake-reviewer", "APPROVED")],
            requested_reviewers=[FakeGithubUser("fake-reviewer", 1001)],
        )
        approved_by, refused_by, waiting_for = self.pr_obj._get_reviewer_info(pr)
        self.assertEqual(approved_by, [])
        self.assertEqual(refused_by, [])
        self.assertEqual(waiting_for, [self._github_user_id("fake-reviewer")])

    def test_get_reviewer_info__reviewers_are_independent(self):
        """Each reviewer's latest decisive review is tracked separately.

        A commenter who never submitted a decisive review appears in no list.
        """
        pr = FakePullRequest(
            reviews=[
                self._review("fake-reviewer", "APPROVED", ext_id=1001),
                self._review("fake-reviewer", "COMMENTED", ext_id=1001),
                self._review("fake-refuser", "CHANGES_REQUESTED", ext_id=1002),
                self._review("fake-refuser", "COMMENTED", ext_id=1002),
                self._review("fake-commenter", "COMMENTED", ext_id=1003),
            ]
        )
        approved_by, refused_by, waiting_for = self.pr_obj._get_reviewer_info(pr)
        self.assertEqual(approved_by, [self._github_user_id("fake-reviewer")])
        self.assertEqual(refused_by, [self._github_user_id("fake-refuser")])
        self.assertEqual(waiting_for, [])
