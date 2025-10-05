import os
import re
import json
import logging
import sqlite3
from flask import Flask, request, redirect, session, g, render_template_string, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from youtubesearchpython import VideosSearch
# Optional: Google GenAI client
try:
    import google.generativeai as genai
except Exception:
    genai = None

# ---------------- Basic config ----------------
logging.basicConfig(level=logging.INFO)
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-super-secret-key")
DATABASE = os.environ.get("DATABASE_PATH", "users.db")
# GENAI_KEY = os.environ.get("GENAI_API_KEY", "")
# GENAI_KEY = "AIzaSyDe7d5oU2vAK_-uMgQfH2qrPJQ4fjkp1Bc"
GENAI_KEY = "AIzaSyD8grmA5JrtyG6Ipes5Tvl34KsJeMcVWQE"
GENAI_MODEL = "gemini-2.0-flash"

if genai and GENAI_KEY:
    try:
        genai.configure(api_key=GENAI_KEY)
        logging.info("GenAI configured from environment variable.")
    except Exception:
        logging.exception("Failed to configure GenAI client. Using fallback.")

# ---------------- DB helpers ----------------
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE, check_same_thread=False)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    with app.app_context():
        db = get_db()
        db.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            language TEXT,
            diet TEXT,
            allergies TEXT,
            likes TEXT,
            hates TEXT
        )""")
        db.commit()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db:
        db.close()

# ---------------- Utilities ----------------
def valid_password(pwd: str) -> bool:
    return bool(pwd and len(pwd) >= 6 and re.search(r"\d", pwd) and re.search(r"[!@#$%^&*(),.?\":{}|<>]", pwd))

def get_user_profile(username: str):
    db = get_db()
    row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
    if not row:
        return None
    def _safe_json(val):
        if not val: return []
        try: return json.loads(val)
        except: return [x.strip() for x in val.split(",") if x.strip()]
    return {
        "username": row["username"],
        "language": row["language"] or "",
        "diet": row["diet"] or "",
        "allergies": _safe_json(row["allergies"]),
        "likes": _safe_json(row["likes"]),
        "hates": _safe_json(row["hates"]),
    }

# def generate_recipe_or_plan(user_profile: dict, query: str):
#     query_lower = query.lower()
#     try:
        
#         if query_lower.startswith("weekly plan") or query_lower.startswith("recipe hive recipe"):
#             likes = user_profile.get("likes") or []
#             hates = set(user_profile.get("hates") or [])
#             default_meals = [
#                 ("Oatmeal", "Lentil soup", "Grilled veggies"),
#                 ("Smoothie", "Chapati veg curry", "Stir-fry tofu"),
#                 ("Poha", "Rice+dal", "Baked paneer"),
#                 ("Idli", "Veg biryani", "Dal+veggies"),
#                 ("Yogurt+nuts", "Pasta", "Grilled chicken/tofu"),
#                 ("Egg scramble", "Rice bowls", "Light curry"),
#                 ("Fruit+nuts", "Salad", "Soup+bread")
#             ]
#             plan = []
#             days = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
#             for i, day in enumerate(days):
#                 b,l,d = default_meals[i]
#                 if likes:
#                     candidate = likes[i % len(likes)]
#                     if candidate not in hates:
#                         d += f" + {candidate}"
#                 plan.append({"day": day, "meals": {"Breakfast": b, "Lunch": l, "Dinner": d}})
#             return {"type":"weekly_plan", "plan": plan}
        
#         if genai:
#             model = genai.TextGenerationModel(model=GENAI_MODEL)
#             response = model.predict(
#                 f"User profile: {user_profile}\nUser query: {query}\nPlease provide a detailed, friendly response."
#             )
#             return {"type": "llm_response", "content": response.text}
#         else:
#             return {"type":"llm_response", "content": "🍳 Sorry! AI generation is not configured."}
#     except Exception as e:
#         logging.exception("Error generating response")
#         return {"type":"llm_response", "content":"❌ Something went wrong while generating the response."}

# def fetch_youtube_link(query: str, language: str = "English") -> str:
#     """
#     Search YouTube for the user query in preferred language and return the top video embed link.
#     """
#     search_query = f"{query} in {language}"
#     try:
#         videosSearch = VideosSearch(search_query, limit=1)
#         results = videosSearch.result()
#         video_id = results['result'][0]['id']
#         return f"https://www.youtube.com/embed/{video_id}"
#     except Exception as e:
#         logging.warning(f"YouTube search failed: {e}")
#         # fallback to placeholder video
#         return "https://www.youtube.com/embed/dQw4w9WgXcQ"
    
# from youtubesearchpython import VideosSearch
import logging
import json

def generate_recipe_or_plan(user_profile: dict, query: str):
    """
    Generate a recipe or weekly meal plan.
    Uses GenAI if available; otherwise falls back to a local deterministic generator.
    Automatically fetches a relevant YouTube video for recipes.
    """
    # ----- Prepare prompt for GenAI -----
    prompt_template = """
You are a professional chef and nutritionist. Based on the user's preferences, generate a recipe or a weekly meal plan.

User Profile:
- Language: __LANG__
- Diet: __DIET__
- Allergies: __ALLERGIES__
- Likes: __LIKES__
- Hates: __HATES__

User Query: "__QUERY__"

Instructions:
1) If the user asks for a single recipe, return ONLY valid JSON in this format:
{
  "type": "recipe",
  "title": "Recipe Title",
  "description": "Short description (1-2 sentences).",
  "steps": ["Step 1", "Step 2", "..."],
  "ingredients": ["Ingredient 1", "Ingredient 2"],
  "youtube_link": "https://www.youtube.com/embed/VIDEO_ID"
}

2) If the user asks for a weekly plan, return ONLY valid JSON in this format:
{
  "type": "weekly_plan",
  "plan": [
    {"day": "Monday", "meals": {"Breakfast": "Dish", "Lunch": "Dish", "Dinner": "Dish"}},
    ...
    {"day": "Sunday", "meals": {...}}
  ]
}

Make sure to obey the user's diet and avoid allergies/hates.
"""

    prompt = (prompt_template
              .replace("__LANG__", user_profile.get("language", "English"))
              .replace("__DIET__", user_profile.get("diet", ""))
              .replace("__ALLERGIES__", ", ".join(user_profile.get("allergies", [])))
              .replace("__LIKES__", ", ".join(user_profile.get("likes", [])))
              .replace("__HATES__", ", ".join(user_profile.get("hates", [])))
              .replace("__QUERY__", query))

    # ----- Try GenAI -----
    content = None
    if genai and GENAI_KEY:
        try:
            if hasattr(genai, "generate_text"):
                resp = genai.generate_text(model=GENAI_MODEL, prompt=prompt)
                content = getattr(resp, "text", None) or (resp.get("text") if isinstance(resp, dict) else None)
            elif hasattr(genai, "generate"):
                resp = genai.generate(model=GENAI_MODEL, prompt=prompt)
                content = getattr(resp, "text", None) or (resp.get("output") if isinstance(resp, dict) else None)
            else:
                model_cls = getattr(genai, "GenerativeModel", None)
                if model_cls:
                    m = genai.GenerativeModel(GENAI_MODEL)
                    resp = m.generate_content(prompt)
                    content = getattr(resp, "text", None)
        except Exception:
            logging.exception("GenAI call failed - falling back to local generator.")

    # ----- Parse GenAI response if available -----
    if content:
        content = content.strip()
        if content.startswith("```"):
            try:
                idx = content.find("\n")
                content = content[idx+1:] if "\n" in content else content
                if content.endswith("```"):
                    content = content[:-3].strip()
            except Exception:
                pass
        try:
            return json.loads(content)
        except Exception:
            logging.exception("Failed to parse GenAI response; using local fallback.")

    # ----- Local fallback -----
    q = query.lower()
    if "plan" in q or "weekly" in q:
        # 7-day simple plan
        likes = user_profile.get("likes", []) or []
        hates = set(user_profile.get("hates", []) or [])
        default_meals = [
            ("Oatmeal with fruit", "Lentil soup with rice", "Grilled vegetables & quinoa"),
            ("Smoothie bowl", "Chapati + mixed veg curry", "Stir-fry tofu & veggies"),
            ("Poha / Upma", "Rice + dal + sabzi", "Baked fish / paneer with salad"),
            ("Idli + sambar", "Vegetable biryani", "Dal + roasted veggies"),
            ("Greek yogurt + nuts", "Pasta with tomato sauce", "Grilled chicken / tofu with greens"),
            ("Eggs or tofu scramble", "Rice bowls with veggies", "Light curry & chapati"),
            ("Fruit + nuts", "Leftover bowl / salad", "Soup & whole-grain bread")
        ]
        plan = []
        days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        for i, day in enumerate(days):
            b, l, d = default_meals[i]
            if likes:
                candidate = likes[i % len(likes)]
                if candidate not in hates:
                    d = f"{candidate} (adapted)"
            plan.append({"day": day, "meals": {"Breakfast": b, "Lunch": l, "Dinner": d}})
        return {"type": "weekly_plan", "plan": plan}

    # ----- Single recipe fallback -----
    title = f"Quick {user_profile.get('diet', '').title() or 'Balanced'} Stir-Fry"
    ingredients = ["1 tbsp oil", "2 cups mixed vegetables (cut)", "1 garlic clove (minced)",
                   "1/2 tsp salt", "1 tbsp soy sauce", "Serve with rice or noodles"]
    ing_filtered = []
    for ing in ingredients:
        low = ing.lower()
        skip = False
        for a in user_profile.get("allergies", []) + user_profile.get("hates", []):
            if a and a.lower() in low:
                skip = True
                break
        if not skip:
            ing_filtered.append(ing)
    if not ing_filtered:
        ing_filtered = ["Assorted vegetables (use what you can)", "Salt to taste", "Oil", "Serve with rice or bread"]

    steps = [
        "Heat oil in a pan over medium heat. Add minced garlic and sauté until fragrant.",
        "Add mixed vegetables and stir-fry until just tender-crisp.",
        "Stir in soy sauce and salt. Cook for 1-2 more minutes and adjust seasoning.",
        "Serve hot with rice or noodles."
    ]

    # ----- YouTube search -----
    # ----- YouTube search fallback -----
    # ----- YouTube search -----
# ----- YouTube search fallback -----
    FALLBACK_VIDEO_ID = "dQw4w9WgXcQ"
    video_embed_url = f"https://www.youtube.com/embed/{FALLBACK_VIDEO_ID}"

    try:
        search_query = f"{query} recipe in {language}"
        search_term = f"ytsearch1:{search_query}"
        command = [
            'yt-dlp', '--print', 'id', '--skip-download',
            '--match-filter', 'duration < 1800 & !is_live & availability = "public"',
            search_term
        ]
        result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=20)
        video_id = result.stdout.strip().split('\n')[0]
        if video_id and len(video_id) == 11:
            video_embed_url = f"https://www.youtube.com/embed/{video_id}"
            logging.info(f"Successfully found YouTube video ID: {video_id}")
        else:
            logging.warning("yt-dlp returned invalid ID. Using fallback.")
    except Exception as e:
        logging.error(f"An error occurred during YouTube search: {e}")
    # --- END OF TRY/EXCEPT BLOCK ---

    # 6. Final safe print statements
    print(f"\nFinal URL used: {video_embed_url}")
    with("log.txt",'w') as f:
      f.write(video_embed_url)
    

    final_result_dict = {
        "type": "recipe",
        "title": title,
        "description": "A quick, adaptable stir-fry tailored to simple tastes and quick prep.",
        "steps": steps,
        "ingredients": ing_filtered,
        "youtube_link": video_embed_url
    }

    print(final_result_dict)
    return final_result_dict


# ---------------- UI Templates ----------------
# Modern Base Template with Dark Theme and Animations
BASE_UI = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>PlatePilot - Your Smart Cooking Companion</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }
    
    :root {
      --primary: #6366f1;
      --primary-dark: #4f46e5;
      --secondary: #f59e0b;
      --success: #10b981;
      --danger: #ef4444;
      --warning: #f59e0b;
      --dark: #0f172a;
      --dark-light: #1e293b;
      --gray: #64748b;
      --gray-light: #cbd5e1;
      --white: #ffffff;
      --bg-gradient: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      --card-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
      --card-shadow-hover: 0 35px 60px -12px rgba(0, 0, 0, 0.3);
    }
    
    body {
      font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
      background: var(--bg-gradient);
      color: var(--white);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      line-height: 1.6;
    }
    
    .container {
      background: rgba(255, 255, 255, 0.95);
      backdrop-filter: blur(20px);
      border: 1px solid rgba(255, 255, 255, 0.2);
      padding: 2rem;
      border-radius: 24px;
      width: 100%;
      max-width: 1000px;
      box-shadow: var(--card-shadow);
      color: var(--dark);
      animation: slideUp 0.6s ease-out;
      position: relative;
      overflow: hidden;
    }
    
    .container::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 4px;
      background: linear-gradient(90deg, var(--primary), var(--secondary), var(--success));
    }
    
    @keyframes slideUp {
      from {
        opacity: 0;
        transform: translateY(30px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }
    
    .logo {
      display: flex;
      align-items: center;
      justify-content: center;
      margin-bottom: 2rem;
      font-size: 2.5rem;
      font-weight: 700;
      color: var(--primary);
      text-align: center;
    }
    
    .logo::before {
      content: '🍽️';
      margin-right: 12px;
      font-size: 3rem;
    }
    
    h1, h2, h3 {
      margin: 0 0 1.5rem 0;
      color: var(--dark);
      font-weight: 600;
    }
    
    h1 { font-size: 2.5rem; text-align: center; }
    h2 { font-size: 1.8rem; text-align: center; color: var(--primary); }
    h3 { font-size: 1.4rem; }
    
    .subtitle {
      text-align: center;
      color: var(--gray);
      margin-bottom: 2rem;
      font-size: 1.1rem;
    }
    
    form {
      display: flex;
      flex-direction: column;
      gap: 1.5rem;
    }
    
    .form-group {
      position: relative;
    }
    
    .form-label {
      display: block;
      font-weight: 500;
      color: var(--dark);
      margin-bottom: 0.5rem;
      font-size: 0.875rem;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    
    input[type="text"],
    input[type="password"],
    textarea {
      width: 100%;
      padding: 1rem 1.25rem;
      border: 2px solid var(--gray-light);
      border-radius: 12px;
      font-size: 1rem;
      font-family: inherit;
      transition: all 0.3s ease;
      background: var(--white);
      color: var(--dark);
    }
    
    input[type="text"]:focus,
    input[type="password"]:focus,
    textarea:focus {
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 4px rgba(99, 102, 241, 0.1);
      transform: translateY(-2px);
    }
    
    input::placeholder {
      color: var(--gray);
    }
    
    .btn {
      padding: 1rem 2rem;
      border: none;
      border-radius: 12px;
      font-size: 1rem;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
      transition: all 0.3s ease;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      position: relative;
      overflow: hidden;
    }
    
    .btn::before {
      content: '';
      position: absolute;
      top: 0;
      left: -100%;
      width: 100%;
      height: 100%;
      background: linear-gradient(90deg, transparent, rgba(255,255,255,0.3), transparent);
      transition: left 0.5s;
    }
    
    .btn:hover::before {
      left: 100%;
    }
    
    .btn-primary {
      background: linear-gradient(135deg, var(--primary), var(--primary-dark));
      color: var(--white);
      box-shadow: 0 4px 15px rgba(99, 102, 241, 0.3);
    }
    
    .btn-primary:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 25px rgba(99, 102, 241, 0.4);
    }
    
    .btn-success {
      background: linear-gradient(135deg, var(--success), #059669);
      color: var(--white);
      box-shadow: 0 4px 15px rgba(16, 185, 129, 0.3);
    }
    
    .btn-success:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 25px rgba(16, 185, 129, 0.4);
    }
    
    .btn-warning {
      background: linear-gradient(135deg, var(--warning), #d97706);
      color: var(--white);
      box-shadow: 0 4px 15px rgba(245, 158, 11, 0.3);
    }
    
    .btn-warning:hover {
      transform: translateY(-2px);
      box-shadow: 0 8px 25px rgba(245, 158, 11, 0.4);
    }
    
    .btn-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1rem;
    }
    
    .message {
      background: linear-gradient(135deg, #dbeafe, #bfdbfe);
      border-left: 4px solid var(--primary);
      padding: 1.5rem;
      border-radius: 12px;
      margin-bottom: 1.5rem;
      animation: fadeIn 0.5s ease-out;
    }
    
    .error-message {
      background: linear-gradient(135deg, #fee2e2, #fecaca);
      border-left: 4px solid var(--danger);
      padding: 1.5rem;
      border-radius: 12px;
      color: #991b1b;
      margin-bottom: 1.5rem;
      animation: shake 0.5s ease-out;
    }
    
    .success-message {
      background: linear-gradient(135deg, #d1fae5, #a7f3d0);
      border-left: 4px solid var(--success);
      padding: 1.5rem;
      border-radius: 12px;
      color: #065f46;
      margin-bottom: 1.5rem;
      animation: fadeIn 0.5s ease-out;
    }
    
    @keyframes fadeIn {
      from { opacity: 0; transform: translateY(10px); }
      to { opacity: 1; transform: translateY(0); }
    }
    
    @keyframes shake {
      0%, 20%, 50%, 80%, 100% { transform: translateX(0); }
      10% { transform: translateX(-5px); }
      30% { transform: translateX(5px); }
      60% { transform: translateX(-3px); }
      90% { transform: translateX(3px); }
    }
    
    .recipe-card {
      background: var(--white);
      padding: 2rem;
      border-radius: 20px;
      box-shadow: var(--card-shadow);
      margin-top: 2rem;
      border: 1px solid rgba(99, 102, 241, 0.1);
      animation: slideUp 0.6s ease-out;
    }
    
    .recipe-title {
      font-size: 1.8rem;
      color: var(--primary);
      margin-bottom: 1rem;
      display: flex;
      align-items: center;
    }
    
    .recipe-title::before {
      content: '👨‍🍳';
      margin-right: 12px;
      font-size: 2rem;
    }
    
    .youtube-container {
      position: relative;
      width: 100%;
      padding-bottom: 56.25%;
      height: 0;
      overflow: hidden;
      border-radius: 16px;
      margin: 1.5rem 0;
      box-shadow: 0 10px 25px rgba(0, 0, 0, 0.15);
    }
    
    .youtube-container iframe {
      position: absolute;
      top: 0;
      left: 0;
      width: 100%;
      height: 100%;
      border-radius: 16px;
    }
    
    .recipe-section {
      margin: 2rem 0;
    }
    
    .section-title {
      font-size: 1.3rem;
      color: var(--primary);
      margin-bottom: 1rem;
      display: flex;
      align-items: center;
      font-weight: 600;
    }
    
    .section-title.ingredients::before {
      content: '🛒';
      margin-right: 8px;
    }
    
    .section-title.instructions::before {
      content: '📝';
      margin-right: 8px;
    }
    
    ol, ul {
      padding-left: 1.5rem;
    }
    
    li {
      margin-bottom: 0.8rem;
      line-height: 1.6;
    }
    
    table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 1.5rem;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 4px 15px rgba(0, 0, 0, 0.1);
    }
    
    th {
      background: linear-gradient(135deg, var(--primary), var(--primary-dark));
      color: var(--white);
      padding: 1.2rem;
      font-weight: 600;
      text-align: left;
    }
    
    td {
      padding: 1.2rem;
      border-bottom: 1px solid var(--gray-light);
      background: var(--white);
    }
    
    tr:hover td {
      background: #f8fafc;
    }
    
    .logout-section {
      text-align: center;
      margin-top: 2rem;
      padding-top: 2rem;
      border-top: 2px solid var(--gray-light);
    }
    
    .logout-link {
      display: inline-flex;
      align-items: center;
      color: var(--gray);
      text-decoration: none;
      font-weight: 500;
      padding: 0.75rem 1.5rem;
      border-radius: 50px;
      transition: all 0.3s ease;
      border: 2px solid var(--gray-light);
    }
    
    .logout-link:hover {
      color: var(--danger);
      border-color: var(--danger);
      transform: translateY(-2px);
    }
    
    .logout-link::before {
      content: '👋';
      margin-right: 8px;
    }
    
    .password-requirements {
      background: #f1f5f9;
      padding: 1rem;
      border-radius: 8px;
      font-size: 0.875rem;
      color: var(--gray);
      margin-top: 0.5rem;
    }
    
    .welcome-header {
      text-align: center;
      margin-bottom: 2rem;
    }
    
    .welcome-emoji {
      font-size: 3rem;
      margin-bottom: 1rem;
      display: block;
    }
    
    .chat-input-container {
      position: relative;
      margin-bottom: 1rem;
    }
    
    .chat-input {
      padding-right: 120px;
    }
    
    .chat-submit {
      position: absolute;
      right: 8px;
      top: 50%;
      transform: translateY(-50%);
      padding: 0.75rem 1.5rem;
      border-radius: 8px;
    }
    
    @media (max-width: 768px) {
      .container {
        padding: 1.5rem;
        margin: 10px;
      }
      
      .logo {
        font-size: 2rem;
      }
      
      .logo::before {
        font-size: 2.5rem;
      }
      
      h1 { font-size: 2rem; }
      h2 { font-size: 1.5rem; }
      
      .btn-row {
        grid-template-columns: 1fr;
      }
      
      .chat-input {
        padding-right: 1.25rem;
      }
      
      .chat-submit {
        position: static;
        transform: none;
        width: 100%;
        margin-top: 1rem;
      }
      
      .chat-input-container {
        position: static;
      }
    }
  </style>
</head>
<body>
  <div class="container">
    <div class="logo">PlatePilot</div>
    {{ content|safe }}
    {% if session.get('user') %}
      <div class="logout-section">
        <a href="{{ url_for('logout') }}" class="logout-link">Logout</a>
      </div>
    {% endif %}
  </div>
</body>
</html>
"""

# Modern Login UI
LOGIN_UI = """
<h2>Welcome to Your Culinary Journey</h2>
<p class="subtitle">Sign in to discover personalized recipes and meal plans</p>

{% if message %}
  <div class="{{ 'error-message' if '❌' in message else 'success-message' }}">{{ message }}</div>
{% endif %}

<form method="post">
  <div class="form-group">
    <label class="form-label">Username</label>
    <input name="username" type="text" placeholder="Enter your username" required />
  </div>
  
  <div class="form-group">
    <label class="form-label">Password</label>
    <input name="password" type="password" placeholder="Enter your password" required />
  </div>
  
  <div class="btn-row">
    <button name="login" type="submit" class="btn btn-primary">Sign In</button>
    <button name="signup" type="submit" class="btn btn-success">Create Account</button>
  </div>
  
  <div class="password-requirements">
    <strong>Password Requirements:</strong><br>
    • Minimum 6 characters<br>
    • At least one digit<br>
    • At least one special character (!@#$%^&*...)
  </div>
</form>
"""

# Modern Profile UI
PROFILE_UI = """
<div class="welcome-header">
  <span class="welcome-emoji">👨‍🍳</span>
  <h2>Welcome, {{ username }}!</h2>
  <p class="subtitle">Tell us about your culinary preferences to get personalized recommendations</p>
</div>

<form method="post">
  <div class="form-group">
    <label class="form-label">Preferred Language</label>
    <input name="language" type="text" placeholder="e.g., English, Spanish, Hindi" value="{{ user_profile.language }}" required />
  </div>
  
  <div class="form-group">
    <label class="form-label">Dietary Preference</label>
    <input name="diet" type="text" placeholder="e.g., Vegetarian, Vegan, Mediterranean, Keto" value="{{ user_profile.diet }}" required />
  </div>
  
  <div class="form-group">
    <label class="form-label">Food Allergies</label>
    <input name="allergies" type="text" placeholder="e.g., Nuts, Dairy, Gluten (comma separated)" value="{{ ', '.join(user_profile.allergies) }}" />
  </div>
  
  <div class="form-group">
    <label class="form-label">Foods You Love</label>
    <input name="likes" type="text" placeholder="e.g., Chicken, Rice, Tomatoes (comma separated)" value="{{ ', '.join(user_profile.likes) }}" />
  </div>
  
  <div class="form-group">
    <label class="form-label">Foods You Dislike</label>
    <input name="hates" type="text" placeholder="e.g., Mushrooms, Spinach, Fish (comma separated)" value="{{ ', '.join(user_profile.hates) }}" />
  </div>
  
  <button type="submit" class="btn btn-warning" style="width: 100%;">Save My Preferences</button>
</form>
"""

# Modern Chat UI
CHAT_UI = """
<div class="welcome-header">
  <span class="welcome-emoji">🍽️</span>
  <h2>Hello, {{ username }}!</h2>
  <p class="subtitle">What would you like to cook today? Ask for a recipe or weekly meal plan.</p>
</div>

<form method="post">
  <div class="chat-input-container">
    <input name="msg" type="text" class="chat-input" placeholder="Try: 'Quick chicken curry recipe' or 'Vegetarian weekly meal plan'" required />
    <button type="submit" class="btn btn-primary chat-submit">Get Recipe</button>
  </div>
</form>

{% if response_html %}
  {{ response_html|safe }}
{% endif %}
"""
# ---------------- Routes ----------------
@app.route("/", methods=["GET","POST"])
def index():
    if session.get("user"): return redirect(url_for("chat"))
    message = ""
    if request.method=="POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()
        db = get_db()
        if "signup" in request.form:
            if not valid_password(password):
                message = "❌ Password must be 6+ chars, include digit & special char."
            else:
                try:
                    db.execute("INSERT INTO users (username,password,language,diet,allergies,likes,hates) VALUES (?,?,?,?,?,?,?)",
                               (username, generate_password_hash(password), "", "", "[]", "[]", "[]"))
                    db.commit()
                    session["user"]=username
                    return redirect(url_for("profile"))
                except sqlite3.IntegrityError:
                    message = "❌ User already exists!"
        elif "login" in request.form:
            row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
            if row and (check_password_hash(row["password"], password) or row["password"]==password):
                session["user"]=username
                if not row["language"]: return redirect(url_for("profile"))
                return redirect(url_for("chat"))
            message = "❌ Invalid username or password!"
    content = render_template_string(LOGIN_UI, message=message)
    return render_template_string(BASE_UI, content=content)

@app.route("/profile", methods=["GET","POST"])
def profile():
    if "user" not in session: return redirect(url_for("index"))
    username = session["user"]
    profile = get_user_profile(username) or {"language":"","diet":"","allergies":[],"likes":[],"hates":[]}
    if request.method=="POST":
        def _to_json(s): return json.dumps([x.strip() for x in (s or "").split(",") if x.strip()])
        db = get_db()
        db.execute("UPDATE users SET language=?,diet=?,allergies=?,likes=?,hates=? WHERE username=?",
                   ((request.form.get("language") or "").strip(),
                    (request.form.get("diet") or "").strip(),
                    _to_json(request.form.get("allergies","")),
                    _to_json(request.form.get("likes","")),
                    _to_json(request.form.get("hates","")),
                    username))
        db.commit()
        return redirect(url_for("chat"))
    content = render_template_string(PROFILE_UI, username=username, user_profile=profile)
    return render_template_string(BASE_UI, content=content)

@app.route("/chat", methods=["GET", "POST"])
def chat():
    if "user" not in session:
        return redirect(url_for("index"))

    username = session["user"]
    profile = get_user_profile(username)
    if not profile or not profile.get("language"):
        return redirect(url_for("profile"))

    response_html = ""

    if request.method == "POST":
        msg = (request.form.get("msg") or "").strip()
        if not msg:
            response_html = "<div class='error-message'>Please enter a query.</div>"
        else:
            res = generate_recipe_or_plan(profile, msg)

            if res["type"] == "weekly_plan":
                # Build table for weekly plan
                table = "<table><tr><th>Day</th><th>Breakfast</th><th>Lunch</th><th>Dinner</th></tr>"
                for day_info in res["plan"]:
                    meals = day_info["meals"]
                    table += "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                        day_info["day"], meals["Breakfast"], meals["Lunch"], meals["Dinner"]
                    )
                table += "</table>"
                response_html = f"<div class='message'><h3>Your Weekly Meal Plan</h3>{table}</div>"

            elif res["type"] == "recipe":
                # Build recipe card
                steps_html = "<ol>" + "".join(f"<li>{step}</li>" for step in res["steps"]) + "</ol>"
                ingredients_html = "<ul>" + "".join(f"<li>{ing}</li>" for ing in res["ingredients"]) + "</ul>"
                response_html = (
                    f"<div class='message'>"
                    f"<h3>{res['title']}</h3>"
                    f"<p>{res['description']}</p>"
                    f"<h4>Ingredients:</h4>{ingredients_html}"
                    f"<h4>Steps:</h4>{steps_html}"
                    f"<h4>Video Tutorial:</h4>"
                    f"<iframe width='560' height='315' src='{res['youtube_link']}' "
                    f"frameborder='0' allowfullscreen></iframe>"
                    f"</div>"
                )

            elif res["type"] == "llm_response":
                # General LLM text response fallback
                response_html = f"<div class='message'><p>{res['content']}</p></div>"

            else:
                response_html = "<div class='error-message'>❌ Unknown response type.</div>"

    content = render_template_string(CHAT_UI, username=username, response_html=response_html)
    return render_template_string(BASE_UI, content=content)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

if __name__=="__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)), debug=False)
