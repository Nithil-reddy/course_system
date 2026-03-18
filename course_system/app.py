from flask import Flask, render_template, request, redirect, session, flash
import mysql.connector

app = Flask(__name__)
app.secret_key = "supersecretkey"

db = mysql.connector.connect(
    host="localhost",
    user="root",
    password="Tiger",
    database="course_system"
)

cursor = db.cursor(dictionary=True)

# ---------------- HOME ----------------
@app.route("/")
def home():
    return render_template("login.html")


# ---------------- SIGNUP ----------------
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        role = request.form["role"]
        full_name = request.form["full_name"]
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        department = request.form["department"]
        year = request.form.get("year")
        dob = request.form.get("dob")

        print(role, full_name, username, email, department, year, dob)

        # Check if username exists
        cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
        if cursor.fetchone():
            return "Username already exists."

        # Check if email exists
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            flash("Username already exists.", "error")
            return redirect("/signup")

        cursor.execute("""
            INSERT INTO users 
            (full_name, username, email, password, role, department, year, dob)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, (full_name, username, email, password, role, department, year, dob))
        db.commit()

        flash("Signup successful! Wait for admin approval.", "success")
        return redirect("/")

    return render_template("signup.html")


# ---------------- LOGIN ----------------
@app.route("/login", methods=["POST"])
def login():
    username = request.form["username"]
    password = request.form["password"]

    cursor.execute("SELECT * FROM users WHERE username=%s", (username,))
    user = cursor.fetchone()

    if not user:
        flash("User not found.", "error")
        return redirect("/")

    if user["password"] != password:
        flash("Incorrect password.", "error")
        return redirect("/")

    if user["status"] != "approved":
        flash("Your account is not approved yet.", "warning")
        return redirect("/")

    session["user_id"] = user["id"]
    session["role"] = user["role"]
    session["username"] = user["username"]

    return redirect(f"/{user['role']}")


# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("SELECT * FROM users WHERE status='pending'")
    pending_users = cursor.fetchall()

    cursor.execute("SELECT * FROM courses")
    courses = cursor.fetchall()

    return render_template("admin_dashboard.html",
                           pending_users=pending_users,
                           courses=courses)


# ---------------- APPROVAL ----------------
@app.route("/approve/<int:user_id>")
def approve_user(user_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("UPDATE users SET status='approved' WHERE id=%s", (user_id,))
    db.commit()
    return redirect("/admin")


@app.route("/reject/<int:user_id>")
def reject_user(user_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("UPDATE users SET status='rejected' WHERE id=%s", (user_id,))
    db.commit()
    return redirect("/admin")


# ---------------- ADD COURSE ----------------
@app.route("/add_course", methods=["POST"])
def add_course():
    if session.get("role") != "admin":
        return redirect("/")

    title = request.form["title"]
    description = request.form["description"]
    template = request.form["template"]
    thumbnail = request.form["thumbnail"]

    cursor.execute("""
        INSERT INTO courses (title, description, template, thumbnail, created_by)
        VALUES (%s,%s,%s,%s,%s)
    """, (title, description, template, thumbnail, session["user_id"]))
    db.commit()

    return redirect("/admin")


# ---------------- COURSE DETAIL (Admin & Student) ----------------
@app.route("/course/<int:course_id>")
def course_detail(course_id):
    if "user_id" not in session:
        return redirect("/")

    cursor.execute("SELECT * FROM courses WHERE id=%s", (course_id,))
    course = cursor.fetchone()

    cursor.execute("SELECT * FROM topics WHERE course_id=%s", (course_id,))
    topics = cursor.fetchall()

    return render_template("course_detail.html",
                           course=course,
                           topics=topics)


@app.route("/edit_course/<int:course_id>", methods=["GET", "POST"])
def edit_course(course_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("SELECT * FROM courses WHERE id=%s", (course_id,))
    course = cursor.fetchone()

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        template = request.form["template"]
        thumbnail = request.form["thumbnail"]

        cursor.execute("""
            UPDATE courses
            SET title=%s, description=%s, template=%s, thumbnail=%s
            WHERE id=%s
        """, (title, description, template, thumbnail, course_id))
        db.commit()

        return redirect(f"/course/{course_id}")

    return render_template("edit_course.html", course=course)


@app.route("/delete_course/<int:course_id>")
def delete_course(course_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("DELETE FROM courses WHERE id=%s", (course_id,))
    db.commit()

    return redirect("/admin")


# ---------------- ADD TOPIC ----------------
@app.route("/add_topic/<int:course_id>", methods=["POST"])
def add_topic(course_id):
    if session.get("role") != "admin":
        return redirect("/")

    title = request.form["title"]
    video_link = request.form["video_link"]
    material_link = request.form["material_link"]

    # Extract YouTube video ID
    video_id = ""

    if "watch?v=" in video_link:
        video_id = video_link.split("watch?v=")[1].split("&")[0]
    elif "youtu.be/" in video_link:
        video_id = video_link.split("youtu.be/")[1].split("?")[0]

    embed_link = f"https://www.youtube.com/embed/{video_id}"

    cursor.execute("""
        INSERT INTO topics (course_id, title, video_link, material_link)
        VALUES (%s,%s,%s,%s)
    """, (course_id, title, embed_link, material_link))
    db.commit()

    return redirect(f"/course/{course_id}")


@app.route("/topic/<int:topic_id>")
def view_topic(topic_id):
    if "user_id" not in session:
        return redirect("/")

    cursor.execute("SELECT * FROM topics WHERE id=%s", (topic_id,))
    topic = cursor.fetchone()

    cursor.execute("SELECT * FROM courses WHERE id=%s", (topic["course_id"],))
    course = cursor.fetchone()

    # Get all topics for sidebar
    cursor.execute("SELECT * FROM topics WHERE course_id=%s",
                   (course["id"],))
    topics = cursor.fetchall()

    return render_template("topic_detail.html",
                           topic=topic,
                           course=course,
                           topics=topics)

@app.route("/edit_topic/<int:topic_id>", methods=["GET", "POST"])
def edit_topic(topic_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("SELECT * FROM topics WHERE id=%s", (topic_id,))
    topic = cursor.fetchone()

    if request.method == "POST":
        title = request.form["title"]
        video_link = request.form["video_link"]
        material_link = request.form["material_link"]

        cursor.execute("""
            UPDATE topics
            SET title=%s, video_link=%s, material_link=%s
            WHERE id=%s
        """, (title, video_link, material_link, topic_id))
        db.commit()

        return redirect(f"/course/{topic['course_id']}")

    return render_template("edit_topic.html", topic=topic)

@app.route("/delete_topic/<int:topic_id>")
def delete_topic(topic_id):
    if session.get("role") != "admin":
        return redirect("/")

    cursor.execute("SELECT course_id FROM topics WHERE id=%s", (topic_id,))
    topic = cursor.fetchone()

    cursor.execute("DELETE FROM topics WHERE id=%s", (topic_id,))
    db.commit()

    return redirect(f"/course/{topic['course_id']}")


# ---------------- STUDENT DASHBOARD ----------------
@app.route("/student")
def student_dashboard():
    if session.get("role") != "student":
        return redirect("/")

    cursor.execute("SELECT * FROM courses")
    courses = cursor.fetchall()

    cursor.execute("SELECT course_id FROM enrollments WHERE student_id=%s",
                   (session["user_id"],))
    enrolled = cursor.fetchall()
    enrolled_ids = [row["course_id"] for row in enrolled]

    return render_template("student_dashboard.html",
                           courses=courses,
                           enrolled_ids=enrolled_ids)


# ---------------- ENROLL ----------------
@app.route("/enroll/<int:course_id>")
def enroll(course_id):
    if session.get("role") != "student":
        return redirect("/")

    cursor.execute("""
        INSERT IGNORE INTO enrollments (student_id, course_id)
        VALUES (%s,%s)
    """, (session["user_id"], course_id))
    db.commit()

    return redirect("/student")


# ---------------- UNENROLL ----------------
@app.route("/unenroll/<int:course_id>")
def unenroll(course_id):
    if session.get("role") != "student":
        return redirect("/")

    cursor.execute("""
        DELETE FROM enrollments
        WHERE student_id=%s AND course_id=%s
    """, (session["user_id"], course_id))
    db.commit()

    return redirect("/student")

@app.route("/profile")
def profile():
    if "user_id" not in session:
        return redirect("/")

    cursor.execute("SELECT * FROM users WHERE id=%s", (session["user_id"],))
    user = cursor.fetchone()

    return render_template("profile.html", user=user)

@app.route("/change_password", methods=["POST"])
def change_password():
    if "user_id" not in session:
        return redirect("/")

    old_password = request.form["old_password"]
    new_password = request.form["new_password"]

    cursor.execute("SELECT password FROM users WHERE id=%s",
                   (session["user_id"],))
    user = cursor.fetchone()

    if user["password"] != old_password:
        return "Old password incorrect."

    cursor.execute("""
        UPDATE users SET password=%s WHERE id=%s
    """, (new_password, session["user_id"]))
    db.commit()

    return redirect("/profile")


# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")
@app.after_request
def add_header(response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


if __name__ == "__main__":
    app.run(debug=True)