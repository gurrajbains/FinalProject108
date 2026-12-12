from flask import jsonify, request
from sqlalchemy.exc import IntegrityError

import extensions
from database_models import Follow, User


# Returns the follower count, following count and whether the viewer is following the user 
def follow_stats(user_id, viewer_id):

    followers = Follow.query.filter_by(
        followedID=user_id
    ).count()

    following = Follow.query.filter_by(
        followerID=user_id
    ).count()

    relationship = Follow.query.filter_by(
        followerID=viewer_id,
        followedID=user_id
    ).first()

    return {
        "followers_count": followers,
        "following_count": following,
        "is_following": relationship is not None
    }


# Registers the following routes using the existing authenticati
def register_follow_routes(app, login_required, current_user):

    # Handles both following and unfollowing users
    @app.route("/api/users/<int:user_id>/follow", methods=["POST", "DELETE"])
    @login_required
    def follow_user(user_id):

        user = current_user()
        session = extensions.database.session

        # Checks whether the account exists
        if session.get(User, user_id) is None:
            return jsonify({"error": "User not found"}), 404

        # Prevents users from following themselves
        if user.id == user_id:
            return jsonify({"error": "You cannot follow yourself"}), 400

        # Checks if the relationship already exists
        relationship = Follow.query.filter_by(
            followerID=user.id,
            followedID=user_id
        ).first()


        # Creates a relationship if the user isn't already following
        if request.method == "POST":

            if relationship is None:
                session.add(
                    Follow(
                        followerID=user.id,
                        followedID=user_id
                    )
                )

        elif relationship is not None:
            session.delete(relationship)

        try:
            session.commit()

        except IntegrityError:
            session.rollback()

            return jsonify({
                "error": "Unable to update following status"
            }), 409

        return jsonify(follow_stats(user_id, user.id))


  # Retrieves the followers //following list of an account
    @app.route("/api/users/<int:user_id>/connections/<kind>")
    @login_required
    def user_connections(user_id, kind):

        target = extensions.database.session.get(User, user_id)

        if target is None:
            return jsonify({"error": "User not found"}), 404

        # Uses the relationships created in databasemodel
        if kind == "followers":

            users = [
                relationship.follower
                for relationship in target.followers
            ]

        elif kind == "following":

            users = [
                relationship.followed
                for relationship in target.following
            ]

        else:
            return jsonify({
                "error": "Invalid connection type"
            }), 400

        # Sorts users alphabetically by username
        users.sort(key=lambda user: user.username.lower())

        # Only returns public infoi ie the username 
        return jsonify([user.toDict() for user in users])