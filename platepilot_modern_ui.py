"""
PlatePilot - Modern UI Design Templates
Replace the UI templates in your Flask app with these modern designs
"""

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

# You'll also need to update the response HTML generation in your chat route:
# Replace the response_html generation in your generate_recipe_or_plan function with this:

def generate_response_html(ai_response):
    """Generate modern HTML for AI responses"""
    if ai_response.get("type") == "recipe":
        recipe = ai_response
        youtube_embed_link = recipe.get("youtube_link", "").replace("watch?v=", "embed/")
        if "youtube.com/embed/" not in youtube_embed_link:
            youtube_embed_link = "https://www.youtube.com/embed/dQw4w9WgXcQ"
        
        steps_html = "".join(f"<li>{step}</li>" for step in recipe.get("steps", []))
        ingredients_html = "".join(f"<li>{ing}</li>" for ing in recipe.get("ingredients", []))
        
        return f"""
        <div class="recipe-card">
          <h3 class="recipe-title">{recipe.get('title', 'Recipe')}</h3>
          <p style="color: var(--gray); font-size: 1.1rem; margin-bottom: 1.5rem;">{recipe.get('description', '')}</p>
          
          <div class="youtube-container">
            <iframe src="{youtube_embed_link}" frameborder="0" 
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" 
                    allowfullscreen></iframe>
          </div>
          
          <div class="recipe-section">
            <h4 class="section-title ingredients">Ingredients</h4>
            <ul style="background: #f8fafc; padding: 1.5rem; border-radius: 12px; border-left: 4px solid var(--success);">
              {ingredients_html}
            </ul>
          </div>
          
          <div class="recipe-section">
            <h4 class="section-title instructions">Instructions</h4>
            <ol style="background: #f8fafc; padding: 1.5rem; border-radius: 12px; border-left: 4px solid var(--primary);">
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
              <td style="font-weight: 600; color: var(--primary);">{day.get("day", "N/A")}</td>
              <td>{meals.get("Breakfast", "N/A")}</td>
              <td>{meals.get("Lunch", "N/A")}</td>
              <td>{meals.get("Dinner", "N/A")}</td>
            </tr>
            """
        
        return f"""
        <div class="recipe-card">
          <h3 class="recipe-title">Your Weekly Meal Plan</h3>
          <p style="color: var(--gray); margin-bottom: 1.5rem;">Here's your personalized 7-day meal plan based on your preferences:</p>
          <table>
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
    
    return "<div class='error-message'>❌ Unexpected response format. Please try again.</div>"