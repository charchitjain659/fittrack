from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, date
from fpdf import FPDF
import os

app = Flask(__name__)
app.secret_key = "fittrack_secret_key_2024"
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///fittrack.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# ─── MODELS ───────────────────────────────────────────────────────────────────

class User(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    name       = db.Column(db.String(100), nullable=False)
    email      = db.Column(db.String(120), unique=True, nullable=False)
    password   = db.Column(db.String(200), nullable=False)
    age        = db.Column(db.Integer)
    gender     = db.Column(db.String(10))
    weight     = db.Column(db.Float)
    height     = db.Column(db.Float)
    activity   = db.Column(db.Float, default=1.55)
    goal       = db.Column(db.String(20))   # fatloss | bulking
    workout    = db.Column(db.String(10))   # gym | home
    diet       = db.Column(db.String(10))   # veg | nonveg
    points     = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    logs       = db.relationship("DailyLog", backref="user", lazy=True)

class DailyLog(db.Model):
    id         = db.Column(db.Integer, primary_key=True)
    user_id    = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    log_date   = db.Column(db.Date, default=date.today)
    weight     = db.Column(db.Float)
    water      = db.Column(db.Float)
    calories   = db.Column(db.Integer)
    workout_done = db.Column(db.Boolean, default=False)
    points_earned = db.Column(db.Integer, default=0)

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def calc_metrics(user):
    bmi = user.weight / ((user.height / 100) ** 2)
    if user.gender == "Male":
        bmr = 88.36 + (13.4 * user.weight) + (4.8 * user.height) - (5.7 * user.age)
    else:
        bmr = 447.6 + (9.2 * user.weight) + (3.1 * user.height) - (4.3 * user.age)
    tdee = bmr * user.activity
    goal_cal = tdee - 500 if user.goal == "fatloss" else tdee + 300
    return dict(bmi=round(bmi, 1), bmr=round(bmr), tdee=round(tdee), goal_cal=round(goal_cal))

def bmi_label(bmi):
    if bmi < 18.5: return "Underweight"
    if bmi < 25:   return "Normal"
    if bmi < 30:   return "Overweight"
    return "Obese"

def get_badges(user):
    logs = user.logs
    streak = sum(1 for l in logs if l.workout_done)
    badges = []
    if logs:                                          badges.append(("🌟", "First Log"))
    if streak >= 3:                                   badges.append(("🔥", "3-Day Streak"))
    if streak >= 7:                                   badges.append(("🏆", "7-Day Streak"))
    if any(l.water >= 2.5 for l in logs):            badges.append(("💧", "Hydration Hero"))
    if sum(1 for l in logs if l.workout_done) >= 5:  badges.append(("💪", "5 Workouts"))
    if user.points >= 100:                            badges.append(("⭐", "100 Points"))
    return badges

def smart_adjustment(user):
    logs = sorted(user.logs, key=lambda l: l.log_date)[-3:]
    if len(logs) < 3:
        return "Keep logging to get smart plan adjustments."
    avg_w = sum(l.weight for l in logs) / len(logs)
    if user.goal == "fatloss" and avg_w >= user.weight:
        return "⚠️ Weight not dropping. Reduce carbs by 50g and add 10 min extra cardio daily."
    if user.goal == "bulking" and avg_w <= user.weight:
        return "⚠️ Not gaining mass. Increase calories by 200–300 and add one extra protein meal."
    return "✅ Great progress! Your current plan is working well."

# ─── DATA ─────────────────────────────────────────────────────────────────────

WORKOUT_DATA = {
    "gym_fatloss": [
        ("Day 1","Chest","Bench Press, Incline DB, Decline, Fly, Cable, Machine, Push-ups","30 min brisk walk","Low carbs, high protein"),
        ("Day 2","Back","Lat Pulldown, Row, Deadlift, Cable Row, Straight Arm, Hyperextension","30 min cycling","Add salad + fiber"),
        ("Day 3","Shoulders","OHP, Lateral, Front, Rear Delt, Face Pull, Shrugs","30 min walk","Avoid fried food"),
        ("Day 4","Arms","Curl, Hammer, Concentration, Pushdown, Skull Crusher, Dips","30 min treadmill","High protein"),
        ("Day 5","Legs","Squat, Leg Press, Lunges, Extension, Curl, RDL, Calf","30 min cycling","Control roti/rice"),
        ("Day 6","Core + HIIT","Plank, Crunch, Leg Raise, Russian Twist, Burpees, Climbers","30 min HIIT","Light dinner"),
        ("Day 7","Active Rest","Stretching + walking","20–30 min light","Detox style eating"),
    ],
    "gym_bulking": [
        ("Day 1","Chest","Bench Press, Incline, Decline, Fly, Cable, Machine, Push-ups","20–30 min light","High carbs + protein"),
        ("Day 2","Back","Deadlift, Lat Pulldown, Row, Cable Row, Pull-over, Hyperextension","20–30 min","Add rice + roti"),
        ("Day 3","Shoulders","OHP, DB Press, Lateral, Front, Rear, Face Pull, Shrugs","20 min","Calorie surplus"),
        ("Day 4","Arms","Barbell Curl, DB Curl, Hammer, Pushdown, Skull, Dips","20 min","Protein rich"),
        ("Day 5","Legs","Squat, Leg Press, Lunges, Extension, Curl, RDL, Calf","20 min","Heavy carbs day"),
        ("Day 6","Core","Plank, Leg Raise, Crunch, Twist, Hanging Raise, Abs machine","20 min","Balanced"),
        ("Day 7","Rest","Recovery","Optional walk","High protein"),
    ],
    "home_fatloss": [
        ("Monday","Full Body + Cardio","Jumping jacks (2 min), Squats (3×15), Push-ups (3×10), Plank (3×30 sec), High knees (2 min)","Included","Low cal, high protein"),
        ("Tuesday","Lower Body","Bodyweight squats (4×15), Lunges (3×12 each), Glute bridge (3×15), Wall sit (3×30 sec)","Light walk","Add fiber + salad"),
        ("Wednesday","Cardio + Core","Mountain climbers (3×30 sec), Burpee (3×10), Bicycle crunch (3×15), Plank (3×40 sec)","Included","Control carbs"),
        ("Thursday","Upper Body","Push-ups (4×10), Incline push-ups (3×10), Arm circles (3×20), Plank shoulder taps (3×20)","20 min walk","High protein"),
        ("Friday","HIIT Fat Burn","Jump squats (3×12), High knees (3×30 sec), Burpee (3×10), Mountain climbers (3×30 sec)","Included","Light dinner"),
        ("Saturday","Core + Light Cardio","Leg raises (3×12), Russian twists (3×20), Plank (3×45 sec), Brisk walking 15–20 min","Included","Detox style"),
        ("Sunday","Rest / Active Recovery","Light walking, stretching, or yoga","Optional","Light & clean"),
    ],
    "home_bulking": [
        ("Monday","Chest + Triceps","Push-ups (4×12), Decline push-ups (3×10), Diamond push-ups (3×8), Bench dips (3×10)","Light","High carbs + protein"),
        ("Tuesday","Legs","Bodyweight squats (4×15), Lunges (3×12 each), Bulgarian split squats (3×10), Calf raises (4×20)","Light","Heavy carbs"),
        ("Wednesday","Core","Plank (4×40 sec), Leg raises (3×12), Russian twists (3×20), Bicycle crunch (3×15)","20 min","Balanced"),
        ("Thursday","Back + Biceps","Superman hold (4×30 sec), Doorframe rows (3×10), Towel curls (3×12)","20 min","Protein rich"),
        ("Friday","Full Body","Burpee (3×10), Push-ups (3×12), Squats (3×15), Plank (3×30 sec)","Light","Surplus calories"),
        ("Saturday","Legs + Core","Jump squats (3×12), Glute bridge (3×15), Wall sit (3×45 sec), Plank (3×40 sec)","20 min","High carbs"),
        ("Sunday","Rest","Recovery + stretching","Optional walk","High protein"),
    ],
}

DIET_DATA = {
    "veg_bulking": [
        ("Mon","Oats + milk + banana + peanut butter","Handful almonds","3 roti + dal + paneer sabzi + salad","Banana shake","Paneer curry + rice","Milk"),
        ("Tue","Poha + peanuts + curd","Apple + walnuts","Brown rice + rajma + salad","Peanut chaat","Soya chunk curry + roti","Milk"),
        ("Wed","Besan chilla + paneer stuffing","Fruit smoothie","3 roti + chole + salad","Roasted makhana","Palak paneer + rice","Milk"),
        ("Thu","Upma + veggies + peanuts","Banana","Quinoa + dal + paneer","Peanut butter toast","Mixed veg + tofu","Milk"),
        ("Fri","Smoothie (milk + oats + banana)","Dry fruits","3 roti + dal + sabzi + curd","Sprouts chaat","Paneer tikka + rice","Milk"),
        ("Sat","Idli + sambar + chutney","Coconut water + nuts","Veg pulao + raita","Banana shake","Soya curry + roti","Milk"),
        ("Sun","Aloo paratha (2) + butter + curd","Fruit bowl","Paneer biryani (moderate)","Ice cream (small)","Light khichdi","Milk"),
    ],
    "nonveg_bulking": [
        ("Mon","3 eggs omelette + toast + milk","Banana + peanuts","3 roti + chicken curry + salad","Protein shake / banana shake","Grilled chicken + rice","Milk"),
        ("Tue","Oats + milk + boiled eggs","Apple + almonds","Brown rice + fish curry","Peanut chaat","Egg curry + roti","Milk"),
        ("Wed","Omelette + paratha","Smoothie","3 roti + chicken + sabzi","Boiled eggs (2)","Fish + rice","Milk"),
        ("Thu","Poha + egg whites","Banana","Quinoa + chicken + salad","Peanut butter toast","Grilled chicken","Milk"),
        ("Fri","Smoothie + boiled eggs","Dry fruits","3 roti + egg curry","Sprouts chaat","Chicken curry + rice","Milk"),
        ("Sat","Idli + sambar + omelette","Coconut water + nuts","Chicken pulao + raita","Banana shake","Fish curry + roti","Milk"),
        ("Sun","Chicken sandwich + cheese","Fruit bowl","Chicken biryani (moderate)","Dessert (small)","Light soup + salad","Milk"),
    ],
    "veg_fatloss": [
        ("Mon","Oats + water + berries","Green tea + almonds (5)","2 roti + dal + salad","Sprouts chaat","Palak sabzi + 1 roti","Warm milk"),
        ("Tue","Besan chilla (no oil) + curd","Apple","Brown rice (small) + rajma + salad","Cucumber + lemon","Soya chunks + sabzi","Herbal tea"),
        ("Wed","Poha (less oil) + veggies","Buttermilk","Quinoa + dal + salad","Roasted makhana","Mixed veg + 1 roti","Warm water + jeera"),
        ("Thu","Smoothie: spinach + banana + milk","Walnuts 4–5","2 roti + chana + salad","Green tea","Tofu sabzi + salad","Milk (low fat)"),
        ("Fri","Idli (2) + sambar + less chutney","Fruit (1 cup)","Brown rice + dal + salad","Sprouts","Palak paneer (small) + roti","Warm milk"),
        ("Sat","Upma + veggies (less oil)","Coconut water","Veg soup + 2 roti + salad","Cucumber + carrot sticks","Khichdi (light)","Herbal tea"),
        ("Sun","Moong dal chilla + mint chutney","Apple + green tea","Salad bowl + dal + 1 roti","Roasted chana","Soup + salad (light)","Warm water"),
    ],
    "nonveg_fatloss": [
        ("Mon","2 boiled eggs + toast + green tea","Apple","2 roti + grilled chicken + salad","Boiled egg (1)","Grilled chicken + salad","Warm milk"),
        ("Tue","Oats + water + 2 egg whites","Walnuts 4–5","Brown rice (small) + fish curry + salad","Green tea","Egg bhurji (1 egg) + salad","Herbal tea"),
        ("Wed","Omelette (2 eggs no butter) + toast","Buttermilk","2 roti + chicken + sabzi","Sprouts","Fish (baked) + salad","Warm milk"),
        ("Thu","Poha + boiled egg","Fruit (1 cup)","Quinoa + chicken + salad","Roasted chana","Grilled chicken (small) + salad","Low fat milk"),
        ("Fri","Smoothie + 2 boiled eggs","Green tea + almonds","Brown rice + egg curry + salad","Cucumber + lemon","Chicken soup + salad","Herbal tea"),
        ("Sat","Idli (2) + sambar + omelette (1 egg)","Coconut water","Chicken salad bowl + 1 roti","Boiled egg + tea","Fish + veggies (light)","Warm milk"),
        ("Sun","2 eggs scrambled + toast","Apple + green tea","Chicken broth + salad + 1 roti","Sprouts chaat","Light soup + chicken (small)","Warm water"),
    ],
}

# ─── ROUTES ───────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"]
        if User.query.filter_by(email=email).first():
            flash("Email already registered.", "error")
            return redirect(url_for("register"))
        user = User(
            name     = request.form["name"],
            email    = email,
            password = generate_password_hash(request.form["password"]),
            age      = int(request.form["age"]),
            gender   = request.form["gender"],
            weight   = float(request.form["weight"]),
            height   = float(request.form["height"]),
            activity = float(request.form["activity"]),
            goal     = request.form["goal"],
            workout  = request.form["workout"],
            diet     = request.form["diet"],
        )
        db.session.add(user)
        db.session.commit()
        session["user_id"] = user.id
        return redirect(url_for("dashboard"))
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        user = User.query.filter_by(email=request.form["email"]).first()
        if user and check_password_hash(user.password, request.form["password"]):
            session["user_id"] = user.id
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user = db.session.get(User, session["user_id"])
    metrics = calc_metrics(user)
    key_w = f"{user.workout}_{user.goal}"
    key_d = f"{user.diet}_{user.goal}"
    workout_plan = WORKOUT_DATA.get(key_w, [])
    diet_plan    = DIET_DATA.get(key_d, [])
    logs = sorted(user.logs, key=lambda l: l.log_date)
    badges = get_badges(user)
    adjustment = smart_adjustment(user)
    level = (user.points // 100) + 1
    level_names = {1:"Beginner",2:"Intermediate",3:"Advanced"}
    level_name = level_names.get(level, "Elite")
    log_dates   = [str(l.log_date) for l in logs]
    log_weights = [l.weight for l in logs]
    log_cals    = [l.calories for l in logs]
    return render_template("dashboard.html",
        user=user, metrics=metrics, bmi_label=bmi_label(metrics["bmi"]),
        workout_plan=workout_plan, diet_plan=diet_plan,
        logs=logs, badges=badges, adjustment=adjustment,
        level=level, level_name=level_name,
        log_dates=log_dates, log_weights=log_weights, log_cals=log_cals,
    )

@app.route("/log", methods=["POST"])
def log_day():
    if "user_id" not in session:
        return redirect(url_for("login"))
    user = db.session.get(User, session["user_id"])
    wo = request.form.get("workout_done") == "1"
    water = float(request.form.get("water", 0))
    pts = 10 + (15 if wo else 0) + (5 if water >= 2.5 else 0)
    existing = DailyLog.query.filter_by(user_id=user.id, log_date=date.today()).first()
    if existing:
        existing.weight = float(request.form.get("weight", user.weight))
        existing.water  = water
        existing.calories = int(request.form.get("calories", 0))
        existing.workout_done = wo
        existing.points_earned = pts
    else:
        log = DailyLog(
            user_id      = user.id,
            weight       = float(request.form.get("weight", user.weight)),
            water        = water,
            calories     = int(request.form.get("calories", 0)),
            workout_done = wo,
            points_earned = pts,
        )
        db.session.add(log)
    user.points += pts
    db.session.commit()
    flash(f"✅ Day logged! +{pts} points earned.", "success")
    return redirect(url_for("dashboard"))

@app.route("/report")
def generate_report():
    if "user_id" not in session:
        return redirect(url_for("login"))
    from flask import send_file
    import io
    user = db.session.get(User, session["user_id"])
    metrics = calc_metrics(user)
    logs = sorted(user.logs, key=lambda l: l.log_date)[-7:]
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 12, "FitTrack AI - Weekly Report", ln=True, align="C")
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 8, f"Name: {user.name}  |  Goal: {user.goal.title()}  |  Date: {date.today()}", ln=True, align="C")
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Health Metrics", ln=True)
    pdf.set_font("Helvetica", "", 12)
    pdf.cell(0, 8, f"BMI: {metrics['bmi']} ({bmi_label(metrics['bmi'])})   BMR: {metrics['bmr']} kcal   TDEE: {metrics['tdee']} kcal   Goal Cal: {metrics['goal_cal']} kcal", ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Points & Level", ln=True)
    pdf.set_font("Helvetica", "", 12)
    level = (user.points // 100) + 1
    pdf.cell(0, 8, f"Total Points: {user.points}   Level: {level}", ln=True)
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Last 7 Days Log", ln=True)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(35, 8, "Date", border=1)
    pdf.cell(30, 8, "Weight(kg)", border=1)
    pdf.cell(30, 8, "Water(L)", border=1)
    pdf.cell(35, 8, "Calories", border=1)
    pdf.cell(40, 8, "Workout", border=1, ln=True)
    pdf.set_font("Helvetica", "", 11)
    for l in logs:
        pdf.cell(35, 8, str(l.log_date), border=1)
        pdf.cell(30, 8, str(l.weight), border=1)
        pdf.cell(30, 8, str(l.water), border=1)
        pdf.cell(35, 8, str(l.calories), border=1)
        pdf.cell(40, 8, "Yes" if l.workout_done else "No", border=1, ln=True)
    pdf.ln(6)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 10, "Smart Adjustment", ln=True)
    pdf.set_font("Helvetica", "", 12)
    pdf.multi_cell(0, 8, smart_adjustment(user))
    pdf_bytes = pdf.output()
    return send_file(io.BytesIO(pdf_bytes), mimetype="application/pdf",
                     download_name=f"fittrack_report_{user.name}.pdf", as_attachment=True)

@app.route("/api/logs")
def api_logs():
    if "user_id" not in session:
        return jsonify([])
    user = db.session.get(User, session["user_id"])
    logs = sorted(user.logs, key=lambda l: l.log_date)
    return jsonify([{"date": str(l.log_date), "weight": l.weight,
                     "water": l.water, "calories": l.calories,
                     "workout": l.workout_done} for l in logs])

if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
