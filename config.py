import os

class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'your_secret_key_here')
    MONGO_URI = os.getenv('MONGO_URI', 'your_mongodb_atlas_uri')
    MAILEROO_API_KEY = os.getenv('MAILEROO_API_KEY', 'your_maileroo_api_key')

