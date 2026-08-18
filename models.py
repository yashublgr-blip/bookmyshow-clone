from database import db
from flask_login import UserMixin
from datetime import datetime


# ============================================================
# USER MODEL
# ============================================================

class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(100),
        nullable=False
    )

    email = db.Column(
        db.String(120),
        unique=True,
        nullable=False
    )

    phone = db.Column(
        db.String(15),
        unique=True,
        nullable=True
    )

    password = db.Column(
        db.String(255),
        nullable=False
    )

    profile_image = db.Column(
        db.String(255),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    def __repr__(self):
        return f"<User {self.email}>"


# ============================================================
# MOVIE MODEL
# ============================================================

class Movie(db.Model):
    __tablename__ = "movies"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    title = db.Column(
        db.String(150),
        nullable=False
    )

    description = db.Column(
        db.Text,
        nullable=True
    )

    genre = db.Column(
        db.String(100),
        nullable=True
    )

    language = db.Column(
        db.String(50),
        nullable=True
    )

    duration = db.Column(
        db.Integer,
        nullable=True
    )

    rating = db.Column(
        db.Float,
        default=0
    )

    release_date = db.Column(
        db.Date,
        nullable=True
    )
    poster = db.Column(
        db.String(255),
        nullable=True
    )

    trailer_url = db.Column(
        db.String(500),
        nullable=True
    )

    age_certification = db.Column(
        db.String(20),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )
    # Relationship with shows
    shows = db.relationship(
        "Show",
        backref="movie",
        lazy=True
    )

    def __repr__(self):
        return f"<Movie {self.title}>"


# ============================================================
# THEATRE MODEL
# ============================================================

class Theatre(db.Model):
    __tablename__ = "theatres"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    name = db.Column(
        db.String(150),
        nullable=False
    )

    city = db.Column(
        db.String(100),
        nullable=False
    )

    address = db.Column(
        db.String(255),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    # Relationship with shows
    shows = db.relationship(
        "Show",
        backref="theatre",
        lazy=True
    )

    def __repr__(self):
        return f"<Theatre {self.name}>"


# ============================================================
# SHOW MODEL
# ============================================================

class Show(db.Model):
    __tablename__ = "shows"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    movie_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id"),
        nullable=False
    )

    theatre_id = db.Column(
        db.Integer,
        db.ForeignKey("theatres.id"),
        nullable=False
    )

    screen = db.Column(
        db.String(50),
        nullable=True
    )

    show_date = db.Column(
        db.Date,
        nullable=False
    )

    show_time = db.Column(
        db.Time,
        nullable=False
    )

    price = db.Column(
        db.Float,
        nullable=False,
        default=0
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    # Seats belonging to this show
    seats = db.relationship(
        "Seat",
        backref="show",
        lazy=True
    )

    def __repr__(self):
        return f"<Show {self.id}>"


# ============================================================
# SEAT MODEL - SMART RESERVATION
# ============================================================

class Seat(db.Model):
    __tablename__ = "seats"
    

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    show_id = db.Column(
        db.Integer,
        db.ForeignKey("shows.id"),
        nullable=False
    )

    seat_number = db.Column(
        db.String(20),
        nullable=False
    )

    seat_type = db.Column(
        db.String(50),
        default="Regular"
    )

    price = db.Column(
        db.Float,
        nullable=False,
        default=0
    )

    status = db.Column(
        db.String(20),
        default="Available"
    )
    reservation_token = db.Column(
        db.String(100),
        nullable=True,
        index=True
    )
    reserved_by = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    reserved_until = db.Column(
        db.DateTime,
        nullable=True
    )

    def __repr__(self):
        return f"<Seat {self.seat_number}>"


# ============================================================
# BOOKING MODEL
# ============================================================

class Booking(db.Model):
    __tablename__ = "bookings"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    booking_id = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    show_id = db.Column(
        db.Integer,
        db.ForeignKey("shows.id"),
        nullable=False
    )

    seats = db.Column(
        db.String(255),
        nullable=False
    )

    total_amount = db.Column(
        db.Float,
        nullable=False
    )

    payment_reference = db.Column(
        db.String(150),
        nullable=True
    )

    booking_status = db.Column(
        db.String(50),
        default="Confirmed"
    )

    ticket_path = db.Column(
        db.String(255),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref=db.backref("bookings", lazy=True)
    )

    show = db.relationship(
        "Show",
        backref=db.backref("bookings", lazy=True)
    )

    def __repr__(self):
        return f"<Booking {self.booking_id}>"


# ============================================================
# REVIEW MODEL
# ============================================================

class Review(db.Model):
    __tablename__ = "reviews"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    movie_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id"),
        nullable=False
    )

    rating = db.Column(
        db.Integer,
        nullable=False
    )

    comment = db.Column(
        db.Text,
        nullable=True
    )

    verified_viewer = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    is_reported = db.Column(
        db.Boolean,
        default=False,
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

    user = db.relationship(
        "User",
        backref=db.backref("reviews", lazy=True)
    )

    movie = db.relationship(
        "Movie",
        backref=db.backref("reviews", lazy=True)
    )

    def __repr__(self):
        return f"<Review {self.id}>"


# ============================================================
# WISHLIST MODEL
# ============================================================

class Wishlist(db.Model):
    __tablename__ = "wishlist"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    movie_id = db.Column(
        db.Integer,
        db.ForeignKey("movies.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow
    )

    user = db.relationship(
        "User",
        backref=db.backref("wishlist_items", lazy=True)
    )

    movie = db.relationship(
        "Movie",
        backref=db.backref("wishlisted_by", lazy=True)
    )

    def __repr__(self):
        return f"<Wishlist {self.id}>"