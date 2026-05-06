from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///bugtracker.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ─── Models ───────────────────────────────────────────────────────────────────

class User(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(80),  unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    role          = db.Column(db.String(20),  default='developer')  # 'admin' or 'developer'
    developer_id  = db.Column(db.Integer, db.ForeignKey('developer.id'), nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Developer(db.Model):
    id    = db.Column(db.Integer, primary_key=True)
    name  = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    bugs  = db.relationship('Bug', backref='assignee', lazy=True)
    user  = db.relationship('User', backref='developer', lazy=True)

class Bug(db.Model):
    id          = db.Column(db.Integer, primary_key=True)
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, nullable=False)
    priority    = db.Column(db.String(20), default='Medium')
    severity    = db.Column(db.String(20), default='Minor')
    status      = db.Column(db.String(20), default='Open')
    assigned_to = db.Column(db.Integer, db.ForeignKey('developer.id'), nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at  = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    comments    = db.relationship('Comment', backref='bug', lazy=True, cascade='all, delete-orphan')

class Comment(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    bug_id     = db.Column(db.Integer, db.ForeignKey('bug.id'), nullable=False)
    author     = db.Column(db.String(100), nullable=False)
    content    = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ─── Helpers ──────────────────────────────────────────────────────────────────

def bug_to_dict(bug):
    return {
        'id': bug.id, 'title': bug.title, 'description': bug.description,
        'priority': bug.priority, 'severity': bug.severity, 'status': bug.status,
        'assigned_to': bug.assigned_to,
        'assignee_name': bug.assignee.name if bug.assignee else None,
        'created_at': bug.created_at.isoformat(),
        'updated_at': bug.updated_at.isoformat(),
        'comment_count': len(bug.comments),
    }

def comment_to_dict(c):
    return {'id': c.id, 'bug_id': c.bug_id, 'author': c.author,
            'content': c.content, 'created_at': c.created_at.isoformat()}

def dev_to_dict(d):
    user = User.query.filter_by(developer_id=d.id).first()
    return {'id': d.id, 'name': d.name, 'email': d.email,
            'has_account': user is not None,
            'username': user.username if user else None}

# ─── Auth Routes ──────────────────────────────────────────────────────────────

@app.route('/login', methods=['POST'])
def login():
    data = request.json
    user = User.query.filter_by(username=data.get('username')).first()
    if not user or not user.check_password(data.get('password', '')):
        return jsonify({'error': 'Invalid username or password'}), 401
    dev = Developer.query.get(user.developer_id) if user.developer_id else None
    return jsonify({
        'id':           user.id,
        'username':     user.username,
        'role':         user.role,
        'developer_id': user.developer_id,
        'name':         dev.name if dev else 'Admin',
    })

@app.route('/users', methods=['POST'])
def create_user():
    data = request.json
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 400
    user = User(username=data['username'], role=data.get('role', 'developer'),
                developer_id=data.get('developer_id'))
    user.set_password(data['password'])
    db.session.add(user)
    db.session.commit()
    return jsonify({'id': user.id, 'username': user.username, 'role': user.role}), 201

@app.route('/users/<int:user_id>', methods=['DELETE'])
def delete_user(user_id):
    user = User.query.get_or_404(user_id)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': f'User {user.username} deleted'})

# ─── Bug Routes ───────────────────────────────────────────────────────────────

@app.route('/bugs', methods=['GET'])
def get_bugs():
    q = Bug.query
    for field, val in [('status',   request.args.get('status')),
                       ('priority', request.args.get('priority')),
                       ('severity', request.args.get('severity'))]:
        if val: q = q.filter(getattr(Bug, field) == val)
    if request.args.get('assigned_to'):
        q = q.filter_by(assigned_to=int(request.args.get('assigned_to')))
    return jsonify([bug_to_dict(b) for b in q.order_by(Bug.created_at.desc()).all()])

@app.route('/bugs/<int:bug_id>', methods=['GET'])
def get_bug(bug_id):
    return jsonify(bug_to_dict(Bug.query.get_or_404(bug_id)))

@app.route('/bugs', methods=['POST'])
def create_bug():
    data = request.json
    if data.get('role') != 'admin':
        return jsonify({'error': 'Only admin can report bugs'}), 403
    bug = Bug(title=data['title'], description=data['description'],
              priority=data.get('priority', 'Medium'),
              severity=data.get('severity', 'Minor'),
              status=data.get('status', 'Open'),
              assigned_to=data.get('assigned_to'))
    db.session.add(bug)
    db.session.commit()
    return jsonify(bug_to_dict(bug)), 201

@app.route('/bugs/<int:bug_id>', methods=['PUT'])
def update_bug(bug_id):
    bug  = Bug.query.get_or_404(bug_id)
    data = request.json
    role = data.get('role', 'developer')
    # Admin can update everything; developer can only update status
    allowed = ['title', 'description', 'priority', 'severity', 'status', 'assigned_to'] \
              if role == 'admin' else ['status']
    for f in allowed:
        if f in data: setattr(bug, f, data[f])
    bug.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(bug_to_dict(bug))

@app.route('/bugs/<int:bug_id>', methods=['DELETE'])
def delete_bug(bug_id):
    data = request.json or {}
    if data.get('role') != 'admin':
        return jsonify({'error': 'Only admin can delete bugs'}), 403
    bug = Bug.query.get_or_404(bug_id)
    db.session.delete(bug)
    db.session.commit()
    return jsonify({'message': f'Bug #{bug_id} deleted'})

# ─── Comment Routes ───────────────────────────────────────────────────────────

@app.route('/bugs/<int:bug_id>/comments', methods=['GET'])
def get_comments(bug_id):
    return jsonify([comment_to_dict(c) for c in
                    Comment.query.filter_by(bug_id=bug_id).order_by(Comment.created_at).all()])

@app.route('/bugs/<int:bug_id>/comments', methods=['POST'])
def add_comment(bug_id):
    Bug.query.get_or_404(bug_id)
    data = request.json
    c = Comment(bug_id=bug_id, author=data['author'], content=data['content'])
    db.session.add(c)
    db.session.commit()
    return jsonify(comment_to_dict(c)), 201

@app.route('/comments/<int:comment_id>', methods=['DELETE'])
def delete_comment(comment_id):
    c = Comment.query.get_or_404(comment_id)
    db.session.delete(c)
    db.session.commit()
    return jsonify({'message': 'Comment deleted'})

# ─── Developer Routes ─────────────────────────────────────────────────────────

@app.route('/developers', methods=['GET'])
def get_developers():
    return jsonify([dev_to_dict(d) for d in Developer.query.all()])

@app.route('/developers', methods=['POST'])
def create_developer():
    data = request.json
    if data.get('role') != 'admin':
        return jsonify({'error': 'Only admin can add developers'}), 403
    dev = Developer(name=data['name'], email=data['email'])
    db.session.add(dev)
    db.session.commit()
    # Auto-create login account for the developer
    if data.get('username') and data.get('password'):
        user = User(username=data['username'], role='developer', developer_id=dev.id)
        user.set_password(data['password'])
        db.session.add(user)
        db.session.commit()
    return jsonify(dev_to_dict(dev)), 201

@app.route('/developers/<int:dev_id>', methods=['DELETE'])
def delete_developer(dev_id):
    data = request.json or {}
    if data.get('role') != 'admin':
        return jsonify({'error': 'Only admin can remove developers'}), 403
    dev = Developer.query.get_or_404(dev_id)
    user = User.query.filter_by(developer_id=dev_id).first()
    if user: db.session.delete(user)
    db.session.delete(dev)
    db.session.commit()
    return jsonify({'message': f'Developer {dev.name} deleted'})

# ─── Stats Route ──────────────────────────────────────────────────────────────

@app.route('/stats', methods=['GET'])
def get_stats():
    dev_id = request.args.get('developer_id')
    q = Bug.query
    if dev_id:
        q = q.filter_by(assigned_to=int(dev_id))
    return jsonify({
        'total':       q.count(),
        'open':        q.filter(Bug.status == 'Open').count(),
        'in_progress': q.filter(Bug.status == 'In Progress').count(),
        'resolved':    q.filter(Bug.status == 'Resolved').count(),
        'closed':      q.filter(Bug.status == 'Closed').count(),
        'critical':    q.filter(Bug.priority == 'Critical').count(),
        'blocker':     q.filter(Bug.severity == 'Blocker').count(),
    })

# ─── Init ─────────────────────────────────────────────────────────────────────

with app.app_context():
    db.create_all()

    # Create admin user
    if not User.query.filter_by(username='admin').first():
        admin = User(username='admin', role='admin')
        admin.set_password('admin123')
        db.session.add(admin)

    # Seed developers with accounts
    if Developer.query.count() == 0:
        for name, email, uname, pwd in [
            ('Nazish Jamal', 'nazish@dev.com', 'nazish', 'nazish123'),
            ('Xyz',     'xyz@dev.com',   'xyz',   'xyz123'),
            ('Basavaraj',   'bassi@dev.com', 'bassi', 'bassi123'),
        ]:
            dev = Developer(name=name, email=email)
            db.session.add(dev)
            db.session.flush()
            user = User(username=uname, role='developer', developer_id=dev.id)
            user.set_password(pwd)
            db.session.add(user)

    db.session.commit()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
