import pandas as pd
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import train_test_split as sk_train_test_split
from sklearn.metrics import mean_squared_error, mean_absolute_error
from scipy.sparse import issparse



recipes = {
    'recipe_id': [101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115],
    'title': ['Spicy Chicken Curry', 'Vegan Salad Bowl', 'Italian Pasta', 'Quick Omelette', 'Steak Dinner', 
              'Chocolate Cake', 'Fish Tacos', 'Lentil Soup', 'Smoothie', 'Classic Burger', 'Hot Chocolate', 
              'Iced Coffee', 'Vegetable Stew', 'Chicken Biryani', 'Fruit Platter'],
    'content': ['chicken, curry, rice, spicy, onion, tomato, warm', 'lettuce, nuts, dressing, vegan, healthy, light, cold', 'pasta, tomato, cheese, basil, garlic, italian, neutral', 'eggs, cheese, pepper, quick, easy, neutral', 'beef, potato, butter, heavy, grill, neutral',
                'flour, sugar, chocolate, sweet, dessert, neutral', 'fish, lime, corn, spicy, tortilla, neutral', 'lentil, vegetable, water, healthy, warm', 'fruit, yogurt, milk, breakfast, quick, cold', 'beef, bun, cheese, sauce, fastfood, neutral',
                'milk, chocolate, sweet, warm, drink', 'coffee, ice, cold, drink', 'carrot, potato, broth, vegetable, warm', 'chicken, rice, spices, heavy, warm', 'fruit, light, healthy, cold'],
    'cuisine': ['Indian', 'Vegetarian', 'Italian', 'Breakfast', 'Western', 'Dessert', 'Mexican', 'Vegan', 'Breakfast', 'Western', 'Drink', 'Drink', 'Vegan', 'Indian', 'Dessert']
}
recipes_df = pd.DataFrame(recipes)
recipes_df.set_index('recipe_id', inplace=True)


ratings_data = {
    'user_id': [1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9, 9, 9, 10, 10, 10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15, 16, 16],
    'recipe_id': [101, 103, 104, 114, 102, 104, 109, 115, 101, 102, 105, 108, 104, 109, 106, 102, 103, 107, 110, 112, 101, 106, 108, 113, 103, 105, 107, 102, 102, 107, 111, 113, 108, 109, 114, 101, 106, 110, 111, 112, 103, 105, 104, 109, 101, 104, 102, 107, 103, 114, 104, 109],
    'rating': [5, 3, 5, 4, 4, 5, 4, 3, 2, 5, 4, 5, 5, 4, 3, 5, 5, 2, 4, 5, 4, 5, 3, 4, 4, 3, 5, 4, 5, 5, 4, 5, 4, 5, 5, 5, 5, 5, 3, 4, 3, 5, 5, 4, 5, 4, 5, 5, 4, 5, 4, 5],
    
    'context_time_of_day': ['Dinner', 'Dinner', 'Breakfast', 'Dinner', 'Lunch', 'Breakfast', 'Breakfast', 'Dessert', 'Dinner', 'Lunch', 'Dinner', 'Lunch', 'Breakfast', 'Breakfast', 'Dessert', 'Lunch', 'Dinner', 'Lunch', 'Dinner', 'Lunch', 'Dinner', 'Dessert', 'Lunch', 'Dinner', 'Dinner', 'Dinner', 'Lunch', 'Lunch', 'Lunch', 'Lunch', 'Drink', 'Dinner', 'Dinner', 'Breakfast', 'Dinner', 'Dessert', 'Dessert', 'Dinner', 'Drink', 'Drink', 'Dinner', 'Dinner', 'Breakfast', 'Breakfast', 'Dinner', 'Breakfast', 'Lunch', 'Lunch', 'Dinner', 'Dinner', 'Breakfast', 'Breakfast'],
    'context_weather': ['Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Sunny', 'Cloudy', 'Sunny', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Sunny', 'Sunny', 'Cloudy', 'Rainy', 'Rainy', 'Sunny', 'Cloudy', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Sunny', 'Cloudy', 'Rainy', 'Sunny', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Rainy', 'Cloudy', 'Sunny', 'Sunny', 'Rainy', 'Sunny', 'Cloudy', 'Sunny', 'Rainy', 'Rainy', 'Sunny', 'Cloudy'],
    'proximity_score': [0.8, 0.7, 0.9, 0.8, 0.9, 0.8, 0.9, 0.7, 0.6, 0.9, 0.7, 0.8, 0.9, 0.8, 0.7, 0.9, 0.8, 0.7, 0.9, 0.8, 0.6, 0.9, 0.7, 0.8, 0.9, 0.6, 0.7, 0.8, 0.9, 0.8, 0.7, 0.9, 0.8, 0.9, 0.7, 0.8, 0.9, 0.8, 0.7, 0.6, 0.9, 0.8, 0.9, 0.7, 0.8, 0.9, 0.7, 0.8, 0.9, 0.8, 0.9, 0.8]
}
ratings_df = pd.DataFrame(ratings_data)




tfidf = TfidfVectorizer(stop_words='english')
tfidf_matrix = tfidf.fit_transform(recipes_df['content'])
content_sim = cosine_similarity(tfidf_matrix, tfidf_matrix)
content_sim_df = pd.DataFrame(content_sim, index=recipes_df.index, columns=recipes_df.index)


def get_cb_score(user_id, recipe_id, new_user_profile=None):
    is_valid_new_profile = issparse(new_user_profile) and new_user_profile.nnz > 0
    
    if user_id == 999 and is_valid_new_profile:
        target_recipe_features = tfidf_matrix[recipes_df.index.get_loc(recipe_id)]
        cb_score = cosine_similarity(new_user_profile, target_recipe_features).flatten()[0]
        return cb_score
    
    user_history = ratings_df[(ratings_df['user_id'] == user_id) & (ratings_df['rating'] >= 4)]
    if user_history.empty:
        return 0.5 
    
    liked_recipes = user_history['recipe_id'].tolist()
    target_recipe_sims = content_sim_df.loc[recipe_id, liked_recipes]
    cb_score = target_recipe_sims.mean() if not target_recipe_sims.empty else 0.0
    return cb_score



user_item_matrix = ratings_df.pivot_table(index='user_id', columns='recipe_id', values='rating').fillna(0)
user_similarity = cosine_similarity(user_item_matrix)
user_similarity_df = pd.DataFrame(user_similarity, index=user_item_matrix.index, columns=user_item_matrix.index)

def get_cf_score(user_id, recipe_id, k=3):
    global_mean = user_item_matrix.replace(0, np.nan).stack().mean()
    if user_id not in user_item_matrix.index or recipe_id not in user_item_matrix.columns:
        return (global_mean - 1) / 4.0 if not np.isnan(global_mean) else 0.5

    similar_users = user_similarity_df[user_id].drop(user_id).sort_values(ascending=False)
    valid_neighbors = user_item_matrix.index[user_item_matrix.loc[:, recipe_id] > 0]
    top_k_neighbors = similar_users[similar_users.index.isin(valid_neighbors)].head(k)
    
    if top_k_neighbors.empty or np.sum(np.abs(top_k_neighbors.values)) == 0:
        return (global_mean - 1) / 4.0 if not np.isnan(global_mean) else 0.5 
    
    neighbor_ratings = user_item_matrix.loc[top_k_neighbors.index, recipe_id]
    neighbor_weights = top_k_neighbors.values
    
    user_means = user_item_matrix.replace(0, np.nan).mean(axis=1)
    user_mean = user_means.loc[user_id] if user_id in user_means and not np.isnan(user_means.loc[user_id]) else global_mean
    
    deviations = neighbor_ratings - user_means.loc[top_k_neighbors.index]
    
    if np.sum(np.abs(neighbor_weights)) == 0:
         return (global_mean - 1) / 4.0 if not np.isnan(global_mean) else 0.5 

    predicted_rating = user_mean + (np.sum(neighbor_weights * deviations) / np.sum(np.abs(neighbor_weights)))
    predicted_rating = np.clip(predicted_rating, 1.0, 5.0)

    cf_score = (predicted_rating - 1.0) / 4.0 
    return cf_score



def get_context_score(user_id, recipe_id, current_time_of_day, user_location, current_weather):
    target_cuisine = recipes_df.loc[recipe_id, 'cuisine']
    recipe_content = recipes_df.loc[recipe_id, 'content']
    
    
    time_match = 1.0 if (current_time_of_day in target_cuisine or current_time_of_day == target_cuisine) else 0.0

    
    weather_score = 0.0
    is_warm_dish = 'warm' in recipe_content
    is_cold_dish = 'cold' in recipe_content or 'light' in recipe_content
    
    if current_weather in ['Rainy', 'Cloudy', 'Cold'] and is_warm_dish:
        weather_score = 1.0  
    elif current_weather in ['Sunny', 'Hot'] and is_cold_dish:
        weather_score = 1.0  
    elif current_weather in ['Sunny', 'Hot'] and is_warm_dish:
        weather_score = 0.3 

    
    if user_id == 999:
        proximity_match = 0.9
    else:
        
        proximity_match = ratings_df[(ratings_df['user_id'] == user_id) & (ratings_df['recipe_id'] == recipe_id)]['proximity_score'].mean()
        proximity_match = proximity_match if not pd.isna(proximity_match) else 0.7 
    
    
    return 0.7 * time_match + 0.4 * weather_score + 0.3 * proximity_match



alpha = 0.8
beta = 0.3 

def get_hybrid_recommendation(user_id, current_time_of_day, user_location, current_weather, new_user_profile, all_recipe_ids, N=3):
    hybrid_scores = {}
    for recipe_id in all_recipe_ids:
        
        cb_score = get_cb_score(user_id, recipe_id, new_user_profile)
        cf_score = get_cf_score(user_id, recipe_id) 
        
        context_score = get_context_score(user_id, recipe_id, current_time_of_day, user_location, current_weather)
        
        hybrid_score = (alpha * cb_score) + ((1 - alpha) * cf_score) + (beta * context_score)
        
        hybrid_scores[recipe_id] = hybrid_score

    recommended_ids = sorted(hybrid_scores, key=hybrid_scores.get, reverse=True)[:N]
    
    recommendations = []
    for rid in recommended_ids:
        title = recipes_df.loc[rid, 'title']
        cuisine = recipes_df.loc[rid, 'cuisine']
        score = hybrid_scores[rid]
        recommendations.append(f"({cuisine}) {title} [Score: {score:.4f}]")
        
    return recommendations



def gather_user_input():
    print("\n--- Welcome to Culinary Compass: New User Setup ---")
    user_name = input("Enter your name: ")
    user_city = input("Enter your current city/location (e.g., Chennai): ")
    current_weather = input("Enter current weather (e.g., Sunny, Cold, Rainy): ").strip().capitalize()
    fav_ingredients = input("List your favorite ingredients (comma-separated, e.g., chicken, basil, egg): ").lower().split(',')
    disliked_ingredients = input("List ingredients you dislike (comma-separated, e.g., fish, nuts): ").lower().split(',')
    time_of_day = input("What meal are you looking for now? (e.g., Breakfast, Lunch, Dinner, Dessert): ").strip().capitalize()
    
    fav_str = " ".join([i.strip() for i in fav_ingredients if i.strip()])
    
    user_vector = tfidf.transform([fav_str])
    
    return user_name, user_city, time_of_day, current_weather, user_vector, fav_str, disliked_ingredients


USER_ID_NEW = 999
all_items = recipes_df.index.tolist()

user_name, user_location, current_context, current_weather, new_user_profile_vector, fav_str, disliked_ingredients = gather_user_input()

if new_user_profile_vector.nnz == 0:
    print("\n[Warning] No favorite ingredients provided. Recommendations will be based on popularity and context.")
    new_user_profile_vector = None

valid_recipes = []
for rid, row in recipes_df.iterrows():
    is_disliked = False
    recipe_content = row['content'].lower()
    for dislike in disliked_ingredients:
        dislike_clean = dislike.strip()
        if dislike_clean and dislike_clean in recipe_content:
            is_disliked = True
            break
    if not is_disliked:
        valid_recipes.append(rid)

print(f"\n--- Culinary Compass Recommendations for {user_name} ({current_context}) ---")
print(f"Context: Location={user_location}, Weather={current_weather}")
print("-" * 60)

recommendations = get_hybrid_recommendation(
    user_id=USER_ID_NEW, 
    current_time_of_day=current_context, 
    user_location=user_location, 
    current_weather=current_weather, 
    new_user_profile=new_user_profile_vector, 
    all_recipe_ids=valid_recipes,
    N=3
)

for i, rec in enumerate(recommendations, 1):
    print(f"{i}. {rec}")

print("-" * 60)




train_df, test_df = sk_train_test_split(ratings_df, test_size=0.25, random_state=42)


train_user_item_matrix = train_df.pivot_table(index='user_id', columns='recipe_id', values='rating').fillna(0)
train_user_similarity = cosine_similarity(train_user_item_matrix)
train_user_similarity_df = pd.DataFrame(train_user_similarity, index=train_user_item_matrix.index, columns=train_user_item_matrix.index)


def cf_predict_rating_on_train(user_id, recipe_id, k_val):
    global_mean = train_user_item_matrix.replace(0, np.nan).stack().mean()
    if user_id not in train_user_item_matrix.index or recipe_id not in train_user_item_matrix.columns:
        return global_mean
    
    similar_users = train_user_similarity_df[user_id].drop(user_id).sort_values(ascending=False)
    valid_neighbors = train_user_item_matrix.index[train_user_item_matrix.loc[:, recipe_id] > 0]
    top_k_neighbors = similar_users[similar_users.index.isin(valid_neighbors)].head(k_val)

    if top_k_neighbors.empty or np.sum(np.abs(top_k_neighbors.values)) == 0:
        return global_mean

    neighbor_ratings = train_user_item_matrix.loc[top_k_neighbors.index, recipe_id]
    neighbor_weights = top_k_neighbors.values
    user_means = train_user_item_matrix.replace(0, np.nan).mean(axis=1)
    
    user_mean = user_means.loc[user_id] if user_id in user_means and not np.isnan(user_means.loc[user_id]) else global_mean
    
    deviations = neighbor_ratings - user_means.loc[top_k_neighbors.index]
    
    predicted_rating = user_mean + (np.sum(neighbor_weights * deviations) / np.sum(np.abs(neighbor_weights)))
    
    return np.clip(predicted_rating, 1.0, 5.0)


true_ratings = []
predicted_ratings = []
k_neighbors = 3

for index, row in test_df.iterrows():
    u_id = row['user_id']
    i_id = row['recipe_id']
    true_r = row['rating']
    pred_r = cf_predict_rating_on_train(u_id, i_id, k_neighbors)
    
    true_ratings.append(true_r)
    predicted_ratings.append(pred_r)


rmse = np.sqrt(mean_squared_error(true_ratings, predicted_ratings))


mae = mean_absolute_error(true_ratings, predicted_ratings)


def precision_at_k_cf_on_train(test_df, k=1, threshold=4.0):
    precisions = []
    user_test_groups = test_df.groupby('user_id')
    
    for u_id, group in user_test_groups:
        user_preds = []
        for index, row in group.iterrows():
            i_id = row['recipe_id']
            true_r = row['rating']
            est_r = cf_predict_rating_on_train(u_id, i_id, k_neighbors)
            user_preds.append((est_r, true_r))
        
        user_preds.sort(key=lambda x: x[0], reverse=True)
        n_rec_k = k
        n_rel_and_rec_k = sum((true_r >= threshold) for (est_r, true_r) in user_preds[:k])
        precision = n_rel_and_rec_k / n_rec_k if n_rec_k != 0 else 0
        precisions.append(precision)

    return np.mean(precisions) if precisions else 0.0

p_at_1 = precision_at_k_cf_on_train(test_df, k=1, threshold=4.0)

print("\n--- Model Evaluation (CF Component - User-Based Similarity) ---")
print(f"RMSE (Actual Rating Prediction Error): {rmse:.4f}")
print(f"MAE (Actual Rating Prediction Error): {mae:.4f}")
print(f"Precision@1 (Relevant=Rating>={4.0}): {p_at_1:.4f}")