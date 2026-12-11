"""Run with:  python3 -m unittest -v     (uses a temporary database, not your real one)"""
import os
import tempfile
import unittest

_fd, _path = tempfile.mkstemp(suffix=".sqlite")
os.close(_fd)
os.environ["DATABASE_URL"] = "sqlite:///" + _path
os.environ["FLASK_SECRET_KEY"] = "test-flask-key"
os.environ["JWT_SECRET_KEY"] = "test-jwt-key-that-is-long-enough-for-hs256"

import app as backend  # noqa: E402  (must come after the environment variables are set)
import database_functions  # noqa: E402
import extensions  # noqa: E402


class Browser:
    """A test client that behaves like a browser: it keeps cookies and sends the
    X-CSRF-TOKEN header (read from the csrf_access_token cookie) on write requests."""

    def __init__(self):
        self.client = backend.app.test_client()

    def _headers(self):
        cookie = self.client.get_cookie("csrf_access_token")
        return {"X-CSRF-TOKEN": cookie.value if cookie else ""}

    def get(self, url):
        return self.client.get(url)

    def post(self, url, json=None, csrf=True, **kwargs):
        return self.client.post(url, json=json, headers=self._headers() if csrf else {}, **kwargs)

    def patch(self, url, json=None):
        return self.client.patch(url, json=json, headers=self._headers())

    def delete(self, url):
        return self.client.delete(url, headers=self._headers())


def register(browser, username="alice", email=None, password="password123"):
    return browser.post("/api/register", json={
        "username": username, "email": email or f"{username}@example.com", "password": password})


class ApiTests(unittest.TestCase):
    def setUp(self):
        with backend.app.app_context():
            extensions.database.drop_all()
            extensions.database.create_all()
        self.user = Browser()

    # --- accounts ---
    def test_register_logs_in_and_me_works(self):
        response = register(self.user)
        self.assertEqual(response.status_code, 201)
        body = response.get_json()
        self.assertEqual(body["user"]["username"], "alice")
        self.assertNotIn("password", body["user"])
        me = self.user.get("/api/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json()["email"], "alice@example.com")

    def test_register_validation_and_duplicates(self):
        self.assertEqual(register(self.user, password="short").status_code, 400)
        self.assertEqual(register(self.user, password="a" * 73).status_code, 400)   # bcrypt's 72-byte limit
        self.assertEqual(register(self.user, username="a!").status_code, 400)
        self.assertEqual(register(self.user, email="not-an-email").status_code, 400)
        self.assertEqual(register(self.user).status_code, 201)
        self.assertEqual(register(Browser(), username="ALICE", email="x@example.com").status_code, 409)
        self.assertEqual(register(Browser(), username="bob", email="alice@example.com").status_code, 409)

    def test_login_logout(self):
        register(self.user)
        self.assertEqual(self.user.post("/api/logout").status_code, 200)
        self.assertEqual(self.user.get("/api/me").status_code, 401)
        bad = self.user.post("/api/login", json={"username": "alice", "password": "wrongpass1"})
        self.assertEqual(bad.status_code, 401)
        good = self.user.post("/api/login", json={"username": "Alice", "password": "password123"})
        self.assertEqual(good.status_code, 200)
        self.assertEqual(self.user.get("/api/me").status_code, 200)

    def test_requires_login_and_csrf(self):
        self.assertEqual(Browser().get("/api/posts").status_code, 401)
        self.assertEqual(Browser().post("/api/posts", json={"content": "hi"}).status_code, 401)
        register(self.user)
        # logged in, but the CSRF header is missing -> rejected
        self.assertEqual(self.user.post("/api/posts", json={"content": "hi"}, csrf=False).status_code, 401)
        self.assertEqual(self.user.post("/api/posts", json={"content": "hi"}).status_code, 201)

    # --- posts ---
    def test_create_list_filter_paginate(self):
        register(self.user)
        for i in range(3):
            self.user.post("/api/posts", json={"content": f"post {i}", "category": "Homework"})
        self.user.post("/api/posts", json={"content": "other", "category": "General"})
        self.assertEqual(self.user.post("/api/posts", json={"content": "  "}).status_code, 400)
        self.assertEqual(self.user.post("/api/posts", json={"content": "x", "category": "Nope"}).status_code, 400)
        self.assertEqual(self.user.post("/api/posts", json={"content": "x" * 1001}).status_code, 400)

        everything = self.user.get("/api/posts").get_json()
        self.assertEqual(len(everything["posts"]), 4)
        self.assertEqual(everything["posts"][0]["content"], "other")      # newest first
        self.assertTrue(everything["posts"][0]["is_mine"])
        homework = self.user.get("/api/posts?category=Homework").get_json()["posts"]
        self.assertEqual(len(homework), 3)

        page1 = self.user.get("/api/posts?limit=2").get_json()
        self.assertEqual(len(page1["posts"]), 2)
        page2 = self.user.get(f"/api/posts?limit=2&before={page1['next_before']}").get_json()
        self.assertEqual(len(page2["posts"]), 2)
        page3 = self.user.get(f"/api/posts?limit=2&before={page2['next_before']}").get_json()
        self.assertEqual(page3["posts"], [])
        self.assertIsNone(page3["next_before"])

    def test_edit_and_delete_permissions(self):
        register(self.user, "alice")
        post_id = self.user.post("/api/posts", json={"content": "mine"}).get_json()["id"]
        other = Browser()
        register(other, "bob")
        self.assertEqual(other.patch(f"/api/posts/{post_id}", json={"content": "hacked"}).status_code, 403)
        self.assertEqual(other.delete(f"/api/posts/{post_id}").status_code, 403)
        edited = self.user.patch(f"/api/posts/{post_id}", json={"content": "edited"})
        self.assertEqual(edited.get_json()["content"], "edited")
        self.assertEqual(self.user.delete(f"/api/posts/{post_id}").status_code, 200)
        self.assertEqual(self.user.delete(f"/api/posts/{post_id}").status_code, 404)

    # --- reactions ---
    def test_reactions(self):
        register(self.user, "alice")
        post_id = self.user.post("/api/posts", json={"content": "hello"}).get_json()["id"]
        other = Browser()
        register(other, "bob")

        liked = self.user.post(f"/api/posts/{post_id}/reaction", json={"value": 1}).get_json()
        self.assertEqual((liked["likes"], liked["dislikes"], liked["my_reaction"]), (1, 0, 1))
        both = other.post(f"/api/posts/{post_id}/reaction", json={"value": -1}).get_json()
        self.assertEqual((both["likes"], both["dislikes"], both["my_reaction"]), (1, 1, -1))
        switched = self.user.post(f"/api/posts/{post_id}/reaction", json={"value": -1}).get_json()
        self.assertEqual((switched["likes"], switched["dislikes"]), (0, 2))     # one reaction per user
        removed = self.user.post(f"/api/posts/{post_id}/reaction", json={"value": 0}).get_json()
        self.assertEqual((removed["dislikes"], removed["my_reaction"]), (1, 0))
        self.assertEqual(self.user.post(f"/api/posts/{post_id}/reaction", json={"value": 5}).status_code, 400)
        self.assertEqual(self.user.post(f"/api/posts/{post_id}/reaction", json={"value": True}).status_code, 400)
        self.assertEqual(self.user.post("/api/posts/999/reaction", json={"value": 1}).status_code, 404)

    # --- comments ---
    def test_comments_and_cascade(self):
        register(self.user, "alice")
        post_id = self.user.post("/api/posts", json={"content": "hello"}).get_json()["id"]
        created = self.user.post(f"/api/posts/{post_id}/comments", json={"content": "nice"})
        self.assertEqual(created.status_code, 201)
        comment_id = created.get_json()["id"]
        self.assertEqual(self.user.post(f"/api/posts/{post_id}/comments", json={"content": ""}).status_code, 400)
        self.assertEqual(len(self.user.get(f"/api/posts/{post_id}/comments").get_json()), 1)
        self.assertEqual(self.user.get("/api/posts").get_json()["posts"][0]["comment_count"], 1)

        other = Browser()
        register(other, "bob")
        self.assertEqual(other.delete(f"/api/comments/{comment_id}").status_code, 403)
        self.assertEqual(self.user.delete(f"/api/comments/{comment_id}").status_code, 200)

        self.user.post(f"/api/posts/{post_id}/comments", json={"content": "again"})
        self.user.delete(f"/api/posts/{post_id}")          # deleting the post removes its comments
        self.assertEqual(self.user.get(f"/api/posts/{post_id}/comments").status_code, 404)

    def test_categories(self):
        register(self.user)
        self.user.post("/api/posts", json={"content": "a", "category": "Homework"})
        counts = {c["name"]: c["post_count"] for c in self.user.get("/api/categories").get_json()}
        self.assertEqual(counts["Homework"], 1)
        self.assertEqual(counts["General"], 0)

    # --- pages ---
    def test_feed_page_requires_login(self):
        response = Browser().get("/feed")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.headers["Location"].endswith("/"))

        register(self.user)
        self.assertEqual(self.user.get("/feed").status_code, 200)
        skipped = self.user.get("/")                      # signed-in users skip the login page
        self.assertEqual(skipped.status_code, 302)
        self.assertIn("/feed", skipped.headers["Location"])

        self.user.post("/api/logout")
        self.assertEqual(self.user.get("/feed").status_code, 302)
        self.assertEqual(self.user.get("/").status_code, 200)

    # --- sample data ---
    # --- profile and settings ---
    def test_profile_update(self):
        register(self.user)
        me = self.user.get("/api/me").get_json()
        self.assertEqual((me["name"], me["displayName"], me["bio"]), ("alice", "", ""))

        ok = self.user.patch("/api/me/profile", json={"displayName": "  Alice J  ", "bio": "Hello"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["name"], "Alice J")
        self.assertEqual(self.user.get("/api/me").get_json()["bio"], "Hello")

        self.assertEqual(self.user.patch("/api/me/profile", json={"displayName": "x" * 51}).status_code, 400)
        self.assertEqual(self.user.patch("/api/me/profile", json={"bio": "x" * 301}).status_code, 400)
        self.assertEqual(self.user.patch("/api/me/profile", json={"bio": 5}).status_code, 400)
        self.assertEqual(self.user.patch("/api/me/profile", json={}).status_code, 400)

        cleared = self.user.patch("/api/me/profile", json={"displayName": ""}).get_json()
        self.assertEqual(cleared["name"], "alice")  # falls back to the username
        self.assertEqual(Browser().patch("/api/me/profile", json={"bio": "x"}).status_code, 401)

    def test_profile_view_stats_and_privacy(self):
        register(self.user)
        self.user.patch("/api/me/profile", json={"displayName": "Alice J", "bio": "Hello there"})
        post = self.user.post("/api/posts", json={"category": "General", "content": "hi"}).get_json()
        bob = Browser()
        register(bob, "bob")
        bob.post(f"/api/posts/{post['id']}/reaction", json={"value": 1})
        bob.post(f"/api/posts/{post['id']}/comments", json={"content": "nice"})

        own = self.user.get("/api/users/alice").get_json()
        self.assertTrue(own["isMe"])
        self.assertEqual(own["email"], "alice@example.com")
        self.assertEqual((own["post_count"], own["likes_received"]), (1, 1))

        seen = bob.get("/api/users/ALICE").get_json()  # lookup ignores case
        self.assertFalse(seen["isMe"])
        self.assertEqual((seen["name"], seen["bio"]), ("Alice J", "Hello there"))
        self.assertEqual(bob.get("/api/users/bob").get_json()["comment_count"], 1)
        self.assertNotIn("email", seen)  # emails are private
        self.assertEqual(bob.get("/api/users/nobody").status_code, 404)
        self.assertEqual(Browser().get("/api/users/alice").status_code, 401)

        author = bob.get("/api/posts").get_json()["posts"][0]["author"]
        self.assertNotIn("email", author)

    def test_posts_author_filter(self):
        register(self.user)
        bob = Browser()
        register(bob, "bob")
        self.user.post("/api/posts", json={"category": "General", "content": "from alice"})
        bob.post("/api/posts", json={"category": "General", "content": "from bob"})
        found = self.user.get("/api/posts?author=BOB").get_json()["posts"]
        self.assertEqual([p["content"] for p in found], ["from bob"])
        self.assertEqual(self.user.get("/api/posts?author=nobody").get_json()["posts"], [])

    def test_profile_pages(self):
        self.assertEqual(self.user.get("/profile").status_code, 302)
        register(self.user)
        register(Browser(), "bob")
        self.assertEqual(self.user.get("/profile").status_code, 200)
        page = self.user.get("/profile/bob")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b'PROFILE_USERNAME = "bob"', page.data)
        self.assertEqual(self.user.get("/profile/nobody").status_code, 404)

    def test_change_password(self):
        register(self.user)
        bad = self.user.post("/api/me/password", json={"currentPassword": "wrong", "newPassword": "newpassword1"})
        self.assertEqual(bad.status_code, 403)
        short = self.user.post("/api/me/password", json={"currentPassword": "password123", "newPassword": "short"})
        self.assertEqual(short.status_code, 400)
        same = self.user.post("/api/me/password", json={"currentPassword": "password123", "newPassword": "password123"})
        self.assertEqual(same.status_code, 400)
        ok = self.user.post("/api/me/password", json={"currentPassword": "password123", "newPassword": "newpassword1"})
        self.assertEqual(ok.status_code, 200)

        other = Browser()
        self.assertEqual(other.post("/api/login", json={"username": "alice", "password": "password123"}).status_code, 401)
        self.assertEqual(other.post("/api/login", json={"username": "alice", "password": "newpassword1"}).status_code, 200)

    def test_change_username_and_email(self):
        register(self.user)
        register(Browser(), "bob")

        self.assertEqual(self.user.patch("/api/me/account", json={"username": "alice2"}).status_code, 403)
        taken = self.user.patch("/api/me/account", json={"username": "BOB", "currentPassword": "password123"})
        self.assertEqual(taken.status_code, 409)
        email_taken = self.user.patch("/api/me/account", json={"email": "bob@example.com", "currentPassword": "password123"})
        self.assertEqual(email_taken.status_code, 409)
        invalid = self.user.patch("/api/me/account", json={"username": "no spaces", "currentPassword": "password123"})
        self.assertEqual(invalid.status_code, 400)

        ok = self.user.patch("/api/me/account", json={
            "username": "alice2", "email": "New@Example.com", "currentPassword": "password123"})
        self.assertEqual(ok.status_code, 200)
        me = self.user.get("/api/me").get_json()  # the session keeps working under the new username
        self.assertEqual((me["username"], me["email"]), ("alice2", "new@example.com"))

    def test_export_and_delete_account(self):
        register(self.user)
        bob = Browser()
        register(bob, "bob")
        alice_post = self.user.post("/api/posts", json={"category": "General", "content": "alice post"}).get_json()
        bob_post = bob.post("/api/posts", json={"category": "General", "content": "bob post"}).get_json()
        self.user.post(f"/api/posts/{bob_post['id']}/comments", json={"content": "hi bob"})
        self.user.post(f"/api/posts/{bob_post['id']}/reaction", json={"value": 1})
        bob.post(f"/api/posts/{alice_post['id']}/comments", json={"content": "hi alice"})
        day = self.user.get("/api/quests").get_json()["day"]
        self.assertEqual(self.user.post("/api/quests/post/claim", json={"day": day}).status_code, 200)

        data = self.user.get("/api/me/export").get_json()
        self.assertEqual(data["account"]["username"], "alice")
        self.assertEqual((len(data["posts"]), len(data["comments"])), (1, 1))
        self.assertNotIn("password", data["account"])

        def delete(password):
            return self.user.client.delete("/api/me", json={"password": password}, headers=self.user._headers())

        self.assertEqual(delete("nope").status_code, 403)
        self.assertEqual(delete("password123").status_code, 200)
        self.assertEqual(self.user.get("/api/me").status_code, 401)
        self.assertEqual(Browser().post("/api/login", json={"username": "alice", "password": "password123"}).status_code, 401)

        # Bob's data is intact; nothing of Alice's remains.
        posts = bob.get("/api/posts").get_json()["posts"]
        self.assertEqual([p["content"] for p in posts], ["bob post"])
        self.assertEqual((posts[0]["comment_count"], posts[0]["likes"]), (0, 0))
        with backend.app.app_context():
            from quests import QuestClaim
            self.assertEqual(QuestClaim.query.count(), 0)

    def test_settings_page_and_csrf(self):
        self.assertEqual(self.user.get("/settings").status_code, 302)
        register(self.user)
        page = self.user.get("/settings")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Delete account", page.data)
        self.assertIn(b'href="/settings"', self.user.get("/feed").data)
        no_csrf = self.user.post("/api/me/password", json={"currentPassword": "password123", "newPassword": "newpassword1"}, csrf=False)
        self.assertEqual(no_csrf.status_code, 401)

    def test_upgrade_adds_missing_columns(self):
        from sqlalchemy import create_engine, inspect, text
        engine = create_engine("sqlite://")
        with engine.begin() as connection:
            connection.execute(text('CREATE TABLE "user" (id INTEGER PRIMARY KEY, username VARCHAR(30))'))
        database_functions.upgradeDatabase(engine)
        columns = {c["name"] for c in inspect(engine).get_columns("user")}
        self.assertTrue({"displayName", "bio"} <= columns)
        database_functions.upgradeDatabase(engine)  # safe to run twice

    def test_example_data(self):
        with backend.app.app_context():
            self.assertFalse(database_functions.exampleDataExists())
            database_functions.initExampleData()
            self.assertTrue(database_functions.exampleDataExists())
        login = self.user.post("/api/login", json={"username": "alice", "password": "password123"})
        self.assertEqual(login.status_code, 200)
        posts = self.user.get("/api/posts").get_json()["posts"]
        self.assertEqual(len(posts), 3)
        self.assertEqual(sum(p["comment_count"] for p in posts), 1)


if __name__ == "__main__":
    unittest.main()