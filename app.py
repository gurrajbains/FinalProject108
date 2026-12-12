import os
import re
from datetime import timedelta
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_jwt_extended import (
    create_access_token,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
    verify_jwt_in_request
)
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import joinedload

import encryption
import extensions

# Create the Flask application and connect its template and static folders.
app = Flask(
    __name__,
    static_folder='static',
    static_url_path='/static',
    template_folder='templates'
)

# Store configuration and secret keys in Flask's instance folder
INSTANCE_PATH = Path(app.instance_path)
INSTANCE_PATH.mkdir(parents=True, exist_ok=True)

FLASK_SECRET_FILE = encryption.init_secret_file(
    INSTANCE_PATH / "flask_secret.txt"
)
JWT_SECRET_FILE = encryption.init_secret_file(
    INSTANCE_PATH / "jwt_secret.txt"
)

# Configure the SQLite database.
app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
    "DATABASE_URL", "sqlite:///final_project.sqlite"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

app.secret_key = (
    os.getenv("FLASK_SECRET_KEY") or
    encryption.get_secret(FLASK_SECRET_FILE)
)
app.config["JWT_SECRET_KEY"] = (
    os.getenv("JWT_SECRET_KEY") or
    encryption.get_secret(JWT_SECRET_FILE)
)

# Use authentication cookies with CSRF protection.
app.config["JWT_TOKEN_LOCATION"] = ["cookies"]
app.config["JWT_COOKIE_SECURE"] = os.getenv("COOKIE_SECURE", "0") == "1"
app.config["JWT_COOKIE_CSRF_PROTECT"] = True
app.config["JWT_COOKIE_SAMESITE"] = "Lax"
# Keep users logged in for a working session (the library default is 15 minutes).
app.config["JWT_ACCESS_TOKEN_EXPIRES"] = timedelta(hours=8)

# Initialize shared database, password-hashing, and JWT extensions.
extensions.init_database(app)
extensions.init_bcrypt(app)
extensions.init_jwt(app)

import database_functions
from database_models import (
    CATEGORIES,
    MAX_BIO_LENGTH,
    MAX_COMMENT_LENGTH,
    MAX_DISPLAY_NAME_LENGTH,
    MAX_POST_LENGTH,
    Comment,
    Post,
    Reaction,
    User,
    isoTime, 
    Follow
)

USERNAME_PATTERN = re.compile(r"[A-Za-z0-9_]{3,30}")
EMAIL_PATTERN = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
MAX_PASSWORD_BYTES = 72  # BCrypt cannot hash more than 72 bytes


# Find the user associated with the current authentication token.
def current_user():
    username = get_jwt_identity()
    return User.query.filter_by(username=username).first()


# Require a valid login cookie that belongs to an existing account.
def login_required(func_):
    @wraps(func_)
    @jwt_required()
    def wrapped(*args, **kwargs):
        if current_user() is None:
            return jsonify({"error": "Unknown user"}), 401
        return func_(*args, **kwargs)
    return wrapped


def error_response(message, status):
    return jsonify({"error": message}), status


# Read a stripped text value from a JSON object, or None if it is not text.
def text_field(data, key):
    value = data.get(key)
    return value.strip() if isinstance(value, str) else None


# Check post/comment text and return (content, error_response).
def checked_content(data, limit):
    content = text_field(data, "content")
    if not content:
        return None, error_response("Content is required", 400)
    if len(content) > limit:
        return None, error_response(
            f"Content must be {limit} characters or fewer", 400
        )
    return content, None


# Add like/dislike/comment counts and the viewer's own reaction to posts.
def serialize_posts(posts, user_id):
    session = extensions.database.session
    ids = [post.id for post in posts]
    likes, dislikes, comment_counts, mine = {}, {}, {}, {}

    if ids:
        reaction_rows = session.query(
            Reaction.postID, Reaction.value, func.count()
        ).filter(
            Reaction.postID.in_(ids)
        ).group_by(Reaction.postID, Reaction.value).all()

        for post_id, value, count in reaction_rows:
            (likes if value == 1 else dislikes)[post_id] = count

        comment_rows = session.query(
            Comment.postID, func.count()
        ).filter(
            Comment.postID.in_(ids)
        ).group_by(Comment.postID).all()

        for post_id, count in comment_rows:
            comment_counts[post_id] = count

        for reaction in Reaction.query.filter(
            Reaction.postID.in_(ids),
            Reaction.userID == user_id
        ):
            mine[reaction.postID] = reaction.value

    return [
        {
            "id": post.id,
            "author": post.author.toDict(),
            "category": post.category,
            "content": post.content,
            "createdAt": isoTime(post.createdAt),
            "likes": likes.get(post.id, 0),
            "dislikes": dislikes.get(post.id, 0),
            "comment_count": comment_counts.get(post.id, 0),
            "my_reaction": mine.get(post.id, 0),
            "is_mine": post.userID == user_id
        }
        for post in posts
    ]


# Create a new account and log the user in right away.
@app.route("/register", methods=["POST"])
@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    username = text_field(data, "username")
    email = text_field(data, "email")
    password = data.get("password")

    if not username or not USERNAME_PATTERN.fullmatch(username):
        return error_response(
            "Username must be 3-30 letters, numbers, or underscores", 400
        )

    if not email or len(email) > 120 or not EMAIL_PATTERN.fullmatch(email):
        return error_response("A valid email is required", 400)

    if (
        not isinstance(password, str)
        or len(password) < 8
        or len(password.encode("utf-8")) > MAX_PASSWORD_BYTES
    ):
        return error_response("Password must be 8 to 72 characters", 400)

    email = email.lower()

    if User.query.filter(
        func.lower(User.username) == username.lower()
    ).first():
        return error_response("That username is taken", 409)

    if User.query.filter_by(email=email).first():
        return error_response("That email is already registered", 409)

    user = database_functions.createUser(username, email, password)
    extensions.database.session.add(user)

    try:
        extensions.database.session.commit()
    except IntegrityError:
        extensions.database.session.rollback()
        return error_response("That username or email is already registered", 409)

    response = jsonify({
        "message": "Registration successful",
        "user": user.toDict(private=True)
    })

    set_access_cookies(
        response,
        create_access_token(identity=user.username)
    )
    return response, 201


# Verify login credentials and create a JWT authentication cookie.
@app.route("/login", methods=["POST"])
@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    username = data.get("username", "")
    password = data.get("password", "")

    user = None
    if isinstance(username, str) and isinstance(password, str):
        user = User.query.filter(
            func.lower(User.username) == username.strip().lower()
        ).first()

    # Use one message for unknown user and wrong password.
    if not user or not extensions.bcrypt.check_password_hash(
        user.password, password
    ):
        return error_response("Invalid username or password", 401)

    response = jsonify({
        "message": "Login successful",
        "user": user.toDict(private=True)
    })

    set_access_cookies(
        response,
        create_access_token(identity=user.username)
    )
    return response


# Clear authentication cookies when the user logs out.
@app.route("/logout", methods=["POST"])
@app.route("/api/logout", methods=["POST"])
@jwt_required()
def logout():
    response = jsonify({"message": "Logged out"})
    unset_jwt_cookies(response)
    return response


@app.route("/api/me")
@jwt_required()
def me():
    user = current_user()
    return jsonify(user.toDict(private=True)) if user else (
        jsonify({"error": "Unknown user"}), 404
    )


# List the categories with how many posts each one has.
@app.route("/api/categories")
@login_required
def categories():
    counts = dict(
        extensions.database.session.query(
            Post.category, func.count()
        ).group_by(Post.category).all()
    )
    return jsonify([
        {"name": name, "post_count": counts.get(name, 0)}
        for name in CATEGORIES
    ])


# Retrieve the feed (newest first) or create a new post.
@app.route("/api/posts", methods=["GET", "POST"])
@login_required
def posts():
    user = current_user()

    if request.method == "GET":
        query = Post.query.options(
            joinedload(Post.author)
        ).order_by(Post.id.desc())
        # Determines whether to show everyone's posts or followed users
        feed_type = request.args.get("feed","all")

        # Only displays posts from accounts the current user follows.
        if feed_type == "following":

            followed_users = extensions.database.session.query(
                Follow.followedID
            ).filter(
                Follow.followerID == user.id
            )

            query = query.filter(
                Post.userID.in_(followed_users)
            )

        elif feed_type != "all":
            return error_response("Invalid feed type", 400)
        category = request.args.get("category")
        if category:
            if category not in CATEGORIES:
                return error_response("Unknown category", 400)
            query = query.filter(Post.category == category)

        # Only posts written by this username (used by profile pages).
        author = request.args.get("author", "").strip().lower()
        if author:
            query = query.filter(
                Post.author.has(func.lower(User.username) == author)
            )

        # Pagination: only posts older than this id.
        before = request.args.get("before", type=int)
        if before:
            query = query.filter(Post.id < before)

        limit = min(max(request.args.get("limit", 20, type=int), 1), 50)
        found = query.limit(limit).all()

        return jsonify({
            "posts": serialize_posts(found, user.id),
            "next_before": found[-1].id if len(found) == limit else None
        })

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    content, problem = checked_content(data, MAX_POST_LENGTH)
    if problem:
        return problem

    category = text_field(data, "category") or "General"
    if category not in CATEGORIES:
        return error_response("Unknown category", 400)

    post = database_functions.createPost(user, category, content)
    extensions.database.session.add(post)
    extensions.database.session.commit()

    return jsonify(serialize_posts([post], user.id)[0]), 201


# Let authors edit or delete their own posts.
@app.route("/api/posts/<int:post_id>", methods=["PATCH", "DELETE"])
@login_required
def post_detail(post_id):
    user = current_user()
    post = extensions.database.session.get(Post, post_id)

    if not post:
        return error_response("Post not found", 404)

    if post.userID != user.id:
        return error_response("You can only change your own posts", 403)

    if request.method == "DELETE":
        # Its comments and reactions are removed too (cascade).
        extensions.database.session.delete(post)
        extensions.database.session.commit()
        return jsonify({"message": "Post deleted"})

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    content, problem = checked_content(data, MAX_POST_LENGTH)
    if problem:
        return problem

    post.content = content
    extensions.database.session.commit()

    return jsonify(serialize_posts([post], user.id)[0])


# Save, change, or remove the signed-in user's like or dislike.
@app.route("/api/posts/<int:post_id>/reaction", methods=["POST"])
@login_required
def react(post_id):
    user = current_user()
    post = extensions.database.session.get(Post, post_id)

    if not post:
        return error_response("Post not found", 404)

    data = request.get_json(silent=True) or {}
    value = data.get("value")

    # 1 = like, -1 = dislike, 0 = remove the reaction.
    if isinstance(value, bool) or value not in (1, -1, 0):
        return error_response(
            "value must be 1 (like), -1 (dislike), or 0 (remove)", 400
        )

    reaction = Reaction.query.filter_by(
        postID=post_id,
        userID=user.id
    ).first()

    if value == 0:
        if reaction:
            extensions.database.session.delete(reaction)
    elif reaction:
        reaction.value = value
    else:
        extensions.database.session.add(
            Reaction(postID=post_id, userID=user.id, value=value)
        )

    try:
        extensions.database.session.commit()
    except IntegrityError:
        extensions.database.session.rollback()
        return error_response("Please try again", 409)

    return jsonify(serialize_posts([post], user.id)[0])


# Retrieve the comments on a post or add a new comment.
@app.route("/api/posts/<int:post_id>/comments", methods=["GET", "POST"])
@login_required
def post_comments(post_id):
    user = current_user()
    post = extensions.database.session.get(Post, post_id)

    if not post:
        return error_response("Post not found", 404)

    if request.method == "GET":
        return jsonify([
            c.toDict()
            for c in Comment.query.options(
                joinedload(Comment.author)
            ).filter_by(postID=post_id).order_by(Comment.id).all()
        ])

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    content, problem = checked_content(data, MAX_COMMENT_LENGTH)
    if problem:
        return problem

    comment = database_functions.createComment(user, post, content)
    extensions.database.session.add(comment)
    extensions.database.session.commit()

    return jsonify(comment.toDict()), 201


# Let authors delete their own comments.
@app.route("/api/comments/<int:comment_id>", methods=["DELETE"])
@login_required
def delete_comment(comment_id):
    comment = extensions.database.session.get(Comment, comment_id)

    if not comment:
        return error_response("Comment not found", 404)

    if comment.userID != current_user().id:
        return error_response("You can only delete your own comments", 403)

    extensions.database.session.delete(comment)
    extensions.database.session.commit()

    return jsonify({"message": "Comment deleted"})


# ---------------------------------------------------------------------------
# Profile and account settings
# ---------------------------------------------------------------------------

# True when the password in the request matches the signed-in user's password.
def password_matches(user, password):
    return isinstance(password, str) and extensions.bcrypt.check_password_hash(
        user.password, password
    )


# The public profile data and stats for a user; Addded following count as well with followStats function
def profile_dict(target, viewer):
    is_me = target.id == viewer.id
    data = target.toDict(private=is_me)
    # Put update functions/ operations here
    data.update(database_functions.userStats(target))
    #data.update(database_functions.followStats(target.id,viewer.id))
    data.update(follow_stats(target.id, viewer.id))
    data["isMe"] = is_me
    data["joinedAt"] = isoTime(target.createdAt)
    return data


# Show one member's profile (username lookup ignores upper/lower case).
@app.route("/api/users/<username>")
@login_required
def user_profile(username):
    target = database_functions.findUser(username)
    if target is None:
        return error_response("User not found", 404)
    return jsonify(profile_dict(target, current_user()))


# Let users change their own display name and bio. An empty string clears a field.
@app.route("/api/me/profile", methods=["PATCH"])
@login_required
def update_profile():
    user = current_user()
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    limits = {
        "displayName": MAX_DISPLAY_NAME_LENGTH,
        "bio": MAX_BIO_LENGTH
    }
    updates = {}

    for field, limit in limits.items():
        if field not in data:
            continue
        value = text_field(data, field)
        if value is None:
            return error_response(f"{field} must be text", 400)
        if len(value) > limit:
            return error_response(
                f"{field} must be {limit} characters or fewer", 400
            )
        updates[field] = value or None

    if not updates:
        return error_response("Nothing to update", 400)

    for field, value in updates.items():
        setattr(user, field, value)
    extensions.database.session.commit()

    return jsonify(profile_dict(user, user))


# Change username and/or email. The current password is required.
@app.route("/api/me/account", methods=["PATCH"])
@login_required
def update_account():
    user = current_user()
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    if not password_matches(user, data.get("currentPassword")):
        return error_response("Current password is incorrect", 403)

    username = text_field(data, "username")
    email = text_field(data, "email")
    if username is None and email is None:
        return error_response("Nothing to update", 400)

    if username is not None and username != user.username:
        if not USERNAME_PATTERN.fullmatch(username):
            return error_response(
                "Username must be 3-30 letters, numbers, or underscores", 400
            )
        taken = User.query.filter(
            func.lower(User.username) == username.lower(),
            User.id != user.id
        ).first()
        if taken:
            return error_response("That username is taken", 409)
        user.username = username

    if email is not None:
        email = email.lower()
        if len(email) > 120 or not EMAIL_PATTERN.fullmatch(email):
            return error_response("A valid email is required", 400)
        if User.query.filter(User.email == email, User.id != user.id).first():
            return error_response("That email is already registered", 409)
        user.email = email

    try:
        extensions.database.session.commit()
    except IntegrityError:
        extensions.database.session.rollback()
        return error_response("That username or email is already registered", 409)

    response = jsonify(profile_dict(user, user))
    # The login cookie is tied to the username, so issue a new one.
    set_access_cookies(response, create_access_token(identity=user.username))
    return response


# Change the password. The current password is required.
@app.route("/api/me/password", methods=["POST"])
@login_required
def change_password():
    user = current_user()
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return error_response("Request body must be JSON", 400)

    if not password_matches(user, data.get("currentPassword")):
        return error_response("Current password is incorrect", 403)

    new_password = data.get("newPassword")
    if (
        not isinstance(new_password, str)
        or len(new_password) < 8
        or len(new_password.encode("utf-8")) > MAX_PASSWORD_BYTES
    ):
        return error_response("New password must be 8 to 72 characters", 400)

    if new_password == data.get("currentPassword"):
        return error_response("New password must be different", 400)

    user.password = extensions.bcrypt.generate_password_hash(
        new_password
    ).decode("utf-8")
    extensions.database.session.commit()
    return jsonify({"message": "Password changed"})


# Download everything the user has created as JSON.
@app.route("/api/me/export")
@login_required
def export_account():
    response = jsonify(database_functions.exportData(current_user()))
    response.headers["Content-Disposition"] = (
        'attachment; filename="my-data.json"'
    )
    return response


# Permanently delete the account and everything it owns. Password required.
@app.route("/api/me", methods=["DELETE"])
@login_required
def delete_account():
    user = current_user()
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not password_matches(
        user, data.get("password")
    ):
        return error_response("Password is incorrect", 403)

    database_functions.deleteAccount(user)
    extensions.database.session.commit()

    response = jsonify({"message": "Account deleted"})
    unset_jwt_cookies(response)
    return response


# Return the signed-in user for a page request, or None (no cookie, expired, or invalid).
def logged_in_user():
    try:
        verify_jwt_in_request(optional=True)
    except Exception:
        return None
    return current_user() if get_jwt_identity() else None


# Render the frontend pages from the templates folder.
# Signed-in users skip the login page.
@app.route("/index.html")
@app.route("/")
def index():
    if logged_in_user():
        return redirect(url_for("feed"))
    return render_template("index.html")


# The feed is only for signed-in users; everyone else goes to the login page.
@app.route("/feed")
@app.route("/feed.html")
def feed():
    if logged_in_user() is None:
        return redirect(url_for("index"))
    return render_template("feed.html")


# The signed-in user iis redirected to their own profile page
@app.context_processor
def template_context():
    user = logged_in_user()
    if user is None:
        return {"me": {"id": None, "username": "", "displayName": ""}}
    return {
        "me": {
            "id": user.id,
            "username": user.username,
            "displayName": user.name
        }
    }

# Account settings page (profile, username/email, password, data, delete).
@app.route("/settings")
def settings():
    if logged_in_user() is None:
        return redirect(url_for("index"))
    return render_template("settings.html", active_page="settings")


# The profile page: your own, or another member's at /pr
@app.route("/profile")
@app.route("/profile/<username>")
def profile(username=None):
    user = logged_in_user()
    if user is None:
        return redirect(url_for("index"))

    target = user if username is None else database_functions.findUser(username)
    if target is None:
        return render_template(
            "profile.html", active_page="profile", profile_username=None), 404

    return render_template("profile.html",active_page="profile",profile_username=target.username)


# Register daily quests
from quests import register_quest_routes
register_quest_routes(app, login_required, current_user, logged_in_user)

# Register analytics
from analytics import register_analytics_routes
register_analytics_routes(app, login_required, current_user, logged_in_user)

# Register following
from following import follow_stats, register_follow_routes
register_follow_routes(app, login_required, current_user)

# Register explore
from explore import register_explore_routes
register_explore_routes(app, login_required, current_user, logged_in_user)


if __name__ == "__main__":
    with app.app_context():
        extensions.database.create_all()
        database_functions.upgradeDatabase()  # add newer columns to older databases

        if not database_functions.exampleDataExists():
            database_functions.initExampleData()

    app.run(
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
        port=int(os.getenv("PORT", "8080")),  # Get it out of debug mode when we make it live 
    )