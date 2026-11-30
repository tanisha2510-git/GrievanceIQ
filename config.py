# config.py
# PURPOSE: Central configuration file for the entire application.
#          All settings are loaded from environment variables (from .env file).
#
# FUTURE CODE:
#   import os
#   from dotenv import load_dotenv
#   load_dotenv()
#
#   class Config:
#       SECRET_KEY = os.getenv("SECRET_KEY", "change-me-in-production")
#       GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
#       DATABASE_PATH = os.getenv("DATABASE_PATH", "database/grievanceiq.db")
#       DEBUG = os.getenv("DEBUG", "True") == "True"
#       GEMINI_MODEL = "gemini-3.5-flash"
