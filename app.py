# -*- coding: utf-8 -*-
"""
二次元论坛网站 - Flask后端
"""

from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'anime-forum-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///forum.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# ==================== 数据库模型 ====================

class User(UserMixin, db.Model):
    """用户模型"""
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    role = db.Column(db.String(20), default='user')  # user, admin, superadmin
    avatar = db.Column(db.String(200), default='/static/img/default-avatar.png')
    bio = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    posts = db.relationship('Post', backref='author', lazy=True)
    comments = db.relationship('Comment', backref='author', lazy=True)

class Post(db.Model):
    """帖子模型"""
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(50), default='general')
    view_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    comments = db.relationship('Comment', backref='post', lazy=True, cascade='all, delete-orphan')

class Comment(db.Model):
    """评论模型"""
    id = db.Column(db.Integer, primary_key=True)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    post_id = db.Column(db.Integer, db.ForeignKey('post.id'), nullable=False)

class Category(db.Model):
    """分类模型"""
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.String(200))
    color = db.Column(db.String(20), default='#FF69B4')

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ==================== 路由 - 主页 ====================

@app.route('/')
def index():
    """首页 - 论坛帖子列表"""
    posts = Post.query.order_by(Post.created_at.desc()).all()
    categories = Category.query.all()
    stats = {
        'total_users': User.query.count(),
        'total_posts': Post.query.count(),
        'total_comments': Comment.query.count()
    }
    return render_template('index.html', posts=posts, categories=categories, stats=stats)

@app.route('/post/<int:post_id>')
def view_post(post_id):
    """查看帖子详情"""
    post = Post.query.get_or_404(post_id)
    post.view_count += 1
    db.session.commit()
    comments = Comment.query.filter_by(post_id=post_id).order_by(Comment.created_at.desc()).all()
    return render_template('post.html', post=post, comments=comments)

@app.route('/post/new', methods=['GET', 'POST'])
@login_required
def new_post():
    """创建新帖子"""
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        category = request.form.get('category', 'general')
        
        if title and content:
            post = Post(title=title, content=content, category=category, author=current_user)
            db.session.add(post)
            db.session.commit()
            flash('帖子发布成功！', 'success')
            return redirect(url_for('index'))
    
    categories = Category.query.all()
    return render_template('new_post.html', categories=categories)

@app.route('/post/<int:post_id>/comment', methods=['POST'])
@login_required
def add_comment(post_id):
    """添加评论"""
    content = request.form.get('content')
    if content:
        comment = Comment(content=content, user_id=current_user.id, post_id=post_id)
        db.session.add(comment)
        db.session.commit()
        flash('评论成功！', 'success')
    return redirect(url_for('view_post', post_id=post_id))

# ==================== 路由 - 认证 ====================

@app.route('/login', methods=['GET', 'POST'])
def login():
    """登录页面"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('登录成功！', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('index'))
        else:
            flash('用户名或密码错误', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """注册页面"""
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('两次密码不一致', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(username=username).first():
            flash('用户名已存在', 'error')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('邮箱已被注册', 'error')
            return render_template('register.html')
        
        hashed_password = generate_password_hash(password)
        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('注册成功！请登录', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    """退出登录"""
    logout_user()
    flash('已退出登录', 'info')
    return redirect(url_for('index'))

# ==================== 路由 - 管理员后台 ====================

@app.route('/admin')
@login_required
def admin_panel():
    """管理员后台主页"""
    if current_user.role not in ['admin', 'superadmin']:
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    users = User.query.all()
    posts = Post.query.order_by(Post.created_at.desc()).all()
    comments = Comment.query.order_by(Comment.created_at.desc()).all()
    categories = Category.query.all()
    
    return render_template('admin.html', 
                         users=users, 
                         posts=posts, 
                         comments=comments,
                         categories=categories)

@app.route('/admin/user/<int:user_id>/delete', methods=['POST'])
@login_required
def delete_user(user_id):
    """删除用户"""
    if current_user.role != 'superadmin':
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    if user.role == 'superadmin':
        flash('不能删除超级管理员', 'error')
        return redirect(url_for('admin_panel'))
    
    db.session.delete(user)
    db.session.commit()
    flash('用户已删除', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/post/<int:post_id>/delete', methods=['POST'])
@login_required
def delete_post(post_id):
    """删除帖子"""
    if current_user.role not in ['admin', 'superadmin']:
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    post = Post.query.get_or_404(post_id)
    db.session.delete(post)
    db.session.commit()
    flash('帖子已删除', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/comment/<int:comment_id>/delete', methods=['POST'])
@login_required
def delete_comment(comment_id):
    """删除评论"""
    if current_user.role not in ['admin', 'superadmin']:
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    comment = Comment.query.get_or_404(comment_id)
    db.session.delete(comment)
    db.session.commit()
    flash('评论已删除', 'success')
    return redirect(url_for('admin_panel'))

@app.route('/admin/category/add', methods=['POST'])
@login_required
def add_category():
    """添加分类"""
    if current_user.role not in ['admin', 'superadmin']:
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    name = request.form.get('name')
    description = request.form.get('description')
    color = request.form.get('color', '#FF69B4')
    
    if name:
        category = Category(name=name, description=description, color=color)
        db.session.add(category)
        db.session.commit()
        flash('分类添加成功', 'success')
    
    return redirect(url_for('admin_panel'))

# ==================== 路由 - 超级管理员后台 ====================

@app.route('/superadmin')
@login_required
def superadmin_panel():
    """超级管理员后台"""
    if current_user.role != 'superadmin':
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    users = User.query.all()
    posts = Post.query.order_by(Post.created_at.desc()).all()
    comments = Comment.query.order_by(Comment.created_at.desc()).all()
    categories = Category.query.all()
    
    # 统计信息
    stats = {
        'total_users': User.query.count(),
        'total_posts': Post.query.count(),
        'total_comments': Comment.query.count(),
        'total_categories': Category.query.count()
    }
    
    return render_template('superadmin.html',
                         users=users,
                         posts=posts,
                         comments=comments,
                         categories=categories,
                         stats=stats)

@app.route('/superadmin/user/<int:user_id>/role', methods=['POST'])
@login_required
def change_user_role(user_id):
    """修改用户角色"""
    if current_user.role != 'superadmin':
        flash('权限不足', 'error')
        return redirect(url_for('index'))
    
    user = User.query.get_or_404(user_id)
    new_role = request.form.get('role')
    
    if user.role == 'superadmin':
        flash('不能修改超级管理员角色', 'error')
        return redirect(url_for('superadmin_panel'))
    
    if new_role in ['user', 'admin', 'superadmin']:
        user.role = new_role
        db.session.commit()
        flash(f'用户 {user.username} 的角色已修改为 {new_role}', 'success')
    
    return redirect(url_for('superadmin_panel'))

# ==================== API接口 ====================

@app.route('/api/stats')
def api_stats():
    """获取统计信息"""
    stats = {
        'total_users': User.query.count(),
        'total_posts': Post.query.count(),
        'total_comments': Comment.query.count(),
        'total_categories': Category.query.count()
    }
    return jsonify(stats)

# ==================== 初始化数据库 ====================

def init_db():
    """初始化数据库和默认数据"""
    with app.app_context():
        db.create_all()
        
        # 创建默认分类
        if Category.query.count() == 0:
            categories = [
Category(name='综合讨论', description='畅所欲言', color='#FF69B4'),
                Category(name='二次元', description='动漫相关内容', color='#87CEEB'),
                Category(name='游戏', description='游戏讨论', color='#98FB98'),
                Category(name='技术', description='技术交流', color='#DDA0DD'),
                Category(name='生活', description='日常生活', color='#FFA07A')
            ]
            for cat in categories:
                db.session.add(cat)
        
        # 创建默认管理员账号
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@forum.com',
                password=generate_password_hash('admin123'),
                role='admin',
                bio='管理员'
            )
            db.session.add(admin)
        
        # 创建默认超级管理员账号
        if not User.query.filter_by(username='superadmin').first():
            superadmin = User(
                username='superadmin',
                email='superadmin@forum.com',
                password=generate_password_hash('superadmin123'),
                role='superadmin',
                bio='超级管理员'
            )
            db.session.add(superadmin)
        
        # 创建测试用户
        if not User.query.filter_by(username='testuser').first():
            testuser = User(
                username='testuser',
                email='test@forum.com',
                password=generate_password_hash('test123'),
                role='user',
                bio='测试用户'
            )
            db.session.add(testuser)
        
        db.session.commit()
        print("数据库初始化完成！")
        print("默认账号：")
        print("  管理员: admin / admin123")
        print("  超级管理员: superadmin / superadmin123")
        print("  普通用户: testuser / test123")

# ==================== 启动应用 ====================

if __name__ == '__main__':
    # 确保static和templates目录存在
    os.makedirs('static/css', exist_ok=True)
    os.makedirs('static/img', exist_ok=True)
    os.makedirs('templates', exist_ok=True)
    
    # 初始化数据库
    init_db()
    
    # 启动服务器
    print("\n" + "="*50)
    print("🎀 二次元论坛网站启动中...")
    print("="*50)
    print("访问地址: http://127.0.0.1:5000")
    print("="*50 + "\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
