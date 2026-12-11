"""Read-only activity statistics for the currently signed-in user."""
from datetime import datetime, time, timedelta

from flask import jsonify, redirect, render_template, request, url_for
from sqlalchemy import func

from database_models import CATEGORIES, Post, Comment, Reaction, utcNow
from extensions import database
from quests import QuestClaim, XP_PER_LEVEL


def analytics_status(user_id, days=7):
    # Dates use UTC, matching the timestamps and daily quest reset.
    today = utcNow().date()
    first_day = today - timedelta(days=days - 1)
    start = datetime.combine(first_day, time.min)
    end = datetime.combine(today + timedelta(days=1), time.min)

    posts = Post.query.filter_by(userID=user_id)
    comments = Comment.query.filter_by(userID=user_id)
    claims = QuestClaim.query.filter_by(userID=user_id)

    # All-time totals; reactions are current votes on this user's posts.
    received = (database.session.query(Reaction.value, func.count(Reaction.id))
                .join(Post, Post.id == Reaction.postID)
                .filter(Post.userID == user_id, Reaction.userID != user_id)
                .group_by(Reaction.value).all())
    votes = dict(received)
    total_xp = claims.with_entities(func.coalesce(func.sum(QuestClaim.xp), 0)).scalar()
    totals = {
        'posts': posts.count(), 'comments': comments.count(),
        'quests': claims.count(), 'xp': int(total_xp),
        'likes_received': votes.get(1, 0), 'dislikes_received': votes.get(-1, 0),
        'level': 1 + total_xp // XP_PER_LEVEL,
        'level_xp': total_xp % XP_PER_LEVEL, 'xp_per_level': XP_PER_LEVEL,
    }

    # Group the selected period by day in SQL rather than loading every record.
    post_date = func.date(Post.createdAt)
    comment_date = func.date(Comment.createdAt)
    post_period = posts.filter(Post.createdAt >= start, Post.createdAt < end)
    comment_period = comments.filter(Comment.createdAt >= start, Comment.createdAt < end)
    claim_period = claims.filter(QuestClaim.day >= first_day, QuestClaim.day <= today)
    post_counts = {str(d): n for d, n in post_period.with_entities(post_date, func.count(Post.id)).group_by(post_date).all()}
    comment_counts = {str(d): n for d, n in comment_period.with_entities(comment_date, func.count(Comment.id)).group_by(comment_date).all()}
    claim_counts = {str(d): (n, int(xp)) for d, n, xp in claim_period.with_entities(QuestClaim.day, func.count(QuestClaim.id), func.sum(QuestClaim.xp)).group_by(QuestClaim.day).all()}

    # Include empty days so the chart displays an uninterrupted time range.
    activity = []
    for offset in range(days):
        day = (first_day + timedelta(days=offset)).isoformat()
        count, xp = claim_counts.get(day, (0, 0))
        activity.append({'day': day, 'posts': post_counts.get(day, 0),
                         'comments': comment_counts.get(day, 0), 'quests': count, 'xp': xp})

    # Count posts in each category within the selected period.
    category_counts = dict(post_period.with_entities(Post.category, func.count(Post.id)).group_by(Post.category).all())
    categories = [{'name': category, 'count': category_counts.get(category, 0)} for category in CATEGORIES]

    # A streak is a run of days with a saved post, comment, or claimed quest.
    # Yesterday counts as the starting point if today has no activity yet.
    active_dates = {str(row[0]) for row in posts.with_entities(post_date).distinct().all()}
    active_dates.update(str(row[0]) for row in comments.with_entities(comment_date).distinct().all())
    active_dates.update(str(row[0]) for row in claims.with_entities(QuestClaim.day).distinct().all())
    cursor = today if today.isoformat() in active_dates else today - timedelta(days=1)
    streak = 0
    while cursor.isoformat() in active_dates:
        streak += 1
        cursor -= timedelta(days=1)
    totals['streak'] = streak

    return {'days': days, 'start': first_day.isoformat(), 'end': today.isoformat(),
            'totals': totals, 'activity': activity, 'categories': categories}


def register_analytics_routes(app, login_required, current_user, logged_in_user):
    # Protect the page using the same authentication as the feed and quests.
    @app.get('/analytics')
    def analytics_page():
        if logged_in_user() is None:
            return redirect(url_for('index'))
        return render_template('analytics.html')

    # Only return statistics belonging to the authenticated user.
    @app.get('/api/analytics')
    @login_required
    def get_analytics():
        days = request.args.get('days', '7')
        if days not in ('7', '30'):
            return jsonify(error='Choose a 7- or 30-day range.'), 400
        response = jsonify(analytics_status(current_user().id, int(days)))
        response.headers['Cache-Control'] = 'no-store'
        return response
