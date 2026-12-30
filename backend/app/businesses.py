"""The four side businesses and what you can create for each. Analytics and weekly checks run for all of them."""

BUSINESSES: dict[str, dict] = {
    "code-craft-space": {
        "name": "Code Craft Space",
        "site": "https://www.codecraftspace.com",
        "repo": "wafafatima66/code-craft-room",
        "ga4": "G-Q7TVEL5XEE",
        # Published posts live in the blog database; the site reads them through public_api.py.
        # The repo file is only where the older posts were imported from (import_posts.py).
        "blog": {"store": "database", "branch": "master", "posts": "src/data/blog-posts.json", "topics": "published-topics.md", "author": "Fatima Amir",
                 "categories": ["Marketing", "Automation", "Online Ordering"]},
        "contact": True,
        "api_key": "code_craft_space_api_key",
        "instagram": None,
        "agents": ["blog"],
    },
    "product-shelf": {
        "name": "Product Shelf",
        "brand": "My Product Shelf",  # the name shown on images
        "site": "https://my-product-shelf.vercel.app",
        "repo": "wafafatima66/my-product-shelf",
        "folder": r"D:\product-rack",  # local copy, named in the to-do prompts
        "ga4": "G-3DC668NFF8",
        "instagram": "cody_with_creative",
        "instagram_token": "instagram_token_product_shelf",
        "blog": {"store": "database", "author": "Fatima Amir",
                 "categories": ["Selling Online", "Product Catalogs", "Social Selling", "Small Business"]},
        "contact": True,
        "api_key": "product_shelf_api_key",
        "sellers": True,  # its accounts, shops and products are kept here (product_shelf.py)
        "agents": ["blog", "instagram"],
    },
    "patchlet": {
        "name": "Patchlet",
        "site": "https://patchlet-app.vercel.app",
        "repo": "wafafatima66/patchlet-web",
        "folder": r"D:\Scrapbook App\web",
        "app_folder": r"D:\Scrapbook App\scrapbook",
        "ga4": "G-2MHN62VPMB",
        # Blog writing is switched off for now: add "blog" to agents to bring it back. It publishes through GitHub.
        "blog": {"branch": "main", "posts": "src/content/posts.ts",
                 "categories": ["Journaling", "Scrapbooking", "Habits", "How-to", "Ideas"]},
        "contact": True,
        # A static site can't keep a key secret, so its form sends from the browser, and only from these places:
        # the website, the Android app, and the site while you develop it.
        "contact_from": ["https://patchlet-app.vercel.app", "https://localhost", "http://localhost:3000"],
        "instagram": "patchlet_app",
        "instagram_token": "instagram_token_patchlet",
        "play_package": "com.patchlet.app",
        "journal": True,  # its app keeps journals, streaks and downloads here (patchlet.py)
        "agents": [],
    },
    "fun-factory": {
        "name": "Fun Factory",
        "site": None,
        "repo": None,
        "instagram": "the.funfactory26",
        "instagram_token": "instagram_token_fun_factory",
        "shop": True,  # products and earnings (shop.py)
        "video_day": 1,  # Tuesday: puts "Make this week's video" on the to-do list (scheduler.py)
        "agents": ["video"],
    },
}
