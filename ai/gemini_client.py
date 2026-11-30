# gemini_client.py
# PURPOSE: Sets up the connection to the Gemini API.
#          This is initialized ONCE and reused by all other AI files.
# FUTURE CODE:
#   - Load the API key from the .env file
#   - Configure the google-generativeai library
#   - Create a reusable model object (e.g. gemini-1.5-flash)
#   - Provide a simple send_prompt(prompt) function that calls the API
