from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    session,
    send_file
)
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from sqlalchemy.engine import URL
from sqlalchemy import func
from datetime import date, time, datetime, timedelta
import csv
from io import StringIO
from flask import Response
import uuid
import io
import qrcode
import razorpay
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4


from database import db, login_manager


# ============================================================
# CREATE FLASK APPLICATION
# ============================================================

app = Flask(__name__)

app.config["SECRET_KEY"] = "bookmyshow_secret_key"
# ============================================================
# RAZORPAY CONFIGURATION
# ============================================================

import os
from dotenv import load_dotenv

load_dotenv()

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

razorpay_client = razorpay.Client(
    auth=(
        RAZORPAY_KEY_ID,
        RAZORPAY_KEY_SECRET
    )
)


# ============================================================
# MYSQL DATABASE CONFIGURATION
# ============================================================

# IMPORTANT:
# Replace YOUR_MYSQL_PASSWORD with the password that worked
# in your MySQL Command Line.
#
# Do NOT send your password to anyone.

app.config["SQLALCHEMY_DATABASE_URI"] = URL.create(
    drivername="mysql+pymysql",
    username="root",
    password="Yashu@2004",
    host="localhost",
    database="bookmyshow"
)

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False


# ============================================================
# INITIALISE DATABASE AND LOGIN MANAGER
# ============================================================

db.init_app(app)
login_manager.init_app(app)

login_manager.login_view = "login"
login_manager.login_message = "Please sign in to continue."
login_manager.login_message_category = "warning"


# ============================================================
# IMPORT MODELS
# ============================================================

from models import (
    User,
    Movie,
    Theatre,
    Show,
    Seat,
    Booking,
    Review,
    Wishlist
)
import os
import io
import uuid
import qrcode

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    Image
)

# ============================================================
# FLASK-LOGIN USER LOADER
# ============================================================

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ============================================================
# HOME PAGE - MOVIE DISCOVERY
# ============================================================

@app.route("/")
def home():

    # --------------------------------------------------------
    # GET FILTER VALUES
    # --------------------------------------------------------

    search = request.args.get("search", "").strip()
    genre = request.args.get("genre", "").strip()
    language = request.args.get("language", "").strip()
    city = request.args.get("city", "").strip()
    theatre_id = request.args.get("theatre", "").strip()
    release_date = request.args.get("release_date", "").strip()
    min_rating = request.args.get("min_rating", "").strip()
    show_time = request.args.get("show_time", "").strip()
    max_price = request.args.get("max_price", "").strip()

    sort = request.args.get(
        "sort",
        "rating"
    )

    page = request.args.get(
        "page",
        1,
        type=int
    )

    if page < 1:
        page = 1

    per_page = 8

    # --------------------------------------------------------
    # BASE QUERY
    # --------------------------------------------------------

    query = (
        Movie.query
        .outerjoin(
            Show,
            Show.movie_id == Movie.id
        )
        .outerjoin(
            Theatre,
            Theatre.id == Show.theatre_id
        )
        .outerjoin(
            Booking,
            Booking.show_id == Show.id
        )
    )

    # --------------------------------------------------------
    # SEARCH BY MOVIE TITLE
    # --------------------------------------------------------

    if search:

        query = query.filter(
            Movie.title.ilike(
                f"%{search}%"
            )
        )

    # --------------------------------------------------------
    # GENRE
    # --------------------------------------------------------

    if genre:

        query = query.filter(
            Movie.genre.ilike(
                f"%{genre}%"
            )
        )

    # --------------------------------------------------------
    # LANGUAGE
    # --------------------------------------------------------

    if language:

        query = query.filter(
            Movie.language.ilike(
                f"%{language}%"
            )
        )

    # --------------------------------------------------------
    # CITY
    # --------------------------------------------------------

    if city:

        query = query.filter(
            Theatre.city.ilike(
                f"%{city}%"
            )
        )

    # --------------------------------------------------------
    # THEATRE
    # --------------------------------------------------------

    if theatre_id:

        try:

            query = query.filter(
                Theatre.id == int(theatre_id)
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # RELEASE DATE
    # --------------------------------------------------------

    if release_date:

        try:

            selected_date = date.fromisoformat(
                release_date
            )

            query = query.filter(
                Movie.release_date == selected_date
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # MINIMUM RATING
    # --------------------------------------------------------

    if min_rating:

        try:

            query = query.filter(
                Movie.rating >= float(min_rating)
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # SHOW TIME
    # --------------------------------------------------------

    if show_time:

        try:

            selected_time = time.fromisoformat(
                show_time
            )

            query = query.filter(
                Show.show_time >= selected_time
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # MAXIMUM TICKET PRICE
    # --------------------------------------------------------

    if max_price:

        try:

            query = query.filter(
                Show.price <= float(max_price)
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # GROUP BY MOVIE
    # --------------------------------------------------------

    query = query.group_by(
        Movie.id
    )

    # --------------------------------------------------------
    # SORTING
    # --------------------------------------------------------

    if sort == "newest":

        query = query.order_by(
            Movie.release_date.desc()
        )

    elif sort == "price_low":

        query = query.order_by(
            func.min(
                Show.price
            ).asc()
        )

    elif sort == "price_high":

        query = query.order_by(
            func.max(
                Show.price
            ).desc()
        )

    elif sort == "popularity":

        query = query.order_by(
            func.count(
                Booking.id
            ).desc()
        )

    elif sort == "title":

        query = query.order_by(
            Movie.title.asc()
        )

    else:

        query = query.order_by(
            Movie.rating.desc()
        )

    # --------------------------------------------------------
    # TOTAL MATCHING MOVIES
    # --------------------------------------------------------

    count_query = (
        query
        .with_entities(Movie.id)
        .subquery()
    )

    total_movies = db.session.query(
        func.count()
    ).select_from(
        count_query
    ).scalar()

    total_movies = total_movies or 0

    # --------------------------------------------------------
    # PAGINATION
    # --------------------------------------------------------

    total_pages = max(
        1,
        (total_movies + per_page - 1) // per_page
    )

    if page > total_pages:
        page = total_pages

    movies = (
        query
        .offset(
            (page - 1) * per_page
        )
        .limit(
            per_page
        )
        .all()
    )

    # --------------------------------------------------------
    # GENRE OPTIONS
    # --------------------------------------------------------

    genres = [
        row[0]
        for row in db.session.query(
            Movie.genre
        )
        .filter(
            Movie.genre.isnot(None)
        )
        .distinct()
        .order_by(
            Movie.genre.asc()
        )
        .all()
    ]

    # --------------------------------------------------------
    # LANGUAGE OPTIONS
    # --------------------------------------------------------

    languages = [
        row[0]
        for row in db.session.query(
            Movie.language
        )
        .filter(
            Movie.language.isnot(None)
        )
        .distinct()
        .order_by(
            Movie.language.asc()
        )
        .all()
    ]

    # --------------------------------------------------------
    # THEATRES
    # --------------------------------------------------------

    theatres = Theatre.query.order_by(
        Theatre.name.asc()
    ).all()

    # --------------------------------------------------------
    # PAGINATION DATA
    # --------------------------------------------------------

    pagination = {
        "page": page,
        "per_page": per_page,
        "total": total_movies,
        "pages": total_pages,
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "prev_num": page - 1,
        "next_num": page + 1
    }

    # --------------------------------------------------------
    # RECOMMENDED FOR YOU
    # --------------------------------------------------------

    recommended_movies = []

    if current_user.is_authenticated:

        booked_movie_ids = []

        for booking in current_user.bookings:

            if (
                booking.show
                and booking.show.movie_id
            ):

                booked_movie_ids.append(
                    booking.show.movie_id
                )

        booked_movie_ids = list(
            set(booked_movie_ids)
        )

        if booked_movie_ids:

            booked_movies = Movie.query.filter(
                Movie.id.in_(
                    booked_movie_ids
                )
            ).all()

            preferred_genres = list({
                movie.genre
                for movie in booked_movies
                if movie.genre
            })

            preferred_languages = list({
                movie.language
                for movie in booked_movies
                if movie.language
            })

            recommendation_query = Movie.query.filter(
                ~Movie.id.in_(
                    booked_movie_ids
                )
            )

            if preferred_genres:

                recommendation_query = (
                    recommendation_query.filter(
                        Movie.genre.in_(
                            preferred_genres
                        )
                    )
                )

            elif preferred_languages:

                recommendation_query = (
                    recommendation_query.filter(
                        Movie.language.in_(
                            preferred_languages
                        )
                    )
                )

            recommended_movies = (
                recommendation_query
                .order_by(
                    Movie.rating.desc()
                )
                .limit(5)
                .all()
            )

    # --------------------------------------------------------
    # RENDER HOME
    # --------------------------------------------------------

    return render_template(
        "index.html",

        movies=movies,

        search=search,

        genres=genres,

        languages=languages,

        theatres=theatres,

        recommended_movies=recommended_movies,

        pagination=pagination,

        total_movies=total_movies,

        selected_genre=genre,

        selected_language=language,

        selected_city=city,

        selected_theatre=theatre_id,

        selected_release_date=release_date,

        selected_rating=min_rating,

        selected_show_time=show_time,

        selected_max_price=max_price,

        selected_sort=sort
    )
# ============================================================
# ADMIN - USER MANAGEMENT
# ============================================================
@app.route("/admin/movies")
@login_required
def admin_movies():

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    movies = Movie.query.order_by(
        Movie.release_date.desc(),
        Movie.created_at.desc()
    ).all()

    return render_template(
        "admin_movies.html",
        movies=movies
    )


# ============================================================
# ADMIN - ADD MOVIE
# ============================================================

@app.route("/admin/movies/add", methods=["GET", "POST"])
@login_required
def admin_add_movie():

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        genre = request.form.get("genre", "").strip()
        language = request.form.get("language", "").strip()
        description = request.form.get("description", "").strip()
        duration = request.form.get("duration")
        rating = request.form.get("rating")
        release_date = request.form.get("release_date")
        trailer_url = request.form.get("trailer_url", "").strip()
        age_certification = request.form.get(
            "age_certification",
            ""
        ).strip()

        # ----------------------------------------
        # VALIDATION
        # ----------------------------------------

        if not title:
            flash("Movie title is required.", "danger")
            return redirect(url_for("admin_add_movie"))

        # ----------------------------------------
        # CONVERT VALUES
        # ----------------------------------------

        try:
            duration_value = int(duration) if duration else None
        except ValueError:
            duration_value = None

        try:
            rating_value = float(rating) if rating else 0
        except ValueError:
            rating_value = 0

        release_date_value = None

        if release_date:
            try:
                release_date_value = datetime.strptime(
                    release_date,
                    "%Y-%m-%d"
                ).date()
            except ValueError:
                flash(
                    "Invalid release date.",
                    "danger"
                )
                return redirect(
                    url_for("admin_add_movie")
                )

        # ----------------------------------------
        # POSTER
        # ----------------------------------------

        poster_file = request.files.get("poster")

        poster_filename = None

        if poster_file and poster_file.filename:

            from werkzeug.utils import secure_filename

            poster_filename = secure_filename(
                poster_file.filename
            )

            poster_path = os.path.join(
                app.root_path,
                "static",
                "posters",
                poster_filename
            )

            poster_file.save(poster_path)

        # ----------------------------------------
        # CREATE MOVIE
        # ----------------------------------------

        movie = Movie(
            title=title,
            genre=genre,
            language=language,
            description=description,
            duration=duration_value,
            rating=rating_value,
            release_date=release_date_value,
            poster=poster_filename,
            trailer_url=trailer_url,
            age_certification=age_certification
        )

        db.session.add(movie)
        db.session.commit()

        flash(
            f"Movie '{title}' added successfully!",
            "success"
        )

        return redirect(
            url_for("admin_movies")
        )

    return render_template(
        "admin_movie_form.html",
        movie=None
    )


# ============================================================
# ADMIN - EDIT MOVIE
# ============================================================

@app.route(
    "/admin/movies/edit/<int:movie_id>",
    methods=["GET", "POST"]
)
@login_required
def admin_edit_movie(movie_id):

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    movie = Movie.query.get_or_404(movie_id)

    if request.method == "POST":

        movie.title = request.form.get(
            "title",
            ""
        ).strip()

        movie.genre = request.form.get(
            "genre",
            ""
        ).strip()

        movie.language = request.form.get(
            "language",
            ""
        ).strip()

        movie.description = request.form.get(
            "description",
            ""
        ).strip()

        movie.trailer_url = request.form.get(
            "trailer_url",
            ""
        ).strip()

        movie.age_certification = request.form.get(
            "age_certification",
            ""
        ).strip()

        duration = request.form.get("duration")
        rating = request.form.get("rating")
        release_date = request.form.get("release_date")

        # ----------------------------------------
        # DURATION
        # ----------------------------------------

        try:
            movie.duration = (
                int(duration)
                if duration
                else None
            )
        except ValueError:
            movie.duration = None

        # ----------------------------------------
        # RATING
        # ----------------------------------------

        try:
            movie.rating = (
                float(rating)
                if rating
                else 0
            )
        except ValueError:
            movie.rating = 0

        # ----------------------------------------
        # RELEASE DATE
        # ----------------------------------------

        if release_date:

            try:
                movie.release_date = datetime.strptime(
                    release_date,
                    "%Y-%m-%d"
                ).date()

            except ValueError:

                flash(
                    "Invalid release date.",
                    "danger"
                )

                return redirect(
                    url_for(
                        "admin_edit_movie",
                        movie_id=movie.id
                    )
                )

        else:

            movie.release_date = None

        # ----------------------------------------
        # NEW POSTER
        # ----------------------------------------

        poster_file = request.files.get("poster")

        if poster_file and poster_file.filename:

            from werkzeug.utils import secure_filename

            poster_filename = secure_filename(
                poster_file.filename
            )

            poster_path = os.path.join(
                app.root_path,
                "static",
                "posters",
                poster_filename
            )

            poster_file.save(poster_path)

            movie.poster = poster_filename

        db.session.commit()

        flash(
            f"Movie '{movie.title}' updated successfully!",
            "success"
        )

        return redirect(
            url_for("admin_movies")
        )

    return render_template(
        "admin_movie_form.html",
        movie=movie
    )


# ============================================================
# ADMIN - DELETE MOVIE
# ============================================================

@app.route(
    "/admin/movies/delete/<int:movie_id>",
    methods=["POST"]
)
@login_required
def admin_delete_movie(movie_id):

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    movie = Movie.query.get_or_404(movie_id)

    movie_title = movie.title

    db.session.delete(movie)
    db.session.commit()

    flash(
        f"Movie '{movie_title}' deleted successfully!",
        "success"
    )

    return redirect(
        url_for("admin_movies")
    )

    # Change this to your admin email
    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    users = User.query.order_by(
        User.created_at.desc()
    ).all()

    return render_template(
        "admin_users.html",
        users=users
    )
# ============================================================
# ADMIN - MOVIE MANAGEMENT
# ============================================================




# ============================================================
# ADMIN - EDIT MOVIE
# ============================================================


    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    movie = Movie.query.get_or_404(
        movie_id
    )

    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()

        if not title:
            flash(
                "Movie title is required.",
                "danger"
            )

            return redirect(
                url_for(
                    "admin_edit_movie",
                    movie_id=movie_id
                )
            )

        movie.title = title

        movie.description = request.form.get(
            "description"
        )

        movie.genre = request.form.get(
            "genre"
        )

        movie.language = request.form.get(
            "language"
        )

        movie.duration = int(
            request.form.get(
                "duration"
            ) or 0
        )

        movie.rating = float(
            request.form.get(
                "rating"
            ) or 0
        )

        movie.poster = request.form.get(
            "poster"
        )

        movie.trailer_url = request.form.get(
            "trailer_url"
        )

        movie.age_certification = request.form.get(
            "age_certification"
        )

        release_date = request.form.get(
            "release_date"
        )

        if release_date:

            from datetime import datetime

            movie.release_date = datetime.strptime(
                release_date,
                "%Y-%m-%d"
            ).date()

        else:

            movie.release_date = None

        db.session.commit()

        flash(
            "Movie updated successfully!",
            "success"
        )

        return redirect(
            url_for("admin_movies")
        )

    return render_template(
        "admin_movie_form.html",
        movie=movie
    )


# ============================================================
# ADMIN - DELETE MOVIE
# ============================================================

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    movie = Movie.query.get_or_404(
        movie_id
    )

    # Don't delete a movie that already has shows
    if movie.shows:

        flash(
            "Cannot delete this movie because shows are already scheduled for it.",
            "danger"
        )

        return redirect(
            url_for("admin_movies")
        )

    db.session.delete(movie)
    db.session.commit()

    flash(
        "Movie deleted successfully!",
        "success"
    )

    return redirect(
        url_for("admin_movies")
    )
# ============================================================
# ADMIN ANALYTICS
# ============================================================

@app.route("/admin/analytics")
@login_required
def admin_analytics():

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    query = Booking.query

    if start_date:
        try:
            start = datetime.strptime(
                start_date,
                "%Y-%m-%d"
            )

            query = query.filter(
                Booking.created_at >= start
            )

        except ValueError:
            pass

    if end_date:
        try:
            end = datetime.strptime(
                end_date,
                "%Y-%m-%d"
            ) + timedelta(days=1)

            query = query.filter(
                Booking.created_at < end
            )

        except ValueError:
            pass

    # --------------------------------------------------------
    # TOTAL BOOKINGS
    # --------------------------------------------------------

    total_bookings = query.count()

    # --------------------------------------------------------
    # REVENUE
    # --------------------------------------------------------

    revenue = (
        query.with_entities(
            db.func.coalesce(
                db.func.sum(Booking.total_amount),
                0
            )
        ).scalar()
    )

    # --------------------------------------------------------
    # CONFIRMED BOOKINGS
    # --------------------------------------------------------

    confirmed_bookings = query.filter(
        Booking.booking_status == "Confirmed"
    ).count()

    # --------------------------------------------------------
    # CANCELLED BOOKINGS
    # --------------------------------------------------------

    cancelled_bookings = query.filter(
        Booking.booking_status.ilike("%cancel%")
    ).count()

    # --------------------------------------------------------
    # MOST BOOKED MOVIES
    # --------------------------------------------------------

    most_booked_movies = (
        db.session.query(
            Movie.title,
            db.func.count(Booking.id).label(
                "booking_count"
            )
        )
        .join(
            Show,
            Show.movie_id == Movie.id
        )
        .join(
            Booking,
            Booking.show_id == Show.id
        )
        .filter(
            Booking.booking_status == "Confirmed"
        )
        .group_by(
            Movie.id,
            Movie.title
        )
        .order_by(
            db.func.count(Booking.id).desc()
        )
        .limit(10)
        .all()
    )

    # --------------------------------------------------------
    # TOP THEATRES
    # --------------------------------------------------------

    top_theatres = (
        db.session.query(
            Theatre.name,
            db.func.count(Booking.id).label(
                "booking_count"
            )
        )
        .join(
            Show,
            Show.theatre_id == Theatre.id
        )
        .join(
            Booking,
            Booking.show_id == Show.id
        )
        .filter(
            Booking.booking_status == "Confirmed"
        )
        .group_by(
            Theatre.id,
            Theatre.name
        )
        .order_by(
            db.func.count(Booking.id).desc()
        )
        .limit(10)
        .all()
    )

    # --------------------------------------------------------
    # PEAK BOOKING HOURS
    # --------------------------------------------------------

    peak_hours = (
        db.session.query(
            db.func.hour(
                Booking.created_at
            ).label("hour"),
            db.func.count(
                Booking.id
            ).label("booking_count")
        )
        .filter(
            Booking.booking_status == "Confirmed"
        )
        .group_by(
            db.func.hour(
                Booking.created_at
            )
        )
        .order_by(
            db.func.count(
                Booking.id
            ).desc()
        )
        .all()
    )

    # --------------------------------------------------------
    # USER GROWTH
    # --------------------------------------------------------

    user_growth = (
        db.session.query(
            db.func.date(
                User.created_at
            ).label("date"),
            db.func.count(
                User.id
            ).label("users")
        )
        .group_by(
            db.func.date(
                User.created_at
            )
        )
        .order_by(
            db.func.date(
                User.created_at
            )
        )
        .all()
    )

    return render_template(
        "admin_dashboard.html",
        total_bookings=total_bookings,
        confirmed_bookings=confirmed_bookings,
        cancelled_bookings=cancelled_bookings,
        revenue=float(revenue or 0),
        most_booked_movies=most_booked_movies,
        top_theatres=top_theatres,
        peak_hours=peak_hours,
        user_growth=user_growth,
        start_date=start_date,
        end_date=end_date
    ) 
# ============================================================
# ADMIN BOOKING CSV EXPORT
# ============================================================

@app.route("/admin/analytics/export")
@login_required
def export_analytics():

    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")

    query = Booking.query

    if start_date:
        start = datetime.strptime(
            start_date,
            "%Y-%m-%d"
        )

        query = query.filter(
            Booking.created_at >= start
        )

    if end_date:
        end = datetime.strptime(
            end_date,
            "%Y-%m-%d"
        ) + timedelta(days=1)

        query = query.filter(
            Booking.created_at < end
        )

    bookings = query.order_by(
        Booking.created_at.desc()
    ).all()

    output = StringIO()

    writer = csv.writer(output)

    writer.writerow([
        "Booking ID",
        "User",
        "Email",
        "Movie",
        "Theatre",
        "Screen",
        "Show Date",
        "Show Time",
        "Seats",
        "Amount",
        "Payment Reference",
        "Status",
        "Created At"
    ])

    for booking in bookings:

        show = booking.show

        writer.writerow([
            booking.booking_id,
            booking.user.name if booking.user else "",
            booking.user.email if booking.user else "",
            show.movie.title if show and show.movie else "",
            show.theatre.name if show and show.theatre else "",
            show.screen if show else "",
            show.show_date if show else "",
            show.show_time if show else "",
            booking.seats,
            booking.total_amount,
            booking.payment_reference or "",
            booking.booking_status,
            booking.created_at
        ])

    response = Response(
        output.getvalue(),
        mimetype="text/csv"
    )

    response.headers[
        "Content-Disposition"
    ] = "attachment; filename=bookmyshow_analytics.csv"

    return response 
# ============================================================
# ADMIN DASHBOARD
# ============================================================

@app.route("/admin/dashboard")
@login_required
def admin_dashboard():

    # ADMIN ACCESS
    ADMIN_EMAIL = "admin@bookmyshow.com"

    if current_user.email != ADMIN_EMAIL:
        return "Access Denied - Admin Only", 403

    # --------------------------------------------------------
    # BASIC COUNTS
    # --------------------------------------------------------

    total_users = User.query.count()
    total_movies = Movie.query.count()
    total_theatres = Theatre.query.count()
    total_shows = Show.query.count()

    total_bookings = Booking.query.filter_by(
        booking_status="Confirmed"
    ).count()

    # --------------------------------------------------------
    # REVENUE
    # --------------------------------------------------------

    total_revenue = db.session.query(
        db.func.coalesce(
            db.func.sum(Booking.total_amount),
            0
        )
    ).filter(
        Booking.booking_status == "Confirmed"
    ).scalar()

    # --------------------------------------------------------
    # TODAY'S BOOKINGS
    # --------------------------------------------------------

    today = datetime.utcnow().date()

    today_bookings = Booking.query.filter(
        Booking.booking_status == "Confirmed",
        db.func.date(Booking.created_at) == today
    ).count()

    today_revenue = db.session.query(
        db.func.coalesce(
            db.func.sum(Booking.total_amount),
            0
        )
    ).filter(
        Booking.booking_status == "Confirmed",
        db.func.date(Booking.created_at) == today
    ).scalar()

    # --------------------------------------------------------
    # MOST BOOKED MOVIES
    # --------------------------------------------------------

    most_booked_movies = (
        db.session.query(
            Movie.title,
            db.func.count(Booking.id).label("booking_count")
        )
        .join(Show, Show.movie_id == Movie.id)
        .join(Booking, Booking.show_id == Show.id)
        .filter(
            Booking.booking_status == "Confirmed"
        )
        .group_by(Movie.id, Movie.title)
        .order_by(
            db.func.count(Booking.id).desc()
        )
        .limit(5)
        .all()
    )

    # --------------------------------------------------------
    # RECENT BOOKINGS
    # --------------------------------------------------------

    recent_bookings = (
        Booking.query
        .filter_by(booking_status="Confirmed")
        .order_by(Booking.created_at.desc())
        .limit(10)
        .all()
    )

    # --------------------------------------------------------
    # RENDER DASHBOARD
    # --------------------------------------------------------

    return render_template(
        "admin_dashboard.html",

        total_users=total_users,
        total_movies=total_movies,
        total_theatres=total_theatres,
        total_shows=total_shows,

        total_bookings=total_bookings,
        total_revenue=total_revenue,

        today_bookings=today_bookings,
        today_revenue=today_revenue,

        most_booked_movies=most_booked_movies,
        recent_bookings=recent_bookings
    )
# ============================================================
# MOVIE DETAILS
# ============================================================

@app.route("/movie/<int:movie_id>")
def movie_details(movie_id):

    movie = Movie.query.get_or_404(movie_id)

    # --------------------------------------------------------
    # REVIEWS
    # --------------------------------------------------------

    reviews = Review.query.filter_by(
        movie_id=movie.id
    ).order_by(
        Review.created_at.desc()
    ).all()

    # --------------------------------------------------------
    # SHOWS
    # --------------------------------------------------------

    shows = Show.query.filter_by(
        movie_id=movie.id
    ).order_by(
        Show.show_date.asc(),
        Show.show_time.asc()
    ).all()

    # --------------------------------------------------------
    # SIMILAR MOVIES
    # Same genre, excluding current movie
    # --------------------------------------------------------

    similar_movies = Movie.query.filter(
        Movie.genre == movie.genre,
        Movie.id != movie.id
    ).order_by(
        Movie.rating.desc()
    ).limit(6).all()

    # --------------------------------------------------------
    # TRENDING MOVIES
    # Highest-rated movies
    # --------------------------------------------------------

    trending_movies = Movie.query.filter(
        Movie.id != movie.id
    ).order_by(
        Movie.rating.desc()
    ).limit(6).all()

    # --------------------------------------------------------
    # RECENTLY RELEASED
    # --------------------------------------------------------

    recent_movies = Movie.query.filter(
        Movie.id != movie.id
    ).order_by(
        Movie.release_date.desc()
    ).limit(6).all()

    # --------------------------------------------------------
    # RENDER
    # --------------------------------------------------------

    return render_template(
        "movie_details.html",
        movie=movie,
        reviews=reviews,
        shows=shows,
        similar_movies=similar_movies,
        trending_movies=trending_movies,
        recent_movies=recent_movies
    )


# ============================================================
# ADD REVIEW
# ============================================================

@app.route("/movie/<int:movie_id>/review", methods=["POST"])
@login_required
def add_review(movie_id):

    movie = Movie.query.get_or_404(movie_id)

    rating = request.form.get("rating", type=int)
    comment = request.form.get("comment", "").strip()

    if not rating or rating < 1 or rating > 5:
        flash("Please select a rating between 1 and 5.", "danger")
        return redirect(url_for("movie_details", movie_id=movie_id))

    # Prevent duplicate reviews
    existing_review = Review.query.filter_by(
        user_id=current_user.id,
        movie_id=movie_id
    ).first()

    if existing_review:
        flash("You have already reviewed this movie.", "warning")
        return redirect(url_for("movie_details", movie_id=movie_id))

    review = Review(
        user_id=current_user.id,
        movie_id=movie.id,
        rating=rating,
        comment=comment
    )

    db.session.add(review)

    # Calculate average rating
    all_reviews = Review.query.filter_by(
        movie_id=movie.id
    ).all()

    total_rating = sum(r.rating for r in all_reviews) + rating
    total_reviews = len(all_reviews) + 1

    movie.rating = total_rating / total_reviews

    db.session.commit()

    flash("Review submitted successfully!", "success")

    return redirect(
        url_for("movie_details", movie_id=movie_id)
    )
# ============================================================
# RELEASE EXPIRED SEAT RESERVATIONS
# ============================================================

def release_expired_seats():

    now = datetime.utcnow()

    expired_seats = Seat.query.filter(
        Seat.status == "Reserved",
        Seat.reserved_until <= now
    ).all()

    for seat in expired_seats:

        seat.status = "Available"
        seat.reserved_by = None
        seat.reserved_until = None

    if expired_seats:
        db.session.commit()


# ============================================================
# SMART SEAT RESERVATION
# ============================================================

@app.route("/book/<int:show_id>", methods=["GET", "POST"])
@login_required
def book_show(show_id):

    show = Show.query.get_or_404(show_id)

    # --------------------------------------------------------
    # RELEASE EXPIRED RESERVATIONS
    # --------------------------------------------------------

    release_expired_seats()

    # --------------------------------------------------------
    # CREATE SEATS IF THEY DON'T EXIST
    # --------------------------------------------------------

    existing_seats = Seat.query.filter_by(
        show_id=show.id
    ).count()

    if existing_seats == 0:

        for row in ["A", "B", "C", "D", "E"]:

            for number in range(1, 11):

                seat = Seat(
                    show_id=show.id,
                    seat_number=f"{row}{number}",
                    seat_type="Regular",
                    price=show.price,
                    status="Available"
                )

                db.session.add(seat)

        db.session.commit()

    # --------------------------------------------------------
    # GET ALL SEATS
    # --------------------------------------------------------

    seats = Seat.query.filter_by(
        show_id=show.id
    ).order_by(
        Seat.id.asc()
    ).all()

    # --------------------------------------------------------
    # POST - RESERVE SELECTED SEATS
    # --------------------------------------------------------

    if request.method == "POST":

        selected_seats = request.form.get(
            "selected_seats",
            ""
        ).strip()

        if not selected_seats:

            flash(
                "Please select at least one seat.",
                "warning"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        # Convert:
        # A1,A2,A3
        # into:
        # ["A1", "A2", "A3"]

        selected_list = [
            seat.strip()
            for seat in selected_seats.split(",")
            if seat.strip()
        ]

        # Remove duplicates
        selected_list = list(
            dict.fromkeys(selected_list)
        )

        # ----------------------------------------------------
        # CHECK AVAILABILITY
        # ----------------------------------------------------

        unavailable = []

        now = datetime.utcnow()

        for seat_number in selected_list:

            seat = Seat.query.filter_by(
                show_id=show.id,
                seat_number=seat_number
            ).first()

            # Seat doesn't exist
            if not seat:

                unavailable.append(
                    seat_number
                )

                continue

            # ------------------------------------------------
            # RELEASE EXPIRED RESERVATION
            # ------------------------------------------------

            if (
                seat.status == "Reserved"
                and seat.reserved_until
                and seat.reserved_until <= now
            ):

                seat.status = "Available"
                seat.reserved_by = None
                seat.reserved_until = None

            # ------------------------------------------------
            # ALREADY BOOKED
            # ------------------------------------------------

            if seat.status == "Booked":

                unavailable.append(
                    seat_number
                )

            # ------------------------------------------------
            # RESERVED BY ANOTHER USER
            # ------------------------------------------------

            elif (
                seat.status == "Reserved"
                and seat.reserved_by != current_user.id
            ):

                unavailable.append(
                    seat_number
                )

        # ----------------------------------------------------
        # IF ANY SEAT IS UNAVAILABLE
        # ----------------------------------------------------

        if unavailable:

            db.session.commit()

            flash(
                "These seats are no longer available: "
                + ", ".join(unavailable),
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        # ----------------------------------------------------
        # RESERVE SEATS FOR 2 MINUTES
        # ----------------------------------------------------

        reservation_expiry = (
            datetime.utcnow()
            + timedelta(minutes=2)
        )

        for seat_number in selected_list:

            seat = Seat.query.filter_by(
                show_id=show.id,
                seat_number=seat_number
            ).first()

            seat.status = "Reserved"
            seat.reserved_by = current_user.id
            seat.reserved_until = reservation_expiry

        db.session.commit()

        # ----------------------------------------------------
        # CALCULATE TOTAL
        # ----------------------------------------------------

        total_amount = (
            len(selected_list)
            * show.price
        )

        # ----------------------------------------------------
        # SAVE PENDING BOOKING
        # ----------------------------------------------------

        session["pending_booking"] = {

            "show_id": show.id,

            "selected_seats": ",".join(
                selected_list
            ),

            "total_amount": float(
                total_amount
            ),

            "expires_at": reservation_expiry.isoformat()
        }

        flash(
            "Seats reserved for 2 minutes. Complete payment now.",
            "success"
        )

        return redirect(
            url_for(
                "payment",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # GET REQUEST - DISPLAY SEATS
    # --------------------------------------------------------

    return render_template(
        "seat_selection.html",
        show=show,
        seats=seats
    )


# ============================================================
# EDIT REVIEW
# ============================================================

@app.route(
    "/review/<int:review_id>/edit",
    methods=["POST"]
)
@login_required
def edit_review(review_id):

    review = Review.query.get_or_404(
        review_id
    )

    if review.user_id != current_user.id:

        return "Access Denied", 403

    rating = request.form.get(
        "rating",
        type=int
    )

    comment = request.form.get(
        "comment",
        ""
    ).strip()

    if not rating or rating < 1 or rating > 5:

        flash(
            "Rating must be between 1 and 5.",
            "danger"
        )

        return redirect(
            url_for(
                "movie_details",
                movie_id=review.movie_id
            )
        )

    review.rating = rating
    review.comment = comment
    review.updated_at = datetime.utcnow()

    db.session.commit()

    # --------------------------------------------------------
    # RECALCULATE MOVIE RATING
    # --------------------------------------------------------

    movie = Movie.query.get(
        review.movie_id
    )

    average = db.session.query(
        db.func.avg(Review.rating)
    ).filter(
        Review.movie_id == movie.id,
        Review.is_reported == False
    ).scalar()

    movie.rating = round(
        float(average or 0),
        1
    )

    db.session.commit()

    flash(
        "Review updated successfully.",
        "success"
    )

    return redirect(
        url_for(
            "movie_details",
            movie_id=movie.id
        )
    )


# ============================================================
# REPORT REVIEW
# ============================================================

@app.route(
    "/review/<int:review_id>/report",
    methods=["POST"]
)
@login_required
def report_review(review_id):

    review = Review.query.get_or_404(
        review_id
    )

    review.is_reported = True

    db.session.commit()

    flash(
        "Review reported successfully.",
        "success"
    )

    return redirect(
        url_for(
            "movie_details",
            movie_id=review.movie_id
        )
    )
# ============================================================
# PAYMENT - CREATE RAZORPAY ORDER
# ============================================================

@app.route("/payment/<int:show_id>", methods=["GET"])
@login_required
def payment(show_id):

    show = Show.query.get_or_404(show_id)

    # --------------------------------------------------------
    # GET PENDING BOOKING
    # --------------------------------------------------------

    pending = session.get("pending_booking")

    if not pending:
        flash(
            "Please select your seats first.",
            "warning"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # CHECK CORRECT SHOW
    # --------------------------------------------------------

    if int(pending.get("show_id", 0)) != show.id:

        session.pop("pending_booking", None)

        flash(
            "Invalid booking session.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # GET SELECTED SEATS
    # --------------------------------------------------------

    selected_seats = [
        seat.strip()
        for seat in pending.get(
            "selected_seats",
            ""
        ).split(",")
        if seat.strip()
    ]

    if not selected_seats:

        session.pop(
            "pending_booking",
            None
        )

        flash(
            "No seats were selected.",
            "warning"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # TOTAL AMOUNT
    # --------------------------------------------------------

    total_amount = float(
        pending.get(
            "total_amount",
            len(selected_seats) * show.price
        )
    )

    # --------------------------------------------------------
    # CHECK SEATS ARE STILL RESERVED
    # --------------------------------------------------------

    for seat_number in selected_seats:

        seat = Seat.query.filter_by(
            show_id=show.id,
            seat_number=seat_number
        ).first()

        if not seat:

            flash(
                f"Seat {seat_number} does not exist.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        if (
            seat.status != "Reserved"
            or seat.reserved_by != current_user.id
        ):

            flash(
                f"Seat {seat_number} is no longer reserved for you.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

    # --------------------------------------------------------
    # CREATE RAZORPAY ORDER
    # --------------------------------------------------------

    amount_in_paise = int(
        round(
            total_amount * 100
        )
    )

    try:

        razorpay_order = razorpay_client.order.create({

            "amount": amount_in_paise,

            "currency": "INR",

            "receipt": (
                f"BMS_SHOW_{show.id}_"
                f"USER_{current_user.id}_"
                f"{uuid.uuid4().hex[:8]}"
            ),

            "notes": {

                "show_id": str(show.id),

                "user_id": str(current_user.id),

                "seats": ",".join(
                    selected_seats
                )
            }
        })

    except Exception as e:

        print("========================================")
        print("RAZORPAY ORDER ERROR:")
        print(e)
        print("========================================")

        flash(
            "Unable to create payment order. Please try again.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # SAVE RAZORPAY ORDER ID
    # --------------------------------------------------------

    pending["razorpay_order_id"] = razorpay_order["id"]

    session["pending_booking"] = pending

    session.modified = True

    print("========================================")
    print("RAZORPAY ORDER CREATED")
    print("ORDER ID:", razorpay_order["id"])
    print("AMOUNT:", razorpay_order["amount"])
    print("SEATS:", selected_seats)
    print("========================================")

    # --------------------------------------------------------
    # SHOW PAYMENT PAGE
    # --------------------------------------------------------

    return render_template(
        "payment.html",

        show=show,

        selected_seats=selected_seats,

        total_amount=total_amount,

        razorpay_order=razorpay_order,

        razorpay_key=RAZORPAY_KEY_ID
    )


# ============================================================
# VERIFY RAZORPAY PAYMENT
# ============================================================

    # --------------------------------------------------------
    # CHECK PAYMENT DATA
    # --------------------------------------------------------

    if not payment_id or not order_id or not signature:

        flash(
            "Invalid payment response.",
            "danger"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # GET PENDING BOOKING
    # --------------------------------------------------------

    pending = session.get(
        "pending_booking"
    )

    if not pending:

        flash(
            "Booking session expired. Please select your seats again.",
            "warning"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # VERIFY ORDER ID
    # --------------------------------------------------------

    if pending.get(
        "razorpay_order_id"
    ) != order_id:

        flash(
            "Invalid payment order.",
            "danger"
        )

        return redirect(
            url_for(
                "home"
            )
        )

    show_id = int(
        pending["show_id"]
    )

    show = Show.query.get_or_404(
        show_id
    )

    selected_seats = [
        seat.strip()
        for seat in pending.get(
            "selected_seats",
            ""
        ).split(",")
        if seat.strip()
    ]

    total_amount = float(
        pending.get(
            "total_amount",
            0
        )
    )

    # --------------------------------------------------------
    # CHECK RESERVATION EXPIRY
    # --------------------------------------------------------

    expires_at = pending.get(
        "expires_at"
    )

    if expires_at:

        try:

            expiry_time = datetime.fromisoformat(
                expires_at
            )

            if datetime.utcnow() >= expiry_time:

                for seat_number in selected_seats:

                    seat = Seat.query.filter_by(
                        show_id=show.id,
                        seat_number=seat_number
                    ).first()

                    if (
                        seat
                        and seat.status == "Reserved"
                        and seat.reserved_by == current_user.id
                    ):

                        seat.status = "Available"
                        seat.reserved_by = None
                        seat.reserved_until = None

                db.session.commit()

                session.pop(
                    "pending_booking",
                    None
                )

                flash(
                    "Your seat reservation expired.",
                    "warning"
                )

                return redirect(
                    url_for(
                        "book_show",
                        show_id=show.id
                    )
                )

        except (ValueError, TypeError):

            session.pop(
                "pending_booking",
                None
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

    # --------------------------------------------------------
    # VERIFY RAZORPAY SIGNATURE
    # --------------------------------------------------------

    try:

        razorpay_client.utility.verify_payment_signature(
            {
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature
            }
        )

        print("RAZORPAY SIGNATURE VERIFIED")

    except Exception as error:

        print("========================================")
        print("SIGNATURE VERIFICATION FAILED")
        print("ERROR:", error)
        print("========================================")

        # Release seats

        for seat_number in selected_seats:

            seat = Seat.query.filter_by(
                show_id=show.id,
                seat_number=seat_number
            ).first()

            if (
                seat
                and seat.status == "Reserved"
                and seat.reserved_by == current_user.id
            ):

                seat.status = "Available"
                seat.reserved_by = None
                seat.reserved_until = None

        db.session.commit()

        session.pop(
            "pending_booking",
            None
        )

        flash(
            "Payment verification failed. Your seats have been released.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # PREVENT DUPLICATE PAYMENT CONFIRMATION
    # --------------------------------------------------------

    existing_booking = Booking.query.filter_by(
        payment_reference=payment_id
    ).first()

    if existing_booking:

        session.pop(
            "pending_booking",
            None
        )

        return redirect(
            url_for(
                "booking_confirmation",
                booking_id=existing_booking.booking_id
            )
        )

    # --------------------------------------------------------
    # CHECK SEATS AGAIN
    # --------------------------------------------------------

    seats_to_book = []

    for seat_number in selected_seats:

        seat = Seat.query.filter_by(
            show_id=show.id,
            seat_number=seat_number
        ).first()

        if not seat:

            flash(
                f"Seat {seat_number} does not exist.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        if (
            seat.status != "Reserved"
            or seat.reserved_by != current_user.id
        ):

            flash(
                f"Seat {seat_number} is no longer reserved for you.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        seats_to_book.append(
            seat
        )

    # --------------------------------------------------------
    # CREATE BOOKING
    # --------------------------------------------------------

    booking_code = (
        "BMS-"
        + uuid.uuid4().hex[:8].upper()
    )

    new_booking = Booking(

        booking_id=booking_code,

        user_id=current_user.id,

        show_id=show.id,

        seats=",".join(
            selected_seats
        ),

        total_amount=total_amount,

        payment_reference=payment_id,

        booking_status="Confirmed",

        created_at=datetime.utcnow()
    )

    try:

        # ----------------------------------------------------
        # ADD BOOKING
        # ----------------------------------------------------

        db.session.add(
            new_booking
        )

        # ----------------------------------------------------
        # RESERVED → BOOKED
        # ----------------------------------------------------

        for seat in seats_to_book:

            seat.status = "Booked"

            seat.reserved_by = None

            seat.reserved_until = None

        # ----------------------------------------------------
        # COMMIT
        # ----------------------------------------------------

        db.session.commit()

        # ----------------------------------------------------
        # SEND BOOKING TICKET EMAIL
        # ----------------------------------------------------

        from email_tasks import send_booking_ticket_email

        send_booking_ticket_email.delay(
            new_booking.booking_id
        )

        # ----------------------------------------------------
        # CLEAR PENDING BOOKING
        # ----------------------------------------------------

        session.pop(
            "pending_booking",
            None
        )

        # ----------------------------------------------------
        # CLEAR PENDING BOOKING
        # ----------------------------------------------------

        session.pop(
            "pending_booking",
            None
        )

        print("========================================")
        print("BOOKING CONFIRMED")
        print("BOOKING ID:", new_booking.booking_id)
        print("PAYMENT ID:", payment_id)
        print("SEATS:", new_booking.seats)
        print("AMOUNT:", new_booking.total_amount)
        print("========================================")

        flash(
            "Payment successful! Booking confirmed.",
            "success"
        )

        return redirect(
            url_for(
                "booking_confirmation",
                booking_id=new_booking.booking_id
            )
        )

    except Exception as error:

        db.session.rollback()

        print("========================================")
        print("BOOKING SAVE ERROR")
        print("ERROR:", error)
        print("========================================")

        flash(
            "Payment was received but booking could not be completed. Please contact support.",
            "danger"
        )

        return redirect(
            url_for(
                "home"
            )
        )# ============================================================
# PAYMENT - CREATE RAZORPAY ORDER
# ============================================================


    show = Show.query.get_or_404(show_id)

    # --------------------------------------------------------
    # GET PENDING BOOKING
    # --------------------------------------------------------

    pending = session.get("pending_booking")

    print("========================================")
    print("PAYMENT PAGE")
    print("PENDING BOOKING:", pending)
    print("========================================")

    if not pending:

        flash(
            "Please select your seats first.",
            "warning"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # CHECK CORRECT SHOW
    # --------------------------------------------------------

    if int(pending.get("show_id", 0)) != show.id:

        session.pop(
            "pending_booking",
            None
        )

        flash(
            "Invalid booking session.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # CHECK RESERVATION EXPIRY
    # --------------------------------------------------------

    expires_at = pending.get("expires_at")

    if expires_at:

        try:

            expiry_time = datetime.fromisoformat(
                expires_at
            )

            if datetime.utcnow() >= expiry_time:

                selected_expired_seats = [
                    seat.strip()
                    for seat in pending.get(
                        "selected_seats",
                        ""
                    ).split(",")
                    if seat.strip()
                ]

                for seat_number in selected_expired_seats:

                    seat = Seat.query.filter_by(
                        show_id=show.id,
                        seat_number=seat_number
                    ).first()

                    if (
                        seat
                        and seat.status == "Reserved"
                        and seat.reserved_by == current_user.id
                    ):

                        seat.status = "Available"
                        seat.reserved_by = None
                        seat.reserved_until = None

                db.session.commit()

                session.pop(
                    "pending_booking",
                    None
                )

                flash(
                    "Your seat reservation expired. Please select your seats again.",
                    "warning"
                )

                return redirect(
                    url_for(
                        "book_show",
                        show_id=show.id
                    )
                )

        except (ValueError, TypeError):

            session.pop(
                "pending_booking",
                None
            )

            flash(
                "Invalid reservation session. Please select your seats again.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

    # --------------------------------------------------------
    # GET SELECTED SEATS
    # --------------------------------------------------------

    selected_seats = [
        seat.strip()
        for seat in pending.get(
            "selected_seats",
            ""
        ).split(",")
        if seat.strip()
    ]

    if not selected_seats:

        session.pop(
            "pending_booking",
            None
        )

        flash(
            "No seats were selected.",
            "warning"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # TOTAL AMOUNT
    # --------------------------------------------------------

    total_amount = float(
        pending.get(
            "total_amount",
            len(selected_seats) * show.price
        )
    )

    # --------------------------------------------------------
    # CHECK SEATS STILL RESERVED
    # --------------------------------------------------------

    for seat_number in selected_seats:

        seat = Seat.query.filter_by(
            show_id=show.id,
            seat_number=seat_number
        ).first()

        if not seat:

            flash(
                f"Seat {seat_number} does not exist.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        if (
            seat.status != "Reserved"
            or seat.reserved_by != current_user.id
        ):

            flash(
                f"Seat {seat_number} is no longer reserved for you.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

    # --------------------------------------------------------
    # CREATE RAZORPAY ORDER
    # --------------------------------------------------------

    amount_in_paise = int(
        round(total_amount * 100)
    )

    try:

        razorpay_order = razorpay_client.order.create(
            {
                "amount": amount_in_paise,
                "currency": "INR",
                "receipt": (
                    f"BMS_SHOW_{show.id}_"
                    f"{current_user.id}_"
                    f"{uuid.uuid4().hex[:8]}"
                ),
                "notes": {
                    "show_id": str(show.id),
                    "user_id": str(current_user.id),
                    "seats": ",".join(selected_seats)
                }
            }
        )

        # Save Razorpay order ID in pending session
        pending["razorpay_order_id"] = razorpay_order["id"]

        session["pending_booking"] = pending

        session.modified = True

        print("========================================")
        print("RAZORPAY ORDER CREATED")
        print("ORDER ID:", razorpay_order["id"])
        print("AMOUNT:", amount_in_paise)
        print("SEATS:", selected_seats)
        print("========================================")

    except Exception as error:

        print("========================================")
        print("RAZORPAY ORDER ERROR")
        print("ERROR:", error)
        print("========================================")

        flash(
            "Unable to start payment. Please try again.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # SHOW PAYMENT PAGE
    # --------------------------------------------------------

    return render_template(
        "payment.html",

        show=show,

        selected_seats=selected_seats,

        total_amount=total_amount,

        razorpay_key_id=RAZORPAY_KEY_ID,

        razorpay_order=razorpay_order
    )


# ============================================================
# VERIFY RAZORPAY PAYMENT
# ============================================================

@app.route("/verify-payment", methods=["POST"])
@login_required
def verify_payment():

    payment_id = request.form.get(
        "razorpay_payment_id"
    )

    order_id = request.form.get(
        "razorpay_order_id"
    )

    signature = request.form.get(
        "razorpay_signature"
    )

    print("========================================")
    print("RAZORPAY PAYMENT VERIFICATION")
    print("PAYMENT ID:", payment_id)
    print("ORDER ID:", order_id)
    print("========================================")

    # --------------------------------------------------------
    # CHECK PAYMENT DATA
    # --------------------------------------------------------

    if not payment_id or not order_id or not signature:

        flash(
            "Invalid payment response.",
            "danger"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # GET PENDING BOOKING
    # --------------------------------------------------------

    pending = session.get(
        "pending_booking"
    )

    if not pending:

        flash(
            "Booking session expired. Please select your seats again.",
            "warning"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # VERIFY ORDER ID
    # --------------------------------------------------------

    if pending.get(
        "razorpay_order_id"
    ) != order_id:

        flash(
            "Invalid payment order.",
            "danger"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # VERIFY RAZORPAY SIGNATURE
    # --------------------------------------------------------

    try:

        razorpay_client.utility.verify_payment_signature({
            "razorpay_payment_id": payment_id,
            "razorpay_order_id": order_id,
            "razorpay_signature": signature
        })

        print("RAZORPAY SIGNATURE VERIFIED SUCCESSFULLY")

    except Exception as e:

        print(
            "RAZORPAY SIGNATURE VERIFICATION FAILED:",
            e
        )

        flash(
            "Payment verification failed.",
            "danger"
        )

        return redirect(
            url_for("home")
        )

    # --------------------------------------------------------
    # GET SHOW DETAILS
    # --------------------------------------------------------

    show_id = int(
        pending["show_id"]
    )

    show = Show.query.get_or_404(
        show_id
    )

    # --------------------------------------------------------
    # GET SELECTED SEATS
    # --------------------------------------------------------

    selected_seats = [
        seat.strip()
        for seat in pending.get(
            "selected_seats",
            ""
        ).split(",")
        if seat.strip()
    ]

    total_amount = float(
        pending.get(
            "total_amount",
            0
        )
    )

    # --------------------------------------------------------
    # CHECK RESERVATION EXPIRY
    # --------------------------------------------------------

    expires_at = pending.get(
        "expires_at"
    )

    if expires_at:

        try:

            expiry_time = datetime.fromisoformat(
                expires_at
            )

            if datetime.utcnow() >= expiry_time:

                for seat_number in selected_seats:

                    seat = Seat.query.filter_by(
                        show_id=show.id,
                        seat_number=seat_number
                    ).first()

                    if (
                        seat
                        and seat.status == "Reserved"
                        and seat.reserved_by == current_user.id
                    ):

                        seat.status = "Available"
                        seat.reserved_by = None
                        seat.reserved_until = None

                db.session.commit()

                session.pop(
                    "pending_booking",
                    None
                )

                flash(
                    "Your seat reservation expired.",
                    "warning"
                )

                return redirect(
                    url_for(
                        "book_show",
                        show_id=show.id
                    )
                )

        except (ValueError, TypeError):

            session.pop(
                "pending_booking",
                None
            )

            flash(
                "Invalid booking session.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

    # --------------------------------------------------------
    # PAYMENT VERIFIED
    # --------------------------------------------------------

    print("========================================")
    print("PAYMENT VERIFIED")
    print("SHOW ID:", show.id)
    print("SEATS:", selected_seats)
    print("TOTAL:", total_amount)
    print("PAYMENT ID:", payment_id)
    print("ORDER ID:", order_id)
    print("========================================")

    flash(
        "Payment verified successfully!",
        "success"
    )

    # --------------------------------------------------------
    # TEMPORARY SUCCESS
    # --------------------------------------------------------
    # We will connect this to the Booking table and change
    # Reserved seats to Booked after verification.

    session.pop(
        "pending_booking",
        None
    )

    return redirect(
        url_for("home")
    )
    # --------------------------------------------------------
    # VERIFY RAZORPAY SIGNATURE
    # --------------------------------------------------------

    try:

        razorpay_client.utility.verify_payment_signature(
            {
                "razorpay_order_id": order_id,
                "razorpay_payment_id": payment_id,
                "razorpay_signature": signature
            }
        )

        print("RAZORPAY SIGNATURE VERIFIED")

    except Exception as error:

        print("========================================")
        print("SIGNATURE VERIFICATION FAILED")
        print("ERROR:", error)
        print("========================================")

        # Release seats

        for seat_number in selected_seats:

            seat = Seat.query.filter_by(
                show_id=show.id,
                seat_number=seat_number
            ).first()

            if (
                seat
                and seat.status == "Reserved"
                and seat.reserved_by == current_user.id
            ):

                seat.status = "Available"
                seat.reserved_by = None
                seat.reserved_until = None

        db.session.commit()

        session.pop(
            "pending_booking",
            None
        )

        flash(
            "Payment verification failed. Your seats have been released.",
            "danger"
        )

        return redirect(
            url_for(
                "book_show",
                show_id=show.id
            )
        )

    # --------------------------------------------------------
    # PREVENT DUPLICATE PAYMENT CONFIRMATION
    # --------------------------------------------------------

    existing_booking = Booking.query.filter_by(
        payment_reference=payment_id
    ).first()

    if existing_booking:

        session.pop(
            "pending_booking",
            None
        )

        return redirect(
            url_for(
                "booking_confirmation",
                booking_id=existing_booking.booking_id
            )
        )

    # --------------------------------------------------------
    # CHECK SEATS AGAIN
    # --------------------------------------------------------

    seats_to_book = []

    for seat_number in selected_seats:

        seat = Seat.query.filter_by(
            show_id=show.id,
            seat_number=seat_number
        ).first()

        if not seat:

            flash(
                f"Seat {seat_number} does not exist.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        if (
            seat.status != "Reserved"
            or seat.reserved_by != current_user.id
        ):

            flash(
                f"Seat {seat_number} is no longer reserved for you.",
                "danger"
            )

            return redirect(
                url_for(
                    "book_show",
                    show_id=show.id
                )
            )

        seats_to_book.append(
            seat
        )

    # --------------------------------------------------------
    # CREATE BOOKING
    # --------------------------------------------------------

    booking_code = (
        "BMS-"
        + uuid.uuid4().hex[:8].upper()
    )

    new_booking = Booking(

        booking_id=booking_code,

        user_id=current_user.id,

        show_id=show.id,

        seats=",".join(
            selected_seats
        ),

        total_amount=total_amount,

        payment_reference=payment_id,

        booking_status="Confirmed",

        created_at=datetime.utcnow()
    )

    try:

        # ----------------------------------------------------
        # ADD BOOKING
        # ----------------------------------------------------

        db.session.add(
            new_booking
        )

        # ----------------------------------------------------
        # RESERVED → BOOKED
        # ----------------------------------------------------

        for seat in seats_to_book:

            seat.status = "Booked"

            seat.reserved_by = None

            seat.reserved_until = None

        # ----------------------------------------------------
        # COMMIT
        # ----------------------------------------------------

        db.session.commit()

        # ----------------------------------------------------
        # CLEAR PENDING BOOKING
        # ----------------------------------------------------

        session.pop(
            "pending_booking",
            None
        )

        print("========================================")
        print("BOOKING CONFIRMED")
        print("BOOKING ID:", new_booking.booking_id)
        print("PAYMENT ID:", payment_id)
        print("SEATS:", new_booking.seats)
        print("AMOUNT:", new_booking.total_amount)
        print("========================================")

        flash(
            "Payment successful! Booking confirmed.",
            "success"
        )

        return redirect(
            url_for(
                "booking_confirmation",
                booking_id=new_booking.booking_id
            )
        )

    except Exception as error:

        db.session.rollback()

        print("========================================")
        print("BOOKING SAVE ERROR")
        print("ERROR:", error)
        print("========================================")

        flash(
            "Payment was received but booking could not be completed. Please contact support.",
            "danger"
        )

        return redirect(
            url_for(
                "home"
            )
        )
        show=show,
        selected_seats=selected_seats,
        total_amount=total_amount
# ============================================================
# BOOKING CONFIRMATION
# ============================================================

@app.route("/booking-confirmation/<booking_id>")
@login_required
def booking_confirmation(booking_id):

    booking = Booking.query.filter_by(
        booking_id=booking_id,
        user_id=current_user.id
    ).first_or_404()

    return render_template(
        "booking_confirmation.html",
        booking=booking
    )
# ============================================================
# BOOKING QR CODE
# ============================================================

@app.route("/booking/<booking_id>/qr")
@login_required
def booking_qr(booking_id):

    booking = Booking.query.filter_by(
        booking_id=booking_id,
        user_id=current_user.id
    ).first_or_404()

    qr_data = request.url_root.rstrip("/") + url_for(
    "booking_confirmation",
    booking_id=booking.booking_id
)

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=10,
        border=4
    )

    qr.add_data(qr_data)
    qr.make(fit=True)

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    qr_buffer = io.BytesIO()
    qr_image.save(qr_buffer, format="PNG")
    qr_buffer.seek(0)

    return send_file(
        qr_buffer,
        mimetype="image/png",
        download_name="booking_qr.png"
    )
# ============================================================
# DOWNLOAD PDF TICKET
# ============================================================

@app.route("/download-ticket/<booking_id>")
@login_required
def download_ticket(booking_id):

    booking = Booking.query.filter_by(
        booking_id=booking_id,
        user_id=current_user.id
    ).first_or_404()

    show = booking.show

    # Create PDF in memory
    pdf_buffer = io.BytesIO()

    pdf = canvas.Canvas(
        pdf_buffer,
        pagesize=A4
    )

    width, height = A4

    # --------------------------------------------------------
    # TITLE
    # --------------------------------------------------------

    pdf.setFont("Helvetica-Bold", 24)

    pdf.drawCentredString(
        width / 2,
        height - 60,
        "BOOKMYSHOW"
    )

    pdf.setFont("Helvetica-Bold", 20)

    pdf.drawCentredString(
        width / 2,
        height - 95,
        "Movie Ticket"
    )

    # --------------------------------------------------------
    # CONFIRMATION
    # --------------------------------------------------------

    pdf.setFont("Helvetica-Bold", 16)

    pdf.drawString(
        60,
        height - 145,
        "Booking Confirmed"
    )

    pdf.setFont("Helvetica", 11)

    pdf.drawString(
        60,
        height - 175,
        f"Booking ID: {booking.booking_id}"
    )

    # --------------------------------------------------------
    # MOVIE DETAILS
    # --------------------------------------------------------

    y = height - 220

    pdf.setFont("Helvetica-Bold", 13)

    pdf.drawString(
        60,
        y,
        "Movie Details"
    )

    y -= 30

    pdf.setFont("Helvetica", 11)

    pdf.drawString(
        60,
        y,
        f"Movie: {show.movie.title}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Theatre: {show.theatre.name}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"City: {show.theatre.city}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Date: {show.show_date}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Time: {show.show_time}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Seats: {booking.seats}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Payment Reference: {booking.payment_reference}"
    )

    y -= 22

    pdf.drawString(
        60,
        y,
        f"Status: {booking.booking_status}"
    )

    y -= 30

    pdf.setFont("Helvetica-Bold", 15)

    pdf.drawString(
        60,
        y,
        f"Total Amount: Rs. {booking.total_amount:.2f}"
    )

    # --------------------------------------------------------
    # QR CODE
    # --------------------------------------------------------

    qr_data = (
        f"BOOKMYSHOW TICKET\n"
        f"Booking ID: {booking.booking_id}\n"
        f"Movie: {show.movie.title}\n"
        f"Theatre: {show.theatre.name}\n"
        f"Date: {show.show_date}\n"
        f"Time: {show.show_time}\n"
        f"Seats: {booking.seats}\n"
        f"Amount: Rs.{booking.total_amount}"
    )

    qr = qrcode.QRCode(
        version=1,
        box_size=8,
        border=4
    )

    qr.add_data(qr_data)

    qr.make(
        fit=True
    )

    qr_image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    qr_buffer = io.BytesIO()

    qr_image.save(
        qr_buffer,
        format="PNG"
    )

    qr_buffer.seek(0)

    # Save temporary QR image
    qr_path = "booking_qr_temp.png"

    with open(qr_path, "wb") as qr_file:
        qr_file.write(qr_buffer.getvalue())

    pdf.drawImage(
        qr_path,
        width - 220,
        height - 430,
        width=150,
        height=150
    )

    # --------------------------------------------------------
    # FOOTER
    # --------------------------------------------------------

    pdf.setFont("Helvetica", 10)

    pdf.drawCentredString(
        width / 2,
        60,
        "Thank you for booking with BookMyShow!"
    )

    pdf.drawCentredString(
        width / 2,
        42,
        "Please show this ticket at the theatre."
    )

    # Finish PDF
    pdf.save()

    pdf_buffer.seek(0)

    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=f"{booking.booking_id}.pdf"
    )
# ============================================================
# ADD SAMPLE MOVIES
# ============================================================

    
@app.route("/add-sample-movies")
def add_sample_movies():

    if Movie.query.count() > 0:
        return "Movies already added!"

    movie1 = Movie(
        title="Kantara",
        description="A thrilling story rooted in folklore, tradition and conflict.",
        genre="Action / Drama",
        language="Kannada",
        duration=148,
        rating=9.2,
        poster="kantara.jpg"
    )

    movie2 = Movie(
        title="KGF Chapter 2",
        description="Rocky rises as the most feared man in the KGF empire.",
        genre="Action / Thriller",
        language="Kannada",
        duration=168,
        rating=9.0,
        poster="kgf.jpg"
    )

    movie3 = Movie(
        title="Leo",
        description="A cafe owner gets pulled into a violent past he tried to escape.",
        genre="Action / Crime",
        language="Tamil",
        duration=164,
        rating=8.4,
        poster="leo.jpg"
    )

    movie4 = Movie(
        title="Jawan",
        description="A high-energy action drama about justice and revenge.",
        genre="Action / Drama",
        language="Hindi",
        duration=169,
        rating=8.6,
        poster="jawan.jpg"
    )

    movie5 = Movie(
        title="Pushpa 2",
        description="Pushpa returns with more power, enemies and attitude.",
        genre="Action / Drama",
        language="Telugu",
        duration=170,
        rating=8.8,
        poster="pushpa2.jpg"
    )

    db.session.add_all([movie1, movie2, movie3, movie4, movie5])
    db.session.commit()

    return "Sample movies added successfully!"
@app.route("/add-sample-shows")
def add_sample_shows():

    if Show.query.count() > 0:
        return "Theatres and shows already added!"

    theatre1 = Theatre(
        name="PVR Orion Mall",
        city="Bengaluru",
        address="Orion Mall, Rajajinagar, Bengaluru"
    )

    theatre2 = Theatre(
        name="INOX Garuda Mall",
        city="Bengaluru",
        address="Garuda Mall, MG Road, Bengaluru"
    )

    theatre3 = Theatre(
        name="Cinepolis Royal Meenakshi",
        city="Bengaluru",
        address="Bannerghatta Road, Bengaluru"
    )

    db.session.add_all([theatre1, theatre2, theatre3])
    db.session.commit()

    movies = Movie.query.all()
    theatres = Theatre.query.all()

    for movie in movies:
        for theatre in theatres:
            show1 = Show(
                movie_id=movie.id,
                theatre_id=theatre.id,
                show_date=date(2026, 8, 12),
                show_time=time(10, 30),
                price=180
            )

            show2 = Show(
                movie_id=movie.id,
                theatre_id=theatre.id,
                show_date=date(2026, 8, 12),
                show_time=time(18, 45),
                price=250
            )

            db.session.add(show1)
            db.session.add(show2)

    db.session.commit()

    return "Sample theatres and shows added successfully!"


# ============================================================
# REGISTER
# ============================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    # Already logged in
    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        # ----------------------------------------------------
        # VALIDATION
        # ----------------------------------------------------

        if not name:
            flash("Please enter your name.", "danger")
            return redirect(url_for("register"))

        if not email:
            flash("Please enter your email address.", "danger")
            return redirect(url_for("register"))

        if not password:
            flash("Please enter a password.", "danger")
            return redirect(url_for("register"))

        if len(password) < 6:
            flash(
                "Password must contain at least 6 characters.",
                "danger"
            )
            return redirect(url_for("register"))

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        # ----------------------------------------------------
        # CHECK EXISTING EMAIL
        # ----------------------------------------------------

        existing_user = User.query.filter_by(email=email).first()

        if existing_user:
            flash(
                "An account with this email already exists.",
                "warning"
            )
            return redirect(url_for("login"))

        # ----------------------------------------------------
        # CHECK EXISTING PHONE
        # ----------------------------------------------------

        if phone:

            existing_phone = User.query.filter_by(phone=phone).first()

            if existing_phone:
                flash(
                    "This phone number is already registered.",
                    "warning"
                )
                return redirect(url_for("register"))

        # ----------------------------------------------------
        # HASH PASSWORD
        # ----------------------------------------------------

        hashed_password = generate_password_hash(password)

        # ----------------------------------------------------
        # CREATE USER
        # ----------------------------------------------------

        new_user = User(
            name=name,
            email=email,
            phone=phone if phone else None,
            password=hashed_password
        )

        try:

            db.session.add(new_user)
            db.session.commit()

            flash(
                "Account created successfully! Please sign in.",
                "success"
            )

            return redirect(url_for("login"))

        except Exception as error:

            db.session.rollback()

            print("REGISTER ERROR:", error)

            flash(
                "Unable to create your account. Please try again.",
                "danger"
            )

            return redirect(url_for("register"))

    return render_template("register.html")


# ============================================================
# LOGIN
# ============================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("home"))

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:

            flash(
                "Please enter both email and password.",
                "danger"
            )

            return redirect(url_for("login"))

        # ----------------------------------------------------
        # FIND USER
        # ----------------------------------------------------

        user = User.query.filter_by(email=email).first()

        # ----------------------------------------------------
        # CHECK PASSWORD
        # ----------------------------------------------------

        if user and check_password_hash(user.password, password):

            login_user(user)

            flash(
                f"Welcome back, {user.name}!",
                "success"
            )

            return redirect(url_for("home"))

        flash(
            "Invalid email or password.",
            "danger"
        )

        return redirect(url_for("login"))

    return render_template("login.html")


# ============================================================
# LOGOUT
# ============================================================

@app.route("/logout")
@login_required
def logout():

    logout_user()

    flash(
        "You have been signed out successfully.",
        "success"
    )

    return redirect(url_for("home"))


# ============================================================
# PROFILE TEST PAGE
# ============================================================

@app.route("/profile")
@login_required
def profile():

    return f"""
    <h1>Welcome {current_user.name}</h1>
    <p>Email: {current_user.email}</p>
    <p>Phone: {current_user.phone or 'Not provided'}</p>
    <br>
    <a href="/">Home</a>
    <br><br>
    <a href="/logout">Logout</a>
    """
# ============================================================
# BOOKING HISTORY
# ============================================================

@app.route("/booking-history")
@login_required
def booking_history():
    bookings = Booking.query.filter_by(
        user_id=current_user.id
    ).order_by(
        Booking.created_at.desc()
    ).all()

    return render_template(
        "booking_history.html",
        bookings=bookings
    )

# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5000,
        debug=True
    )