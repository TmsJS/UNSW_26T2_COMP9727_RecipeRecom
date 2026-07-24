"""Seeds the database with sample recipes on first run (mirrors the data
currently hardcoded in the frontend at src/data/recipes.ts) so the API is
immediately usable end-to-end before the ML teammate loads the full
Food.com dataset via app/ml/data_loader.py."""

from sqlalchemy.orm import Session

from app.models.recipe import Recipe

SAMPLE_RECIPES: list[dict] = [
    {
        "name": "Creamy Garlic Chicken",
        "image": "https://images.unsplash.com/photo-1604908176997-125f25cc6f3d?auto=format&fit=crop&w=900&q=80",
        "calories": 480,
        "cooking_time": 30,
        "ingredients": [
            "Chicken breast",
            "Garlic",
            "Cream",
            "Olive oil",
            "Salt",
            "Black pepper",
        ],
        "instructions": [
            "Season the chicken with salt and pepper.",
            "Heat olive oil in a pan and cook the chicken.",
            "Add garlic and cook for one minute.",
            "Pour in the cream and simmer until thick.",
            "Serve the chicken with the creamy garlic sauce.",
        ],
        "diet": "Non-Vegetarian",
        "tags": [],
    },
    {
        "name": "Tomato Basil Pasta",
        "image": "https://images.unsplash.com/photo-1621996346565-e3dbc646d9a9?auto=format&fit=crop&w=900&q=80",
        "calories": 410,
        "cooking_time": 25,
        "ingredients": ["Pasta", "Tomato", "Garlic", "Fresh basil", "Olive oil"],
        "instructions": [
            "Boil the pasta until cooked.",
            "Cook garlic and tomatoes in olive oil.",
            "Add the cooked pasta to the sauce.",
            "Mix in fresh basil and serve.",
        ],
        "diet": "Vegetarian",
        "tags": [],
    },
    {
        "name": "Vegetable Fried Rice",
        "image": "https://images.unsplash.com/photo-1603133872878-684f208fb84b?auto=format&fit=crop&w=900&q=80",
        "calories": 360,
        "cooking_time": 20,
        "ingredients": ["Rice", "Carrot", "Peas", "Onion", "Soy sauce", "Garlic"],
        "instructions": [
            "Heat oil in a large pan.",
            "Cook the vegetables until slightly soft.",
            "Add cooked rice and soy sauce.",
            "Stir-fry for five minutes and serve.",
        ],
        "diet": "Vegan",
        "tags": [],
    },
    {
        "name": "Chickpea Curry",
        "image": "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=900&q=80",
        "calories": 390,
        "cooking_time": 35,
        "ingredients": [
            "Chickpeas",
            "Tomato",
            "Onion",
            "Garlic",
            "Coconut milk",
            "Curry powder",
        ],
        "instructions": [
            "Cook onion and garlic until soft.",
            "Add tomatoes and curry powder.",
            "Add chickpeas and coconut milk.",
            "Simmer for twenty minutes and serve.",
        ],
        "diet": "Vegan",
        "tags": [],
    },
    {
        "name": "Chicken Rice Bowl",
        "image": "https://images.unsplash.com/photo-1547592180-85f173990554?auto=format&fit=crop&w=900&q=80",
        "calories": 520,
        "cooking_time": 30,
        "ingredients": ["Chicken", "Rice", "Carrot", "Spring onion", "Soy sauce"],
        "instructions": [
            "Cook the rice and keep it warm.",
            "Cook the chicken until golden.",
            "Add vegetables and soy sauce.",
            "Serve the chicken mixture over rice.",
        ],
        "diet": "Non-Vegetarian",
        "tags": [],
    },
]


def seed_recipes(db: Session) -> None:
    """Insert sample recipes if the recipes table is currently empty."""
    existing_count = db.query(Recipe).count()
    if existing_count > 0:
        return

    for recipe_data in SAMPLE_RECIPES:
        db.add(Recipe(**recipe_data))

    db.commit()
