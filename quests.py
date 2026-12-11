"""Daily quests based on actual, saved community activity (UTC)."""
from datetime import datetime, time, timedelta

from flask import jsonify, redirect, render_template, request, url_for
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from database_models import Post, Comment, utcNow
from extensions import database


# Each reward can be claimed only once per user, quest and UTC day.
class QuestClaim(database.Model):
    id = database.Column(database.Integer, primary_key=True)
    userID = database.Column(database.Integer, database.ForeignKey('user.id'), nullable=False)
    quest_key = database.Column(database.String(40), nullable=False)
    day = database.Column(database.Date, nullable=False)
    xp = database.Column(database.Integer, nullable=False)
    __table_args__ = (database.UniqueConstraint('userID', 'quest_key', 'day'),)


QUESTS = {
    'post': {'title': 'Share an update', 'description': 'Create one community post today.', 'target': 1, 'xp': 25},
    'project': {'title': 'Make project progress', 'description': 'Create one class or personal project post today.', 'target': 1, 'xp': 30},
    'comment': {'title': 'Join the discussion', 'description': 'Write two comments today.', 'target': 2, 'xp': 20},
}
XP_PER_LEVEL = 100


def quest_status(user_id, day):
    start = datetime.combine(day, time.min)
    end = start + timedelta(days=1)
    posts = Post.query.filter(Post.userID == user_id, Post.createdAt >= start, Post.createdAt < end)
    comments = Comment.query.filter(Comment.userID == user_id, Comment.createdAt >= start, Comment.createdAt < end)
    counts = {
        'post': posts.count(),
        'project': posts.filter(Post.category.in_(['Class Project', 'Personal Project'])).count(),
        'comment': comments.count(),
    }
    claimed = {row.quest_key for row in QuestClaim.query.filter_by(userID=user_id, day=day)}
    result = []
    for key, definition in QUESTS.items():
        progress = definition['target'] if key in claimed else min(counts[key], definition['target'])
        result.append({'key': key, **definition, 'progress': progress,
                       'complete': progress >= definition['target'], 'claimed': key in claimed})
    total = database.session.query(func.coalesce(func.sum(QuestClaim.xp), 0)).filter(QuestClaim.userID == user_id).scalar()
    return {'day': day.isoformat(), 'quests': result, 'total_xp': total,
            'level': 1 + total // XP_PER_LEVEL, 'level_xp': total % XP_PER_LEVEL,
            'xp_per_level': XP_PER_LEVEL}


def register_quest_routes(app, login_required, current_user, logged_in_user):
    @app.get('/quests')
    def quests_page():
        if logged_in_user() is None:
            return redirect(url_for('index'))
        return render_template('quests.html')

    @app.get('/api/quests')
    @login_required
    def get_quests():
        return jsonify(quest_status(current_user().id, utcNow().date()))

    @app.post('/api/quests/<quest_key>/claim')
    @login_required
    def claim_quest(quest_key):
        day = utcNow().date()
        user_id = current_user().id
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or data.get('day') != day.isoformat():
            return jsonify(error='The quest day changed. Refresh and try again.'), 409
        if quest_key not in QUESTS:
            return jsonify(error='Unknown quest.'), 404
        status = quest_status(user_id, day)
        quest = next(item for item in status['quests'] if item['key'] == quest_key)
        if quest['claimed']:
            return jsonify(status)  # Repeated requests never award extra XP.
        if not quest['complete']:
            return jsonify(error='Complete the quest before claiming XP.'), 400
        database.session.add(QuestClaim(userID=user_id, quest_key=quest_key, day=day, xp=quest['xp']))
        try:
            database.session.commit()
        except IntegrityError:
            database.session.rollback()
            # A concurrent claim may have already inserted the same reward.
            if not QuestClaim.query.filter_by(userID=user_id, quest_key=quest_key, day=day).first():
                raise
        return jsonify(quest_status(user_id, day))
