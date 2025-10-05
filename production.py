import os
import re
import json
import logging
import sqlite3
import random
import subprocess
import sys
import uuid
from datetime import timedelta
from flask import Flask, request, redirect, session, g, render_template_string, url_for, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

# ===================================================================================
# 1. APPLICATION CONFIGURATION & SETUP
# ===================================================================================
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "prod-super-secret-key-for-platepilot")
app.permanent_session_lifetime = timedelta(minutes=60)
DATABASE = os.environ.get("DATABASE_PATH", "platepilot.db")
GENAI_KEY = "AIzaSyD8grmA5JrtyG6Ipes5Tvl34KsJeMcVWQE"
GENAI_MODEL = "gemini-2.0-flash"

# Initialize Google GenAI Client
try:
    import google.generativeai as genai
    if GENAI_KEY:
        genai.configure(api_key=GENAI_KEY)
        logging.info("Google GenAI client configured successfully.")
    else:
        genai = None
        logging.warning("GENAI_API_KEY is not set. AI features will use local fallbacks.")
except ImportError:
    genai = None
    logging.warning("Google GenAI client not found (`pip install google-generativeai`). AI features will be disabled.")

# ===================================================================================
# 2. DATABASE SETUP & HELPERS
# ===================================================================================
def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

def init_db():
    with app.app_context():
        db = get_db()
        cursor = db.cursor()
        logging.info("Initializing database schema...")
        # Expanded Users Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            language TEXT,
            diet TEXT,
            allergies TEXT,
            likes TEXT,
            hates TEXT,
            skill_level TEXT,
            time_constraint INTEGER
        )""")
        # Favorites Table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS favorites(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            recipe_uuid TEXT NOT NULL,
            recipe_title TEXT NOT NULL,
            recipe_data TEXT NOT NULL,
            saved_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )""")
        db.commit()
        logging.info("Database initialized.")

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

# ===================================================================================
# 3. DECORATORS & AUTHENTICATION
# ===================================================================================
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return decorated_function

# ===================================================================================
# 4. CORE LOGIC & UTILITY FUNCTIONS
# ===================================================================================
def valid_password(pwd: str) -> bool:
    """Checks if a password meets the security requirements."""
    return bool(pwd and len(pwd) >= 6 and re.search(r"\d", pwd) and re.search(r"[!@#$%^&*(),.?\":{}|<>]", pwd))

def get_user_profile(username: str):
    """Retrieves a user's full profile from the database."""
    db = get_db()
    user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
    if not user:
        return None
    
    def _safe_json_loads(val, default=None):
        if default is None: default = []
        if not val: return default
        try: return json.loads(val)
        except json.JSONDecodeError: return [x.strip() for x in val.split(",") if x.strip()]

    return {
        "id": user["id"],
        "username": user["username"],
        "language": user["language"] or "",
        "diet": user["diet"] or "",
        "allergies": _safe_json_loads(user["allergies"]),
        "likes": _safe_json_loads(user["likes"]),
        "hates": _safe_json_loads(user["hates"]),
        "skill_level": user["skill_level"] or "Beginner",
        "time_constraint": user["time_constraint"] or 60,
    }

# def fetch_youtube_embed_link(query: str, language: str = "English") -> str:
#     """Uses yt-dlp to find the most relevant YouTube video and return an embeddable link."""
#     FALLBACK_VIDEO_ID = "dQw4w9WgXcQ"
#     video_embed_url = f"https://www.youtube.com/embed/{FALLBACK_VIDEO_ID}"

#     try:
#         search_query = f"{query} recipe in {language}"
#         search_term = f"ytsearch1:{search_query}"
#         command = [
#             'yt-dlp', '--print', 'id', '--skip-download',
#             '--match-filter', 'duration < 1800 & !is_live & availability = "public"',
#             search_term
#         ]
#         logging.info(f"Executing yt-dlp command: {' '.join(command)}")
#         result = subprocess.run(command, capture_output=True, text=True, check=True, timeout=20)
#         video_id = result.stdout.strip().split('\n')[0]
#         if video_id and len(video_id) == 11:
#             video_embed_url = f"https://www.youtube.com/embed/{video_id}"
#             logging.info(f"Successfully found YouTube video ID: {video_id}")
#         else:
#             logging.warning("yt-dlp returned invalid ID. Using fallback.")
#     except subprocess.CalledProcessError as e:
#         logging.error(f"yt-dlp search failed (process error): {e.stderr.strip()}")
#     except FileNotFoundError:
#         logging.error("yt-dlp command not found. Please ensure it is installed and in your PATH.")
#     except Exception as e:
#         logging.error(f"An unexpected error occurred during YouTube search: {e}")

#     return video_embed_url

def fetch_youtube_embed_link(query: str, language: str = "English") -> str:
    """Uses yt-dlp to find the most relevant YouTube video and return an embeddable link."""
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

    return video_embed_url

def generate_recipe_or_plan(user_profile: dict, query: str):
    """Generates a recipe or meal plan, preferably using GenAI, with a local fallback."""
    prompt_template = """
You are PlatePilot, a master chef AI. Generate a response based on the user's detailed profile and query.

User Profile:
- Language: {language}
- Diet: {diet}
- Allergies: {allergies}
- Likes: {likes}
- Hates: {hates}
- Cooking Skill: {skill_level}
- Max Time: {time_constraint} minutes

User Query: "{query}"

Instructions:
1. If asking for a single recipe, return ONLY valid JSON in this format. Add a unique UUID for 'recipe_uuid'.
   {{
     "type": "recipe",
     "recipe_uuid": "...",
     "title": "Recipe Title",
     "description": "A short, enticing description.",
     "steps": ["Step 1...", "Step 2...", "..."],
     "ingredients": ["Ingredient 1", "Ingredient 2", "..."],
     "youtube_link": "PLACEHOLDER"
   }}
2. If asking for a weekly plan, return ONLY valid JSON in this format:
   {{
     "type": "weekly_plan",
     "plan": [
       {{"day": "Monday", "meals": {{"Breakfast": "Dish", "Lunch": "Dish", "Dinner": "Dish"}}}},
       ...
     ]
   }}
Adhere STRICTLY to the user's diet, allergies, dislikes, and time constraints.
"""
    prompt = prompt_template.format(
        language=user_profile.get("language", "English"),
        diet=user_profile.get("diet", "any"),
        allergies=", ".join(user_profile.get("allergies", [])),
        likes=", ".join(user_profile.get("likes", [])),
        hates=", ".join(user_profile.get("hates", [])),
        skill_level=user_profile.get("skill_level", "Any"),
        time_constraint=user_profile.get("time_constraint", 999),
        query=query
    )
    
    content = None
    if genai:
        try:
            model = genai.GenerativeModel(GENAI_MODEL)
            response = model.generate_content(prompt)
            content = response.text
        except Exception as e:
            logging.error(f"GenAI call failed: {e}. Falling back to local generator.")

    if content:
        match = re.search(r'\{.*\}', content, re.DOTALL)
        if match:
            try:
                json_response = json.loads(match.group(0))
                if json_response.get("type") == "recipe":
                    title = json_response.get("title", query)
                    json_response["youtube_link"] = fetch_youtube_embed_link(title, user_profile.get("language", "English"))
                    json_response["recipe_uuid"] = str(uuid.uuid4()) # Ensure UUID
                return json_response
            except json.JSONDecodeError:
                logging.error("Failed to parse JSON from GenAI. Using fallback.")
        else:
            logging.warning("No JSON object found in GenAI response. Using fallback.")

    # --- Local Fallback Logic ---
    q_lower = query.lower()
    if "plan" in q_lower or "weekly" in q_lower:
        # Fallback weekly plan
        return {"type": "weekly_plan", "plan": [
            {"day": day, "meals": {"Breakfast": b, "Lunch": l, "Dinner": d}}
            for day, (b, l, d) in zip(
                ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
                [("Oats", "Salad", "Lentils"), ("Smoothie", "Sandwich", "Pasta"), ("Eggs", "Soup", "Stir-fry"),
                 ("Yogurt", "Rice Bowl", "Curry"), ("Toast", "Wraps", "Pizza"), ("Pancakes", "Leftovers", "Roast Veggies"),
                 ("Cereal", "Quinoa Salad", "Bean Chili")]
            )
        ]}
    else:
        # Fallback single recipe
        title = f"Quick {user_profile.get('diet', 'Balanced').title()} Stir-Fry"
        return {
            "type": "recipe", "recipe_uuid": str(uuid.uuid4()),
            "title": title,
            "description": "A simple, versatile stir-fry adaptable to any ingredients.",
            "steps": ["Heat oil in a pan.", "Sauté garlic and add vegetables.", "Stir in sauce and serve hot."],
            "ingredients": ["1 tbsp oil", "2 cups mixed vegetables", "1 clove garlic", "1 tbsp soy sauce"],
            "youtube_link": fetch_youtube_embed_link(title, user_profile.get("language", "English"))
        }

def get_or_create_fridge_contents(username):
    """Generates a semi-random but persistent set of fridge items for a user."""
    if 'fridge_contents' not in session:
        random.seed(username)
        contents = {
            "door": {
                "eggs": random.randint(3, 11),
                "masalas": random.sample(["Turmeric", "Chili Powder", "Coriander", "Garam Masala", "Cumin"], k=random.randint(3, 5)),
                "dairy": random.sample(["Milk (1L)", "Yogurt (500g)", "Cheese", "Butter"], k=random.randint(2, 4))
            },
            "main": {
                "freezer": random.sample(["Frozen Peas", "Ice Cream", "Chicken Breast", "Fish Fillets"], k=random.randint(2, 3)),
                "leftovers": random.sample(["Dal from yesterday", "Leftover Rice", "Last night's pasta"], k=random.randint(0, 2)),
                "fruits": {
                    "total_kg": round(random.uniform(2.0, 5.0), 1),
                    "items": {"Apples": 40, "Bananas": 35, "Oranges": 25}
                },
                "vegetables": {
                    "total_kg": round(random.uniform(4.0, 8.0), 1),
                    "items": {"Tomatoes": 50, "Carrots": 25, "Onions": 25}
                }
            }
        }
        session['fridge_contents'] = contents
    return session['fridge_contents']

# ===================================================================================
# 5. HTML TEMPLATES (SINGLE FILE APPROACH)
# ===================================================================================

# Using f-strings for templating allows for easier dynamic content insertion in a single file
# Note: In a real large-scale app, Jinja2 template files are preferred.

BASE_UI_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="utf-8"/><meta name="viewport" content="width=device-width,initial-scale=1"/>
    <title>PlatePilot - Your Smart Cooking Companion</title>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root { --primary: #6366f1; --primary-dark: #4f46e5; --secondary: #f59e0b; --success: #10b981; --danger: #ef4444; --dark: #0f172a; --gray: #64748b; --white: #ffffff; --bg-gradient: linear-gradient(135deg, #667eea 0%, #764ba2 100%); --card-shadow: 0 10px 15px -3px rgba(0,0,0,0.1), 0 4px 6px -2px rgba(0,0,0,0.05); }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: 'Inter', sans-serif; background: var(--bg-gradient); color: var(--white); min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }
        .container { background: rgba(255, 255, 255, 0.98); backdrop-filter: blur(10px); padding: 2rem; border-radius: 24px; width: 100%; max-width: 1000px; box-shadow: var(--card-shadow); color: var(--dark); animation: slideUp 0.6s ease-out; }
        @keyframes slideUp { from { opacity: 0; transform: translateY(30px); } to { opacity: 1; transform: translateY(0); } }
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 2rem; border-bottom: 1px solid #e5e7eb; padding-bottom: 1rem; }
        .logo { font-size: 2.5rem; font-weight: 700; color: var(--primary); }
        .logo::before { content: '🍽️'; margin-right: 12px; }
        .header-nav a { color: var(--gray); text-decoration: none; font-weight: 500; padding: 0.5rem 1rem; border-radius: 8px; transition: all 0.3s ease; }
        .header-nav a:hover, .header-nav a.active { color: var(--primary); background: #eef2ff; }
        .header-actions { display: flex; gap: 1rem; align-items: center; }
        h2 { text-align: center; color: var(--primary); margin-bottom: 0.5rem; }
        .subtitle { text-align: center; color: var(--gray); margin-bottom: 2rem; font-size: 1.1rem; }
        form { display: flex; flex-direction: column; gap: 1rem; }
        .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
        .form-group label { display: block; font-weight: 500; color: var(--dark); margin-bottom: 0.5rem; }
        input, select { width: 100%; padding: 0.8rem; border: 2px solid #d1d5db; border-radius: 8px; font-size: 1rem; transition: all 0.3s ease; }
        input:focus, select:focus { outline: none; border-color: var(--primary); box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.2); }
        .btn { padding: 1rem 2rem; border: none; border-radius: 12px; font-size: 1rem; font-weight: 600; cursor: pointer; transition: all 0.3s ease; }
        .btn-primary { background: linear-gradient(135deg, var(--primary), var(--primary-dark)); color: var(--white); }
        .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 4px 15px rgba(99, 102, 241, 0.3); }
        .btn-secondary { background: #e5e7eb; color: var(--dark); }
        .btn-danger { background: var(--danger); color: var(--white); }
        .error-message { background: #fee2e2; border-left: 4px solid var(--danger); color: #991b1b; padding: 1rem; border-radius: 8px; margin-bottom: 1rem; }
        .fridge-icon { font-size: 2rem; cursor: pointer; transition: transform 0.2s; }
        .fridge-icon:hover { transform: scale(1.1); }
        #fridge-modal { display: none; position: fixed; z-index: 1000; left: 0; top: 0; width: 100%; height: 100%; background-color: rgba(0,0,0,0.6); backdrop-filter: blur(5px); animation: fadeIn 0.3s; }
        .fridge-content { position: relative; background: #e2e8f0; border-radius: 20px; margin: 5% auto; padding: 20px; width: 90%; max-width: 800px; display: flex; box-shadow: 0 25px 50px -12px rgba(0,0,0,0.4); border: 8px solid #94a3b8; }
        .fridge-door { flex: 1; padding: 20px; border-right: 4px solid #94a3b8; }
        .fridge-main { flex: 2; padding: 20px; }
        .fridge-rack { background: rgba(255,255,255,0.5); border: 1px solid #cbd5e1; border-radius: 8px; padding: 15px; margin-bottom: 20px; }
        .fridge-rack h4 { margin: 0 0 10px 0; color: var(--dark); border-bottom: 2px solid var(--primary); padding-bottom: 5px; }
        .fridge-rack ul { list-style: none; padding: 0; }
        .fridge-rack li { background: #fff; padding: 8px; border-radius: 6px; margin-bottom: 5px; box-shadow: 0 1px 3px rgba(0,0,0,0.05); }
        .close-fridge { position: absolute; top: 15px; right: 25px; color: #334155; font-size: 35px; font-weight: bold; cursor: pointer; }
        #toast-container { position: fixed; top: 20px; right: 20px; z-index: 9999; }
        .toast { background-color: var(--dark); color: white; padding: 15px 20px; border-radius: 8px; margin-bottom: 10px; box-shadow: 0 4px 12px rgba(0,0,0,0.15); animation: slideIn 0.3s ease, fadeOut 0.3s ease 2.7s; }
        @keyframes slideIn { from { transform: translateX(100%); } to { transform: translateX(0); } }
        @keyframes fadeOut { from { opacity: 1; } to { opacity: 0; } }
        @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
    </style>
</head>
<body>
    <div id="toast-container"></div>
    <div class="container">
        {header_content}
        {main_content}
    </div>
    {fridge_modal_content}
    <script>
        function showToast(message, type = 'success') {{
            const container = document.getElementById('toast-container');
            const toast = document.createElement('div');
            toast.className = 'toast';
            toast.textContent = message;
            if(type === 'error') toast.style.backgroundColor = 'var(--danger)';
            container.appendChild(toast);
            setTimeout(() => toast.remove(), 3000);
        }}
    </script>
</body>
</html>
"""

HEADER_LOGGED_IN_TEMPLATE = """
<div class="header">
    <div class="logo">PlatePilot</div>
    <nav class="header-nav">
        <a href="{chat_url}" class="{chat_active}">Chat</a>
        <a href="{favorites_url}" class="{favorites_active}">My Favorites</a>
    </nav>
    <div class="header-actions">
        <div class="fridge-icon" onclick="toggleFridge()">🧊</div>
        <a href="{logout_url}" class="btn btn-secondary">Logout</a>
    </div>
</div>
"""

HEADER_LOGGED_OUT_TEMPLATE = """
<div class="header" style="justify-content: center;">
    <div class="logo">PlatePilot</div>
</div>
"""

FRIDGE_MODAL_TEMPLATE = """
<div id="fridge-modal">
    <div class="fridge-content">
        <span class="close-fridge" onclick="toggleFridge()">&times;</span>
        <div class="fridge-door">
            <div class="fridge-rack"><h4>🥚 Eggs</h4><ul><li>{eggs} eggs remaining</li></ul></div>
            <div class="fridge-rack"><h4>🌶️ Masalas</h4><ul>{masalas_html}</ul></div>
            <div class="fridge-rack"><h4>🥛 Dairy & More</h4><ul>{dairy_html}</ul></div>
        </div>
        <div class="fridge-main">
            <div class="fridge-rack"><h4>🧊 Freezer</h4><ul>{freezer_html}</ul></div>
            <div class="fridge-rack"><h4>🍲 Leftovers</h4>{leftovers_html}</div>
            <div class="fridge-rack"><h4>🍎 Fruits ({fruits_kg} kg)</h4><ul>{fruits_html}</ul></div>
            <div class="fridge-rack"><h4>🥦 Vegetables ({veg_kg} kg)</h4><ul>{veg_html}</ul></div>
            <button class="btn btn-primary" style="width:100%; margin-top:1rem;" onclick="suggestFromFridge()">Cook with what I have!</button>
        </div>
    </div>
</div>
<script>
    function toggleFridge() {{ document.getElementById('fridge-modal').style.display = document.getElementById('fridge-modal').style.display === 'block' ? 'none' : 'block'; }}
    function suggestFromFridge() {{
        const fridgeItems = {fridge_items_js};
        let query = "Suggest a recipe with: " + fridgeItems.join(', ');
        document.getElementById('chat-input').value = query;
        toggleFridge();
        document.getElementById('chat-form').dispatchEvent(new Event('submit'));
    }}
</script>
"""

LOGIN_UI_TEMPLATE = """
<h2>Welcome to Your Culinary Journey</h2>
<p class="subtitle">Sign in to discover personalized recipes and meal plans</p>
{message_html}
<form method="post">
    <div class="form-group"><label>Username</label><input name="username" type="text" required /></div>
    <div class="form-group"><label>Password</label><input name="password" type="password" required /></div>
    <button name="login" type="submit" class="btn btn-primary" style="width:100%">Sign In</button>
    <button name="signup" type="submit" class="btn btn-secondary" style="width:100%">Create Account</button>
</form>
"""

PROFILE_UI_TEMPLATE = """
<h2>Welcome, {username}!</h2>
<p class="subtitle">Let's set up your taste profile for personalized recommendations.</p>
<form method="post">
    <div class="form-grid">
        <div class="form-group"><label>Preferred Language</label><input name="language" type="text" value="{p[language]}" required /></div>
        <div class="form-group"><label>Dietary Preference</label><input name="diet" type="text" value="{p[diet]}" required /></div>
        <div class="form-group"><label>Cooking Skill</label>
            <select name="skill_level">
                <option value="Beginner" {"selected" if p['skill_level'] == 'Beginner' else ''}>Beginner</option>
                <option value="Intermediate" {"selected" if p['skill_level'] == 'Intermediate' else ''}>Intermediate</option>
                <option value="Expert" {"selected" if p['skill_level'] == 'Expert' else ''}>Expert</option>
            </select>
        </div>
        <div class="form-group"><label>Max Cooking Time (mins)</label><input name="time_constraint" type="number" value="{p[time_constraint]}" required /></div>
    </div>
    <div class="form-group"><label>Food Allergies (comma-separated)</label><input name="allergies" type="text" value="{allergies_str}" /></div>
    <div class="form-group"><label>Foods You Love (comma-separated)</label><input name="likes" type="text" value="{likes_str}" /></div>
    <div class="form-group"><label>Foods You Dislike (comma-separated)</label><input name="hates" type="text" value="{hates_str}" /></div>
    <button type="submit" class="btn btn-primary" style="width: 100%;">Save & Start Cooking</button>
</form>
"""

CHAT_UI_TEMPLATE = """
<h2>Hello, {username}!</h2>
<p class="subtitle">What would you like to cook? Ask for a recipe or a weekly meal plan.</p>
<form id="chat-form">
  <div style="position: relative;">
    <input name="msg" id="chat-input" type="text" class="chat-input" placeholder="e.g., 'Quick paneer butter masala' or 'Vegetarian weekly plan'" required />
    <button type="submit" class="btn btn-primary" style="position:absolute; right:8px; top:50%; transform: translateY(-50%); padding: 0.5rem 1rem;">Generate</button>
  </div>
</form>
<div id="response-container" style="margin-top: 2rem;"></div>
<script>
    document.getElementById('chat-form').addEventListener('submit', async function(e) {
        e.preventDefault();
        const input = document.getElementById('chat-input');
        const msg = input.value.trim();
        if (!msg) return;

        const responseContainer = document.getElementById('response-container');
        responseContainer.innerHTML = '<div style="text-align:center; padding: 2rem; color: var(--gray);">Generating your recipe...</div>';

        try {
            const response = await fetch("{generate_url}", {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ msg: msg })
            });
            if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);
            const data = await response.json();
            
            let html = '';
            if (data.type === 'weekly_plan') {
                html = '<h3>Your Weekly Meal Plan</h3><table><tr><th>Day</th><th>Breakfast</th><th>Lunch</th><th>Dinner</th></tr>';
                data.plan.forEach(day => { html += `<tr><td>${day.day}</td><td>${day.meals.Breakfast}</td><td>${day.meals.Lunch}</td><td>${day.meals.Dinner}</td></tr>`; });
                html += '</table>';
            } else if (data.type === 'recipe') {
                const ingredients = data.ingredients.map(i => `<li>${i}</li>`).join('');
                const steps = data.steps.map(s => `<li>${s}</li>`).join('');
                html = `
                        <div style="border:1px solid #e5e7eb; padding: 1.5rem; border-radius: 12px;">
                            <div style="display:flex; justify-content: space-between; align-items: center;">
                                <h3>${data.title}</h3>
                                <button class="btn btn-secondary" onclick="saveFavorite('${data.recipe_uuid}')">Save to Favorites</button>
                            </div>
                            <p>${data.description}</p>
                            <div style="position: relative; padding-bottom: 56.25%; height: 0; overflow: hidden; max-width: 100%; margin: 1rem 0; border-radius: 12px;">
                                <iframe src="${data.youtube_link}" frameborder="0" allowfullscreen style="position: absolute; top: 0; left: 0; width: 100%; height: 100%;"></iframe>
                            </div>
                            <h4>Ingredients</h4><ul>${ingredients}</ul>
                            <h4>Steps</h4><ol>${steps}</ol>
                            <script>
                                // Store recipe data temporarily for saving
                                window.recipes = window.recipes || {};
                                window.recipes['${data.recipe_uuid}'] = ${JSON.stringify(data)};
                            </script>
                        </div>`;
            }
            responseContainer.innerHTML = html;
        } catch (error) {
            console.error('Fetch Error:', error);
            responseContainer.innerHTML = '<div class="error-message">❌ Something went wrong. Please try again.</div>';
        }
    });
    async function saveFavorite(recipeUuid) {
        const recipeData = window.recipes[recipeUuid];
        if (!recipeData) { showToast('Could not find recipe data to save.', 'error'); return; }

        try {
            const response = await fetch("{favorite_url}", {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(recipeData)
            });
            const result = await response.json();
            if (response.ok) {
                showToast(result.message || 'Recipe saved to favorites!');
            } else {
                showToast(result.error || 'Failed to save recipe.', 'error');
            }
        } catch(e) { showToast('An error occurred.', 'error'); }
    }
</script>
"""

FAVORITES_UI_TEMPLATE = """
<h2>My Favorite Recipes</h2>
<p class="subtitle">Your hand-picked collection of culinary delights.</p>
<div id="favorites-list">
    {favorites_html}
</div>
<script>
async function deleteFavorite(favId) {{
    if (!confirm('Are you sure you want to delete this recipe?')) return;
    try {{
        const response = await fetch(`/favorite/${{favId}}/delete`, {{ method: 'POST' }});
        const result = await response.json();
        if (response.ok) {{
            showToast('Recipe deleted!');
            document.getElementById(`fav-${{favId}}`).remove();
        }} else {{
            showToast(result.error || 'Failed to delete.', 'error');
        }}
    }} catch(e) {{ showToast('An error occurred.', 'error'); }}
}}
</script>
"""

# ===================================================================================
# 6. FLASK ROUTES
# ===================================================================================
def render_page(main_content, fridge_contents=None, active_page=None):
    """Helper to render the base UI with content."""
    if "user" in session:
        header_content = HEADER_LOGGED_IN_TEMPLATE.format(
            chat_url=url_for('chat'),
            favorites_url=url_for('favorites'),
            logout_url=url_for('logout'),
            chat_active='active' if active_page == 'chat' else '',
            favorites_active='active' if active_page == 'favorites' else ''
        )
    else:
        header_content = HEADER_LOGGED_OUT_TEMPLATE

    fridge_modal_content = ""
    if fridge_contents:
        fc = fridge_contents
        fridge_items = fc['door']['masalas'] + fc['door']['dairy'] + fc['main']['freezer'] + \
                       list(fc['main']['fruits']['items'].keys()) + list(fc['main']['vegetables']['items'].keys())
        if fc['door']['eggs'] > 0: fridge_items.append('Eggs')
        
        fridge_modal_content = FRIDGE_MODAL_TEMPLATE.format(
            eggs=fc['door']['eggs'],
            masalas_html="".join(f"<li>{item}</li>" for item in fc['door']['masalas']),
            dairy_html="".join(f"<li>{item}</li>" for item in fc['door']['dairy']),
            freezer_html="".join(f"<li>{item}</li>" for item in fc['main']['freezer']),
            leftovers_html="<ul>" + "".join(f"<li>{item}</li>" for item in fc['main']['leftovers']) + "</ul>" if fc['main']['leftovers'] else "<p>No leftovers!</p>",
            fruits_kg=fc['main']['fruits']['total_kg'],
            fruits_html="".join(f"<li>{item} (~{ (fc['main']['fruits']['total_kg'] * p / 100):.1f} kg)</li>" for item, p in fc['main']['fruits']['items'].items()),
            veg_kg=fc['main']['vegetables']['total_kg'],
            veg_html="".join(f"<li>{item} (~{ (fc['main']['vegetables']['total_kg'] * p / 100):.1f} kg)</li>" for item, p in fc['main']['vegetables']['items'].items()),
            fridge_items_js=json.dumps(fridge_items)
        )

    return render_template_string(BASE_UI_TEMPLATE, header_content=header_content, main_content=main_content, fridge_modal_content=fridge_modal_content)

@app.route("/", methods=["GET", "POST"])
def index():
    if "user" in session:
        return redirect(url_for("chat"))

    message_html = ""
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = (request.form.get("password") or "").strip()
        db = get_db()
        
        if "signup" in request.form:
            if not valid_password(password):
                message_html = '<div class="error-message">Password invalid. Must be 6+ chars, with a digit & special character.</div>'
            else:
                try:
                    db.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, generate_password_hash(password)))
                    db.commit()
                    session["user"] = username
                    return redirect(url_for("profile"))
                except sqlite3.IntegrityError:
                    message_html = '<div class="error-message">Username already exists.</div>'
        elif "login" in request.form:
            user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
            if user and check_password_hash(user["password"], password):
                session["user"] = username
                session.permanent = True
                return redirect(url_for("chat"))
            message_html = '<div class="error-message">Invalid username or password.</div>'
            
    content = LOGIN_UI_TEMPLATE.format(message_html=message_html)
    return render_page(main_content=content)

@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    username = session["user"]
    user_profile = get_user_profile(username)

    if request.method == "POST":
        def _to_json(s): return json.dumps([x.strip() for x in (s or "").split(",") if x.strip()])
        db = get_db()
        db.execute("""
            UPDATE users SET language=?, diet=?, allergies=?, likes=?, hates=?, skill_level=?, time_constraint=?
            WHERE username=?
        """, (
            request.form.get("language", "").strip(),
            request.form.get("diet", "").strip(),
            _to_json(request.form.get("allergies", "")),
            _to_json(request.form.get("likes", "")),
            _to_json(request.form.get("hates", "")),
            request.form.get("skill_level", "Beginner"),
            int(request.form.get("time_constraint", 60)),
            username
        ))
        db.commit()
        return redirect(url_for("chat"))

    content = PROFILE_UI_TEMPLATE.format(
        username=username, p=user_profile,
        allergies_str=", ".join(user_profile['allergies']),
        likes_str=", ".join(user_profile['likes']),
        hates_str=", ".join(user_profile['hates'])
    )
    return render_page(main_content=content, active_page='profile')


@app.route("/chat")
@login_required
def chat():
    profile = get_user_profile(session["user"])
    if not profile or not profile.get("diet"):
        return redirect(url_for("profile"))
    
    fridge_contents = get_or_create_fridge_contents(session["user"])
    content = CHAT_UI_TEMPLATE.format(
        username=session["user"],
        generate_url=url_for('generate'),
        favorite_url=url_for('add_favorite')
    )
    return render_page(main_content=content, fridge_contents=fridge_contents, active_page='chat')

@app.route("/favorites")
@login_required
def favorites():
    profile = get_user_profile(session["user"])
    db = get_db()
    favs = db.execute("SELECT * FROM favorites WHERE user_id = ? ORDER BY saved_at DESC", (profile['id'],)).fetchall()

    favorites_html = ""
    if not favs:
        favorites_html = "<p>You haven't saved any recipes yet. Go to the chat and find something you like!</p>"
    else:
        for fav in favs:
            recipe = json.loads(fav['recipe_data'])
            favorites_html += f"""
            <div id="fav-{fav['id']}" style="border:1px solid #e5e7eb; padding: 1rem; border-radius: 12px; margin-bottom: 1rem;">
                <h4>{recipe['title']}</h4>
                <p>{recipe['description']}</p>
                <button class="btn btn-danger" onclick="deleteFavorite({fav['id']})">Delete</button>
            </div>
            """
    content = FAVORITES_UI_TEMPLATE.format(favorites_html=favorites_html)
    return render_page(main_content=content, active_page='favorites')

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

# ===================================================================================
# 7. API ENDPOINTS (for JavaScript calls)
# ===================================================================================
@app.route("/generate", methods=["POST"])
@login_required
def generate():
    msg = request.json.get("msg", "").strip()
    if not msg:
        return jsonify({"error": "Empty query"}), 400
    profile = get_user_profile(session["user"])
    result = generate_recipe_or_plan(profile, msg)
    return jsonify(result)

@app.route("/favorite", methods=["POST"])
@login_required
def add_favorite():
    profile = get_user_profile(session["user"])
    recipe_data = request.json
    db = get_db()
    
    # Check if already favorited
    existing = db.execute("SELECT id FROM favorites WHERE user_id = ? AND recipe_uuid = ?", (profile['id'], recipe_data['recipe_uuid'])).fetchone()
    if existing:
        return jsonify({"message": "Recipe is already in your favorites."}), 200

    db.execute(
        "INSERT INTO favorites (user_id, recipe_uuid, recipe_title, recipe_data) VALUES (?, ?, ?, ?)",
        (profile['id'], recipe_data['recipe_uuid'], recipe_data['title'], json.dumps(recipe_data))
    )
    db.commit()
    return jsonify({"message": "Recipe saved!"}), 201

@app.route("/favorite/<int:fav_id>/delete", methods=["POST"])
@login_required
def delete_favorite(fav_id):
    profile = get_user_profile(session["user"])
    db = get_db()
    db.execute("DELETE FROM favorites WHERE id = ? AND user_id = ?", (fav_id, profile['id']))
    db.commit()
    return jsonify({"message": "Favorite deleted."}), 200

# ===================================================================================
# 8. APPLICATION RUNNER
# ===================================================================================
if __name__ == "__main__":
    with app.app_context():
        init_db()
    logging.info("Starting Flask application...")
    # For production, use a proper WSGI server like Gunicorn or Waitress.
    # Example: gunicorn --bind 0.0.0.0:5000 production:app
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)