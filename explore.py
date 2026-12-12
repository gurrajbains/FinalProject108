from flask import jsonify, redirect, render_template, request, url_for
from sqlalchemy import func, or_
import extensions
from database_models import User, Follow


def register_explore_routes(app, login_required, current_user, logged_in_user):

    # Displays the explore page
    @app.route("/explore")
    def explore_page():
        if logged_in_user() is None:
            return redirect(url_for("index"))
        return render_template("explore.html", active_page="explore")

    # Searches for community members
    @app.route("/api/explore/users")
    @login_required
    def explore_users():
        viewer = current_user()
        search = request.args.get("q", "").strip().lower()[:100]

        # Exclude the current user
        query = User.query.filter(User.id != viewer.id)

        # Search by username or display name
        if search:
            query = query.filter(or_(
                func.lower(User.username).contains(search, autoescape=True),
                func.lower(User.displayName).contains(search, autoescape=True)
            ))

        # Limit results to 30 users
        users = query.order_by(func.lower(User.username)).limit(30).all()
        user_ids = [user.id for user in users]

        # Get follower counts
        follower_counts = dict(extensions.database.session.query(
            Follow.followedID, func.count(Follow.id)
        ).filter(Follow.followedID.in_(user_ids)).group_by(Follow.followedID).all())

        # Get accounts the current user follows
        following_ids = {row.followedID for row in Follow.query.filter(
            Follow.followerID == viewer.id, Follow.followedID.in_(user_ids)
        ).all()}

        # Return public user infoemation
        results = []
        for user in users:
            data = user.toDict()
            data["followers_count"] = follower_counts.get(user.id, 0)
            data["is_following"] = user.id in following_ids
            results.append(data)

        return jsonify(results)