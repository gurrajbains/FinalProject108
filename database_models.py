
from datetime import datetime, timezone

from extensions import database

# Categories users can post under (must match the feed page's dropdown).
CATEGORIES = ["Class Project", "Personal Project", "Homework", "General"]
MAX_POST_LENGTH = 1000
MAX_COMMENT_LENGTH = 500


# Store the current UTC time without a timezone so SQLite can save it.
def utcNow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Format a stored time as an ISO string the browser can parse.
def isoTime(moment):
    return moment.isoformat() + "Z"


# Store user accounts.
class User(database.Model):
    id = database.Column(
        database.Integer, primary_key=True
    )
    username = database.Column(
        database.String(30), unique=True, nullable=False
    )
    email = database.Column(
        database.String(120), unique=True, nullable=False
    )
    password = database.Column(
        database.String(255), nullable=False
    )  # BCrypt password hash
    createdAt = database.Column(
        database.DateTime, default=utcNow, nullable=False
    )

    def __repr__(self):
        return f"<User {self.username}>"

    # Convert a user record to JSON-safe data without the password.
    def toDict(self, private=False):
        data = {
            "id": self.id,
            "username": self.username
        }
        if private:
            data["email"] = self.email
        return data


# Store each community post, its author, and its category.
class Post(database.Model):
    id = database.Column(
        database.Integer, primary_key=True
    )
    userID = database.Column(
        database.Integer,
        database.ForeignKey('user.id'),
        nullable=False,
        index=True
    )
    category = database.Column(
        database.String(30), nullable=False, index=True
    )
    content = database.Column(
        database.String(MAX_POST_LENGTH), nullable=False
    )
    createdAt = database.Column(
        database.DateTime, default=utcNow, nullable=False
    )

    # Connect each post to the user who wrote it.
    author = database.relationship(
        "User",
        backref=database.backref("posts", lazy=True)
    )

    def __repr__(self):
        return f"<Post {self.id} by UserID: {self.userID}>"


# Store comments written on posts. Deleting a post deletes its comments.
class Comment(database.Model):
    id = database.Column(
        database.Integer, primary_key=True
    )
    postID = database.Column(
        database.Integer,
        database.ForeignKey('post.id'),
        nullable=False,
        index=True
    )
    userID = database.Column(
        database.Integer,
        database.ForeignKey('user.id'),
        nullable=False
    )
    content = database.Column(
        database.String(MAX_COMMENT_LENGTH), nullable=False
    )
    createdAt = database.Column(
        database.DateTime, default=utcNow, nullable=False
    )

    author = database.relationship(
        "User",
        backref=database.backref("comments", lazy=True)
    )
    post = database.relationship(
        "Post",
        backref=database.backref(
            "comments", lazy=True, cascade="all, delete-orphan"
        )
    )

    def __repr__(self):
        return f"<Comment {self.id} on PostID: {self.postID}>"

    # Return comment data and its author for the feed.
    def toDict(self):
        return {
            "id": self.id,
            "postID": self.postID,
            "author": self.author.toDict(),
            "content": self.content,
            "createdAt": isoTime(self.createdAt)
        }


# Store one like (1) or dislike (-1) per user per post.
class Reaction(database.Model):
    __table_args__ = (
        database.UniqueConstraint("postID", "userID"),
    )

    id = database.Column(
        database.Integer, primary_key=True
    )
    postID = database.Column(
        database.Integer,
        database.ForeignKey('post.id'),
        nullable=False
    )
    userID = database.Column(
        database.Integer,
        database.ForeignKey('user.id'),
        nullable=False
    )
    value = database.Column(
        database.Integer, nullable=False
    )  # 1 = like, -1 = dislike

    post = database.relationship(
        "Post",
        backref=database.backref(
            "reactions", lazy=True, cascade="all, delete-orphan"
        )
    )

    def __repr__(self):
        return f"<Reaction PostID: {self.postID}, UserID: {self.userID}, Value: {self.value}>"
