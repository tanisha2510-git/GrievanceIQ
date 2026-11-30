# prompt_templates.py
# PURPOSE: Stores all Gemini AI prompts in one central place.
#          This makes it easy to improve AI behavior without changing other files.
# FUTURE CODE — Example prompts to be defined:
#
#   CLASSIFICATION_PROMPT = """
#       You are a complaint classification assistant.
#       Given the following complaint, assign it to exactly ONE category.
#       Categories: Billing, Technical, Service Quality, Delivery, Other
#       Complaint: {complaint_text}
#       Respond with the category name only.
#   """
#
#   ROOT_CAUSE_PROMPT = """
#       You are a root cause analysis expert.
#       Given this complaint in the {category} category:
#       "{complaint_text}"
#       Identify the most likely root cause in 2-3 sentences.
#   """
#
#   RECOMMENDATION_PROMPT = """
#       Given the root cause: "{root_cause}"
#       Suggest 3 specific preventive actions to stop this from repeating.
#       Be concise and practical.
#   """
