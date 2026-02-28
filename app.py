import csv
import os
from io import StringIO
from flask import Flask, render_template, request, redirect, url_for, flash, Response
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "lightning_vms_ultra_secure_key_2026"

# Database Configuration
basedir = os.path.abspath(os.path.dirname(__file__))
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(basedir, 'vms_enterprise.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# Login Manager Configuration
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# --- DATABASE MODELS ---

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)

class Vendor(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(50))
    status = db.Column(db.String(20), default="Pending")

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Initialize DB and Create Default Admin
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        # Default Login: admin / admin123
        hashed_pw = generate_password_hash('admin123', method='pbkdf2:sha256')
        admin = User(username='admin', password=hashed_pw)
        db.session.add(admin)
        db.session.commit()

# --- ROUTES ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username']).first()
        if user and check_password_hash(user.password, request.form['password']):
            login_user(user)
            return redirect(url_for('index'))
        flash("Invalid login credentials.", "danger")
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

@app.route('/')
@login_required
def index():
    search_query = request.args.get('search')
    if search_query:
        vendors = Vendor.query.filter(
            (Vendor.name.contains(search_query)) | (Vendor.category.contains(search_query))
        ).all()
    else:
        vendors = Vendor.query.all()
    
    stats = {
        "total": len(vendors),
        "pending": len([v for v in vendors if v.status == "Pending"]),
        "active": len([v for v in vendors if v.status == "Active"])
    }
    return render_template('index.html', vendors=vendors, stats=stats)

@app.route('/add', methods=['POST'])
@login_required
def add():
    new_v = Vendor(
        name=request.form['name'],
        email=request.form['email'],
        category=request.form['category']
    )
    db.session.add(new_v)
    db.session.commit()
    flash(f"Vendor {new_v.name} onboarded.", "success")
    return redirect(url_for('index'))

@app.route('/approve/<int:id>')
@login_required
def approve(id):
    vendor = Vendor.query.get_or_404(id)
    vendor.status = "Active"
    db.session.commit()
    flash(f"{vendor.name} approved.", "info")
    return redirect(url_for('index'))

@app.route('/delete/<int:id>')
@login_required
def delete(id):
    vendor = Vendor.query.get_or_404(id)
    name = vendor.name
    db.session.delete(vendor)
    db.session.commit()
    flash(f"Vendor {name} deleted.", "danger")
    return redirect(url_for('index'))

@app.route('/export')
@login_required
def export_csv():
    vendors = Vendor.query.all()
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['ID', 'Name', 'Email', 'Category', 'Status'])
    for v in vendors:
        cw.writerow([v.id, v.name, v.email, v.category, v.status])
    output = si.getvalue()
    return Response(output, mimetype="text/csv", headers={"Content-disposition": "attachment; filename=VMS_Report.csv"})

if __name__ == '__main__':
    app.run(debug=True)
