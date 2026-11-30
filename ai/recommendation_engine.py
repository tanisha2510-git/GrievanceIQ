# recommendation_engine.py
# PURPOSE: Asks Gemini for preventive recommendations based on root cause.
# FUTURE CODE:
#   - get_recommendations(root_cause, category) →
#       1. Take the root cause and category as input
#       2. Use the recommendation prompt from prompt_templates.py
#       3. Send to Gemini API
#       4. Return a list of actionable steps to prevent the issue recurring
