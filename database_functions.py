
from __future__ import annotations

from sqlalchemy import func, inspect, or_, text

import extensions
from database_models import Comment, Post, Reaction, User, isoTime


# Create a user account and hash the password before storing it.
def createUser(
    username: str,
    email: str,
    password: str
) -> User:

    hashed_password = extensions.bcrypt.generate_password_hash(password).decode('utf-8')

    user = User(
        username=username, # type: ignore
        email=email, # type: ignore
        password=hashed_password # type: ignore
    )

    return user


# Create a post written by a user in one category.
def createPost(
    author: User,
    category: str,
    content: str
) -> Post:

    post = Post(
        author=author, # type: ignore
        category=category, # type: ignore
        content=content # type: ignore
    )

    return post


# Create a comment written by a user on a post.
def createComment(
    author: User,
    post: Post,
    content: str
) -> Comment:

    comment = Comment(
        author=author, # type: ignore
        post=post, # type: ignore
        content=content # type: ignore
    )

    return comment


# Add the profile columns to a database created before profiles existed.
def upgradeDatabase(engine=None):
    engine = engine or extensions.database.engine
    inspector = inspect(engine)

    if not inspector.has_table("user"):
        return

    existing = {column["name"] for column in inspector.get_columns("user")}

    with engine.begin() as connection:
        if "displayName" not in existing:
            connection.execute(text('ALTER TABLE "user" ADD COLUMN displayName VARCHAR(50)'))
        if "bio" not in existing:
            connection.execute(text('ALTER TABLE "user" ADD COLUMN bio VARCHAR(300)'))


# Find an account by username, ignoring upper/lower case.
def findUser(username) -> User | None:
    if not isinstance(username, str) or not username.strip():
        return None
    return User.query.filter(
        func.lower(User.username) == username.strip().lower()
    ).first()


# Post, comment, and "likes received" totals for one user.
def userStats(user: User) -> dict:
    session = extensions.database.session
    return {
        "post_count": session.query(func.count(Post.id)).filter(
            Post.userID == user.id
        ).scalar(),
        "comment_count": session.query(func.count(Comment.id)).filter(
            Comment.userID == user.id
        ).scalar(),
        "likes_received": session.query(func.count(Reaction.id)).join(
            Post, Reaction.postID == Post.id
        ).filter(
            Post.userID == user.id, Reaction.value == 1
        ).scalar()
    }


# Everything the user has created, as JSON-safe data (for the settings download button).
def exportData(user: User) -> dict:
    posts = Post.query.filter_by(userID=user.id).order_by(Post.createdAt).all()
    comments = Comment.query.filter_by(userID=user.id).order_by(Comment.createdAt).all()

    return {
        "account": {**user.toDict(private=True), "createdAt": isoTime(user.createdAt)},
        "posts": [
            {"id": p.id, "category": p.category, "content": p.content, "createdAt": isoTime(p.createdAt)}
            for p in posts
        ],
        "comments": [
            {"id": c.id, "postID": c.postID, "content": c.content, "createdAt": isoTime(c.createdAt)}
            for c in comments
        ]
    }


# Permanently remove a user and everything tied to them (the caller commits).
def deleteAccount(user: User) -> None:
    from quests import QuestClaim  # imported here to avoid a circular import

    session = extensions.database.session

    # Posts cascade to their comments and reactions.
    for post in Post.query.filter_by(userID=user.id).all():
        session.delete(post)
    session.flush()

    QuestClaim.query.filter_by(userID=user.id).delete()
    Comment.query.filter_by(userID=user.id).delete()
    Reaction.query.filter_by(userID=user.id).delete()
    session.delete(user)


# Check whether the database already contains example users.
def exampleDataExists() -> bool:
    return User.query.first() is not None


# Populate a new database with sample users, posts, and comments.
def initExampleData():

    # Create example user accounts.
    users: dict[str, User] = {
        "exampleuser": createUser(
            username="exampleuser",
            email="exampleuser@example.com",
            password="password123"
        ),
        "alice": createUser(
            username="alice",
            email="alice@example.com",
            password="password123"
        ),
        "bob": createUser(
            username="bob",
            email="bob@example.com",
            password="password123"
        )
    }

    # Save users first so their IDs are available for posts.
    extensions.database.session.add_all(users.values())
    extensions.database.session.commit()

    # Create example posts.
    posts: list[Post] = [
        createPost(
            author=users["exampleuser"],
            category="Class Project",
            content="Started working on our final project."
        ),
        createPost(
            author=users["alice"],
            category="Homework",
            content="Finished the SQL homework. The joins were tricky!"
        ),
        createPost(
            author=users["bob"],
            category="Personal Project",
            content="Built a small calculator app in React."
        )
    ]
    extensions.database.session.add_all(posts)
    extensions.database.session.commit()

    # Add an example comment to the first post.
    extensions.database.session.add(
        createComment(
            author=users["alice"],
            post=posts[0],
            content="Nice, how is it going so far?"
        )
    )
    extensions.database.session.commit()
