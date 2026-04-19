import joblib
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, session
from pymongo import MongoClient
from bson import ObjectId
from bson.errors import InvalidId

from decision_engine import decide_leave
from nlp_model import classify_leave_reason

app = Flask(__name__)
app.secret_key = "secret"

# ---------------- DATABASE ----------------
client = MongoClient("mongodb://localhost:27017/")
db = client["leave_management"]

users = db["users"]
employees = db["employees"]
leaves = db["leaves"]

# ---------------- DEFAULT USERS ----------------
default_users = [
    {"username": "admin", "password": "admin123", "role": "manager"},
    {"username": "shalini", "password": "123", "role": "employee"}
]

for u in default_users:
    if users.count_documents({"username": u["username"]}) == 0:
        users.insert_one(u)

# ---------------- LOAD MODEL ----------------
model = joblib.load("model.pkl")

def smart_decision_ml(features):
    try:
        prediction = model.predict([features])[0]
        prob = max(model.predict_proba([features])[0])
    except:
        prediction = "Approved"
        prob = 0.8
    return prediction, prob

# ---------------- AI REASON FUNCTION ----------------
def generate_ai_reason(status, history, duration, last30, continuous):

    if status == "Rejected":

        if last30 > 4:
            return "Leave rejected because you have taken too many leaves in last 30 days."

        if continuous == 1 and duration > 3:
            return "Leave rejected due to continuous long leave."

        if history > 5 and duration > 5:
            return "Leave rejected due to high leave history and long duration."

        return "Leave rejected due to unusual leave pattern."

    return "Leave approved because your leave pattern is normal."

# ---------------- HOME ----------------
@app.route('/')
def home():
    return render_template("index.html")

# ---------------- REGISTER ----------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':

        username = request.form.get('username')
        password = request.form.get('password')
        position = request.form.get('position')
        contact = request.form.get('contact')

        if users.find_one({"username": username}):
            return "User already exists"

        users.insert_one({
            "username": username,
            "password": password,
            "role": "employee"
        })

        employees.insert_one({
            "name": username,
            "position": position or "Not Set",
            "contact": contact or "Not Set"
        })

        return redirect('/login')

    return render_template("register.html")

# ---------------- LOGIN ----------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':

        user = users.find_one({
            "username": request.form.get('username'),
            "password": request.form.get('password')
        })

        if user:
            session['username'] = user['username']
            session['role'] = user['role']

            if user['role'] == "manager":
                return redirect('/manager')
            else:
                return redirect('/dashboard')

        return "Invalid login"

    return render_template("login.html")

# ---------------- LOGOUT ----------------
@app.route('/logout')
def logout():
    session.clear()
    return redirect('/login')

# ---------------- DASHBOARD ----------------
@app.route('/dashboard')
def dashboard():

    if not session.get('username'):
        return redirect('/login')

    emp = employees.find_one({"name": session.get('username')})

    if not emp:
        return redirect('/login')

    data = list(leaves.find({"employee_id": emp["_id"]}))

    for d in data:
        d["_id"] = str(d["_id"])

    return render_template("dashboard.html", leaves=data)

# ---------------- MANAGER ----------------
@app.route('/manager')
def manager_dashboard():

    if not session.get('username'):
        return redirect('/login')

    if session.get('role') != "manager":
        return redirect('/dashboard')

    all_employees = list(employees.find())
    all_leaves = list(leaves.find())

    for emp in all_employees:
        emp["_id"] = str(emp["_id"])

    for lv in all_leaves:
        lv["_id"] = str(lv["_id"])

    return render_template("manager.html",
                           employees=all_employees,
                           leaves=all_leaves)

# ---------------- EMPLOYEES ----------------
@app.route('/employees')
def employees_list():

    if not session.get('username'):
        return redirect('/login')

    all_employees = list(employees.find())

    for emp in all_employees:
        emp["_id"] = str(emp["_id"])

    return render_template("employees.html", employees=all_employees)

# ---------------- EMPLOYEE DETAIL ----------------
@app.route('/employee/<emp_id>')
def employee_detail(emp_id):

    if not session.get('username'):
        return redirect('/login')

    try:
        emp = employees.find_one({"_id": ObjectId(emp_id)})
    except:
        return "Invalid Employee ID"

    if not emp:
        return "Employee not found"

    emp["_id"] = str(emp["_id"])

    return render_template("employee_detail.html", emp=emp)

# ---------------- APPLY LEAVE PAGE ----------------
@app.route('/leave')
def leave():
    if not session.get('username'):
        return redirect('/login')
    return render_template("leave.html")

# ---------------- APPLY LEAVE ----------------
@app.route('/apply_leave', methods=['POST'])
def apply_leave():

    if not session.get('username'):
        return redirect('/login')

    emp = employees.find_one({"name": session.get('username')})

    if not emp:
        return redirect('/login')

    start_date = request.form.get('start_date')
    end_date = request.form.get('end_date')
    reason = request.form.get('reason')

    category, confidence = classify_leave_reason(reason)

    if category is None:
        category = "General"
        confidence = 0.0

    start_dt = datetime.strptime(start_date, "%Y-%m-%d")
    end_dt = datetime.strptime(end_date, "%Y-%m-%d")

    duration = (end_dt - start_dt).days
    history = leaves.count_documents({"employee_id": emp["_id"]})

    last30 = datetime.now() - timedelta(days=30)
    last30_count = leaves.count_documents({
        "employee_id": emp["_id"],
        "start_date": {"$gte": last30.strftime("%Y-%m-%d")}
    })

    prev = leaves.find_one({"employee_id": emp["_id"]}, sort=[("end_date",-1)])

    continuous = 0
    if prev:
        prev_end = datetime.strptime(prev["end_date"], "%Y-%m-%d")
        if (start_dt - prev_end).days <= 1:
            continuous = 1

    is_monday = 1 if start_dt.weekday() == 0 else 0
    is_friday = 1 if start_dt.weekday() == 4 else 0

    status, prob = decide_leave(history, duration, last30_count, continuous, is_monday, is_friday)

    if status is None:
        status, prob = smart_decision_ml([history, duration, last30_count, continuous])

    # 🔥 AI REASON
    ai_reason = generate_ai_reason(status, history, duration, last30_count, continuous)

    leaves.insert_one({
        "employee_id": emp["_id"],
        "start_date": start_date,
        "end_date": end_date,
        "reason": reason,
        "category": category,
        "confidence": round(float(confidence or 0), 2),
        "status": status,
        "probability": round(float(prob), 2),
        "ai_reason": ai_reason
    })

    return redirect('/dashboard')

# ---------------- DECISION ----------------
@app.route('/decision/<leave_id>')
def decision(leave_id):

    try:
        leave = leaves.find_one({"_id": ObjectId(leave_id)})
    except InvalidId:
        return "Invalid Leave ID"

    if not leave:
        return "Leave not found"

    emp = employees.find_one({"_id": leave["employee_id"]})

    leave["_id"] = str(leave["_id"])

    return render_template("decision.html",
                           leave=leave,
                           employee=emp["name"] if emp else "Unknown")

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)