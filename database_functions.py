
import extensions
from database_models import Comment, Post, User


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
