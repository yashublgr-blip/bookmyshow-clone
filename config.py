import os

class Config:

    SECRET_KEY = "bookmyshow_secret_key"

    SQLALCHEMY_DATABASE_URI = "mysql+pymysql://root:Yashu%402004@localhost/bookmyshow"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    UPLOAD_FOLDER = os.path.join("static", "posters")

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

    MAIL_SERVER = "smtp.gmail.com"
    MAIL_PORT = 587
    MAIL_USE_TLS = True
    MAIL_USERNAME = "your_email@gmail.com"
    MAIL_PASSWORD = "your_app_password"

    RAZORPAY_KEY_ID = "YOUR_RAZORPAY_KEY"
    RAZORPAY_KEY_SECRET = "YOUR_RAZORPAY_SECRET"