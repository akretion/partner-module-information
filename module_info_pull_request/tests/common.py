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
    """Mimics the PyGithub PullRequest attributes used by the PR sync."""

    def __init__(
        self,
        reviews=(),
        requested_reviewers=(),
        user=None,
        updated_at=None,
        title="",
        closed_at=None,
        state="open",
        draft=False,
        merged=False,
    ):
        self.requested_reviewers = list(requested_reviewers)
        self._reviews = list(reviews)
        self.user = user
        self.updated_at = updated_at
        self.title = title
        self.closed_at = closed_at
        self.state = state
        self.draft = draft
        self.merged = merged

    def get_reviews(self):
        return list(self._reviews)
