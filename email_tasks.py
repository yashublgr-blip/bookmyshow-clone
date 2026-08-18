import os
import io
import smtplib

import qrcode

from email.message import EmailMessage

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4

from celery_app import celery

from app import app
from database import db
from models import Booking
from sqlalchemy.orm import joinedload

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 587

SENDER_EMAIL = os.environ.get("BMS_EMAIL")
SENDER_PASSWORD = os.environ.get("BMS_EMAIL_PASSWORD")


@celery.task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3}
)
def send_booking_ticket_email(self, booking_id):

    with app.app_context():

        print("========================================")
        print("BOOKING EMAIL TASK STARTED")
        print("BOOKING ID:", booking_id)
        print("========================================")

        if not SENDER_EMAIL:
            raise ValueError("BMS_EMAIL is not configured.")

        if not SENDER_PASSWORD:
            raise ValueError("BMS_EMAIL_PASSWORD is not configured.")

            # GET BOOKING

    booking = Booking.query.filter_by(
        booking_id=booking_id
    ).first()

    if not booking:
        raise ValueError(
            f"Booking {booking_id} not found."
        )

    if not booking.user:
        raise ValueError(
            "Booking user was not found."
        )

    show = booking.show

    if not show:
        raise ValueError(
            "Booking show was not found."
        )

    recipient_email = booking.user.email

    # ---------------------------------------------------------
    # CREATE PDF IN MEMORY
    # ---------------------------------------------------------

    pdf_buffer = io.BytesIO()

    pdf = canvas.Canvas(
        pdf_buffer,
        pagesize=A4
    )

    width, height = A4

    pdf.setFont(
        "Helvetica-Bold",
        24
    )

    pdf.drawCentredString(
        width / 2,
        height - 60,
        "BOOKMYSHOW"
    )

    pdf.setFont(
        "Helvetica-Bold",
        20
    )

    pdf.drawCentredString(
        width / 2,
        height - 95,
        "Movie Ticket"
    )

    pdf.setFont(
        "Helvetica-Bold",
        16
    )

    pdf.drawString(
        60,
        height - 145,
        "Booking Confirmed"
    )

    pdf.setFont(
        "Helvetica",
        11
    )

    y = height - 180

    details = [
        f"Booking ID: {booking.booking_id}",
        f"Movie: {show.movie.title}",
        f"Theatre: {show.theatre.name}",
        f"City: {show.theatre.city}",
        f"Date: {show.show_date}",
        f"Time: {show.show_time}",
        f"Seats: {booking.seats}",
        f"Payment Reference: {booking.payment_reference}",
        f"Status: {booking.booking_status}",
        f"Total Amount: Rs. {booking.total_amount:.2f}"
    ]

    for detail in details:

        pdf.drawString(
            60,
            y,
            detail
        )

        y -= 25

    # ---------------------------------------------------------
    # CREATE QR CODE
    # ---------------------------------------------------------

    qr_data = (
        f"BOOKMYSHOW TICKET\n"
        f"Booking ID: {booking.booking_id}\n"
        f"Movie: {show.movie.title}\n"
        f"Theatre: {show.theatre.name}\n"
        f"Date: {show.show_date}\n"
        f"Time: {show.show_time}\n"
        f"Seats: {booking.seats}\n"
        f"Amount: Rs.{booking.total_amount:.2f}"
    )

    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_L,
        box_size=8,
        border=4
    )

    qr.add_data(qr_data)
    qr.make(fit=True)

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

    qr_path = "email_ticket_qr.png"

    with open(
        qr_path,
        "wb"
    ) as qr_file:

        qr_file.write(
            qr_buffer.getvalue()
        )

    pdf.drawImage(
        qr_path,
        width - 220,
        height - 430,
        width=150,
        height=150
    )

    pdf.setFont(
        "Helvetica",
        10
    )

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

    pdf.save()

    pdf_buffer.seek(0)

    pdf_data = pdf_buffer.getvalue()

    # ---------------------------------------------------------
    # CREATE EMAIL
    # ---------------------------------------------------------

    message = EmailMessage()

    message["Subject"] = (
        f"BookMyShow Ticket - {booking.booking_id}"
    )

    message["From"] = SENDER_EMAIL

    message["To"] = recipient_email

    message.set_content(
        f"""
Hello {booking.user.name},

Your BookMyShow booking has been confirmed successfully.

Movie: {show.movie.title}
Theatre: {show.theatre.name}
Date: {show.show_date}
Time: {show.show_time}
Seats: {booking.seats}

Booking ID: {booking.booking_id}

Payment Reference:
{booking.payment_reference}

Total Amount:
₹{booking.total_amount:.2f}

Your PDF ticket is attached to this email.

Thank you for booking with BookMyShow!
"""
    )

    message.add_attachment(
        pdf_data,
        maintype="application",
        subtype="pdf",
        filename=f"{booking.booking_id}.pdf"
    )

    # ---------------------------------------------------------
    # SEND EMAIL
    # ---------------------------------------------------------

    with smtplib.SMTP(
        SMTP_SERVER,
        SMTP_PORT
    ) as server:

        server.starttls()

        server.login(
            SENDER_EMAIL,
            SENDER_PASSWORD
        )

        server.send_message(
            message
        )

    # ---------------------------------------------------------
    # CLEAN QR FILE
    # ---------------------------------------------------------

    try:

        os.remove(
            qr_path
        )

    except OSError:

        pass

    print("========================================")
    print("EMAIL SENT SUCCESSFULLY")
    print("TO:", recipient_email)
    print("BOOKING ID:", booking_id)
    print("========================================")

    return "Booking ticket email sent successfully."