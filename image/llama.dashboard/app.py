from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import func, case
from os.path import exists
from faker import Faker

# ------------------------------------------------
# Flask & Database Configuration
# ------------------------------------------------
app = Flask(__name__)
app.config['SEND_FILE_MAX_AGE_DEFAULT'] = 0
app.config['SQLALCHEMY_DATABASE_URI'] = ('mariadb+mariadbconnector://root:password@mariadb:3306/analyse_anonymised')
db = SQLAlchemy(app)

# ------------------------------------------------
# Models
# ------------------------------------------------
class StudentInfo(db.Model):
    id_student = db.Column(db.Integer, primary_key=True)
    code_module = db.Column(db.String(45), db.ForeignKey('courses.code_module'), nullable=True)
    code_presentation = db.Column(db.String(45), db.ForeignKey('courses.code_presentation'), nullable=True)
    gender = db.Column(db.String(3), nullable=True)
    region = db.Column(db.String(45), nullable=True)
    highest_education = db.Column(db.String(45), nullable=True)
    imd_band = db.Column(db.String(45), nullable=True)
    age_band = db.Column(db.String(45), nullable=True)
    num_of_prev_attempts = db.Column(db.Integer, nullable=True)
    studied_credits = db.Column(db.Integer, nullable=True)
    disability = db.Column(db.String(3), nullable=True)
    final_result = db.Column(db.String(45), nullable=True)

class Assessments(db.Model):
    id_assessment = db.Column(db.Integer, primary_key=True)
    code_module = db.Column(db.String(45), db.ForeignKey('courses.code_module'), nullable=True)
    code_presentation = db.Column(db.String(45), db.ForeignKey('courses.code_presentation'), nullable=True)
    assessment_type = db.Column(db.String(45), nullable=True)
    date = db.Column(db.Integer, nullable=True)
    weight = db.Column(db.Float, nullable=True)

class Courses(db.Model):
    code_module = db.Column(db.String(45), primary_key=True)
    code_presentation = db.Column(db.String(45), primary_key=True)
    module_presentation_length = db.Column(db.Integer, nullable=True)

class StudentAssessment(db.Model):
    id_assessment = db.Column(db.Integer, db.ForeignKey('assessments.id_assessment'), primary_key=True)
    id_student = db.Column(db.Integer, db.ForeignKey('student_info.id_student'), primary_key=True)
    date_submitted = db.Column(db.Integer, nullable=True)
    is_banked = db.Column(db.Integer, nullable=False)
    score = db.Column(db.Float, nullable=True)

class StudentRegistration(db.Model):
    id_student = db.Column(db.Integer, db.ForeignKey('student_info.id_student'), primary_key=True)
    code_module = db.Column(db.String(45), db.ForeignKey('courses.code_module'), nullable=True)
    code_presentation = db.Column(db.String(45), db.ForeignKey('courses.code_presentation'), nullable=True)
    date_registration = db.Column(db.Integer, nullable=True)
    date_unregistration = db.Column(db.Integer, nullable=True)

class StudentVle(db.Model):
    __tablename__ = 'student_vle'
    __table_args__ = (
        # index for (code_module, code_presentation, date)
        db.Index('ix_module_pres_date', 'code_module', 'code_presentation', 'date'),
        
        # per-student queries filtering by (id_student, code_module, code_presentation, date):
        db.Index('ix_student_module_pres_date', 'id_student', 'code_module', 'code_presentation', 'date'),
    )

    code_module = db.Column(db.String(45), db.ForeignKey('courses.code_module'), nullable=True)
    code_presentation = db.Column(db.String(45), db.ForeignKey('courses.code_presentation'), nullable=True)
    id_student = db.Column(db.Integer, db.ForeignKey('student_info.id_student'), primary_key=True)
    id_site = db.Column(db.Integer, nullable=False)
    date = db.Column(db.Integer, nullable=True)
    sum_click = db.Column(db.Integer, nullable=True)

class WeeklyClicks(db.Model):
    code_module = db.Column(db.String(45), db.ForeignKey('courses.code_module'), primary_key=True)
    code_presentation = db.Column(db.String(45), db.ForeignKey('courses.code_presentation'), primary_key=True)
    week = db.Column(db.Integer, primary_key=True)
    average_clicks = db.Column(db.Float, nullable=True)

# ------------------------------------------------
# Helper / Data-Access Functions
# ------------------------------------------------
def get_courses():
    """Returns a list of all courses (module/presentation)."""
    courses_query = Courses.query.all()
    return [
        {"code_module": c.code_module, "code_presentation": c.code_presentation}
        for c in courses_query
    ]

def get_student_statistics(course):
    """Returns counts of Distinction, Pass, Fail, and Withdrawn for a given course dict."""
    student_query = StudentInfo.query.filter_by(
        code_module=course["code_module"],
        code_presentation=course["code_presentation"]
    )
    return {
        "distinct_students": student_query.filter_by(final_result="Distinction").count(),
        "pass_students": student_query.filter_by(final_result="Pass").count(),
        "failed_students": student_query.filter_by(final_result="Fail").count(),
        "withdrawn_students": student_query.filter_by(final_result="Withdrawn").count()
    }

fake = Faker()

def get_student_table(selected):
    """Fetches student data along with aggregated TMA scores for a given course."""
    students_subq = StudentInfo.query.filter_by(
        code_module=selected["code_module"],
        code_presentation=selected["code_presentation"]
    ).subquery()

    # Only TMA type assessments
    assessments_subq = Assessments.query.filter_by(
        code_module=selected["code_module"],
        code_presentation=selected["code_presentation"]
        #assessment_type="TMA"
    ).subquery()

    # Group the TMA scores by student
    student_assessment_score = db.session.query(
        StudentAssessment,
        func.group_concat(StudentAssessment.score).label('result')
    ).join(assessments_subq, StudentAssessment.id_assessment == assessments_subq.c.id_assessment)\
     .group_by(StudentAssessment.id_student).subquery()

    # Join everything
    results = db.session.query(
        students_subq.c.id_student,
        students_subq.c.gender,
        students_subq.c.region,
        students_subq.c.highest_education,
        student_assessment_score.c.result,
        students_subq.c.final_result
    ).join(
        student_assessment_score, student_assessment_score.c.id_student == students_subq.c.id_student
    ).all()

    # Process results: convert gender and add a random name.
    results_with_names = []
    for r in results:
        if r.gender == 'M':
            random_name = fake.name_male()
        else:
            random_name = fake.name_female()

        results_with_names.append({
            'id_student': r.id_student,
            'name': random_name,
            'gender': r.gender,
            'region': r.region,
            'highest_education': r.highest_education,
            'result': r.result,
            'final_result': r.final_result
        })

    return results_with_names

def get_engagement_data(selected):
    # Instead of grouping on student_vle, just select from weekly_clicks
    rows = db.session.query(
        WeeklyClicks.week,
        WeeklyClicks.average_clicks
    ).filter(
        WeeklyClicks.code_module == selected["code_module"],
        WeeklyClicks.code_presentation == selected["code_presentation"]
    ).order_by(WeeklyClicks.week).all()

    labels = [row.week for row in rows]
    data = [round(row.average_clicks, 2) for row in rows]
    return {"labels": labels, "data": data}

def get_student_engagement(id_student, code_module, code_presentation):
    """
    Returns weekly sum_click data for a particular student in a course.
    Only considers days >= 0.
    """
    weekly_clicks = (
        db.session.query(
            func.floor(StudentVle.date / 7).label('week'),
            func.sum(StudentVle.sum_click).label('total_clicks')
        )
        .filter(
            StudentVle.id_student == id_student,
            StudentVle.code_module == code_module,
            StudentVle.code_presentation == code_presentation,
            StudentVle.date >= 0
        )
        .group_by('week')
        .order_by('week')
        .all()
    )

    weeks = [int(row.week) for row in weekly_clicks]
    clicks = [int(row.total_clicks) if row.total_clicks else 0 for row in weekly_clicks]

    if not weeks:
        return {"labels": [], "data": []}

    min_week, max_week = min(weeks), max(weeks)
    full_weeks = list(range(min_week, max_week + 1))

    # Fill missing weeks with zero
    filled_data = [
        (week, clicks[weeks.index(week)] if week in weeks else 0)
        for week in full_weeks
    ]
    filled_weeks = [week for week, _ in filled_data]
    filled_clicks = [click for _, click in filled_data]

    return {"labels": filled_weeks, "data": filled_clicks}

def get_timeline_data(id_student, code_module, code_presentation):
    """
    Returns cutoff dates and submission dates for TMA-like assessments
    to display a timeline of due vs. submitted times.
    """
    # All assessments
    assessments = db.session.query(
        Assessments.id_assessment,
        Assessments.assessment_type,
        Assessments.date,
    ).filter(
        Assessments.code_module == code_module,
        Assessments.code_presentation == code_presentation
    ).all()

    submissions = db.session.query(
        StudentAssessment.id_assessment,
        StudentAssessment.date_submitted
    ).filter(
        StudentAssessment.id_student == id_student
    ).all()

    # Filter out exam-type
    filtered_assessments = [
        a for a in assessments if a.assessment_type.lower() != 'exam'
    ]

    submission_data = []
    cutoff_data = []
    for a in filtered_assessments:
        submission = next(
            (sub for sub in submissions if sub.id_assessment == a.id_assessment),
            None
        )
        submission_data.append({
            "id_assessment": a.id_assessment,
            "assessment": a.assessment_type,
            "date_submitted": submission.date_submitted if submission else None,
        })
        cutoff_data.append({
            "id_assessment": a.id_assessment,
            "assessment": a.assessment_type,
            "date": a.date,
        })

    return {"submission_data": submission_data, "cutoff_data": cutoff_data}

def get_student_assessments(id_student, code_module, code_presentation):
    """Fetches assessments and student scores for a particular student in a given course."""
    assessments = (
        db.session.query(
            Assessments.assessment_type,
            StudentAssessment.score,
            Assessments.id_assessment
        )
        .join(StudentAssessment, Assessments.id_assessment == StudentAssessment.id_assessment)
        .filter(
            StudentAssessment.id_student == id_student,
            Assessments.code_module == code_module,
            Assessments.code_presentation == code_presentation,
            func.lower(Assessments.assessment_type) != 'exam'
        )
        .order_by(Assessments.id_assessment)
        .all()
    )

    assessment_labels = [f"{a[2]} ({a[0]})" for a in assessments]
    student_scores = [a[1] for a in assessments]

    return {
        "labels": assessment_labels,
        "data": student_scores,
    }

def get_average_scores(selected):
    """Returns the average score per assessment for the selected course."""
    assessments = (
        Assessments.query.filter_by(
            code_module=selected["code_module"],
            code_presentation=selected["code_presentation"]
        )
        .filter(func.lower(Assessments.assessment_type) != 'exam')
        .order_by(Assessments.id_assessment)
        .all()
    )

    scores = []
    labels = []
    for assessment in assessments:
        avg_score = db.session.query(
            func.avg(StudentAssessment.score)
        ).filter_by(id_assessment=assessment.id_assessment).scalar()
        scores.append(avg_score if avg_score else 0)
        labels.append(f"{assessment.id_assessment} ({assessment.assessment_type})")

    return {"labels": labels, "data": scores}

def get_registration_trend(selected):
    """
    Returns registration and unregistration trends (count of registrations/unregistrations per week).
    """
    # Registrations
    registrations = (
        db.session.query(
            func.floor(StudentRegistration.date_registration / 7).label("week"),
            func.count(StudentRegistration.id_student).label("count")
        )
        .filter(
            StudentRegistration.date_registration.isnot(None),
            StudentRegistration.code_module == selected["code_module"],
            StudentRegistration.code_presentation == selected["code_presentation"]
        )
        .group_by(func.floor(StudentRegistration.date_registration / 7))
        .all()
    )

    # Unregistrations
    unregistrations = (
        db.session.query(
            func.floor(StudentRegistration.date_unregistration / 7).label("week"),
            func.count(StudentRegistration.id_student).label("count")
        )
        .filter(
            StudentRegistration.date_unregistration.isnot(None),
            StudentRegistration.code_module == selected["code_module"],
            StudentRegistration.code_presentation == selected["code_presentation"]
        )
        .group_by(func.floor(StudentRegistration.date_unregistration / 7))
        .all()
    )

    # Convert to list of (week, count)
    registrations = [(r.week, r.count) for r in registrations if r.week is not None]
    unregistrations = [(u.week, u.count) for u in unregistrations if u.week is not None]

    all_weeks = sorted({r[0] for r in registrations} | {u[0] for u in unregistrations})
    if not all_weeks:
        return {"labels": [], "registrations": [], "unregistrations": []}

    registration_counts = {week: 0 for week in all_weeks}
    unregistration_counts = {week: 0 for week in all_weeks}

    for week, count in registrations:
        registration_counts[week] = count
    for week, count in unregistrations:
        unregistration_counts[week] = count

    return {
        "labels": all_weeks,
        "registrations": [registration_counts[w] for w in all_weeks],
        "unregistrations": [unregistration_counts[w] for w in all_weeks],
    }

def get_assessments(selected):
    """Returns a list of assessment IDs and info for the selected course."""
    assessments = (
        db.session.query(
            Assessments.id_assessment,
            Assessments.assessment_type,
            Assessments.date,
            Assessments.weight
        )
        .filter(
            Assessments.code_module == selected["code_module"],
            Assessments.code_presentation == selected["code_presentation"]
        )
        .all()
    )
    return [
        {"id": a.id_assessment, "name": a.assessment_type, "date": a.date, "weight": a.weight}
        for a in assessments
    ]

# ------------------------------------------------
# Routes
# ------------------------------------------------
@app.route('/')
def home():
    """Landing page: shows overall stats and a list of courses."""
    courses = get_courses()
    total_modules = len(courses)
    total_students = StudentInfo.query.count()

    return render_template(
        'index.html',
        courses=courses,
        total_modules=total_modules,
        total_students=total_students
    )

@app.route('/api/student_count/<year_filter>')
def student_count_api(year_filter):
    """
    Returns JSON with the number of students grouped by course (module/presentation),
    filtered by the given year (e.g., '2013J').
    """
    data = (
        db.session.query(
            StudentInfo.code_module,
            StudentInfo.code_presentation,
            func.count(StudentInfo.id_student).label('student_count')
        )
        .filter(StudentInfo.code_presentation.like(f"%{year_filter}%"))
        .group_by(StudentInfo.code_module, StudentInfo.code_presentation)
        .all()
    )

    modules = [f"{d.code_module} {d.code_presentation}" for d in data]
    student_counts = [d.student_count for d in data]

    return jsonify({"modules": modules, "student_counts": student_counts})

@app.route('/api/student_fail_rate/<year_filter>')
def student_fail_rate_api(year_filter):
    """
    Returns JSON with the percentage of students who have failed in a course 
    (module/presentation), filtered by the given year.
    """
    data = (
        db.session.query(
            StudentInfo.code_module,
            StudentInfo.code_presentation,
            func.count(StudentInfo.id_student).label('total_count'),
            func.sum(
                case((StudentInfo.final_result == "Fail", 1), else_=0)
            ).label('failed_count')
        )
        .filter(StudentInfo.code_presentation.like(f"%{year_filter}%"))
        .group_by(StudentInfo.code_module, StudentInfo.code_presentation)
        .all()
    )

    modules = []
    failed_percentages = []
    for entry in data:
        total = entry.total_count
        fails = entry.failed_count
        percentage = ((fails / total) * 100) if total else 0

        modules.append(f"{entry.code_module} {entry.code_presentation}")
        failed_percentages.append(percentage)

    return jsonify({
        "modules": modules,
        "failed_percentages": failed_percentages
    })


@app.route('/module/<code_module>/<code_presentation>')
def module_page(code_module, code_presentation):
    """Displays a module-specific page with statistics, engagement, etc."""
    selected = {"code_module": code_module, "code_presentation": code_presentation}
    courses = get_courses()

    # Student stats
    student_stats = get_student_statistics(selected)
    # Average scores
    average_scores = get_average_scores(selected)
    # Engagement
    engagement_data = get_engagement_data(selected)
    # Registration/unregistration trend
    trend_data = get_registration_trend(selected)
    # Assessments
    assessments = get_assessments(selected)

    return render_template(
        'module.html',
        student_stats=student_stats,
        code_module=code_module,
        code_presentation=code_presentation,
        engagement_data=engagement_data,
        average_scores=average_scores,
        trend_data=trend_data,
        assessments=assessments,
        courses=courses
    )

@app.route('/api/assessment_submissions/<int:id_assessment>')
def assessment_submissions_api(id_assessment):
    """
    Returns submission counts per day for a given assessment,
    filling in missing days between the first and last submission
    with a count of 0.
    """
    submission_data = (
        db.session.query(
            StudentAssessment.date_submitted,
            func.count(StudentAssessment.id_student)
        )
        .filter(StudentAssessment.id_assessment == id_assessment)
        .group_by(StudentAssessment.date_submitted)
        .order_by(StudentAssessment.date_submitted)
        .all()
    )

    # If there's no submission data, return empty lists
    if not submission_data:
        return jsonify({"labels": [], "data": []})

    # Create a dictionary mapping each day to its submission count.
    submission_dict = {entry.date_submitted: entry[1] for entry in submission_data}

    # Determine the first and last day with a submission.
    min_day = min(submission_dict.keys())
    max_day = max(submission_dict.keys())

    # Generate a complete list of days (labels) from min_day to max_day.
    labels = list(range(min_day, max_day + 1))
    
    # For each day, get the submission count, defaulting to 0 if the day is missing.
    data = [submission_dict.get(day, 0) for day in labels]

    return jsonify({"labels": labels, "data": data})

@app.route('/students/<code_module>/<code_presentation>')
def students_page(code_module, code_presentation):
    """Displays the list of students for a given module/presentation."""
    selected = {"code_module": code_module, "code_presentation": code_presentation}
    students = get_student_table(selected)
    courses = get_courses()

    return render_template(
        'students.html',
        code_module=code_module,
        code_presentation=code_presentation,
        students=students,
        courses=courses
    )

@app.route('/student/<int:id_student>/<code_module>/<code_presentation>')
def student_detail(id_student, code_module, code_presentation):
    """Displays a detailed page for a single student (engagement, timeline, scores, etc.)."""
    student = StudentInfo.query.filter_by(
        id_student=id_student,
        code_module=code_module,
        code_presentation=code_presentation
    ).first()
    #students = get_student_table({"code_module": code_module, "code_presentation": code_presentation})
    courses = get_courses()
    # Fetch student assessments
    student_assessment_data = get_student_assessments(id_student, code_module, code_presentation)
    # Fetch average scores for the module
    selected = {"code_module": code_module, "code_presentation": code_presentation}
    average_scores = get_average_scores(selected)
    # Student-specific engagement data
    engagement_data = get_student_engagement(id_student, code_module, code_presentation)
    # Timeline data
    timeline_data = get_timeline_data(id_student, code_module, code_presentation)

    average_engagement_data = get_engagement_data(selected)

    return render_template(
        'student_detail.html',
        student=student,
        #students=students,
        student_assessment_data=student_assessment_data,
        engagement_data=engagement_data,
        average_scores=average_scores,
        code_module=code_module,
        code_presentation=code_presentation,
        timeline_data=timeline_data,
        courses=courses,
        average_engagement_data=average_engagement_data
    )
