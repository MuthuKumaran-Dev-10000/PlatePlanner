import os
import re
import json
import logging
import sqlite3
import subprocess
from flask import Flask, request, redirect, session, g, render_template_string, url_for, make_response
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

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
GENAI_KEY = "AIzaSyD8grmA5JrtyG6Ipes5Tvl34KsJeMcVWQE"
GENAI_MODEL = "gemini-2.0-flash"

if genai and GENAI_KEY:
    try:
        genai.configure(api_key=GENAI_KEY)
        logging.info("GenAI configured from environment variable.")
    except Exception:
        logging.exception("Failed to configure GenAI client. Using fallback.")

# ---------------- Security Decorator ----------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def no_cache(f):
    """Decorator to prevent caching and browser back button issues"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        response = make_response(f(*args, **kwargs))
        response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, post-check=0, pre-check=0'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '-1'
        return response
    return decorated_function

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

def generate_recipe_or_plan(user_profile: dict, query: str):
    """Generate a recipe or weekly meal plan with YouTube integration"""
    
    # Prepare prompt for GenAI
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
  "ingredients": ["Ingredient 1", "Ingredient 2"]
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

    # Try GenAI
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

    # Parse GenAI response if available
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
            result = json.loads(content)
            # Add YouTube link if it's a recipe
            if result.get("type") == "recipe":
                result["youtube_link"] = get_youtube_link(query, user_profile.get("language", "English"))
            return result
        except Exception:
            logging.exception("Failed to parse GenAI response; using local fallback.")

    # Local fallback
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

    # Single recipe fallback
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

    return {
        "type": "recipe",
        "title": title,
        "description": "A quick, adaptable stir-fry tailored to simple tastes and quick prep.",
        "steps": steps,
        "ingredients": ing_filtered,
        "youtube_link": get_youtube_link(query, user_profile.get("language", "English"))
    }

def get_youtube_link(query: str, language: str = "English") -> str:
    """Get YouTube embed link for recipe"""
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
        logging.error(f"YouTube search failed: {e}")

    return video_embed_url

# ---------------- Modern UI Templates ----------------
BASE_UI = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>PlatePilot - Your Smart Cooking Companion</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&display=swap" rel="stylesheet">
  <style>
    * {
      margin: 0;
      padding: 0;
      box-sizing: border-box;
    }
    
    :root {
      --primary: #8B5FBF;
      --primary-light: #A374D0;
      --secondary: #FF6B6B;
      --accent: #4ECDC4;
      --success: #45B7D1;
      --warning: #FFA726;
      --danger: #EF5350;
      --dark: #2C3E50;
      --light: #F8F9FA;
      --gray: #6C757D;
      --white: #FFFFFF;
      --gradient-bg: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
      --gradient-card: linear-gradient(145deg, #ffffff 0%, #f8f9fa 100%);
      --shadow-soft: 0 10px 40px rgba(139, 95, 191, 0.1);
      --shadow-hover: 0 20px 60px rgba(139, 95, 191, 0.2);
    }
    
    body {
      font-family: 'Poppins', sans-serif;
      background: var(--gradient-bg);
      min-height: 100vh;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 20px;
      line-height: 1.6;
      color: var(--dark);
    }
    
    .container {
      background: var(--gradient-card);
      backdrop-filter: blur(20px);
      border: 1px solid rgba(255, 255, 255, 0.3);
      padding: 3rem;
      border-radius: 30px;
      width: 100%;
      max-width: 1100px;
      box-shadow: var(--shadow-soft);
      position: relative;
      overflow: hidden;
      animation: slideUp 0.8s cubic-bezier(0.22, 1, 0.36, 1);
    }
    
    .container::before {
      content: '';
      position: absolute;
      top: 0;
      left: 0;
      right: 0;
      height: 6px;
      background: linear-gradient(90deg, var(--primary), var(--secondary), var(--accent));
    }
    
    @keyframes slideUp {
      from {
        opacity: 0;
        transform: translateY(50px);
      }
      to {
        opacity: 1;
        transform: translateY(0);
      }
    }
    
    .brand {
      text-align: center;
      margin-bottom: 3rem;
      animation: fadeIn 1s ease-out 0.3s both;
    }
    
    .brand-logo {
      font-size: 4rem;
      margin-bottom: 1rem;
      display: block;
      filter: drop-shadow(0 4px 8px rgba(139, 95, 191, 0.3));
    }
    
    .brand-name {
      font-size: 3rem;
      font-weight: 700;
      background: linear-gradient(135deg, var(--primary), var(--secondary));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      letter-spacing: -2px;
    }
    
    .brand-tagline {
      font-size: 1.2rem;
      color: var(--gray);
      font-weight: 300;
      margin-top: 0.5rem;
    }
    
    h1, h2, h3 {
      margin: 0 0 1.5rem 0;
      color: var(--dark);
      font-weight: 600;
    }
    
    h2 {
      font-size: 2.2rem;
      text-align: center;
      background: linear-gradient(135deg, var(--primary), var(--secondary));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
    }
    
    .subtitle {
      text-align: center;
      color: var(--gray);
      margin-bottom: 2.5rem;
      font-size: 1.1rem;
      font-weight: 400;
    }
    
    .form-container {
      background: rgba(255, 255, 255, 0.7);
      padding: 2.5rem;
      border-radius: 20px;
      backdrop-filter: blur(10px);
      border: 1px solid rgba(255, 255, 255, 0.4);
    }
    
    form {
      display: flex;
      flex-direction: column;
      gap: 2rem;
    }
    
    .form-group {
      position: relative;
    }
    
    .form-label {
      display: block;
      font-weight: 600;
      color: var(--dark);
      margin-bottom: 0.8rem;
      font-size: 0.9rem;
      text-transform: uppercase;
      letter-spacing: 1px;
    }
    
    .form-input {
      width: 100%;
      padding: 1.2rem 1.5rem;
      border: 2px solid rgba(139, 95, 191, 0.2);
      border-radius: 15px;
      font-size: 1rem;
      font-family: inherit;
      transition: all 0.3s cubic-bezier(0.4, 0.0, 0.2, 1);
      background: rgba(255, 255, 255, 0.9);
      color: var(--dark);
    }
    
    .form-input:focus {
      outline: none;
      border-color: var(--primary);
      box-shadow: 0 0 0 4px rgba(139, 95, 191, 0.1);
      transform: translateY(-2px);
    }
    
    .form-input::placeholder {
      color: var(--gray);
      font-weight: 400;
    }
    
    .btn {
      padding: 1.2rem 2.5rem;
      border: none;
      border-radius: 15px;
      font-size: 1rem;
      font-weight: 600;
      font-family: inherit;
      cursor: pointer;
      transition: all 0.3s cubic-bezier(0.4, 0.0, 0.2, 1);
      text-transform: uppercase;
      letter-spacing: 1px;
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
      background: linear-gradient(90deg, transparent, rgba(255,255,255,0.4), transparent);
      transition: left 0.6s;
    }
    
    .btn:hover::before {
      left: 100%;
    }
    
    .btn-primary {
      background: linear-gradient(135deg, var(--primary), var(--primary-light));
      color: var(--white);
      box-shadow: 0 8px 25px rgba(139, 95, 191, 0.3);
    }
    
    .btn-primary:hover {
      transform: translateY(-3px);
      box-shadow: 0 15px 35px rgba(139, 95, 191, 0.4);
    }
    
    .btn-success {
      background: linear-gradient(135deg, var(--accent), var(--success));
      color: var(--white);
      box-shadow: 0 8px 25px rgba(78, 205, 196, 0.3);
    }
    
    .btn-success:hover {
      transform: translateY(-3px);
      box-shadow: 0 15px 35px rgba(78, 205, 196, 0.4);
    }
    
    .btn-warning {
      background: linear-gradient(135deg, var(--warning), #FF8A65);
      color: var(--white);
      box-shadow: 0 8px 25px rgba(255, 167, 38, 0.3);
    }
    
    .btn-warning:hover {
      transform: translateY(-3px);
      box-shadow: 0 15px 35px rgba(255, 167, 38, 0.4);
    }
    
    .btn-row {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 1.5rem;
    }
    
    .alert {
      padding: 1.5rem;
      border-radius: 15px;
      margin-bottom: 2rem;
      border-left: 5px solid;
      animation: slideIn 0.5s ease-out;
    }
    
    .alert-success {
      background: linear-gradient(135deg, #d4edda, #c3e6cb);
      border-color: var(--accent);
      color: #155724;
    }
    
    .alert-error {
      background: linear-gradient(135deg, #f8d7da, #f5c6cb);
      border-color: var(--danger);
      color: #721c24;
    }
    
    @keyframes slideIn {
      from { opacity: 0; transform: translateX(-20px); }
      to { opacity: 1; transform: translateX(0); }
    }
    
    .recipe-card {
      background: var(--gradient-card);
      padding: 3rem;
      border-radius: 25px;
      box-shadow: var(--shadow-soft);
      margin-top: 2rem;
      border: 1px solid rgba(139, 95, 191, 0.1);
      animation: slideUp 0.8s ease-out;
    }
    
    .recipe-header {
      text-align: center;
      margin-bottom: 2.5rem;
    }
    
    .recipe-icon {
      font-size: 4rem;
      margin-bottom: 1rem;
      display: block;
      filter: drop-shadow(0 4px 8px rgba(139, 95, 191, 0.2));
    }
    
    .recipe-title {
      font-size: 2.5rem;
      background: linear-gradient(135deg, var(--primary), var(--secondary));
      -webkit-background-clip: text;
      -webkit-text-fill-color: transparent;
      background-clip: text;
      margin-bottom: 1rem;
      font-weight: 700;
    }
    
    .recipe-description {
      color: var(--gray);
      font-size: 1.2rem;
      font-weight: 400;
    }
    
    .video-container {
      position: relative;
      width: 100%;
      padding-bottom: 56.25%;
      height: 0;
      overflow: hidden;
      border-radius: 20px;
      margin: 2rem 0;
      box-shadow: 0 15px 35px rgba(0, 0, 0, 0.2);
      border: 3px solid var(--white);
    }
    
    .video-container iframe {
      position: absolute;
      top: 0;
      left: 0;
      width: 100%;
      height: 100%;
      border-radius: 17px;
    }
    
    .recipe-section {
      margin: 3rem 0;
      background: rgba(255, 255, 255, 0.6);
      padding: 2rem;
      border-radius: 20px;
      border-left: 5px solid var(--primary);
    }
    
    .section-header {
      display: flex;
      align-items: center;
      margin-bottom: 1.5rem;
    }
    
    .section-icon {
      font-size: 2rem;
      margin-right: 1rem;
    }
    
    .section-title {
      font-size: 1.5rem;
      color: var(--primary);
      font-weight: 600;
    }
    
    .recipe-list {
      list-style: none;
      padding: 0;
    }
    
    .recipe-list li {
      padding: 1rem 0;
      border-bottom: 1px solid rgba(139, 95, 191, 0.1);
      font-size: 1.1rem;
      position: relative;
      padding-left: 2rem;
    }
    
    .recipe-list li:last-child {
      border-bottom: none;
    }
    
    .recipe-list li::before {
      content: '•';
      color: var(--primary);
      font-weight: bold;
      position: absolute;
      left: 0;
      font-size: 1.5rem;
    }
    
    .recipe-list.numbered li {
      counter-increment: step-counter;
    }
    
    .recipe-list.numbered li::before {
      content: counter(step-counter);
      background: var(--primary);
      color: var(--white);
      border-radius: 50%;
      width: 1.5rem;
      height: 1.5rem;
      display: flex;
      align-items: center;
      justify-content: center;
      font-size: 0.8rem;
      font-weight: 600;
    }
    
    .recipe-list.numbered {
      counter-reset: step-counter;
    }
    
    .meal-plan-table {
      width: 100%;
      border-collapse: collapse;
      margin-top: 2rem;
      border-radius: 20px;
      overflow: hidden;
      box-shadow: var(--shadow-soft);
      background: var(--white);
    }
    
    .meal-plan-table th {
      background: linear-gradient(135deg, var(--primary), var(--primary-light));
      color: var(--white);
      padding: 1.5rem;
      font-weight: 600;
      text-align: left;
      font-size: 1.1rem;
    }
    
    .meal-plan-table td {
      padding: 1.5rem;
      border-bottom: 1px solid rgba(139, 95, 191, 0.1);
      background: var(--white);
      transition: background-color 0.3s ease;
    }
    
    .meal-plan-table tr:hover td {
      background: rgba(139, 95, 191, 0.05);
    }
    
    .meal-plan-table .day-cell {
      font-weight: 600;
      color: var(--primary);
      background: rgba(139, 95, 191, 0.05);
    }
    
    .logout-section {
      text-align: center;
      margin-top: 3rem;
      padding-top: 2rem;
      border-top: 2px solid rgba(139, 95, 191, 0.1);
    }
    
    .logout-link {
      display: inline-flex;
      align-items: center;
      color: var(--gray);
      text-decoration: none;
      font-weight: 500;
      padding: 1rem 2rem;
      border-radius: 50px;
      transition: all 0.3s ease;
      border: 2px solid rgba(139, 95, 191, 0.2);
      background: rgba(255, 255, 255, 0.5);
    }
    
    .logout-link:hover {
      color: var(--danger);
      border-color: var(--danger);
      transform: translateY(-2px);
      background: rgba(255, 255, 255, 0.8);
    }
    
    .logout-icon {
      margin-right: 0.5rem;
      font-size: 1.2rem;
    }
    
    .password-info {
      background: rgba(139, 95, 191, 0.1);
      padding: 1.5rem;
      border-radius: 15px;
      font-size: 0.9rem;
      color: var(--dark);
      margin-top: 1rem;
      border-left: 4px solid var(--primary);
    }
    
    .chat-container {
      background: rgba(255, 255, 255, 0.7);
      padding: 2rem;
      border-radius: 20px;
      backdrop-filter: blur(10px);
      margin-bottom: 2rem;
    }
    
    .chat-input-wrapper {
      position: relative;
      display: flex;
      gap: 1rem;
      align-items: stretch;
    }
    
    .chat-input {
      flex: 1;
      padding: 1.2rem 1.5rem;
      border: 2px solid rgba(139, 95, 191, 0.2);
      border-radius: 15px;
      font-size: 1rem;
      background: rgba(255, 255, 255, 0.9);
    }
    
    .chat-submit {
      padding: 1.2rem 2rem;
      white-space: nowrap;
    }
    
    @keyframes fadeIn {
      from { opacity: 0; transform: translateY(20px); }
      to { opacity: 1; transform: translateY(0); }
    }
    
    @media (max-width: 768px) {
      .container {
        padding: 2rem;
        margin: 10px;
        border-radius: 20px;
      }
      
      .brand-name {
        font-size: 2.5rem;
      }
      
      .brand-logo {
        font-size: 3rem;
      }
      
      .btn-row {
        grid-template-columns: 1fr;
      }
      
      .chat-input-wrapper {
        flex-direction: column;
      }
      
      .recipe-card {
        padding: 2rem;
      }
      
      h2 {
        font-size: 1.8rem;
      }
      
      .recipe-title {
        font-size: 2rem;
      }
    }
    
    .fridge-icon-container {
      position: absolute;
      top: 3rem;
      right: 3rem;
      z-index: 100; /* Ensures it stays on top of other content */
    }

    .fridge-icon-container a {
      text-decoration: none;
      font-size: 2.5rem;
      transition: transform 0.2s ease-in-out;
      display: block;
    }

    .fridge-icon-container a:hover {
      transform: scale(1.15) rotate(10deg);
    }
  </style>
  
  <!-- Prevent back button cache issues -->
  <script>
    // Prevent browser caching to fix back/forward button issues
    window.addEventListener('pageshow', function(event) {
      if (event.persisted) {
        window.location.reload();
      }
    });
    
    // Disable back button for authenticated pages
    if (window.location.pathname !== '/') {
      history.pushState(null, null, location.href);
      window.onpopstate = function() {
        history.go(1);
      };
    }
  </script>
</head>
<body>

  <div class="container">
    <div class="fridge-icon-container">
      <a href="{{ url_for('static', filename='smart_fridge_page.html') }}" title="Open Smart Fridge">🧊</a>
    </div>
    <div class="brand">
      <span class="brand-logo">🍽️</span>
      <div class="brand-name">PlatePilot</div>
      <div class="brand-tagline">Your Smart Culinary Companion</div>
    </div>
    {{ content|safe }}
    {% if session.get('user') %}
      <div class="logout-section">
        <a href="{{ url_for('logout') }}" class="logout-link">
          <span class="logout-icon">👋</span>
          Logout
        </a>
      </div>
    {% endif %}
  </div>
</body>
</html>
"""

# Modern Login UI
LOGIN_UI = """
<h2>Welcome Back!</h2>
<p class="subtitle">Sign in to continue your culinary journey</p>

{% if message %}
  <div class="alert {{ 'alert-error' if '❌' in message else 'alert-success' }}">{{ message }}</div>
{% endif %}

<div class="form-container">
  <form method="post">
    <div class="form-group">
      <label class="form-label">Username</label>
      <input name="username" type="text" class="form-input" placeholder="Enter your username" required />
    </div>
    
    <div class="form-group">
      <label class="form-label">Password</label>
      <input name="password" type="password" class="form-input" placeholder="Enter your password" required />
    </div>
    
    <div class="btn-row">
      <button name="login" type="submit" class="btn btn-primary">Sign In</button>
      <button name="signup" type="submit" class="btn btn-success">Create Account</button>
    </div>
    
    <div class="password-info">
      <strong>Password Requirements:</strong><br>
      • Minimum 6 characters<br>
      • At least one digit<br>
      • At least one special character (!@#$%^&*...)
    </div>
  </form>
</div>
"""

# Modern Profile UI
PROFILE_UI = """
<div class="recipe-header">
  <span class="recipe-icon">👨‍🍳</span>
  <h2>Welcome, {{ username }}!</h2>
  <p class="recipe-description">Tell us about your culinary preferences to get personalized recommendations</p>
</div>

<div class="form-container">
  <form method="post">
    <div class="form-group">
      <label class="form-label">Preferred Language</label>
      <input name="language" type="text" class="form-input" placeholder="e.g., English, Spanish, Hindi" value="{{ user_profile.language }}" required />
    </div>
    
    <div class="form-group">
      <label class="form-label">Dietary Preference</label>
      <input name="diet" type="text" class="form-input" placeholder="e.g., Vegetarian, Vegan, Mediterranean, Keto" value="{{ user_profile.diet }}" required />
    </div>
    
    <div class="form-group">
      <label class="form-label">Food Allergies</label>
      <input name="allergies" type="text" class="form-input" placeholder="e.g., Nuts, Dairy, Gluten (comma separated)" value="{{ ', '.join(user_profile.allergies) }}" />
    </div>
    
    <div class="form-group">
      <label class="form-label">Foods You Love</label>
      <input name="likes" type="text" class="form-input" placeholder="e.g., Chicken, Rice, Tomatoes (comma separated)" value="{{ ', '.join(user_profile.likes) }}" />
    </div>
    
    <div class="form-group">
      <label class="form-label">Foods You Dislike</label>
      <input name="hates" type="text" class="form-input" placeholder="e.g., Mushrooms, Spinach, Fish (comma separated)" value="{{ ', '.join(user_profile.hates) }}" />
    </div>
    
    <button type="submit" class="btn btn-warning" style="width: 100%;">Save My Preferences</button>
  </form>
</div>
"""

# Modern Chat UI
CHAT_UI = """

<div class="recipe-header">
  <span class="recipe-icon"></span>
  <h2>Hello, {{ username }}!</h2>
  <p class="recipe-description">What would you like to cook today? Ask for a recipe or weekly meal plan.</p>
</div>

<div class="chat-container">
  <form method="post">
    <div class="chat-input-wrapper">
      <input name="msg" type="text" class="chat-input" placeholder="Try: 'Quick chicken curry recipe' or 'Vegetarian weekly meal plan'" required />
      <button type="submit" class="btn btn-primary chat-submit">Get Recipe</button>
    </div>
  </form>
</div>

{% if response_html %}
  {{ response_html|safe }}
{% endif %}
"""

def generate_response_html(ai_response):
    """Generate modern HTML for AI responses"""
    if ai_response.get("type") == "recipe":
        recipe = ai_response
        youtube_embed_link = recipe.get("youtube_link", "https://www.youtube.com/embed/dQw4w9WgXcQ")
        
        steps_html = "".join(f"<li>{step}</li>" for step in recipe.get("steps", []))
        ingredients_html = "".join(f"<li>{ing}</li>" for ing in recipe.get("ingredients", []))
        
        return f"""
        <div class="recipe-card">
          <div class="recipe-header">
            <span class="recipe-icon">👨‍🍳</span>
            <h3 class="recipe-title">{recipe.get('title', 'Recipe')}</h3>
            <p class="recipe-description">{recipe.get('description', '')}</p>
          </div>
          
          <div class="video-container">
            <iframe src="{youtube_embed_link}" frameborder="0" 
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" 
                    allowfullscreen></iframe>
          </div>
          
          <div class="recipe-section">
            <div class="section-header">
              <span class="section-icon">🛒</span>
              <h4 class="section-title">Ingredients</h4>
            </div>
            <ul class="recipe-list">
              {ingredients_html}
            </ul>
          </div>
          
          <div class="recipe-section">
            <div class="section-header">
              <span class="section-icon">📝</span>
              <h4 class="section-title">Instructions</h4>
            </div>
            <ol class="recipe-list numbered">
              {steps_html}
            </ol>
          </div>
        </div>
        """
    
    elif ai_response.get("type") == "weekly_plan":
        plan = ai_response.get("plan", [])
        table_rows = ""
        for day in plan:
            meals = day.get("meals", {})
            table_rows += f"""
            <tr>
              <td class="day-cell">{day.get("day", "N/A")}</td>
              <td>{meals.get("Breakfast", "N/A")}</td>
              <td>{meals.get("Lunch", "N/A")}</td>
              <td>{meals.get("Dinner", "N/A")}</td>
            </tr>
            """
        
        return f"""
        <div class="recipe-card">
          <div class="recipe-header">
            <span class="recipe-icon">📅</span>
            <h3 class="recipe-title">Your Weekly Meal Plan</h3>
            <p class="recipe-description">Here's your personalized 7-day meal plan based on your preferences</p>
          </div>
          
          <table class="meal-plan-table">
            <thead>
              <tr>
                <th>Day</th>
                <th>🌅 Breakfast</th>
                <th>🌞 Lunch</th>
                <th>🌙 Dinner</th>
              </tr>
            </thead>
            <tbody>
              {table_rows}
            </tbody>
          </table>
        </div>
        """
    
    return "<div class='alert alert-error'>❌ Unexpected response format. Please try again.</div>"

# ---------------- Routes ----------------
@app.route("/", methods=["GET","POST"])
@no_cache
def index():
    # Clear any existing session to prevent back button issues
    if request.method == "GET" and session.get("user"):
        session.clear()
    
    if session.get("user"): 
        return redirect(url_for("chat"))
    
    message = ""
    if request.method=="POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()
        
        if not username or not password:
            message = "❌ Username and password are required."
        else:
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
                        session.permanent = True
                        return redirect(url_for("profile"))
                    except sqlite3.IntegrityError:
                        message = "❌ User already exists!"
            elif "login" in request.form:
                row = db.execute("SELECT * FROM users WHERE username=?", (username,)).fetchone()
                if row and (check_password_hash(row["password"], password) or row["password"]==password):
                    session["user"]=username
                    session.permanent = True
                    if not row["language"]: 
                        return redirect(url_for("profile"))
                    return redirect(url_for("chat"))
                message = "❌ Invalid username or password!"
    
    content = render_template_string(LOGIN_UI, message=message)
    return render_template_string(BASE_UI, content=content)

@app.route("/profile", methods=["GET","POST"])
@login_required
@no_cache
def profile():
    username = session["user"]
    profile = get_user_profile(username) or {"language":"","diet":"","allergies":[],"likes":[],"hates":[]}
    
    if request.method=="POST":
        def _to_json(s): 
            return json.dumps([x.strip() for x in (s or "").split(",") if x.strip()])
        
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
@login_required
@no_cache
def chat():
    username = session["user"]
    profile = get_user_profile(username)
    
    if not profile or not profile.get("language"):
        return redirect(url_for("profile"))

    response_html = ""

    if request.method == "POST":
        msg = (request.form.get("msg") or "").strip()
        if not msg:
            response_html = "<div class='alert alert-error'>Please enter a query.</div>"
        else:
            try:
                res = generate_recipe_or_plan(profile, msg)
                response_html = generate_response_html(res)
            except Exception as e:
                logging.exception("Error generating response")
                response_html = "<div class='alert alert-error'>❌ Something went wrong. Please try again.</div>"

    content = render_template_string(CHAT_UI, username=username, response_html=response_html)
    return render_template_string(BASE_UI, content=content)

@app.route("/logout")
@no_cache
def logout():
    session.clear()
    response = make_response(redirect(url_for("index")))
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

if __name__=="__main__":
    init_db()
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT",5000)), debug=False)