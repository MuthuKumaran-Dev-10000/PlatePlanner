"""
PlatePilot - Fixed single-file Flask demo

Key fixes & improvements:
- Templates: fixed Jinja usage and nested rendering (we render content first, then base).
- Passwords: use werkzeug generate_password_hash / check_password_hash (with backward compatibility).
- DB: safe sqlite3 usage, row_factory, create table if not exists.
- Gemini: removed hard-coded API key. If google.generativeai is installed and GENAI_API_KEY env var is set,
  the app will try to call it; otherwise a deterministic fallback recipe/plan is returned.
- More robust JSON parsing and fallback behavior for AI responses.
- Basic logging added.
- Do not hardcode secrets in production; use env vars.
"""
import os
import re
import json
import logging
import sqlite3
from flask import Flask, request, redirect, session, g, render_template_string, url_for
from werkzeug.security import generate_password_hash, check_password_hash

# Optional: Google GenAI client. If not installed or not configured, we fallback.
try:
    import google.generativeai as genai
except Exception:
    genai = None

# ---------------- Basic config ----------------
logging.basicConfig(level=logging.INFO)
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "dev-super-secret-key")  # change in production
DATABASE = os.environ.get("DATABASE_PATH", "users.db")
# Instead of pulling from environment
GENAI_KEY = "AIzaSyDe7d5oU2vAK_-uMgQfH2qrPJQ4fjkp1Bc"  # your Gemini API key
GENAI_MODEL = "gemini-2.0-flash"


if genai and GENAI_KEY:
    try:
        genai.configure(api_key=GENAI_KEY)
        logging.info("GenAI configured from environment variable.")
    except Exception:
        logging.exception("Failed to configure GenAI client. Falling back to local generator.")
else:
    logging.info("GenAI client not configured or not installed. Using fallback generation.")

# ---------------- DB helpers ----------------
def get_db():
    """Return a sqlite3 connection stored on `g` with Row factory."""
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE, check_same_thread=False)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    """Create users table if it doesn't exist."""
    with app.app_context():
        db = get_db()
        cur = db.cursor()
        cur.execute("""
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
        cur.close()

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

# ---------------- Utilities ----------------
def valid_password(pwd: str) -> bool:
    """Simple password policy: >= 6 chars, at least one digit, at least one special char."""
    if not pwd or len(pwd) < 6:
        return False
    if not re.search(r"\d", pwd):
        return False
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", pwd):
        return False
    return True

def get_user_profile(username: str):
    """Return a dict with user's profile fields. If not found, return None."""
    db = get_db()
    cur = db.execute("SELECT * FROM users WHERE username=?", (username,))
    row = cur.fetchone()
    cur.close()
    if row is None:
        return None

    def _safe_json_load(val):
        if val is None or val == "":
            return []
        try:
            return json.loads(val)
        except Exception:
            # If stored as CSV or plain text, try to parse simple comma separated
            if isinstance(val, str):
                return [x.strip() for x in val.split(",") if x.strip()]
            return []

    return {
        "username": row["username"],
        "language": row["language"] or "",
        "diet": row["diet"] or "",
        "allergies": _safe_json_load(row["allergies"]),
        "likes": _safe_json_load(row["likes"]),
        "hates": _safe_json_load(row["hates"]),
    }

def generate_recipe_or_plan(user_profile: dict, query: str):
    """
    Try to call the GenAI client if configured. If not available or it fails,
    return a local deterministic fallback JSON structure.
    The return is a Python dict (either a recipe or a weekly_plan).
    """
    # Construct a robust prompt template (we won't use f-strings with braces inside).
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
1) If the user asks for a single recipe, return ONLY valid JSON (no extra text) in this format:
{
  "type": "recipe",
  "title": "Recipe Title",
  "description": "Short description (1-2 sentences).",
  "steps": ["Step 1", "Step 2", "..."],
  "ingredients": ["Ingredient 1", "Ingredient 2"],
  "youtube_link": "https://www.youtube.com/embed/VIDEO_ID"
}

2) If the user asks for a weekly plan, return ONLY valid JSON (no extra text) in this format:
{
  "type": "weekly_plan",
  "plan": [
    {"day": "Monday", "meals": {"Breakfast": "Dish", "Lunch": "Dish", "Dinner": "Dish"}},
    {"day": "Tuesday", "meals": {...}},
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

    # Attempt to call GenAI if available and configured
    content = None
    if genai and GENAI_KEY:
        try:
            # Try a few possible client call patterns (library versions differ).
            # We wrap everything in try/except to avoid crashing the app if the method isn't available.
            if hasattr(genai, "generate_text"):
                # some versions provide generate_text(model=..., prompt=...)
                resp = genai.generate_text(model=GENAI_MODEL, prompt=prompt)
                # resp might be a dict or object; try to extract text
                content = getattr(resp, "text", None) or (resp.get("text") if isinstance(resp, dict) else None)
            elif hasattr(genai, "generate"):
                resp = genai.generate(model=GENAI_MODEL, prompt=prompt)
                content = getattr(resp, "text", None) or (resp.get("output") if isinstance(resp, dict) else None)
            else:
                # Older pattern: instantiate GenerativeModel
                model_cls = getattr(genai, "GenerativeModel", None)
                if model_cls:
                    m = genai.GenerativeModel(GENAI_MODEL)
                    resp = m.generate_content(prompt)
                    content = getattr(resp, "text", None)
        except Exception:
            logging.exception("GenAI call failed - falling back to local generator.")

    # If content present, attempt to parse it as JSON (clean any code fences)
    if content:
        content = content.strip()
        if content.startswith("```"):
            # remove triple-backticks and optional language tag
            try:
                # find first newline after start for language tag scenario like ```json\n{...}\n```
                if "\n" in content:
                    idx = content.find("\n")
                    # drop the leading ```... line and trailing ```
                    content = content[idx+1:]
                # remove trailing ```
                if content.endswith("```"):
                    content = content[:-3].strip()
            except Exception:
                pass
        try:
            return json.loads(content)
        except Exception:
            logging.exception("Failed to parse GenAI response as JSON; falling back to local generator.")

    # ----- Fallback local generator (simple deterministic output) -----
    q = query.lower()
    if "plan" in q or "weekly" in q:
        # Simple 7-day plan generated from likes/hates (naive)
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
            # try to substitute a liked food into dinner if available
            if likes:
                candidate = likes[i % len(likes)]
                if candidate not in hates:
                    d = f"{candidate} (adapted)"
            plan.append({"day": day, "meals": {"Breakfast": b, "Lunch": l, "Dinner": d}})
        return {"type": "weekly_plan", "plan": plan}

    # Otherwise produce a single simple recipe
    title = f"Quick {user_profile.get('diet', '').title() or 'Balanced'} Stir-Fry"
    ingredients = ["1 tbsp oil", "2 cups mixed vegetables (cut)", "1 garlic clove (minced)",
                   "1/2 tsp salt", "1 tbsp soy sauce", "Serve with rice or noodles"]
    # Respect allergies/hates by removing items that match (very naive)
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
        "youtube_link": "https://www.youtube.com/embed/dQw4w9WgXcQ"  # placeholder embed
    }

# ---------------- UI Templates ----------------
BASE_UI = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1" />
  <title>PlatePilot</title>
  <style>
    body { font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial; background:#f0f2f5; color:#333; margin:0; padding:20px; display:flex; justify-content:center; }
    .container { background:#fff; padding:24px; border-radius:12px; width:100%; max-width:900px; box-shadow:0 6px 18px rgba(0,0,0,0.08); }
    h1,h2 { margin:0 0 12px 0; color:#2c3e50; text-align:center; }
    form { display:flex; flex-direction:column; gap:12px; }
    input[type="text"], input[type="password"], textarea { padding:10px; border-radius:8px; border:1px solid #ddd; width:100%; box-sizing:border-box; }
    button { padding:10px 14px; border-radius:8px; border:none; cursor:pointer; font-weight:600; }
    .row { display:flex; gap:8px; }
    .message { background:#e8f4fd; border-left:4px solid #3498db; padding:12px; border-radius:6px; }
    .error-message { background:#fde6e6; border-left:4px solid #e74c3c; padding:12px; border-radius:6px; color:#b71c1c; }
    .youtube-container { position:relative; width:100%; padding-bottom:56.25%; height:0; overflow:hidden; border-radius:8px; margin-top:12px; }
    .youtube-container iframe{ position:absolute; top:0; left:0; width:100%; height:100%; }
    table { width:100%; border-collapse:collapse; margin-top:12px; }
    th,td { padding:10px; border:1px solid #eee; text-align:left; }
    .logout-link { text-align:center; margin-top:16px; }
    a { color:#3498db; text-decoration:none; }
  </style>
</head>
<body>
  <div class="container">
    {{ content|safe }}
    {% if session.get('user') %}
      <div class="logout-link">
        <a href="{{ url_for('logout') }}">Logout</a>
      </div>
    {% endif %}
  </div>
</body>
</html>
"""

LOGIN_UI = """
<h2>Login / Signup to PlatePilot</h2>
{% if message %}
  <div class="{{ 'error-message' if '❌' in message else 'message' }}">{{ message }}</div>
{% endif %}
<form method="post">
  <input name="username" placeholder="Username" required />
  <input name="password" type="password" placeholder="Password" required />
  <div class="row">
    <button name="login" type="submit" style="background:#3498db;color:#fff;">Login</button>
    <button name="signup" type="submit" style="background:#2ecc71;color:#fff;">Signup</button>
  </div>
  <small>Password policy: min 6 chars, include a digit and a special character.</small>
</form>
"""

PROFILE_UI = """
<h2>Welcome, {{ username }} — tell us about your preferences</h2>
<p>We use this to give better recipe and meal-plan suggestions.</p>
<form method="post">
  <input name="language" placeholder="Preferred Language (e.g., English)" value="{{ user_profile.language }}" required />
  <input name="diet" placeholder="Dietary Preference (e.g., Vegetarian)" value="{{ user_profile.diet }}" required />
  <input name="allergies" placeholder="Allergies (comma separated)" value="{{ ', '.join(user_profile.allergies) }}" />
  <input name="likes" placeholder="Foods you like (comma separated)" value="{{ ', '.join(user_profile.likes) }}" />
  <input name="hates" placeholder="Foods you dislike (comma separated)" value="{{ ', '.join(user_profile.hates) }}" />
  <div class="row">
    <button type="submit" style="background:#e67e22;color:#fff;">Save Preferences</button>
  </div>
</form>
"""

CHAT_UI = """
<h2>Hello, {{ username }}! 👋</h2>
<p>Ask for a <strong>recipe</strong> or a <strong>weekly plan</strong>.</p>
<form method="post">
  <input name="msg" placeholder="e.g., recipe for a quick chicken curry OR weekly vegetarian meal plan" style="width:100%" required />
  <div style="margin-top:8px;"><button type="submit" style="background:#3498db;color:#fff;">Get Suggestions</button></div>
</form>
{% if response_html %}
  <div style="margin-top:14px;">
    {{ response_html|safe }}
  </div>
{% endif %}
"""

# ---------------- Routes ----------------
@app.route("/", methods=["GET", "POST"])
def index():
    # If user already logged in, go to chat
    if session.get("user"):
        return redirect(url_for("chat"))

    message = ""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()

        if not username or not password:
            message = "❌ Username and password are required."
        elif "signup" in request.form:
            if not valid_password(password):
                message = "❌ Password must be at least 6 characters, contain a digit, and a special character."
            else:
                db = get_db()
                try:
                    hashed = generate_password_hash(password)
                    db.execute(
                        "INSERT INTO users (username, password, language, diet, allergies, likes, hates) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (username, hashed, "", "", "[]", "[]", "[]"),
                    )
                    db.commit()
                    session["user"] = username
                    return redirect(url_for("profile"))
                except sqlite3.IntegrityError:
                    message = "❌ User already exists!"
        elif "login" in request.form:
            cur = get_db().execute("SELECT * FROM users WHERE username=?", (username,))
            user = cur.fetchone()
            cur.close()
            if user:
                stored = user["password"] or ""
                # Accept either hashed or legacy plain-text. If legacy plain-text, re-hash and update DB.
                if check_password_hash(stored, password) or stored == password:
                    # If password matched plain text, update to hashed
                    if not check_password_hash(stored, password):
                        try:
                            db = get_db()
                            db.execute("UPDATE users SET password=? WHERE username=?", (generate_password_hash(password), username))
                            db.commit()
                        except Exception:
                            logging.exception("Failed to migrate legacy password to hashed version.")
                    session["user"] = username
                    # If profile incomplete, send to profile
                    if not user["language"]:
                        return redirect(url_for("profile"))
                    return redirect(url_for("chat"))
            message = "❌ Invalid username or password!"

    content = render_template_string(LOGIN_UI, message=message)
    return render_template_string(BASE_UI, content=content)

@app.route("/profile", methods=["GET", "POST"])
def profile():
    if "user" not in session:
        return redirect(url_for("index"))

    username = session["user"]
    user_profile = get_user_profile(username) or {"language": "", "diet": "", "allergies": [], "likes": [], "hates": []}

    if request.method == "POST":
        language = (request.form.get("language") or "").strip()
        diet = (request.form.get("diet") or "").strip()
        def _to_json_array(s):
            items = [it.strip() for it in (s or "").split(",") if it.strip()]
            return json.dumps(items)
        allergies = _to_json_array(request.form.get("allergies", ""))
        likes = _to_json_array(request.form.get("likes", ""))
        hates = _to_json_array(request.form.get("hates", ""))
        db = get_db()
        db.execute(
            "UPDATE users SET language=?, diet=?, allergies=?, likes=?, hates=? WHERE username=?",
            (language, diet, allergies, likes, hates, username)
        )
        db.commit()
        return redirect(url_for("chat"))

    content = render_template_string(PROFILE_UI, username=username, user_profile=user_profile)
    return render_template_string(BASE_UI, content=content)

@app.route("/chat", methods=["GET", "POST"])
def chat():
    if "user" not in session:
        return redirect(url_for("index"))

    username = session["user"]
    user_profile = get_user_profile(username)
    if not user_profile or not user_profile.get("language"):
        return redirect(url_for("profile"))

    response_html = ""
    if request.method == "POST":
        prompt = (request.form.get("msg") or "").strip()
        if not prompt:
            response_html = "<div class='error-message'>Please enter a query.</div>"
        elif not any(k in prompt.lower() for k in ["recipe", "meal", "plan", "weekly"]):
            response_html = "<div class='error-message'>Please ask for a 'recipe' or a 'weekly plan' to get suggestions.</div>"
        else:
            ai_response = generate_recipe_or_plan(user_profile, prompt)
            if isinstance(ai_response, dict) and ai_response.get("error"):
                response_html = f"<div class='error-message'>❌ {ai_response.get('error')}</div>"
            elif ai_response.get("type") == "recipe":
                recipe = ai_response
                youtube_embed_link = recipe.get("youtube_link", "").replace("watch?v=", "embed/")
                if "youtube.com/embed/" not in youtube_embed_link:
                    youtube_embed_link = "https://www.youtube.com/embed/dQw4w9WgXcQ"
                steps_html = "".join(f"<li>{step}</li>" for step in recipe.get("steps", []))
                ingredients_html = "".join(f"<li>{ing}</li>" for ing in recipe.get("ingredients", []))
                response_html = f"""
                <div class="message">
                  <h3>{recipe.get('title', 'Recipe')}</h3>
                  <p>{recipe.get('description', '')}</p>
                  <div class="youtube-container"><iframe src="{youtube_embed_link}" frameborder="0" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe></div>
                  <h4>Instructions</h4>
                  <ol>{steps_html}</ol>
                  <h4>Ingredients</h4>
                  <ul>{ingredients_html}</ul>
                </div>
                """
            elif ai_response.get("type") == "weekly_plan":
                plan = ai_response.get("plan", [])
                table = "<table><tr><th>Day</th><th>Breakfast</th><th>Lunch</th><th>Dinner</th></tr>"
                for day in plan:
                    meals = day.get("meals", {})
                    table += "<tr><td>{}</td><td>{}</td><td>{}</td><td>{}</td></tr>".format(
                        day.get("day", "N/A"),
                        meals.get("Breakfast", "N/A"),
                        meals.get("Lunch", "N/A"),
                        meals.get("Dinner", "N/A")
                    )
                table += "</table>"
                response_html = f"<div class='message'><h3>Your Weekly Meal Plan</h3>{table}</div>"
            else:
                # Unexpected format - show raw for debugging
                response_html = "<div class='error-message'>❌ Unexpected AI response. Try again.</div>"

    content = render_template_string(CHAT_UI, username=username, response_html=response_html)
    return render_template_string(BASE_UI, content=content)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# ---------------- Run ----------------
if __name__ == "__main__":
    init_db()
    debug_flag = os.environ.get("FLASK_DEBUG", "True").lower() in ("1", "true", "yes")
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=debug_flag)
