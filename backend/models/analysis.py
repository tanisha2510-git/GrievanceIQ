# analysis.py
# PURPOSE: Stores the AI analysis results for each complaint.
# FUTURE CODE: An Analysis record has these columns:
#   - id               → unique ID
#   - complaint_id     → links back to the complaint it belongs to
#   - root_cause       → text returned by Gemini (the "why")
#   - recommendation   → preventive action text from Gemini
#   - similar_ids      → comma-separated IDs of similar past complaints
#   - analyzed_at      → when the AI ran this analysis
