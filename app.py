from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    JWTManager,
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from flask_cors import CORS
from datetime import datetime, timedelta
from dotenv import load_dotenv
import os

load_dotenv()

app = Flask(__name__)
CORS(app)

# =========================
# CONFIG
# =========================

app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv(
    'DATABASE_URL',
    'sqlite:///blog.db'
)

app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', 'super-secret-key')
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=1)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)
jwt = JWTManager(app)

# =========================
# MODELS
# =========================

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    username = db.Column(
        db.String(80),
        unique=True,
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    posts = db.relationship(
        'Post',
        backref='author',
        cascade='all, delete',
        lazy=True
    )

    comments = db.relationship(
        'Comment',
        backref='author',
        cascade='all, delete',
        lazy=True
    )


class Post(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(
        db.String(200),
        nullable=False
    )

    content = db.Column(
        db.Text,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    comments = db.relationship(
        'Comment',
        backref='post',
        cascade='all, delete',
        lazy=True
    )


class Comment(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    content = db.Column(
        db.Text,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey('user.id'),
        nullable=False
    )

    post_id = db.Column(
        db.Integer,
        db.ForeignKey('post.id'),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

# =========================
# HELPERS
# =========================

def success_response(message, data=None, status_code=200):
    return jsonify({
        'success': True,
        'message': message,
        'data': data
    }), status_code


def error_response(message, status_code=400):
    return jsonify({
        'success': False,
        'message': message
    }), status_code

# =========================
# HOME
# =========================

@app.route('/')
def home():
    return success_response('Welcome to Blog API')

# =========================
# AUTH
# =========================

@app.route('/register', methods=['POST'])
def register():

    data = request.get_json()

    username = data.get('username')
    email = data.get('email')
    password = data.get('password')

    if not username or not email or not password:
        return error_response('All fields are required')

    if User.query.filter_by(username=username).first():
        return error_response('Username already exists')

    if User.query.filter_by(email=email).first():
        return error_response('Email already exists')

    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')

    user = User(
        username=username,
        email=email,
        password=hashed_password
    )

    db.session.add(user)
    db.session.commit()

    return success_response(
        'User created successfully',
        {
            'user_id': user.id
        },
        201
    )


@app.route('/login', methods=['POST'])
def login():

    data = request.get_json()

    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return error_response('Email and password are required')

    user = User.query.filter_by(email=email).first()

    if not user:
        return error_response('Invalid credentials', 401)

    if not bcrypt.check_password_hash(user.password, password):
        return error_response('Invalid credentials', 401)

    access_token = create_access_token(identity=str(user.id))

    return success_response(
        'Login successful',
        {
            'token': access_token
        }
    )

# =========================
# POSTS
# =========================

@app.route('/posts', methods=['POST'])
@jwt_required()
def create_post():

    current_user_id = get_jwt_identity()

    data = request.get_json()

    title = data.get('title')
    content = data.get('content')

    if not title or not content:
        return error_response('Title and content are required')

    post = Post(
        title=title,
        content=content,
        user_id=current_user_id
    )

    db.session.add(post)
    db.session.commit()

    return success_response(
        'Post created successfully',
        {
            'post_id': post.id
        },
        201
    )


@app.route('/posts', methods=['GET'])
def get_posts():

    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 5, type=int)

    posts = Post.query.paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    result = []

    for post in posts.items:

        result.append({
            'id': post.id,
            'title': post.title,
            'content': post.content,
            'author': post.author.username,
            'created_at': post.created_at,
            'comments': [
                {
                    'id': comment.id,
                    'content': comment.content,
                    'author': comment.author.username
                }
                for comment in post.comments
            ]
        })

    return success_response(
        'Posts fetched successfully',
        {
            'posts': result,
            'total_pages': posts.pages,
            'current_page': posts.page
        }
    )


@app.route('/posts/<int:post_id>', methods=['GET'])
def get_post(post_id):

    post = Post.query.get(post_id)

    if not post:
        return error_response('Post not found', 404)

    return success_response(
        'Post fetched successfully',
        {
            'id': post.id,
            'title': post.title,
            'content': post.content,
            'author': post.author.username,
            'comments': [
                {
                    'id': comment.id,
                    'content': comment.content,
                    'author': comment.author.username
                }
                for comment in post.comments
            ]
        }
    )


@app.route('/posts/<int:post_id>', methods=['PUT'])
@jwt_required()
def update_post(post_id):

    current_user_id = int(get_jwt_identity())

    post = Post.query.get(post_id)

    if not post:
        return error_response('Post not found', 404)

    if post.user_id != current_user_id:
        return error_response('Unauthorized', 403)

    data = request.get_json()

    post.title = data.get('title', post.title)
    post.content = data.get('content', post.content)

    db.session.commit()

    return success_response('Post updated successfully')


@app.route('/posts/<int:post_id>', methods=['DELETE'])
@jwt_required()
def delete_post(post_id):

    current_user_id = int(get_jwt_identity())

    post = Post.query.get(post_id)

    if not post:
        return error_response('Post not found', 404)

    if post.user_id != current_user_id:
        return error_response('Unauthorized', 403)

    db.session.delete(post)
    db.session.commit()

    return success_response('Post deleted successfully')

# =========================
# COMMENTS
# =========================

@app.route('/posts/<int:post_id>/comments', methods=['POST'])
@jwt_required()
def create_comment(post_id):

    current_user_id = int(get_jwt_identity())

    post = Post.query.get(post_id)

    if not post:
        return error_response('Post not found', 404)

    data = request.get_json()

    content = data.get('content')

    if not content:
        return error_response('Content is required')

    comment = Comment(
        content=content,
        user_id=current_user_id,
        post_id=post_id
    )

    db.session.add(comment)
    db.session.commit()

    return success_response(
        'Comment added successfully',
        {
            'comment_id': comment.id
        },
        201
    )


@app.route('/posts/<int:post_id>/comments/<int:comment_id>', methods=['DELETE'])
@jwt_required()
def delete_comment(post_id, comment_id):

    current_user_id = int(get_jwt_identity())

    comment = Comment.query.get(comment_id)

    if not comment or comment.post_id != post_id:
        return error_response('Comment not found', 404)

    if comment.user_id != current_user_id:
        return error_response('Unauthorized', 403)

    db.session.delete(comment)
    db.session.commit()

    return success_response('Comment deleted successfully')

# =========================
# SEARCH
# =========================

@app.route('/posts/search')
def search_posts():

    keyword = request.args.get('title')

    if not keyword:
        return error_response('Search keyword is required')

    posts = Post.query.filter(
        Post.title.ilike(f'%{keyword}%')
    ).all()

    result = []

    for post in posts:
        result.append({
            'id': post.id,
            'title': post.title,
            'content': post.content
        })

    return success_response(
        'Search completed',
        result
    )

# =========================
# ERROR HANDLERS
# =========================

@app.errorhandler(404)
def not_found(error):
    return error_response('Route not found', 404)


@app.errorhandler(500)
def internal_error(error):
    return error_response('Internal server error', 500)

# =========================
# CREATE DATABASE
# =========================

with app.app_context():
    db.create_all()

# =========================
# RUN
# =========================

if __name__ == '__main__':
    app.run(debug=True)